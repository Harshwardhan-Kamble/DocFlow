import fitz  # PyMuPDF
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()

model = SentenceTransformer("all-MiniLM-L6-v2")  # 384-dim embeddings

def load_and_chunk_pdf(path: str, chunk_size=800, overlap=150):
    doc = fitz.open(path)
    text = ""
    for page in doc:
        text += page.get_text()

    chunks = []
    i = 0
    while i < len(text):
        chunks.append(text[i:i + chunk_size])
        i += chunk_size - overlap

    return chunks


def embed_texts(texts: list[str]) -> list[list[float]]:
    return model.encode(texts, normalize_embeddings=True).tolist()