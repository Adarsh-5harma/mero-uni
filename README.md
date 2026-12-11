# MeroUni v2 ≡ƒÄô

**An Intelligent, AI-Powered Academic Resource Hub for Lumbini Technological University (LTU)**

MeroUni v2 is a full-stack, microservice-based **Retrieval-Augmented Generation (RAG)** platform that turns static university PDFs into an interactive, queryable knowledge base. Instead of just hosting files, MeroUni **reads them** ΓÇö students upload a syllabus, lab manual, or past paper, and instantly chat with it to get **direct answers with exact page-level citations**.

> Powered by a **local LLM (Ollama/Qwen 2.5)** and **vector search (ChromaDB)** ΓÇö 100% free, privacy-first, and zero cloud API cost.

---

## ≡ƒôû Table of Contents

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

## Γ£¿ Features

- ≡ƒôñ **Smart PDF Upload** ΓÇö Upload syllabi, lab manuals, past papers, and notes.
- ≡ƒñû **AI Metadata Extraction** ΓÇö Automatically predicts **semester, subject, and document type** using Pydantic-validated LLM outputs (zero hallucinated fields).
- ≡ƒöì **Semantic Search** ΓÇö Find content by meaning, not just keywords.
- ≡ƒÆ¼ **Chat with Documents** ΓÇö Ask natural-language questions and get **direct answers with exact page-level citations**.
- ≡ƒ¢í∩╕Å **Grounding Guardrail** ΓÇö Refuses out-of-scope questions via similarity threshold (no made-up answers).
- ≡ƒöÆ **Privacy-First** ΓÇö All AI runs **locally** via Ollama; no student data leaves your machine/network.
- ≡ƒÆ╕ **Zero Cost** ΓÇö No paid cloud LLM APIs. Ever.
- ≡ƒæÑ **User Accounts & Admin Moderation** ΓÇö Django auth, document dashboard, and admin review.
- Γ£à **Well-Tested** ΓÇö 66+ passing unit tests (39 AI tests + 27 web tests).

---

## ≡ƒÅù∩╕Å Architecture

```
ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ        ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ
Γöé  Django Web App        Γöé  REST  Γöé        FastAPI AI Microservice          Γöé
Γöé  - Auth / Users        ΓöéΓùäΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓû║Γöé  ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ   ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ   Γöé
Γöé  - Upload UI           Γöé        Γöé  Γöé Ingestion Γöé   Γöé  Query / RAG     Γöé   Γöé
Γöé  - Document Dashboard  Γöé        Γöé  Γöé PyMuPDF   Γöé   Γöé  retriever + LLM Γöé   Γöé
Γöé  - Chat interface      Γöé        Γöé  ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓö¼ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ   ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓö¼ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ   Γöé
Γöé  - Admin moderation    Γöé        Γöé        Γû╝                  Γû╝             Γöé
ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓö¼ΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ        Γöé  ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ   ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ   Γöé
            Γöé                     Γöé  Γöé Chunking  Γöé   Γöé  ChromaDB        Γöé   Γöé
            Γû╝                     Γöé  Γöé + Embeds  ΓöéΓöÇΓöÇΓû║Γöé  (vector store)  Γöé   Γöé
     ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ              Γöé  ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ   ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ   Γöé
     Γöé PostgreSQL  Γöé              Γöé        Γöé                                Γöé
     Γöé (metadata,  Γöé              Γöé        Γû╝                                Γöé
     Γöé  users,     Γöé              Γöé  ΓöîΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÉ                          Γöé
     Γöé  docs)      Γöé              Γöé  Γöé  Ollama   Γöé                          Γöé
     ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ              Γöé  Γöé Qwen 2.5  Γöé (local LLM)              Γöé
                                  Γöé  ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ                          Γöé
                                  ΓööΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÇΓöÿ
```

### Core Pipeline

