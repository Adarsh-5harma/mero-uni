# MeroUni 🎓

**An AI-powered academic resource hub for B.Tech CS&AI students at Lumbini Technological University (LTU).**

MeroUni turns static course documents into an interactive knowledge base. Students browse resources by institute, program and semester, upload notes and past papers, and **chat with their course materials** - getting grounded answers with citations back to the source document. Everything runs locally: no cloud LLM APIs, no student data leaving the machine.

> Stack: **Django 5.2** (web) + **FastAPI** (AI microservice) + **PostgreSQL** + **ChromaDB** + **Ollama / Qwen 2.5** (local LLM).

---

## Features

- 🏫 **Institute-first browsing** - LTU institutes (Engineering, IT, Agriculture, Forestry, Tourism) → programs → semesters → subjects → resources.
- 📚 **Official curriculum seeded** - the complete B.Tech CS&AI curriculum (46 courses, 8 semesters) is available as data, with an idempotent `seed_curriculum` command.
- 📤 **Resource uploads** - PDF/Word/PowerPoint/text with size and type validation; AI-assisted metadata extraction.
- 💬 **RAG chat** - multi-turn conversation grounded in indexed course materials, with citations linked back to resources.
- 🤖 **Per-resource study assistant** - "Chat with this document", scoped to a single resource.
- 🔍 **Semantic search** - meaning-based retrieval, not just keywords.
- 🛡️ **Grounding guardrail** - refuses when the materials don't support an answer instead of hallucinating.
- 👤 **Accounts & Google sign-in** - Django auth plus optional Google OAuth 2.0 / OpenID Connect.
- 🛠️ **Admin moderation** - approve/reject submitted resources from the Django admin.
- ⏱️ **Rate limiting** - per-IP limits on the expensive AI endpoints.
- ✅ **Tested** - 114 Django tests and 72 AI-service tests.

---

## Architecture

```
┌──────────────────────────┐            ┌─────────────────────────────────────┐
│  Django Web App (:8001)   │   REST     │   FastAPI AI Service (:8002)         │
│  - Auth / Google OAuth   │◄──────────►│   /extract /ingest /search /rag /suggest │
│  - Curriculum browsing   │            │   /resources/{id}                   │
│  - Upload + moderation   │            │                                     │
│  - Chat UI               │            │   ┌────────────┐  ┌──────────────┐  │
└───────────┬──────────────┘            │   │  ChromaDB  │  │    Ollama    │  │
            │                           │   │ (vectors)  │  │  Qwen 2.5    │  │
            ▼                           │   └────────────┘  └──────────────┘  │
     ┌──────────────┐                   └─────────────────────────────────────┘
     │  PostgreSQL  │
     └──────────────┘
```

### The RAG pipeline

1. **PDF parsing** - PyMuPDF extracts text page by page.
2. **Contextual chunking** - paragraph/sentence-aware splits; each chunk is prefixed with its document context (`Context: Semester 5 OOP Notes. ...`) before embedding.
3. **Indexing** - chunks plus metadata (resource, page, subject, semester, type) are stored in ChromaDB.
4. **Query understanding** - follow-up questions are rewritten into standalone queries using the chat history; **HyDE** expands the query with a hypothetical answer to close the semantic gap.
5. **Hybrid retrieval** - vector candidates are filtered by distance, de-duplicated, and re-ranked by blending semantic similarity with query-term overlap.
6. **Grounded generation** - strict prompt with a context budget; the answer must cite `[Resource: <id>]`.
7. **Validation** - citations are checked against what was actually retrieved, and invalid markers are stripped before the answer reaches the UI.

---

## Tech stack

| Layer | Technology |
|---|---|
| Web app | Django 5.2, PostgreSQL, WhiteNoise |
| AI service | FastAPI, Uvicorn, Pydantic |
| Vector store | ChromaDB (persistent, local) |
| LLM | Ollama - `qwen2.5-coder:7b` by default |
| PDF parsing | PyMuPDF |
| Package manager | uv (workspace: Django + AI service share one `.venv`) |
| Tests | Django test runner, pytest |

---

## Project structure

```
mero-uni/
├── manage.py
├── pyproject.toml / uv.lock          # uv workspace (root + ai_service)
├── accounts/                        # auth, Google OAuth, roles
├── resources/                       # programs, semesters, subjects, resources, chat
│   ├── curriculum.py                # official CS&AI curriculum data
│   ├── services.py                  # client for the AI microservice
│   ├── signals.py                   # ingest/remove documents on upload/delete
│   ├── throttling.py                # cache-based rate limiter
│   ├── management/commands/         # seed_curriculum
│   └── tests.py
├── merouni/                         # Django settings & root URLs
├── ai_service/                      # FastAPI RAG microservice
│   ├── main.py                      # endpoints + RAG orchestration
│   ├── vector_store.py              # chunking, ingestion, ChromaDB search
│   ├── schemas.py                   # Pydantic request/response models
│   └── tests/
├── templates/                       # Bootstrap UI
├── static/
├── docs/
└── deploy/                          # cPanel deployment script
```

---

## Getting started

### Prerequisites

