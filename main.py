from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from data_loader import load_and_chunk_pdf, embed_texts
from vector_db import QdrantStorage
import google.generativeai as genai
from openai import OpenAI
import os
import uuid
from pydantic import BaseModel
from dotenv import load_dotenv

import logging

# Configure logging to file
logging.basicConfig(
    filename='app.log',
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

# Initialize OpenAI Client
openai_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# Configure Gemini with Key Rotation
api_keys = [k.strip() for k in os.getenv("GOOGLE_API_KEY", "").split(",") if k.strip()]
current_key_idx = 0

def get_next_key() -> str:
    global current_key_idx
    if not api_keys:
        return ""
    key = api_keys[current_key_idx]
    current_key_idx = (current_key_idx + 1) % len(api_keys)
    return key

# Initial configuration (will be updated during rotation if needed)
if api_keys:
    genai.configure(api_key=api_keys[0])

logger.info(f"Application starting with {len(api_keys)} API keys...")

qdrant = QdrantStorage()

app = FastAPI()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.get("/")
def serve_ui():
    return FileResponse("static/index.html")

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/health")
def health():
    return {"status": "DocFlow is online"}


@app.post("/clear-database")
async def clear_database():
    qdrant.clear_all()
    return {"status": "Database cleared successfully"}


@app.post("/ingest-pdf")
async def ingest_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files allowed")

    file_id = f"{uuid.uuid4()}.pdf"
    logger.info(f"Ingesting PDF: {file.filename}")
    path = os.path.join(UPLOAD_DIR, file_id)

    with open(path, "wb") as f:
        f.write(await file.read())

    try:
        chunks = load_and_chunk_pdf(path)
        if not chunks:
            logger.warning(f"No text found in {file.filename}")
            raise HTTPException(status_code=400, detail="No text found in PDF")

        vectors = embed_texts(chunks)
        ids = [str(uuid.uuid4()) for _ in chunks]
        payloads = [{"text": c, "source": file.filename} for c in chunks]

        qdrant.upsert(ids, vectors, payloads)
        logger.info(f"Successfully ingested {file.filename} ({len(chunks)} chunks)")
    except Exception as e:
        logger.error(f"Error during ingestion of {file.filename}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "file_id": file_id,
        "chunks": len(chunks)
    }


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


@app.post("/query")
async def query_rag(req: QueryRequest):
    logger.info(f"Processing query: {req.query}")
    # 1) Embed the user query
    try:
        query_vec = embed_texts([req.query])[0]
    except Exception as e:
        logger.error(f"Embedding error: {e}")
        return {"answer": "I'm sorry, I had trouble understanding your question. Please try again.", "sources": []}

    # 2) Retrieve similar chunks from Qdrant
    results = qdrant.search(query_vec, top_k=req.top_k)

    # results is now a dict: {"contexts": [...], "sources": [...]}
    contexts = results.get("contexts", [])
    sources = results.get("sources", [])

    if not contexts:
        logger.info("No relevant context found for query.")
        return {"answer": "I'm sorry, but I couldn't find specific information about that in the uploaded documents.", "sources": []}

    # 3) Construct grounded prompt
    context_block = "\n\n".join(f"- {c}" for c in contexts)
    prompt = (
        "You are a helpful assistant. Use ONLY the following context to answer the question.\n\n"
        f"Context:\n{context_block}\n\n"
        f"Question: {req.query}\n\n"
        "If the answer is not in the context, say 'I'm sorry, but I couldn't find specific information about that in the uploaded documents.'.\n"
        "Answer:"
    )

    # 4) Call Gemini with multiple fallbacks, retries, and key rotation
    # Confirming available models: 2.0-flash, 2.0-flash-lite, flash-latest, flash-lite-latest
    models_to_try = [
        "gemini-2.0-flash", 
        "gemini-2.0-flash-lite", 
        "gemini-flash-latest", 
        "gemini-flash-lite-latest"
    ]
    answer = None
    
    import time
    from google.api_core import exceptions
    
    # Try all Gemini models
    for model_name in models_to_try:
        if answer: break
        
        # Try each Gemini model with available keys
        for attempt in range(len(api_keys)):
            try:
                # Rotate key
                current_key = get_next_key()
                if current_key:
                    genai.configure(api_key=current_key)
                
                logger.info(f"Attempting query with {model_name} using key {current_key_idx} (Attempt {attempt+1})...")
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                
                try:
                    answer = response.text
                    if answer: 
                        logger.info(f"Successfully generated answer using {model_name}")
                        break
                except ValueError:
                    logger.warning(f"Safety filter blocked response for {model_name}")
                    answer = "I'm sorry, I encountered a policy restriction and couldn't process that specific query."
                    break
            except exceptions.ResourceExhausted:
                logger.warning(f"Rate limit hit for key {current_key_idx} on {model_name}. Rotating...")
                time.sleep(1) # Small pause before rotating to next key
                continue
            except Exception as e:
                logger.error(f"Error with {model_name} on key {current_key_idx}: {e}")
                if "404" in str(e):
                    # If model doesn't exist, skip to next model immediately
                    break
                continue 
        
    # --- Emergency OpenAI Fallback ---
    if not answer:
        logger.warning("All Gemini keys and models exhausted. Triggering OpenAI Fallback...")
        try:
            openai_response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant for DocFlow. Use ONLY the provided context and follow tone instructions from the user prompt."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1000
            )
            answer = openai_response.choices[0].message.content
            logger.info("Successfully generated answer using OpenAI (GPT-4o-mini)")
        except Exception as oe:
            logger.error(f"Emergency OpenAI Fallback Failed: {oe}")
            answer = "I'm sorry, I'm currently experiencing high demand across all my systems. Please try again in a moment."


    return {
        "answer": answer,
        "sources": sources
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)