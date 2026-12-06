# MeroUni v2 🎓

**An Intelligent, AI-Powered Academic Resource Hub for Lumbini Technological University (LTU)**

MeroUni v2 is a full-stack, microservice-based **Retrieval-Augmented Generation (RAG)** platform that turns static university PDFs into an interactive, queryable knowledge base. Instead of just hosting files, MeroUni **reads them** — students upload a syllabus, lab manual, or past paper, and instantly chat with it to get **direct answers with exact page-level citations**.

> Powered by a **local LLM (Ollama/Qwen 2.5)** and **vector search (ChromaDB)** — 100% free, privacy-first, and zero cloud API cost.

---

## 📖 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Prerequisites](#-prerequisites)
- [Getting Started](#-getting-started)
  - [1. Clone the Repository](#1-clone-the-repository)
  - [2. Environment Variables](#2-environment-variables)
  - [3. Run with Docker Compose (Recommended)](#3-run-with-docker-compose-recommended)
  - [4. Manual Setup (Development)](#4-manual-setup-development)
- [Usage](#-usage)
- [API Reference](#-api-reference)
- [Testing](#-testing)
- [Project Structure](#-project-structure)
- [Evaluation Metrics](#-evaluation-metrics)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)
- [License](#-license)
- [Acknowledgements](#-acknowledgements)

---

## ✨ Features

- 📤 **Smart PDF Upload** — Upload syllabi, lab manuals, past papers, and notes.
- 🤖 **AI Metadata Extraction** — Automatically predicts **semester, subject, and document type** using Pydantic-validated LLM outputs (zero hallucinated fields).
- 🔍 **Semantic Search** — Find content by meaning, not just keywords.
- 💬 **Chat with Documents** — Ask natural-language questions and get **direct answers with exact page-level citations**.
- 🛡️ **Grounding Guardrail** — Refuses out-of-scope questions via similarity threshold (no made-up answers).
- 🔒 **Privacy-First** — All AI runs **locally** via Ollama; no student data leaves your machine/network.
- 💸 **Zero Cost** — No paid cloud LLM APIs. Ever.
- 👥 **User Accounts & Admin Moderation** — Django auth, document dashboard, and admin review.
- ✅ **Well-Tested** — 66+ passing unit tests (39 AI tests + 27 web tests).

---

## 🏗️ Architecture

```
┌────────────────────────┐        ┌────────────────────────────────────────┐
│  Django Web App        │  REST  │        FastAPI AI Microservice          │
│  - Auth / Users        │◄──────►│  ┌───────────┐   ┌──────────────────┐   │
│  - Upload UI           │        │  │ Ingestion │   │  Query / RAG     │   │
│  - Document Dashboard  │        │  │ PyMuPDF   │   │  retriever + LLM │   │
│  - Chat interface      │        │  └─────┬─────┘   └────────┬─────────┘   │
│  - Admin moderation    │        │        ▼                  ▼             │
└───────────┬────────────┘        │  ┌───────────┐   ┌──────────────────┐   │
            │                     │  │ Chunking  │   │  ChromaDB        │   │
            ▼                     │  │ + Embeds  │──►│  (vector store)  │   │
     ┌─────────────┐              │  └───────────┘   └──────────────────┘   │
     │ PostgreSQL  │              │        │                                │
     │ (metadata,  │              │        ▼                                │
     │  users,     │              │  ┌───────────┐                          │
     │  docs)      │              │  │  Ollama   │                          │
     └─────────────┘              │  │ Qwen 2.5  │ (local LLM)              │
                                  │  └───────────┘                          │
                                  └────────────────────────────────────────┘
```

### Core Pipeline

1. **PDF Parsing** — PyMuPDF extracts text with page-number mapping.
2. **Semantic Chunking** — Token-aware, overlap-controlled chunks preserving page boundaries.
3. **Metadata Extraction** — LLM output constrained by **Pydantic schemas** → no hallucinated fields.
4. **Embedding + Indexing** — Sentence-transformer embeddings stored in **ChromaDB**.
5. **Retrieval** — Cosine top-k retrieval for a user query.
6. **RAG Generation** — Grounded prompt with retrieved chunks + **citation enforcement**.
7. **Guardrail** — Similarity threshold blocks out-of-scope questions.

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Web App** | Django + PostgreSQL | Auth, ORM, admin, document metadata |
| **AI Microservice** | FastAPI + PyMuPDF | Async ingestion & query API, PDF extraction |
| **Vector Database** | ChromaDB | Persistent local vector store |
| **LLM Engine** | Ollama (Qwen 2.5) | Local, free, privacy-first generation |
| **Embeddings** | sentence-transformers | Offline semantic embeddings |
| **Validation** | Pydantic | Strict schema enforcement |
| **Testing** | Pytest + Django Test Runner | 66+ unit/integration tests |
| **Deployment** | Docker Compose | Reproducible local deployment |

---

## 📋 Prerequisites

Ensure you have the following installed:

- **Python** ≥ 3.10
- **PostgreSQL** ≥ 14
- **Docker** & **Docker Compose** (recommended path)
- **Ollama** ≥ 0.1.30 — [Install Ollama](https://ollama.com/download)
- **Git**

Pull the local model (first time only):

```bash
ollama pull qwen2.5:7b
```

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/merouni-v2.git
cd merouni-v2
```

### 2. Environment Variables

Copy the example env file and configure it:

```bash
cp .env.example .env
```

Edit `.env`:

```env
# Django
DJANGO_SECRET_KEY=change-me-in-production
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# PostgreSQL
POSTGRES_DB=merouni
POSTGRES_USER=merouni
POSTGRES_PASSWORD=merouni_dev_password
POSTGRES_HOST=db
POSTGRES_PORT=5432

# FastAPI AI Service
AI_SERVICE_URL=http://ai-service:8000
AI_SERVICE_API_KEY=change-me-too

# Ollama
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=qwen2.5:7b

# Vector Store
CHROMA_PERSIST_DIR=/data/chroma

# Embeddings
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Retrieval
TOP_K=5
SIMILARITY_THRESHOLD=0.35
```

### 3. Run with Docker Compose (Recommended)

```bash
docker compose up --build
```

Services will be available at:

| Service | URL |
|---|---|
| Django Web App | http://localhost:8000 |
| FastAPI Docs (Swagger) | http://localhost:8001/docs |
| ChromaDB | http://localhost:8002 |
| Ollama | http://localhost:11434 |

Create a superuser:

```bash
docker compose exec web python manage.py createsuperuser
```

### 4. Manual Setup (Development)

<details>
<summary><b>Click to expand manual setup steps</b></summary>

#### a) PostgreSQL

Create the database and user:

```sql
CREATE DATABASE merouni;
CREATE USER merouni WITH PASSWORD 'merouni_dev_password';
GRANT ALL PRIVILEGES ON DATABASE merouni TO merouni;
```

#### b) Django Web App

```bash
cd web
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 8000
```

#### c) FastAPI AI Service

```bash
cd ai_service
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

#### d) Ollama

```bash
ollama serve              # in a separate terminal
ollama pull qwen2.5:7b
```

</details>

---

## 💡 Usage

1. **Register / Log in** at `http://localhost:8000`.
2. **Upload a PDF** (syllabus, lab manual, or past paper).
3. **Wait for indexing** — the AI service extracts metadata, chunks, and embeds the document.
4. **Review auto-tagged metadata** (semester, subject, document type) — admins can correct.
5. **Open the Chat interface** and ask questions, e.g.:
   > *"What is a binary search tree?"*
   > *"Explain the topics in Unit 3 of the Machine Learning syllabus."*
6. Receive a **direct answer with page-level citations**, e.g.:
   > *"A binary search tree is a node-based binary tree data structure...* **[ML_Syllabus.pdf, p. 12]**

---

## 🔌 API Reference

### AI Microservice (FastAPI)

Interactive docs: `http://localhost:8001/docs`

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/ingest` | Upload & index a PDF (multipart/form-data) |
| `POST` | `/query` | Ask a question; returns answer + citations |
| `POST` | `/search` | Semantic search over indexed chunks |
| `GET` | `/documents` | List indexed documents |
| `GET` | `/documents/{id}` | Get document metadata & status |
| `DELETE` | `/documents/{id}` | Remove a document & its vectors |
| `GET` | `/health` | Service + Ollama + ChromaDB health check |

#### Example: Query

```bash
curl -X POST http://localhost:8001/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $AI_SERVICE_API_KEY" \
  -d '{
    "question": "What is a binary search tree?",
    "document_ids": ["doc_123"],
    "top_k": 5
  }'
```

#### Example Response

```json
{
  "answer": "A binary search tree is a node-based binary tree where each node has at most two children, and for each node, all values in the left subtree are less than the node's value, and all values in the right subtree are greater.",
  "citations": [
    {
      "document_id": "doc_123",
      "document_name": "ML_Syllabus.pdf",
      "page": 12,
      "snippet": "...binary search tree is a node-based binary tree data structure..."
    }
  ],
  "grounded": true,
  "latency_ms": 3240
}
```

### Django Web App

| Method | Endpoint | Description |
|---|---|---|
| `GET/POST` | `/accounts/register/` | User registration |
| `GET/POST` | `/accounts/login/` | Login |
| `GET` | `/documents/` | Document dashboard |
| `POST` | `/documents/upload/` | Upload a document |
| `GET` | `/documents/<id>/` | Document detail |
| `GET/POST` | `/chat/<document_id>/` | Chat interface |
| `GET` | `/admin/` | Django admin (moderation) |

---

## 🧪 Testing

### Run all tests

```bash
# Django tests (27)
cd web
python manage.py test

# AI microservice tests (39)
cd ../ai_service
pytest -v
```

### With Docker

```bash
docker compose exec web python manage.py test
docker compose exec ai-service pytest -v
```

### Coverage

```bash
cd ai_service
pytest --cov=app --cov-report=html
```

Target: **66+ tests passing**, coverage ≥ 80% on the AI pipeline.

---

## 📁 Project Structure

```
merouni-v2/
├── docker-compose.yml
├── .env.example
├── README.md
├── web/                          # Django Web App
│   ├── manage.py
│   ├── requirements.txt
│   ├── merouni/                  # Project settings
│   ├── accounts/                 # Auth & users
│   ├── documents/                # Upload, metadata, dashboard
│   ├── chat/                     # Chat UI + API client
│   └── templates/
├── ai_service/                   # FastAPI AI Microservice
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               # FastAPI entrypoint
│   │   ├── routers/
│   │   │   ├── ingest.py
│   │   │   ├── query.py
│   │   │   └── search.py
│   │   ├── core/
│   │   │   ├── pdf_parser.py     # PyMuPDF extraction
│   │   │   ├── chunker.py        # Semantic chunking
│   │   │   ├── embedder.py       # sentence-transformers
│   │   │   ├── vector_store.py   # ChromaDB wrapper
│   │   │   ├── rag.py            # RAG pipeline
│   │   │   ├── guardrail.py      # Grounding threshold
│   │   │   └── metadata.py       # Pydantic-validated extraction
│   │   └── schemas/              # Pydantic models
│   └── tests/                    # 39 AI tests
├── data/
│   ├── uploads/                  # Uploaded PDFs
│   └── chroma/                   # ChromaDB persistence
└── docs/
    ├── diagrams/                 # UML, ER, deployment
    └── evaluation/               # Metrics & reports
```

---

## 📊 Evaluation Metrics

| Metric | Target | Status |
|---|---|---|
| Metadata extraction accuracy | ≥ 95% | 🔄 In progress |
| Retrieval recall@5 | ≥ 0.85 | 🔄 In progress |
| Citation correctness | ≥ 90% | 🔄 In progress |
| Answer groundedness | ≥ 90% | 🔄 In progress |
| Out-of-scope refusal rate | ≥ 95% | 🔄 In progress |
| Median query latency | ≤ 10 s | 🔄 In progress |
| Unit tests passing | 66+ | ✅ Achieved |

---

## 🗺️ Roadmap

- [x] Microservices scaffolding (Django + FastAPI)
- [x] PDF ingestion & PyMuPDF extraction
- [x] Semantic chunking + ChromaDB indexing
- [x] Pydantic-validated metadata extraction
- [x] RAG query endpoint with citations
- [x] Grounding guardrail
- [x] 66+ unit tests passing
- [ ] Evaluation on labeled LTU dataset
- [ ] Usability testing (SUS ≥ 75)
- [ ] Admin moderation dashboard
- [ ] (Future) OCR support for scanned PDFs
- [ ] (Future) Multi-university deployment

---

## 🤝 Contributing

This is an academic capstone project, but contributions and feedback are welcome.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature`.
3. Commit your changes: `git commit -m "feat: add your feature"`.
4. Push: `git push origin feature/your-feature`.
5. Open a Pull Request.

Please follow **PEP 8**, write tests for new features, and run `pytest` before opening a PR.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

> **Disclaimer:** AI-generated answers are **study aids only** and are not official university material. Always verify against the original document.

---

## 🙏 Acknowledgements

- **Lumbini Technological University (LTU)** — Institute of Engineering and Information Technology, for the academic framework.
- **Ollama** and **Qwen** teams — for making local LLMs accessible.
- **ChromaDB**, **PyMuPDF**, **FastAPI**, and **Django** communities — for excellent open-source tools.
- **Capstone Supervisor** — for guidance throughout BAI445.

---

<p align="center">
  <b>Built with ❤️ at LTU — Semester VII, B.Tech in CS & AI</b><br/>
  <i>From a static data graveyard to a dynamic, interactive learning environment.</i>
</p>
