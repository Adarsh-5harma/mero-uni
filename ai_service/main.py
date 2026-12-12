import json
import os
import re
import tempfile

import ollama
import pymupdf
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import ValidationError

from schemas import ResourceMetadata, SearchQuery
from vector_store import (
    count_resource_chunks,
    ingest_pdf_to_vector_store,
    remove_resource_from_vector_store,
    search_vector_store,
)

app = FastAPI(title="MeroUni AI Service")

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:7b")
OLLAMA_TIMEOUT = float(os.environ.get("OLLAMA_TIMEOUT", "120"))
DISTANCE_THRESHOLD = float(os.environ.get("AI_DISTANCE_THRESHOLD", "2.0"))
MAX_UPLOAD_BYTES = int(os.environ.get("AI_MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
MAX_CONTEXT_CHARS = int(os.environ.get("AI_MAX_CONTEXT_CHARS", "6000"))

# Hybrid retrieval: vector similarity plus query-term overlap.
SEMANTIC_WEIGHT = 0.7
LEXICAL_WEIGHT = 0.3
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is",
    "it", "of", "on", "or", "that", "the", "this", "to", "was", "what", "when",
    "where", "which", "who", "why", "with",
}
TOKEN_RE = re.compile(r"[a-z0-9]+")
RESOURCE_MARKER_RE = re.compile(r"\[Resource:\s*(\d+)[^\]]*\]")
REWRITE_MAX_CHARS = 300
REWRITE_MAX_TURN_CHARS = 1000

# HyDE: embed a hypothetical answer instead of the bare question.
HYDE_ENABLED = os.environ.get("AI_HYDE_ENABLED", "1") == "1"
HYDE_MAX_CHARS = 400

EXTRACT_PAGES = 5
MAX_EXTRACT_CHARS = 2000

NO_ANSWER = (
    "I could not find relevant information about this topic in the course "
    "materials. Try rephrasing your question or searching for a different topic."
)

_ollama_client = None


def _ollama():
    """Return a lazily created Ollama client with host and timeout configured."""
    global _ollama_client
    if _ollama_client is None:
        _ollama_client = ollama.Client(host=OLLAMA_HOST, timeout=OLLAMA_TIMEOUT)
    return _ollama_client


def _chat(prompt: str, *, json_schema: dict = None, temperature: float = 0.0,
          num_predict: int = None) -> str:
    """Send a single-prompt chat request to Ollama and return the text reply."""
    kwargs = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "options": {"temperature": temperature},
        "think": False,
    }
    if json_schema is not None:
        kwargs["format"] = json_schema
    if num_predict is not None:
        kwargs["options"]["num_predict"] = num_predict

    response = _ollama().chat(**kwargs)
    return response["message"]["content"]


