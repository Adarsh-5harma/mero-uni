import pymupdf

import vector_store


class FakeCollection:
    def __init__(self):
        self.added = []
        self.queries = []
        self.deleted = []

    def add(self, **kwargs):
        self.added.append(kwargs)

    def query(self, **kwargs):
        self.queries.append(kwargs)
        return {
            "documents": [["hello"]],
            "distances": [[0.1]],
            "metadatas": [[{"resource_id": 1}]],
        }

    def delete(self, where=None):
        self.deleted.append(where)

    def get(self, where=None, include=None):
        self.gets = getattr(self, 'gets', [])
        self.gets.append(where)
        return {'ids': ['chunk-a', 'chunk-b']}


# ---------------------------------------------------------------- build_chunks


def test_build_chunks_uses_deterministic_ids_and_metadata():
    chunks, metadatas, ids = vector_store.build_chunks(
        [(1, "A" * 600)],
        resource_id=42,
        metadata={"subject": "DS", "semester": 3, "resource_type": "notes"},
    )

    assert ids == [f"res_42_chunk_{i}" for i in range(len(ids))]
    assert metadatas[0]["page"] == 1
    assert metadatas[0]["subject"] == "DS"
    assert metadatas[0]["semester"] == 3
    # 600 chars with chunk 500 / overlap 50 -> starts at 0 and 450
    assert len(chunks) == 2


def test_build_chunks_skips_blank_and_tiny_pages():
    chunks, _, ids = vector_store.build_chunks(
        [(1, "   "), (2, "tiny"), (3, "B" * 100)],
        resource_id=1,
    )

    assert len(chunks) == 1
    assert ids == ["res_1_chunk_0"]


def test_build_chunks_normalizes_none_metadata():
    _, metadatas, _ = vector_store.build_chunks(
        [(1, "C" * 100)],
        resource_id=5,
        metadata={"subject": None, "semester": None},
    )

    assert metadatas[0]["subject"] == ""
    assert metadatas[0]["semester"] == ""


def test_build_chunks_prepends_document_context():
    chunks, _, _ = vector_store.build_chunks(
        [(1, "It was invented in 1989.")],
        resource_id=7,
        metadata={"subject": "OOP", "semester": 5, "resource_type": "notes"},
    )

    assert chunks[0].startswith("Context: Semester 5 OOP Notes. ")
    assert chunks[0].endswith("It was invented in 1989.")


def test_build_chunks_without_metadata_has_no_context_prefix():
    chunks, _, _ = vector_store.build_chunks([(1, "D" * 100)], resource_id=8)

    assert not chunks[0].startswith("Context:")


def test_build_chunks_dedupes_identical_windows():
    # 1000 identical chars yield windows of 500, 500 and 100; the duplicate is indexed once.
    chunks, _, ids = vector_store.build_chunks([(1, "X" * 1000)], resource_id=2)

    assert len(chunks) == 2
    assert len(set(chunks)) == 2
    assert ids == ["res_2_chunk_0", "res_2_chunk_1"]


def test_build_chunks_packs_paragraphs_without_cutting_them():
    para1 = "First paragraph. " * 18
    para2 = "Second paragraph. " * 18

    chunks, _, _ = vector_store.build_chunks([(1, f"{para1}\n\n{para2}")], resource_id=3)

    assert len(chunks) == 2
    assert chunks[0].startswith("First paragraph.")
    assert chunks[1].startswith("Second paragraph.")
    assert "Second paragraph" not in chunks[0]


def test_build_chunks_splits_long_paragraph_on_sentence_boundaries():
    sentence = "This is one fairly long sentence about algorithms and data structures. "
    chunks, _, _ = vector_store.build_chunks([(1, sentence * 10)], resource_id=4)

    assert len(chunks) >= 2
    assert all(chunk.endswith(".") for chunk in chunks)


# ---------------------------------------------------------------- lazy collection


def test_get_collection_is_lazy_and_cached(monkeypatch):
    created = []

    class FakeClient:
        def __init__(self, path):
            created.append(path)

        def get_or_create_collection(self, name):
            return f"collection:{name}"

    monkeypatch.setattr(vector_store.chromadb, "PersistentClient", FakeClient)
    monkeypatch.setattr(vector_store, "_client", None)
    monkeypatch.setattr(vector_store, "_collection", None)

    assert vector_store.get_collection() == "collection:merouni_docs"
    assert vector_store.get_collection() == "collection:merouni_docs"
    assert created == [vector_store.CHROMA_PATH]