1. **PDF Parsing** ΓÇö PyMuPDF extracts text with page-number mapping.
2. **Semantic Chunking** ΓÇö Token-aware, overlap-controlled chunks preserving page boundaries.
3. **Metadata Extraction** ΓÇö LLM output constrained by **Pydantic schemas** ΓåÆ no hallucinated fields.
4. **Embedding + Indexing** ΓÇö Sentence-transformer embeddings stored in **ChromaDB**.
5. **Retrieval** ΓÇö Cosine top-k retrieval for a user query.
6. **RAG Generation** ΓÇö Grounded prompt with retrieved chunks + **citation enforcement**.
7. **Guardrail** ΓÇö Similarity threshold blocks out-of-scope questions.

---

## ≡ƒ¢á∩╕Å Tech Stack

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

## ≡ƒôï Prerequisites

Ensure you have the following installed:

- **Python** ΓëÑ 3.10
- **PostgreSQL** ΓëÑ 14
- **Docker** & **Docker Compose** (recommended path)
- **Ollama** ΓëÑ 0.1.30 ΓÇö [Install Ollama](https://ollama.com/download)
- **Git**

Pull the local model (first time only):

```bash
ollama pull qwen2.5:7b
```

---

## ≡ƒÜÇ Getting Started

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

## ≡ƒÆí Usage

1. **Register / Log in** at `http://localhost:8000`.
2. **Upload a PDF** (syllabus, lab manual, or past paper).
3. **Wait for indexing** ΓÇö the AI service extracts metadata, chunks, and embeds the document.
4. **Review auto-tagged metadata** (semester, subject, document type) ΓÇö admins can correct.
5. **Open the Chat interface** and ask questions, e.g.:
   > *"What is a binary search tree?"*
   > *"Explain the topics in Unit 3 of the Machine Learning syllabus."*
6. Receive a **direct answer with page-level citations**, e.g.:
   > *"A binary search tree is a node-based binary tree data structure...* **[ML_Syllabus.pdf, p. 12]**

---

## ≡ƒöî API Reference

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

## ≡ƒº¬ Testing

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

Target: **66+ tests passing**, coverage ΓëÑ 80% on the AI pipeline.

---

## ≡ƒôü Project Structure

```
merouni-v2/
Γö£ΓöÇΓöÇ docker-compose.yml
Γö£ΓöÇΓöÇ .env.example
Γö£ΓöÇΓöÇ README.md
Γö£ΓöÇΓöÇ web/                          # Django Web App
Γöé   Γö£ΓöÇΓöÇ manage.py
Γöé   Γö£ΓöÇΓöÇ requirements.txt
Γöé   Γö£ΓöÇΓöÇ merouni/                  # Project settings
Γöé   Γö£ΓöÇΓöÇ accounts/                 # Auth & users
Γöé   Γö£ΓöÇΓöÇ documents/                # Upload, metadata, dashboard
Γöé   Γö£ΓöÇΓöÇ chat/                     # Chat UI + API client
Γöé   ΓööΓöÇΓöÇ templates/
Γö£ΓöÇΓöÇ ai_service/                   # FastAPI AI Microservice
Γöé   Γö£ΓöÇΓöÇ requirements.txt
Γöé   Γö£ΓöÇΓöÇ app/
Γöé   Γöé   Γö£ΓöÇΓöÇ main.py               # FastAPI entrypoint
Γöé   Γöé   Γö£ΓöÇΓöÇ routers/
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ ingest.py
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ query.py
Γöé   Γöé   Γöé   ΓööΓöÇΓöÇ search.py
Γöé   Γöé   Γö£ΓöÇΓöÇ core/
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ pdf_parser.py     # PyMuPDF extraction
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ chunker.py        # Semantic chunking
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ embedder.py       # sentence-transformers
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ vector_store.py   # ChromaDB wrapper
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ rag.py            # RAG pipeline
Γöé   Γöé   Γöé   Γö£ΓöÇΓöÇ guardrail.py      # Grounding threshold
Γöé   Γöé   Γöé   ΓööΓöÇΓöÇ metadata.py       # Pydantic-validated extraction
Γöé   Γöé   ΓööΓöÇΓöÇ schemas/              # Pydantic models
Γöé   ΓööΓöÇΓöÇ tests/                    # 39 AI tests
Γö£ΓöÇΓöÇ data/
Γöé   Γö£ΓöÇΓöÇ uploads/                  # Uploaded PDFs
Γöé   ΓööΓöÇΓöÇ chroma/                   # ChromaDB persistence
ΓööΓöÇΓöÇ docs/
    Γö£ΓöÇΓöÇ diagrams/                 # UML, ER, deployment
    ΓööΓöÇΓöÇ evaluation/               # Metrics & reports
```

---

## ≡ƒôè Evaluation Metrics

| Metric | Target | Status |
|---|---|---|
| Metadata extraction accuracy | ΓëÑ 95% | ≡ƒöä In progress |
| Retrieval recall@5 | ΓëÑ 0.85 | ≡ƒöä In progress |
| Citation correctness | ΓëÑ 90% | ≡ƒöä In progress |
| Answer groundedness | ΓëÑ 90% | ≡ƒöä In progress |
| Out-of-scope refusal rate | ΓëÑ 95% | ≡ƒöä In progress |
| Median query latency | Γëñ 10 s | ≡ƒöä In progress |
| Unit tests passing | 66+ | Γ£à Achieved |

---

## ≡ƒù║∩╕Å Roadmap

- [x] Microservices scaffolding (Django + FastAPI)
- [x] PDF ingestion & PyMuPDF extraction
- [x] Semantic chunking + ChromaDB indexing
- [x] Pydantic-validated metadata extraction
- [x] RAG query endpoint with citations
- [x] Grounding guardrail
- [x] 66+ unit tests passing
- [ ] Evaluation on labeled LTU dataset
- [ ] Usability testing (SUS ΓëÑ 75)
- [ ] Admin moderation dashboard
- [ ] (Future) OCR support for scanned PDFs
- [ ] (Future) Multi-university deployment

---

## ≡ƒñ¥ Contributing

This is an academic capstone project, but contributions and feedback are welcome.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature`.
3. Commit your changes: `git commit -m "feat: add your feature"`.
4. Push: `git push origin feature/your-feature`.
5. Open a Pull Request.

Please follow **PEP 8**, write tests for new features, and run `pytest` before opening a PR.

---

## ≡ƒôä License

This project is licensed under the **MIT License** ΓÇö see the [LICENSE](LICENSE) file for details.

> **Disclaimer:** AI-generated answers are **study aids only** and are not official university material. Always verify against the original document.

---

## ≡ƒÖÅ Acknowledgements

- **Lumbini Technological University (LTU)** ΓÇö Institute of Engineering and Information Technology, for the academic framework.
- **Ollama** and **Qwen** teams ΓÇö for making local LLMs accessible.
- **ChromaDB**, **PyMuPDF**, **FastAPI**, and **Django** communities ΓÇö for excellent open-source tools.
- **Capstone Supervisor** ΓÇö for guidance throughout BAI445.

---

<p align="center">
  <b>Built with Γ¥ñ∩╕Å at LTU ΓÇö Semester VII, B.Tech in CS & AI</b><br/>
  <i>From a static data graveyard to a dynamic, interactive learning environment.</i>
</p>

---

### Google sign-in (optional)

Create an **OAuth 2.0 Client ID (Web application)** in the Google Cloud Console and add
`http://127.0.0.1:8001/accounts/google/callback/` (plus your production callback URL) as an
authorized redirect URI. Then set in `.env`:

```bash
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-client-secret
# Optional: only if the auto-detected callback URL is wrong
GOOGLE_OAUTH_REDIRECT_URI=
```

The "Continue with Google" button appears on login/signup only when both values are set.

### Deployment (cPanel)

Production deployment happens only after CI succeeds. On the cPanel server, set
`APP_VENV` to the Python environment created by **Setup Python App**, pull the
tested `main` branch, and run `bash deploy/deploy_cpanel.sh` from the application
directory. Keep the production `.env` on the server; never add it to Git.
