# MeroUni AI Service

FastAPI microservice providing PDF metadata extraction, semantic search, and
grounded RAG answers for the MeroUni Django app. It uses a local Ollama model
and a ChromaDB vector store.

## Endpoints

| Method | Path       | Description |
|--------|------------|-------------|
| GET    | `/`        | Health check |
| POST   | `/extract` | Upload a PDF (`multipart/form-data`, field `file`) and get structured `ResourceMetadata` |
| POST   | `/search`  | `{"query": "..."}` → semantic matches + a short generated answer |
| POST   | `/rag`     | `{"query": "..."}` → grounded answer with validated citations |

## Configuration

All settings are read from environment variables at startup:

| Variable | Default | Purpose |
|----------|---------|---------|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `qwen2.5-coder:3b` | Model used for extraction and generation |
| `OLLAMA_TIMEOUT` | `120` | Seconds before an Ollama request times out |
| `AI_DISTANCE_THRESHOLD` | `1.5` | Maximum ChromaDB distance for a match to be considered relevant |
| `AI_MAX_CONTEXT_CHARS` | `6000` | Maximum context text sent to the model per RAG request |
| `AI_HYDE_ENABLED` | `1` | Generate a hypothetical answer (HyDE) to improve retrieval; set `0` to disable |
| `AI_MAX_UPLOAD_BYTES` | `20971520` (20 MB) | Maximum accepted PDF upload size |
| `CHROMA_PATH` | `./chroma_db` | ChromaDB persistence directory |

## Running locally

From this directory, bind to localhost only - the service has no authentication:

```bash
uv run uvicorn main:app --host 127.0.0.1 --port 8002 --reload
```

The Django app reaches the service through the `AI_SERVICE_URL` setting
(default `http://127.0.0.1:8002`, override in `.env`). Never expose this
port publicly without adding authentication in front of it.

## Tests

The tests mock Ollama and ChromaDB, so they run without a model server or a
vector database:

```bash
uv run pytest tests -q
```

> Note: this directory is a member of the uv workspace declared in the repo-root
> `pyproject.toml`, so dependencies are shared with the root `.venv`. Use
> `uv sync --all-packages` from the repository root to keep both the Django and
> AI dependencies installed.