# ---------------------------------------------------------------- search


def test_search_passes_where_filter(monkeypatch):
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    vector_store.search_vector_store("q", n_results=2, where={"semester": 3})

    assert fake.queries == [
        {"query_texts": ["q"], "n_results": 2, "where": {"semester": 3}}
    ]


def test_search_omits_empty_where_filter(monkeypatch):
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    vector_store.search_vector_store("q")

    assert fake.queries == [{"query_texts": ["q"], "n_results": 3}]


# ---------------------------------------------------------------- ingestion


def test_ingest_pdf_adds_chunks(tmp_path, monkeypatch):
    pdf_path = tmp_path / "doc.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(page.rect, "Data structures and algorithms. " * 30, fontsize=10)
    doc.save(str(pdf_path))
    doc.close()

    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    chunk_count = vector_store.ingest_pdf_to_vector_store(
        str(pdf_path), resource_id=9, metadata={"subject": "DSA"}
    )

    assert chunk_count > 0
    # Old chunks for the resource are dropped before the new ones are added.
    assert fake.deleted == [{"resource_id": 9}]
    assert len(fake.added) == 1
    added = fake.added[0]
    assert added["ids"][0] == "res_9_chunk_0"
    assert len(added["ids"]) == chunk_count
    assert all(m["resource_id"] == 9 for m in added["metadatas"])
    assert all(m["subject"] == "DSA" for m in added["metadatas"])
    assert all(doc.startswith("Context: DSA. ") for doc in added["documents"])


def test_ingest_blank_pdf_replaces_with_nothing(tmp_path, monkeypatch):
    pdf_path = tmp_path / "blank.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(pdf_path))
    doc.close()

    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    assert vector_store.ingest_pdf_to_vector_store(str(pdf_path), resource_id=4) == 0
    assert fake.deleted == [{"resource_id": 4}]
    assert fake.added == []


def test_remove_resource_deletes_chunks(monkeypatch):
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    vector_store.remove_resource_from_vector_store(9)

    assert fake.deleted == [{"resource_id": 9}]


# ---------------------------------------------------------------- OCR fallback


def make_blank_pdf(tmp_path, name='blank.pdf'):
    pdf_path = tmp_path / name
    doc = pymupdf.open()
    doc.new_page()
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


def test_ocr_fallback_used_when_page_has_no_text(tmp_path, monkeypatch):
    pdf_path = make_blank_pdf(tmp_path)
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)
    monkeypatch.setattr(
        vector_store.pytesseract, "image_to_string",
        lambda image: "Scanned page text about data structures and algorithms.",
    )

    chunk_count = vector_store.ingest_pdf_to_vector_store(str(pdf_path), resource_id=11)

    assert chunk_count == 1
    assert fake.added[0]["documents"][0].endswith(
        "Scanned page text about data structures and algorithms."
    )


def test_ocr_not_used_for_digital_pages(tmp_path, monkeypatch):
    pdf_path = tmp_path / "digital.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(
        page.rect,
        "Digital text that is long enough to skip OCR. " * 5,
        fontsize=10,
    )
    doc.save(str(pdf_path))
    doc.close()

    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    def boom(image):
        raise AssertionError("OCR must not run for pages with a text layer")

    monkeypatch.setattr(vector_store.pytesseract, "image_to_string", boom)

    assert vector_store.ingest_pdf_to_vector_store(str(pdf_path), resource_id=12) > 0


def test_ocr_page_skipped_when_ocr_text_is_short(tmp_path, monkeypatch):
    pdf_path = make_blank_pdf(tmp_path)
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)
    monkeypatch.setattr(vector_store.pytesseract, "image_to_string", lambda image: "tiny")

    assert vector_store.ingest_pdf_to_vector_store(str(pdf_path), resource_id=13) == 0
    assert fake.added == []


def test_ocr_failure_does_not_break_ingestion(tmp_path, monkeypatch):
    pdf_path = make_blank_pdf(tmp_path)
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    def no_tesseract(image):
        raise RuntimeError("tesseract is not installed")

    monkeypatch.setattr(vector_store.pytesseract, "image_to_string", no_tesseract)

    assert vector_store.ingest_pdf_to_vector_store(str(pdf_path), resource_id=14) == 0


def test_count_resource_chunks(monkeypatch):
    fake = FakeCollection()
    monkeypatch.setattr(vector_store, "get_collection", lambda: fake)

    assert vector_store.count_resource_chunks(9) == 2
    assert fake.gets == [{"resource_id": 9}]
