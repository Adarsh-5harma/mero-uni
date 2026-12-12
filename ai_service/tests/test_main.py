import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

import main
from schemas import ResourceMetadata

client = TestClient(main.app)

LONG_TEXT = (
    "Object Oriented Programming notes for semester 5 covering inheritance, "
    "polymorphism, encapsulation and abstraction in depth. "
)


def make_pdf(text=None):
    """Build a minimal in-memory PDF, optionally with text on its first page."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_textbox(page.rect, text, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def fake_results(texts=("chunk text",), distances=(0.2,), metadatas=None):
    metadatas = metadatas or [
        {
            "resource_id": 7,
            "page": 3,
            "chunk_index": 0,
            "subject": "Data Structures",
            "semester": 3,
            "resource_type": "notes",
        }
    ]
    return {
        "documents": [list(texts)],
        "distances": [list(distances)],
        "metadatas": [metadatas],
    }


def upload(name="notes.pdf", content=None):
    return {"file": (name, content if content is not None else make_pdf(LONG_TEXT), "application/pdf")}


# ---------------------------------------------------------------- health


def test_health_check():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "AI Service is running"}


# ---------------------------------------------------------------- /extract


def test_extract_returns_metadata(monkeypatch):
    metadata = ResourceMetadata(
        resource_type="notes",
        semester=5,
        subject="OOP",
        key_topics=["Inheritance"],
        summary="Test summary.",
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: metadata.model_dump_json())

    response = client.post("/extract", files=upload())

    assert response.status_code == 200
    assert response.json()["subject"] == "OOP"
    assert response.json()["semester"] == 5


def test_extract_rejects_non_pdf(monkeypatch):
    response = client.post("/extract", files=upload(name="notes.txt"))
    assert response.status_code == 400
    assert "Only PDF files" in response.json()["detail"]


def test_extract_rejects_pdf_without_readable_text(monkeypatch):
    # Regression: this HTTPException used to be swallowed and re-raised as 500.
    response = client.post("/extract", files=upload(content=make_pdf()))
    assert response.status_code == 400
    assert "No readable text" in response.json()["detail"]


def test_extract_rejects_oversized_upload(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 10)
    response = client.post("/extract", files=upload())
    assert response.status_code == 413


def test_extract_returns_502_on_invalid_model_metadata(monkeypatch):
    monkeypatch.setattr(main, "_chat", lambda *a, **k: '{"resource_type": "hacking-notes"}')
    response = client.post("/extract", files=upload())
    assert response.status_code == 502
    assert "invalid metadata" in response.json()["detail"]


def test_extract_returns_502_when_ollama_fails(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("ollama is down")

    monkeypatch.setattr(main, "_chat", boom)
    response = client.post("/extract", files=upload())
    assert response.status_code == 502
    assert "AI extraction failed" in response.json()["detail"]


def test_extract_cleans_up_temp_file(monkeypatch):
    metadata = ResourceMetadata(
        resource_type="notes", semester=None, subject="OOP",
        key_topics=["x"], summary="y",
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: metadata.model_dump_json())

    created = []
    real_mkstemp = main.tempfile.mkstemp

    def tracking_mkstemp(*args, **kwargs):
        fd, path = real_mkstemp(*args, **kwargs)
        created.append(path)
        return fd, path

    monkeypatch.setattr(main.tempfile, "mkstemp", tracking_mkstemp)
    assert client.post("/extract", files=upload()).status_code == 200
    assert created and not main.os.path.exists(created[0])


# ---------------------------------------------------------------- /search


def test_search_returns_answer_and_results(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "Inheritance lets subclasses reuse behavior.")

    response = client.post("/search", json={"query": "What is inheritance?"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Inheritance lets subclasses reuse behavior."
    assert body["results"] == [{"text": "chunk text", "page": 3, "resource_id": 7}]


def test_search_handles_missing_page_metadata(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results(metadatas=[{"resource_id": 7}]))
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "q"})

    assert response.status_code == 200
    assert response.json()["results"][0]["page"] == 0


def test_search_refuses_weak_matches_without_calling_llm(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results(distances=(9.0,)))
    llm_calls = []
    monkeypatch.setattr(main, "_chat", lambda *a, **k: llm_calls.append(1) or "should not run")

    response = client.post("/search", json={"query": "q"})

    assert response.status_code == 200
    assert response.json() == {"answer": main.NO_ANSWER, "results": []}
    assert llm_calls == []


def test_search_handles_empty_vector_store(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: {"documents": [[]], "distances": [[]], "metadatas": [[]]})

    response = client.post("/search", json={"query": "q"})

    assert response.status_code == 200
    assert response.json() == {"answer": main.NO_ANSWER, "results": []}


# ---------------------------------------------------------------- /rag


def test_rag_keeps_only_valid_citations(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())
    model_reply = {
        "answer": "A stack is LIFO [Resource: 7].",
        "citations": [
            {"resource_id": "7", "chunk_index": 0, "subject": "Data Structures", "snippet": "LIFO"},
            {"resource_id": "999", "chunk_index": 0, "subject": "Bogus", "snippet": "nope"},
        ],
        "is_grounded": True,
    }
    monkeypatch.setattr(main, "_chat", lambda *a, **k: json.dumps(model_reply))

    response = client.post("/rag", json={"query": "What is a stack?"})

    assert response.status_code == 200
    body = response.json()
    assert body["is_grounded"] is True
    assert [c["resource_id"] for c in body["citations"]] == ["7"]


def test_rag_parses_json_wrapped_in_prose(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())
    reply = 'Here you go:\n{"answer": "A queue is FIFO [Resource: 7].", "citations": [], "is_grounded": true}\nThanks!'
    monkeypatch.setattr(main, "_chat", lambda *a, **k: reply)

    response = client.post("/rag", json={"query": "q"})

    assert response.json()["answer"] == "A queue is FIFO [Resource: 7]."
    assert response.json()["is_grounded"] is True


def test_rag_falls_back_when_model_output_is_not_json(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "plain text answer")

    response = client.post("/rag", json={"query": "q"})

    body = response.json()
    assert body == {"answer": "plain text answer", "citations": [], "is_grounded": False}


def test_rag_returns_ungrounded_when_nothing_relevant(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", False)
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results(distances=(9.0,)))

    response = client.post("/rag", json={"query": "q"})

    assert response.status_code == 200
    assert response.json() == {"answer": main.NO_ANSWER, "citations": [], "is_grounded": False}


def test_rag_includes_conversation_history_in_prompt(monkeypatch):
    captured = {}
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())

    def fake_chat(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"answer": "ok", "citations": [], "is_grounded": True})

    monkeypatch.setattr(main, "_chat", fake_chat)

    response = client.post(
        "/rag",
        json={"query": "explain more", "history": ["What is a stack?", "A stack is LIFO."]},
    )

    assert response.status_code == 200
    assert "CONVERSATION SO FAR" in captured["prompt"]
    assert "What is a stack?" in captured["prompt"]


def test_rag_without_history_has_no_conversation_block(monkeypatch):
    captured = {}
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())

    def fake_chat(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"answer": "ok", "citations": [], "is_grounded": True})

    monkeypatch.setattr(main, "_chat", fake_chat)

    client.post("/rag", json={"query": "q"})

    assert "CONVERSATION SO FAR" not in captured["prompt"]


# ---------------------------------------------------------------- filters / dedup


def test_search_passes_combined_filters(monkeypatch):
    captured = {}

    def fake_search(query, n_results=3, where=None):
        captured["where"] = where
        return fake_results()

    monkeypatch.setattr(main, "search_vector_store", fake_search)
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "q", "semester": 3, "resource_id": 7})

    assert response.status_code == 200
    assert captured["where"] == {"$and": [{"semester": 3}, {"resource_id": 7}]}


def test_search_passes_single_filter(monkeypatch):
    captured = {}

    def fake_search(query, n_results=3, where=None):
        captured["where"] = where
        return fake_results()

    monkeypatch.setattr(main, "search_vector_store", fake_search)
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    client.post("/search", json={"query": "q", "semester": 3})

    assert captured["where"] == {"semester": 3}


def test_search_omits_where_without_filters(monkeypatch):
    captured = {}

    def fake_search(query, n_results=3, where=None):
        captured["where"] = where
        return fake_results()

    monkeypatch.setattr(main, "search_vector_store", fake_search)
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    client.post("/search", json={"query": "q"})

    assert captured["where"] is None


def test_search_deduplicates_identical_chunks(monkeypatch):
    metadatas = [
        {"resource_id": 7, "page": 1},
        {"resource_id": 7, "page": 2},
        {"resource_id": 8, "page": 1},
    ]
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(texts=("same", "same", "other"), distances=(0.1, 0.2, 0.3), metadatas=metadatas),
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "q"})

    assert [r["text"] for r in response.json()["results"]] == ["same", "other"]


# ---------------------------------------------------------------- /ingest and /remove


def test_ingest_indexes_pdf_with_metadata(monkeypatch):
    calls = []

    def fake_ingest(path, resource_id, metadata=None):
        calls.append({"resource_id": resource_id, "metadata": metadata})
        return 3

    monkeypatch.setattr(main, "ingest_pdf_to_vector_store", fake_ingest)

    response = client.post(
        "/ingest",
        files=upload(),
        data={"resource_id": 9, "subject": "DSA", "resource_type": "notes", "semester": 4},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ingested", "resource_id": 9, "chunks": 3}
    assert calls == [{
        "resource_id": 9,
        "metadata": {"subject": "DSA", "resource_type": "notes", "semester": 4},
    }]


def test_ingest_rejects_pdf_without_text(monkeypatch):
    monkeypatch.setattr(main, "ingest_pdf_to_vector_store", lambda *a, **k: 0)

    response = client.post("/ingest", files=upload(), data={"resource_id": 9})

    assert response.status_code == 400
    assert "No readable text" in response.json()["detail"]


def test_ingest_rejects_non_pdf(monkeypatch):
    called = []
    monkeypatch.setattr(main, "ingest_pdf_to_vector_store", lambda *a, **k: called.append(1) or 1)

    response = client.post("/ingest", files=upload(name="notes.docx"), data={"resource_id": 9})

    assert response.status_code == 400
    assert called == []


def test_remove_resource_endpoint(monkeypatch):
    removed = []
    monkeypatch.setattr(main, "remove_resource_from_vector_store", lambda rid: removed.append(rid))

    response = client.delete("/resources/12")

    assert response.status_code == 200
    assert response.json() == {"status": "removed", "resource_id": 12}
    assert removed == [12]


def test_resource_chunks_endpoint(monkeypatch):
    monkeypatch.setattr(main, "count_resource_chunks", lambda rid: 13)

    response = client.get("/resources/38/chunks")

    assert response.status_code == 200
    assert response.json() == {"resource_id": 38, "chunks": 13}


def test_retrieve_prints_distances_before_threshold(monkeypatch, capsys):
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(
            texts=("close", "far"),
            distances=(0.2, 9.0),
            metadatas=[{"resource_id": 7}, {"resource_id": 8}],
        ),
    )

    main._retrieve("q", 2)

    out = capsys.readouterr().out
    assert "Distances for 'q'" in out
    assert "0.2" in out and "9.0" in out


# ---------------------------------------------------------------- /suggest


def test_suggest_returns_questions(monkeypatch):
    monkeypatch.setattr(
        main, "_chat",
        lambda *a, **k: '{"questions": ["What is a stack?", "When is LIFO useful?", "What is O(1)?"]}',
    )

    response = client.post("/suggest", files=upload())

    assert response.status_code == 200
    assert response.json()["questions"] == [
        "What is a stack?", "When is LIFO useful?", "What is O(1)?",
    ]


def test_suggest_dedupes_and_caps_questions(monkeypatch):
    monkeypatch.setattr(
        main, "_chat",
        lambda *a, **k: '{"questions": ["a?", "a?", "b?", "c?", "d?", "e?", "f?"]}',
    )

    response = client.post("/suggest", files=upload())

    assert response.json()["questions"] == ["a?", "b?", "c?", "d?", "e?"]


def test_suggest_rejects_non_pdf():
    response = client.post("/suggest", files=upload(name="notes.txt"))

    assert response.status_code == 400
    assert "Only PDF files" in response.json()["detail"]


def test_suggest_rejects_pdf_without_text():
    response = client.post("/suggest", files=upload(content=make_pdf()))

    assert response.status_code == 400
    assert "No readable text" in response.json()["detail"]


def test_suggest_returns_502_on_invalid_model_output(monkeypatch):
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "not json at all")

    response = client.post("/suggest", files=upload())

    assert response.status_code == 502


def test_suggest_returns_502_when_ollama_fails(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("ollama is down")

    monkeypatch.setattr(main, "_chat", boom)

    response = client.post("/suggest", files=upload())

    assert response.status_code == 502


def test_suggest_returns_502_when_no_questions(monkeypatch):
    monkeypatch.setattr(main, "_chat", lambda *a, **k: '{"questions": []}')

    response = client.post("/suggest", files=upload())

    assert response.status_code == 502


# ---------------------------------------------------------------- retrieval quality


def test_search_drops_weak_chunks_individually(monkeypatch):
    metadatas = [{"resource_id": 7}, {"resource_id": 8}]
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(
            texts=("strong match", "weak match"),
            distances=(0.2, 9.0),
            metadatas=metadatas,
        ),
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "q"})

    assert [r["text"] for r in response.json()["results"]] == ["strong match"]


def test_search_drops_overlapping_duplicate_chunks(monkeypatch):
    base = "Operating systems manage processes and memory."
    longer = base + " Scheduling decides which process runs next."
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(
            texts=(base, longer),
            distances=(0.2, 0.25),
            metadatas=[{"resource_id": 7}, {"resource_id": 7}],
        ),
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "processes"})

    assert len(response.json()["results"]) == 1


def test_search_reranks_candidates_by_query_terms(monkeypatch):
    texts = (
        "Database normalization removes redundancy.",
        "Binary search trees keep keys ordered.",
    )
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(
            texts=texts,
            distances=(0.30, 0.35),
            metadatas=[{"resource_id": 7}, {"resource_id": 8}],
        ),
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "answer")

    response = client.post("/search", json={"query": "binary search tree"})

    # The slightly weaker vector hit wins because it matches the query terms.
    assert response.json()["results"][0]["text"] == texts[1]


def test_rag_context_includes_page_number(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(metadatas=[{"resource_id": 7, "page": 3, "chunk_index": 1}]),
    )

    def fake_chat(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"answer": "ok", "citations": [], "is_grounded": True})

    monkeypatch.setattr(main, "_chat", fake_chat)

    client.post("/rag", json={"query": "q"})

    assert "Page: 3" in captured["prompt"]


def test_rag_limits_context_size(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        main, "search_vector_store",
        lambda *a, **k: fake_results(
            texts=("A" * 400, "B" * 400),
            distances=(0.1, 0.2),
            metadatas=[{"resource_id": 7}, {"resource_id": 8}],
        ),
    )
    monkeypatch.setattr(main, "MAX_CONTEXT_CHARS", 500)

    def fake_chat(prompt, **kwargs):
        captured["prompt"] = prompt
        return json.dumps({"answer": "ok", "citations": [], "is_grounded": True})

    monkeypatch.setattr(main, "_chat", fake_chat)

    client.post("/rag", json={"query": "q"})

    assert "A" * 400 in captured["prompt"]
    assert "B" * 400 not in captured["prompt"]


def test_rag_strips_invalid_resource_markers_from_answer(monkeypatch):
    monkeypatch.setattr(main, "search_vector_store", lambda *a, **k: fake_results())
    reply = {
        "answer": "Stacks are LIFO [Resource: 7, Chunk: 2]. Queues are FIFO [Resource: 999].",
        "citations": [{"resource_id": "7"}],
        "is_grounded": True,
    }
    monkeypatch.setattr(main, "_chat", lambda *a, **k: json.dumps(reply))

    response = client.post("/rag", json={"query": "q"})

    answer = response.json()["answer"]
    # Valid markers are normalized; markers for non-retrieved resources are dropped.
    assert "[Resource: 7]" in answer
    assert "Chunk: 2" not in answer
    assert "999" not in answer


# ---------------------------------------------------------------- query rewriting


def test_rewrite_query_without_history_skips_the_llm(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr(main, "_chat", boom)

    assert main._rewrite_query("what is a stack?", None) == "what is a stack?"
    assert main._rewrite_query("what is a stack?", []) == "what is a stack?"


def test_rewrite_query_uses_history(monkeypatch):
    captured = {}

    def fake_chat(prompt, **kwargs):
        captured["prompt"] = prompt
        return '"stack time complexity"\n'

    monkeypatch.setattr(main, "_chat", fake_chat)

    rewritten = main._rewrite_query("explain more", ["Student: what is a stack?", "Assistant: LIFO."])

    assert rewritten == "stack time complexity"
    assert "what is a stack?" in captured["prompt"]


def test_rewrite_query_falls_back_on_llm_error(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("model down")

    monkeypatch.setattr(main, "_chat", boom)

    assert main._rewrite_query("explain more", ["Student: stacks"]) == "explain more"


def test_rewrite_query_falls_back_on_empty_output(monkeypatch):
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "   \n ")

    assert main._rewrite_query("explain more", ["Student: stacks"]) == "explain more"


def test_rewrite_query_is_capped(monkeypatch):
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "word " * 200)

    assert len(main._rewrite_query("q", ["Student: previous"])) <= main.REWRITE_MAX_CHARS


def test_rag_retrieves_with_rewritten_query(monkeypatch):
    captured = {"queries": []}

    def fake_search(query, n_results=3, where=None):
        captured["queries"].append(query)
        return fake_results()

    monkeypatch.setattr(main, "search_vector_store", fake_search)

    def fake_chat(prompt, **kwargs):
        if "Rewrite the student's latest question" in prompt:
            return "binary search tree complexity"
        if "Hypothetical answer:" in prompt:
            return "A BST has O(log n) search complexity."
        return json.dumps({"answer": "O(log n)", "citations": [], "is_grounded": True})

    monkeypatch.setattr(main, "_chat", fake_chat)

    response = client.post(
        "/rag",
        json={"query": "what about its complexity?", "history": ["Student: what is a binary search tree?"]},
    )

    assert response.status_code == 200
    assert captured["queries"][0] == "binary search tree complexity"
    assert any("O(log n)" in query for query in captured["queries"])


def test_rag_retrieves_with_original_query_without_history(monkeypatch):
    captured = {"queries": []}
    monkeypatch.setattr(main, "HYDE_ENABLED", False)

    def fake_search(query, n_results=3, where=None):
        captured["queries"].append(query)
        return fake_results()

    monkeypatch.setattr(main, "search_vector_store", fake_search)
    monkeypatch.setattr(
        main, "_chat",
        lambda *a, **k: json.dumps({"answer": "ok", "citations": [], "is_grounded": True}),
    )

    client.post("/rag", json={"query": "what is a stack?"})

    assert captured["queries"] == ["what is a stack?"]


def test_bad_hyde_draft_does_not_hide_good_matches(monkeypatch):
    # Regression: HyDE drifted to "AI overview" for "Summarize this resource",
    # pushing every Statistics chunk past the threshold. The raw query must
    # still be searched.
    captured = {}

    def fake_search(query, n_results=3, where=None):
        if "artificial intelligence" in query:
            return fake_results(
                texts=("unrelated AI text",), distances=(9.0,), metadatas=[{"resource_id": 9}],
            )
        return fake_results(
            texts=("statistics assignment content",), distances=(1.4,),
            metadatas=[{"resource_id": 38}],
        )

    monkeypatch.setattr(main, "search_vector_store", fake_search)

    def fake_chat(prompt, **kwargs):
        if "Hypothetical answer:" in prompt:
            return "This resource covers artificial intelligence and machine learning."
        captured["prompt"] = prompt
        return json.dumps({
            "answer": "A statistics assignment [Resource: 38].",
            "citations": [{"resource_id": "38"}],
            "is_grounded": True,
        })

    monkeypatch.setattr(main, "_chat", fake_chat)

    response = client.post(
        "/rag", json={"query": "Summarize this resource.", "resource_id": 38},
    )

    assert response.status_code == 200
    assert "statistics assignment content" in captured["prompt"]
    assert "unrelated AI text" not in captured["prompt"]


# ---------------------------------------------------------------- HyDE


def test_hypothetical_answer_generates_clean_text(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", True)
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "  A BST is an ordered\nbinary tree. ")

    assert main._hypothetical_answer("What is a BST?") == "A BST is an ordered binary tree."


def test_hypothetical_answer_can_be_disabled(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", False)

    def boom(*args, **kwargs):
        raise AssertionError("LLM must not be called when HyDE is disabled")

    monkeypatch.setattr(main, "_chat", boom)

    assert main._hypothetical_answer("What is a BST?") == ""


def test_hypothetical_answer_falls_back_on_error(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", True)

    def boom(*args, **kwargs):
        raise RuntimeError("model down")

    monkeypatch.setattr(main, "_chat", boom)

    assert main._hypothetical_answer("What is a BST?") == ""


def test_hypothetical_answer_is_capped(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", True)
    monkeypatch.setattr(main, "_chat", lambda *a, **k: "word " * 500)

    assert len(main._hypothetical_answer("q")) <= main.HYDE_MAX_CHARS


def test_hypothetical_answer_discards_repetitive_loop(monkeypatch):
    monkeypatch.setattr(main, "HYDE_ENABLED", True)
    looped = (
        "The student asked 'How many questions?' and the hypothetical answer provided is "
        "'The student asked 'How many questions?' and the hypothetical answer provided is "
        "'The student asked 'How many questions?' and the hypothetical answer provided is "
        "'The student asked 'How many questions?' and the hypothetical answer provided is '"
    )
    monkeypatch.setattr(main, "_chat", lambda *a, **k: looped)

    assert main._hypothetical_answer("how many questions") == ""


def test_retrieval_queries_includes_hyde_draft(monkeypatch):
    monkeypatch.setattr(main, "_rewrite_query", lambda query, history: query)
    monkeypatch.setattr(main, "_hypothetical_answer", lambda query: "hypothetical answer")

    assert main._retrieval_queries("What is a BST?", None) == [
        "What is a BST?", "hypothetical answer",
    ]


def test_retrieval_queries_falls_back_without_hypothesis(monkeypatch):
    monkeypatch.setattr(main, "_rewrite_query", lambda query, history: query)
    monkeypatch.setattr(main, "_hypothetical_answer", lambda query: "")

    assert main._retrieval_queries("What is a BST?", None) == ["What is a BST?"]