def _read_upload(file: UploadFile) -> bytes:
    """Validate an uploaded PDF and return its bytes, enforcing the size cap."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed.")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Limit is {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    return data


def _extract_pdf_text(file_path: str, max_pages: int = None) -> str:
    """Extract text from a PDF, optionally only the first ``max_pages`` pages."""
    doc = pymupdf.open(file_path)
    try:
        if len(doc) == 0:
            raise HTTPException(status_code=400, detail="PDF is empty.")
        page_count = len(doc) if max_pages is None else min(max_pages, len(doc))
        return "\n".join(doc[i].get_text() for i in range(page_count))
    finally:
        doc.close()


def _build_where(request: SearchQuery):
    """Translate optional SearchQuery filters into a ChromaDB ``where`` clause."""
    filters = []
    if request.semester is not None:
        filters.append({"semester": request.semester})
    if request.resource_id is not None:
        filters.append({"resource_id": request.resource_id})

    if not filters:
        return None
    if len(filters) == 1:
        return filters[0]
    return {"$and": filters}


def _tokens(text: str):
    """Lowercase content words, used for the lexical half of hybrid search."""
    return {
        token for token in TOKEN_RE.findall((text or "").lower())
        if len(token) > 1 and token not in STOPWORDS
    }


def _lexical_score(query_tokens, text: str) -> float:
    """Share of query terms that appear in the chunk (0..1)."""
    if not query_tokens:
        return 0.0
    return len(query_tokens & _tokens(text)) / len(query_tokens)


def _normalized(text: str) -> str:
    return " ".join((text or "").lower().split())


def _is_near_duplicate(candidate: str, seen) -> bool:
    """Overlapping windows repeat text; treat containment as a duplicate."""
    return any(
        candidate == other or candidate in other or other in candidate
        for other in seen
    )


def _rewrite_query(query: str, history) -> str:
    """Turn a follow-up into a standalone retrieval query.

    Uses the conversation only to resolve references like "it" or
    "explain more". Falls back to the original query when there is no
    history, the model fails, or it returns nothing useful.
    """
    if not history:
        return query
    conversation = "\n".join(
        turn.strip()[:REWRITE_MAX_TURN_CHARS]
        for turn in history[-6:]
        if turn and turn.strip()
    )
    if not conversation:
        return query

    prompt = f"""
    Rewrite the student's latest question as a standalone search query for a
    course-material search engine. Use the conversation only to resolve
    references (pronouns, "it", "explain more"). Keep the original language
    and key technical terms. Return ONLY the rewritten query - no quotes,
    no explanation.

    === CONVERSATION ===
    {conversation}

    === LATEST QUESTION ===
    {query}

    Standalone query:
    """
    try:
        raw = _chat(prompt, temperature=0.0, num_predict=40)
    except Exception:
        return query

    rewritten = " ".join((raw or "").split())[:REWRITE_MAX_CHARS].strip('"\' ')
    return rewritten or query


def _looks_degenerate(text: str) -> bool:
    """Detect looping or meta-talk in a generated draft (seen with small models)."""
    words = text.split()
    if len(words) < 8:
        return False
    unique_ratio = len({word.lower() for word in words}) / len(words)
    if unique_ratio < 0.5:
        return True
    lowered = text.lower()
    return 'hypothetical answer' in lowered or lowered.count('?') > 3


def _hypothetical_answer(query: str) -> str:
    """HyDE: draft a short hypothetical answer to embed instead of the bare query.

    Returns "" when disabled, on failure, or when the draft degenerates
    (looping/meta-talk), so retrieval can fall back to the query itself.
    """
    if not HYDE_ENABLED:
        return ""
    prompt = f"""
    Write a short, plausible 1-2 sentence answer to the student's question,
    as it might appear in course notes. Do not add caveats or explanations.
    Return only the answer text.

    Question: {query}
    Hypothetical answer:
    """
    try:
        raw = _chat(prompt, temperature=0.0, num_predict=80)
    except Exception:
        return ""
    hypothetical = " ".join((raw or "").split())[:HYDE_MAX_CHARS]
    if _looks_degenerate(hypothetical):
        print("⚠️ Discarding degenerate HyDE draft.")
        return ""
    return hypothetical


def _retrieval_queries(query: str, history):
    """Query formulations used for vector search.

    The standalone question is always searched. When HyDE is enabled its
    hypothetical answer is searched as an additional view - keeping both
    means a bad hypothetical draft can never make retrieval worse than
    the raw question.
    """
    standalone = _rewrite_query(query, history)
    queries = [standalone]
    hypothetical = _hypothetical_answer(standalone)
    if hypothetical and hypothetical != standalone:
        queries.append(hypothetical)
    return queries


def _retrieve(query: str, n_results: int, where: dict = None):
    """Hybrid retrieval: vector candidates, filtered, deduped and re-ranked.

    Fetches a wider candidate pool, drops weak matches chunk by chunk,
    removes overlapping duplicates, then blends semantic similarity with
    query-term overlap before keeping the best ``n_results``.
    """
    results = search_vector_store(query, n_results=max(n_results * 3, 10), where=where)

    documents = (results.get("documents") or [[]])[0]
    distances = (results.get("distances") or [[]])[0]
    metadatas = (results.get("metadatas") or [[]])[0]

    if distances:
        print(f"📏 Distances for {query[:60]!r}: {[round(d, 3) for d in distances if d is not None]}")

    query_tokens = _tokens(query)
    chunks = []
    seen_texts = []

    for i, text in enumerate(documents):
        if not text or not text.strip():
            continue

        distance = distances[i] if i < len(distances) else None
        # ChromaDB distance: lower is closer. Reject weak matches before calling the LLM.
        if distance is not None and distance > DISTANCE_THRESHOLD:
            print(
                f"⚠️ Rejected: Distance score was {distance:.3f}, "
                f"which is greater than {DISTANCE_THRESHOLD}."
            )
            continue

        normalized = _normalized(text)
        if _is_near_duplicate(normalized, seen_texts):
            continue
        seen_texts.append(normalized)

        metadata = metadatas[i] if i < len(metadatas) and metadatas[i] else {}
        semantic = 1.0 / (1.0 + distance) if distance is not None else 0.0
        lexical = _lexical_score(query_tokens, text)
        chunks.append({
            "text": text,
            "metadata": metadata,
            "distance": distance,
            "semantic_score": semantic,
            "lexical_score": lexical,
            "score": SEMANTIC_WEIGHT * semantic + LEXICAL_WEIGHT * lexical,
        })

    chunks.sort(key=lambda chunk: chunk["score"], reverse=True)
    return chunks[:n_results]


def _retrieve_many(queries, n_results: int, where: dict = None):
    """Retrieve for several query formulations and merge by best score."""
    merged = {}
    for query in queries:
        for chunk in _retrieve(query, n_results, where=where):
            key = _normalized(chunk["text"])
            if key not in merged or chunk["score"] > merged[key]["score"]:
                merged[key] = chunk
    ranked = sorted(merged.values(), key=lambda chunk: chunk["score"], reverse=True)
    return ranked[:n_results]


def _parse_json_object(raw: str) -> dict:
    """Extract the first JSON object from a model reply, which may wrap it in prose."""
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start == -1 or end <= start:
        raise ValueError("No JSON object found in model output")
    return json.loads(raw[start:end])


@app.get("/")
def health_check():
    return {"status": "AI Service is running"}


@app.post("/extract", response_model=ResourceMetadata)
def extract_metadata(file: UploadFile = File(...)):
    """Extract structured resource metadata from an uploaded PDF."""
    data = _read_upload(file)

    fd, temp_file_path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as buffer:
            buffer.write(data)

        text = _extract_pdf_text(temp_file_path, max_pages=EXTRACT_PAGES)
        if len(text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="No readable text found. PDF might be a scanned image.",
            )

        try:
            raw = _chat(
                f"Extract metadata from this text: {text[:MAX_EXTRACT_CHARS]}",
                json_schema=ResourceMetadata.model_json_schema(),
                num_predict=400,
            )
            return ResourceMetadata.model_validate_json(raw)
        except ValidationError as exc:
            raise HTTPException(status_code=502, detail=f"AI returned invalid metadata: {exc}")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI extraction failed: {exc}")
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


@app.post("/ingest")
def ingest_resource(
    file: UploadFile = File(...),
    resource_id: int = Form(...),
    subject: str = Form(""),
    resource_type: str = Form(""),
    semester: int | None = Form(None),
):
    """Index an uploaded PDF, replacing any chunks previously stored for it."""
    data = _read_upload(file)

    fd, temp_file_path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as buffer:
            buffer.write(data)

        try:
            chunk_count = ingest_pdf_to_vector_store(
                temp_file_path,
                resource_id=resource_id,
                metadata={
                    "subject": subject,
                    "resource_type": resource_type,
                    "semester": semester,
                },
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}")

        if chunk_count == 0:
            raise HTTPException(
                status_code=400,
                detail="No readable text found. PDF might be a scanned image.",
            )

        return {"status": "ingested", "resource_id": resource_id, "chunks": chunk_count}
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


@app.get("/resources/{resource_id}/chunks")
def resource_chunks(resource_id: int):
    """Debug helper: number of chunks indexed for a resource."""
    try:
        chunks = count_resource_chunks(resource_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chunk lookup failed: {exc}")
    return {"resource_id": resource_id, "chunks": chunks}


@app.delete("/resources/{resource_id}")
def remove_resource(resource_id: int):
    """Remove every indexed chunk for a resource (e.g. after unpublishing)."""
    try:
        remove_resource_from_vector_store(resource_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Removal failed: {exc}")
    return {"status": "removed", "resource_id": resource_id}


@app.post("/suggest")
def suggest_questions(file: UploadFile = File(...)):
    """Generate starter study questions from an uploaded PDF."""
    data = _read_upload(file)

    fd, temp_file_path = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(fd, "wb") as buffer:
            buffer.write(data)

        text = _extract_pdf_text(temp_file_path, max_pages=EXTRACT_PAGES)
        if len(text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="No readable text found. PDF might be a scanned image.",
            )

        prompt = f"""
        Read this course material excerpt and write exactly 3 short study
        questions a student could ask about it. Return STRICT JSON:
        {{"questions": ["...", "...", "..."]}}
        No extra text.

        Text:
        {text[:MAX_EXTRACT_CHARS]}
        """
        try:
            raw = _chat(prompt, temperature=0.0, num_predict=200)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI generation failed: {exc}")

        try:
            parsed = _parse_json_object(raw)
        except (ValueError, json.JSONDecodeError):
            raise HTTPException(status_code=502, detail="AI returned invalid questions.")

        questions = []
        for question in parsed.get("questions", []):
            if isinstance(question, str) and question.strip() and question.strip() not in questions:
                questions.append(question.strip())
        if not questions:
            raise HTTPException(status_code=502, detail="AI returned no questions.")
        return {"questions": questions[:5]}
    finally:
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)


@app.post("/search")
def search_documents(request: SearchQuery):
    """Semantic search with a short generated answer."""
    print(f"Searching for: {request.query}")
    try:
        chunks = _retrieve(request.query, n_results=3, where=_build_where(request))
        if not chunks:
            return {"answer": NO_ANSWER, "results": []}

        context_text = "\n\n".join(c["text"] for c in chunks)
        prompt = f"""
        You are a helpful university AI assistant for MeroUni.
        Answer the student's question using ONLY the context provided below.
        If the answer is not in the context, say "I could not find the answer in the provided documents."
        Keep the answer concise and clear.

        Context:
        {context_text}

        Student Question: {request.query}
        """

        try:
            ai_answer = _chat(prompt, temperature=0.2)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI generation failed: {exc}")

        formatted_results = [
            {
                "text": c["text"],
                "page": c["metadata"].get("page", 0),
                "resource_id": c["metadata"].get("resource_id"),
            }
            for c in chunks
        ]
        return {"answer": ai_answer, "results": formatted_results}
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/rag")
def rag_answer(request: SearchQuery):
    """Grounded RAG Q&A: hybrid search + cited answer generation."""
    print(f"RAG question: {request.query}")
    try:
        queries = _retrieval_queries(request.query, request.history)
        if len(queries) > 1:
            print(f"Retrieval queries: {queries}")
        chunks = _retrieve_many(queries, n_results=5, where=_build_where(request))
        if request.resource_id is not None:
            print(f"✅ Retrieved {len(chunks)} chunks for resource {request.resource_id}.")
        else:
            print(f"✅ Retrieved {len(chunks)} chunks.")
        if not chunks:
            return {"answer": NO_ANSWER, "citations": [], "is_grounded": False}

        context_blocks = []
        used_chars = 0
        for idx, c in enumerate(chunks, start=1):
            m = c["metadata"]
            header = (
                f"[Context Chunk {idx} | Resource ID: {m.get('resource_id', 'unknown')} | "
                f"Subject: {m.get('subject', '')} | Sem: {m.get('semester', '')} | "
                f"Type: {m.get('resource_type', '')} | Page: {m.get('page', 0)} | "
                f"Chunk: {m.get('chunk_index', 0)}]"
            )
            block = f"{header}\n{c['text'].strip()}"
            # Keep at least one block, then respect the context budget.
            if context_blocks and used_chars + len(block) > MAX_CONTEXT_CHARS:
                break
            context_blocks.append(block)
            used_chars += len(block)
        formatted_context = "\n\n".join(context_blocks)

        history_block = ""
        if request.history:
            turns = "\n".join(f"- {turn.strip()}" for turn in request.history[-6:] if turn.strip())
            if turns:
                history_block = f"""
        === CONVERSATION SO FAR (oldest first) ===
        {turns}
        Use it only to understand follow-up references like "it" or "explain more".
        It is NOT a source of facts - answer only from the Academic Context.
        """

        prompt = f"""
        You are MeroUni Academic AI. Answer using ONLY the Academic Context below.
        Rules:
        1. Do NOT extrapolate, speculate, or introduce external knowledge.
        2. If the context does not contain enough information, say:
           "The provided academic resources do not contain sufficient information to answer this question."
        3. Every factual statement must cite the source as [Resource: <resource_id>].
        4. Output STRICTLY as valid JSON:
        {{
          "answer": "<answer with [Resource: <resource_id>] citations>",
          "citations": [
            {{"resource_id": "<resource_id>", "chunk_index": <int|null>, "subject": "<subject|null>", "snippet": "<short quote>"}}
          ],
          "is_grounded": true
        }}

        === ACADEMIC CONTEXT ===
        {formatted_context}
        {history_block}
        === STUDENT QUERY ===
        {request.query}

        Generate the grounded JSON response:
        """

        try:
            raw = _chat(prompt, temperature=0.0).strip()
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"AI generation failed: {exc}")

        try:
            parsed = _parse_json_object(raw)
        except (ValueError, json.JSONDecodeError):
            parsed = {"answer": raw, "citations": [], "is_grounded": False}

        # Only keep citations that reference resources actually retrieved.
        valid_res_ids = {
            str(c["metadata"].get("resource_id"))
            for c in chunks
            if c["metadata"].get("resource_id") is not None
        }
        clean_citations = [
            c for c in parsed.get("citations", [])
            if isinstance(c, dict) and str(c.get("resource_id", "")) in valid_res_ids
        ]

        answer = RESOURCE_MARKER_RE.sub(
            lambda match: (
                f"[Resource: {match.group(1)}]" if match.group(1) in valid_res_ids else ""
            ),
            parsed.get("answer", raw) or "",
        )
        answer = re.sub(r"[ \t]{2,}", " ", answer).strip()

        return {
            "answer": answer,
            "citations": clean_citations,
            "is_grounded": bool(parsed.get("is_grounded", False)),
        }
    except HTTPException:
        raise
    except Exception as exc:
        print(f"Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))
