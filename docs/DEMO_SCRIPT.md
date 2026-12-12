# MeroUni - Capstone Defense Demo Script (3 minutes)

**Goal:** show the full loop: a student signs in, uploads a PDF, the AI understands it, the student chats with it, and an admin moderates content.

---

## Pre-demo checklist (do this 10 minutes before)

1. **Start the three services** (see README):
   - Ollama: `ollama serve` (and `ollama pull qwen2.5-coder:7b` once)
   - FastAPI, from `ai_service/`: `uv run uvicorn main:app --host 127.0.0.1 --port 8002`
   - Django, from the repo root: `uv run python manage.py runserver 127.0.0.1:8001`
2. Prepare **two PDFs** (both with readable text, e.g. a statistics assignment):
   - `demo-upload.pdf` - upload live during the demo.
   - A **pre-indexed copy** - upload it 5 minutes earlier and keep its tab open. Use it if the live upload is slow.
3. Have open: a browser with `http://127.0.0.1:8001` and `http://127.0.0.1:8001/meroboss/`, plus a terminal showing the Django/FastAPI logs.
4. Accounts: a **student** account and an **admin** (superuser) account.
5. One **pending** resource is already waiting in the admin (the one you will approve).

> Tip: the local Qwen model needs 10-60 seconds per generation. Narrate while it runs - never wait silently.

---

## The script

### 0:00 - 0:15 · Opening
> "MeroUni is an AI-powered academic resource hub for LTU CS&AI students. Everything runs locally - no cloud API - and answers are grounded in the uploaded course materials with citations. Here is the full loop: upload, understand, chat, moderate."

### 0:15 - 0:30 · Login
1. Open `http://127.0.0.1:8001` and click **Login**.
2. Sign in as the student.

> "We have a revamped auth flow: server-side validation, lockout after repeated failures, and optional Google sign-in."

### 0:30 - 1:00 · Upload a PDF
1. Go to **Submit** (`/submit/`).
2. Fill in title "Statistics Assignment I", pick the subject and type, choose `demo-upload.pdf`, submit.
3. Switch to the terminal while it processes.

> "On upload, a Django signal sends the PDF to the FastAPI AI service. It extracts metadata - subject, type, semester - generates starter questions, and indexes the text into ChromaDB as contextual chunks."

Show the terminal lines (`AI Extracted Data`, `Saved N chunks to ChromaDB`).

> "If the AI service is down the upload still succeeds - the integration is fail-safe."

### 1:00 - 1:20 · The AI extracting metadata
1. Open the uploaded resource in **Admin → Resources** (or the resource page).

> "The metadata the model extracted is stored on the resource, and the PDF is now searchable. Each chunk carries its document context - semester, subject, type - so the embeddings know what 'it' refers to."

### 1:20 - 2:20 · Chatting with the PDF
1. Open the resource → **AI Study Assistant** (`/resource/<id>/assistant/`).
2. Point at the **generated suggested questions** and click one (e.g. *"What is the purpose of ...?"*).
3. While it thinks, point at the typing indicator and the "searching your course materials" hint.
4. When the answer arrives: read one sentence and **click the citation chip**.

> "This is RAG with a grounding guardrail: the query is rewritten using the conversation, expanded with HyDE, retrieved hybrid-style from ChromaDB, and answered by Qwen with strict citation rules. Invalid citations are stripped, and if the material does not cover the question, it refuses instead of hallucinating."
>
> "The citation takes us straight back to the source document."

Optional (5 s): ask a follow-up like *"Explain that more simply."* to show multi-turn memory.

### 2:20 - 2:50 · Admin approving a resource
1. Open `http://127.0.0.1:8001/meroboss/` as the admin.
2. **Resources** → filter **status: Pending review**.
3. Select the pending "asd" resource → action **"Approve selected resources"** → Go.

> "Student submissions land in a moderation queue. The admin can approve or reject in bulk; the status filter makes pending items obvious. Only approved resources are visible on the public site."

### 2:50 - 3:00 · Closing
> "That is MeroUni: Django and PostgreSQL for the platform, FastAPI and ChromaDB for retrieval, Qwen running locally for generation - tested with 114 Django tests and 72 AI-service tests. Thank you."

---

## Fallbacks

| Problem | Do this |
|---|---|
| Upload takes too long | Switch to the pre-indexed copy and say the ingestion runs asynchronously in practice. |
| Model answer is a refusal | Re-ask with a suggested question; check the PDF is indexed (FastAPI log `Retrieved N chunks`). |
| FastAPI is down | Restart it, then retry; Django shows a friendly offline message. |
| Ollama is down | `ollama serve` in a terminal; the AI service reports the failure cleanly. |
| Chat is slow | Keep talking about the guardrail and citations while it thinks. |

## Likely examiner questions

- **Why local LLM?** Privacy, zero cost, offline campus use - with citations to control hallucination.
- **How do you stop hallucination?** Distance threshold, strict prompt, citation validation against retrieved chunks, `is_grounded` flag.
- **Why ChromaDB?** Embedded persistent store, metadata filtering, simple ops for a small academic corpus.
- **How is it tested?** 186 tests total; the AI service tests mock Ollama and ChromaDB so they run without a model.
