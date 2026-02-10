# DocFlow 🌊

**DocFlow** is a premium, intelligent document companion that allows you to chat with your PDFs effortlessly. Built with a high-end interface and a resilient AI engine.

## Features ✨

- 📄 **Seamless PDF Ingestion**: Upload documents and they are ready for questioning in seconds.
- 🎨 **Premium UI**: A sleek "Midnight & Aurora" interface designed for a superior user experience.
- 🛡️ **Ultra-Resilient AI**: Smart rotation between multiple Gemini API keys and automatic failover to OpenAI.
- 🔒 **Privacy Focused**: Uses session-only, in-memory storage. Your data is cleared whenever the server restarts.
- ⚡ **Blazing Fast**: Optimized semantic search using the `all-MiniLM-L6-v2` embedding model.

## Prerequisites

- Python 3.13+
- Google Gemini API Key(s)
- OpenAI API Key (Optional fallback)

## Setup Instructions 🚀

### 1. Install Dependencies

```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file with your keys:

```env
GOOGLE_API_KEY=key1,key2,key3
OPENAI_API_KEY=your_openai_key
```

### 3. Run DocFlow

```bash
python main.py
```

Open [http://localhost:8000](http://localhost:8000) to start your session!

## Tech Stack 🛠️

- **FastAPI**: Modern web framework
- **Qdrant**: Vector storage (running in-memory)
- **Sentence Transformers**: Embedding generation
- **Google Gemini**: Primary LLM (Flash & Lite versions)
- **OpenAI**: Fail-safe fallback LLM
- **Vanilla CSS**: Custom premium styling

## License

MIT
