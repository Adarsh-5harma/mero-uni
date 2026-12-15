import os
import re

import chromadb
import pymupdf
import pytesseract
from PIL import Image

CHROMA_PATH = os.environ.get("CHROMA_PATH", "./chroma_db")
COLLECTION_NAME = "merouni_docs"
CHUNK_SIZE = 500  # characters per chunk
CHUNK_OVERLAP = 50
MIN_CHUNK_CHARS = 20
OCR_MIN_CHARS = 50  # pages with less text than this are treated as scanned
OCR_DPI = 200

_client = None
_collection = None


def get_collection():
    """Return the ChromaDB collection, initializing it on first use.

    Keeping initialization lazy avoids creating a persistent client (and its
    on-disk directory) as a side effect of importing this module.
    """
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
        _collection = _client.get_or_create_collection(name=COLLECTION_NAME)
    return _collection


def _metadata_value(value):
    """ChromaDB metadata only accepts str/int/float/bool; normalize the rest."""
    if value is None:
        return ""
    return value


def _split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Split text into ~chunk_size pieces on paragraph/sentence boundaries.

    Keeps sentences intact when possible instead of cutting mid-word, and
    falls back to overlapping character windows for very long fragments.
    """
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    step = max(1, chunk_size - overlap)
    units = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= chunk_size:
            units.append(paragraph)
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) <= chunk_size:
                units.append(sentence)
            else:
                units.extend(sentence[i:i + chunk_size] for i in range(0, len(sentence), step))

    chunks = []
    current = ""
    for unit in units:
        candidate = f"{current}\n{unit}" if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
        current = unit
    if current:
        chunks.append(current)
    return chunks



def _context_prefix(meta):
    """Human-readable document context prepended to every chunk before embedding.

    A chunk like "It was invented in 1989." becomes "Context: Semester 5 OOP
    Notes. It was invented in 1989." so the embedding knows what "it" is.
    """
    parts = []
    if meta.get("semester") not in (None, ""):
        parts.append(f"Semester {meta['semester']}")
    if meta.get("subject"):
        parts.append(str(meta["subject"]))
    if meta.get("resource_type"):
        parts.append(str(meta["resource_type"]).replace("-", " ").title())
    if not parts:
        return ""
    return f"Context: {' '.join(parts)}. "


def build_chunks(pages, resource_id, metadata=None, chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP):
    """Split page texts into overlapping chunks with deterministic IDs.

    Args:
        pages: Iterable of ``(page_number, text)`` pairs (page_number is 1-based).
        resource_id: ID of the source resource.
        metadata: Optional dict with subject, resource_type, semester, etc.

    Returns:
        ``(chunks, metadatas, ids)`` ready to hand to ChromaDB.
    """
    meta = metadata or {}
    prefix = _context_prefix(meta)
    chunks, metadatas, ids = [], [], []
    seen = set()
    chunk_index = 0

    for page_num, text in pages:
        if not text or not text.strip():
            continue
        for chunk in _split_text(text, chunk_size, chunk_overlap):
            if len(chunk.strip()) <= MIN_CHUNK_CHARS:
                continue
            # Overlapping windows can produce identical text; index it once.
            fingerprint = chunk.strip()
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            chunks.append(prefix + chunk)
            metadatas.append({
                "resource_id": int(resource_id),
                "page": page_num,
                "chunk_index": chunk_index,
                "subject": _metadata_value(meta.get("subject")),
                "resource_type": _metadata_value(meta.get("resource_type")),
                "semester": _metadata_value(meta.get("semester")),
            })
            ids.append(f"res_{resource_id}_chunk_{chunk_index}")
            chunk_index += 1

    return chunks, metadatas, ids


def _ocr_page(page, page_num):
    """Render a page to an image and OCR it. Returns "" when OCR is unavailable."""
    try:
        pixmap = page.get_pixmap(dpi=OCR_DPI)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        return pytesseract.image_to_string(image)
    except Exception as exc:
        print(f"⚠️ OCR failed for page {page_num}: {exc}")
        return ""


def _page_text(page, page_num):
    """Extract page text, falling back to OCR for scanned/image pages."""
    text = page.get_text()
    if len(text.strip()) >= OCR_MIN_CHARS:
        return text

    print(f"📷 OCR fallback triggered for page {page_num}")
    ocr_text = _ocr_page(page, page_num)
    if len(ocr_text.strip()) < OCR_MIN_CHARS:
        print(f"⚠️ OCR produced no usable text for page {page_num}; skipping it.")
        return ""
    return ocr_text


def ingest_pdf_to_vector_store(file_path: str, resource_id: int, metadata: dict = None) -> int:
    """
    Reads a PDF, chunks it, and saves the chunks to ChromaDB.

    Pages without a text layer are OCR'd when Tesseract is available.

    Re-ingesting the same resource replaces its previous chunks, so the
    operation is idempotent and stays consistent if the PDF changes.

    Args:
        file_path: Path to the PDF file.
        resource_id: ID of the source resource.
        metadata: Optional dict with subject, resource_type, semester, etc.

    Returns:
        Number of chunks stored.
    """
    print(f"Ingesting {file_path} into Vector DB...")
    doc = pymupdf.open(file_path)
    try:
        pages = [
            (page_num + 1, _page_text(page, page_num + 1))
            for page_num, page in enumerate(doc)
        ]
    finally:
        doc.close()

    chunks, metadatas, ids = build_chunks(pages, resource_id, metadata)
    collection = get_collection()

    # Drop stale chunks first so re-ingestion never duplicates or leaves orphans.
    collection.delete(where={"resource_id": int(resource_id)})

    if chunks:
        collection.add(
            documents=chunks,
            metadatas=metadatas,
            ids=ids,
        )
        print(f"Saved {len(chunks)} chunks to ChromaDB.")
    else:
        print("No readable text found to chunk.")

    return len(chunks)


def remove_resource_from_vector_store(resource_id: int) -> None:
    """Delete every indexed chunk belonging to a resource."""
    get_collection().delete(where={"resource_id": int(resource_id)})
    print(f"Removed resource {resource_id} from ChromaDB.")


def count_resource_chunks(resource_id: int) -> int:
    """Return how many chunks are indexed for one resource."""
    data = get_collection().get(where={"resource_id": int(resource_id)}, include=[])
    return len(data.get("ids", []))


def search_vector_store(query: str, n_results: int = 3, where: dict = None):
    """
    Searches ChromaDB for the most relevant chunks.

    Args:
        query: Search query text.
        n_results: Number of results to return.
        where: Optional ChromaDB where filter dict.
    """
    kwargs = {
        "query_texts": [query],
        "n_results": n_results,
    }
    if where:
        kwargs["where"] = where

    return get_collection().query(**kwargs)