- Python **3.12+**, [uv](https://docs.astral.sh/uv/)
- PostgreSQL 14+
- [Ollama](https://ollama.com/download) with a model pulled: `ollama pull qwen2.5-coder:7b`

### 1. Clone and install

```bash
git clone https://github.com/Adarsh-5harma/mero-uni.git
cd mero-uni
uv sync --all-packages        # installs both Django and AI service dependencies
```

### 2. Configure environment

Create a `.env` file in the repository root:

```env
SECRET_KEY=change-me-in-production
ENVIRONMENT=development
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgres://merouni:password@localhost:5432/merouni

# Base URL of the FastAPI AI service
AI_SERVICE_URL=http://127.0.0.1:8002
```

Optional Google sign-in (button is hidden unless configured):

```env
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
# GOOGLE_OAUTH_REDIRECT_URI=   # defaults to <host>/accounts/google/callback/
```

### 3. Prepare the database

```bash
uv run python manage.py migrate      # seeds the curriculum via migration 0005
uv run python manage.py createsuperuser
```

### 4. Start the full stack (three terminals)

**Terminal 1 - Ollama (local LLM):**

```bash
ollama serve
# first time only:
ollama pull qwen2.5-coder:7b
```

**Terminal 2 - FastAPI AI service (port 8002):**

```bash
cd ai_service
uv run uvicorn main:app --host 127.0.0.1 --port 8002 --reload
```

**Terminal 3 - Django web app (port 8001):**

```bash
uv run python manage.py runserver 127.0.0.1:8001
```

Then open http://127.0.0.1:8001.

> The AI service has **no authentication** - keep it bound to localhost and never expose it publicly.

### AI service configuration

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `qwen2.5-coder:7b` | Model for extraction and generation |
| `OLLAMA_TIMEOUT` | `120` | Ollama request timeout (seconds) |
| `AI_DISTANCE_THRESHOLD` | `1.5` | Max vector distance for a relevant match |
| `AI_MAX_CONTEXT_CHARS` | `6000` | Context budget sent to the model |
| `AI_HYDE_ENABLED` | `1` | HyDE query expansion (`0` disables) |
| `AI_MAX_UPLOAD_BYTES` | `20971520` | Max accepted PDF size (20 MB) |
| `CHROMA_PATH` | `./chroma_db` | ChromaDB persistence directory |

---

## Usage

1. Open http://127.0.0.1:8001 and pick your institute.
2. Browse a program and semester, or open **Resources → Notes** (you'll be asked for your institution first).
3. Submit a PDF from **Submit** - it is extracted, tagged and indexed by the AI service.
4. Open **AI Chat** (or a resource's **AI Study Assistant**) and ask questions.
   Example: *"Explain normalization with an example."*
5. Read the answer with citations, then click a citation to open the source resource.

---

## API reference

### AI service (FastAPI, port 8002)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/extract` | Upload a PDF (`multipart/form-data`, field `file`) → structured metadata |
| `POST` | `/ingest` | Upload a PDF + `resource_id`, `subject`, `resource_type`, `semester` → indexes chunks |
| `DELETE` | `/resources/{id}` | Remove all indexed chunks for a resource |
| `POST` | `/search` | `{"query": "..."}` → semantic matches + short answer |
| `POST` | `/rag` | `{"query": "...", "history": [...], "resource_id": 7}` → grounded answer with validated citations |
| `POST` | `/suggest` | Upload a PDF (`multipart/form-data`, field `file`) → 3 suggested study questions |

### Django routes (port 8001)

| Path | Description |
|---|---|
| `/` | Home - institutes |
| `/institute/<code>/` | Programs of one institute |
| `/program/<id>/` | Semester ladder |
| `/semester/<id>/` | Subjects |
| `/subject/<id>/` | Resources of a subject |
| `/type/<slug>/?institution=IT` | Resources by type, scoped to an institute |
| `/resource/<id>/` | Resource detail |
| `/resource/<id>/assistant/` | AI study assistant for one resource |
| `/chat/` | Global AI chat |
| `/search/?q=...` | Search |
| `/accounts/login/`, `/accounts/signup/` | Authentication |
| `/meroboss/` | Django admin |

---

## Curriculum data

`resources/curriculum.py` is the single source of truth for the CS&AI programme (46 courses across 8 semesters). Migration `0005` seeds it on deploy, and the command can refresh it at any time:

```bash
uv run python manage.py seed_curriculum                 # create/update courses
uv run python manage.py seed_curriculum --prune         # also delete courses not in the curriculum
uv run python manage.py seed_curriculum --dry-run       # report only
```

---

## Testing

```bash
# Django (114 tests)
uv run python manage.py test

# AI service (72 tests)
uv run pytest ai_service/tests -q
```

---

## Deployment

- CI (`.github/workflows`) runs migration checks, Django security checks, tests and static-file collection on every push.
- Production uses cPanel: set `APP_VENV` to the Python environment created by **Setup Python App**, pull `main`, and run `bash deploy/deploy_cpanel.sh`.
- Before going public, set the real `ALLOWED_HOSTS`. HTTPS hardening (SSL redirect, secure cookies, HSTS) is applied automatically when `DEBUG=False` - see `merouni/settings.py` - and keep the AI service bound to localhost.

---

## Roadmap

- [ ] LLM-generated suggested questions per resource
- [ ] Program/stream step in the browsing flow
- [ ] Retrieval evaluation on a labelled LTU dataset
- [ ] OCR support for scanned PDFs
- [ ] Shared cache (Redis) for rate limiting across workers

---

## Acknowledgements

- **Lumbini Technological University (LTU)** - Institute of Engineering and Information Technology.
- **Ollama** and **Qwen** teams for accessible local LLMs.
- The **ChromaDB**, **PyMuPDF**, **FastAPI** and **Django** communities.

<p align="center">
  <b>Built with ❤️ at LTU - B.Tech in CS & AI</b><br/>
  <i>From a static data graveyard to a dynamic, interactive learning environment.</i>
</p>
