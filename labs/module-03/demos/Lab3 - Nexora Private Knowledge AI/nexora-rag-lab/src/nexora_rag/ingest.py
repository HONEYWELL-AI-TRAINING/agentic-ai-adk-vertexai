"""Ingestion: extract -> clean -> chunk -> embed -> persist. Every file ends 'ready' or 'failed' with a reason."""
from __future__ import annotations

import hashlib
import io
import time
from dataclasses import dataclass, field
from typing import Callable

from . import db
from .chunking import Chunk, chunk_pages
from .config import Settings

EMBED_MODEL_NAME = "embeddinggemma"


@dataclass
class IngestReport:
    filename: str
    status: str = "pending"  # ready | failed | skipped
    pages: int = 0
    chunks: int = 0
    error: str | None = None
    stage_ms: dict[str, float] = field(default_factory=dict)
    preview: list[tuple[int | None, str]] = field(default_factory=list)
    chunk_preview: list[Chunk] = field(default_factory=list)


def extract_pages(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if name.endswith((".txt", ".md")):
        return [(1, data.decode("utf-8", errors="replace"))]
    raise ValueError(f"Unsupported file type: {filename}. Use PDF, TXT or MD.")


def ingest_file(
    conn,
    embedder,
    cfg: Settings,
    filename: str,
    data: bytes,
    on_stage: Callable[[str, IngestReport], None] | None = None,
) -> IngestReport:
    rep = IngestReport(filename=filename)
    tick = lambda stage: on_stage(stage, rep) if on_stage else None  # noqa: E731
    sha = hashlib.sha256(data).hexdigest()
    doc_id: int | None = None
    try:
        existing = db.find_document(conn, sha)
        if existing and existing[1] == "ready":
            rep.status = "skipped"
            rep.error = "Already ingested (same content hash)."
            return rep
        if existing:  # a previous attempt failed or was interrupted: retry cleanly
            db.delete_document(conn, existing[0])

        t = time.perf_counter()
        pages = extract_pages(filename, data)
        rep.pages, rep.preview = len(pages), pages
        if not any(text.strip() for _, text in pages):
            raise ValueError("No extractable text. Scanned PDFs need OCR, which this lab does not include.")
        rep.stage_ms["extract"] = (time.perf_counter() - t) * 1000
        tick("extract")

        t = time.perf_counter()
        chunks = chunk_pages(pages, cfg.chunk_size, cfg.chunk_overlap)
        if not chunks:
            raise ValueError("Chunking produced no chunks.")
        rep.chunks, rep.chunk_preview = len(chunks), chunks
        rep.stage_ms["chunk"] = (time.perf_counter() - t) * 1000
        tick("chunk")

        doc_id = db.create_document(conn, filename, sha, len(pages))

        t = time.perf_counter()
        vectors = embedder.embed_documents([(c.text, filename) for c in chunks])
        rep.stage_ms["embed"] = (time.perf_counter() - t) * 1000
        tick("embed")

        t = time.perf_counter()
        db.add_chunks(conn, doc_id, [(c.index, c.page, c.text, v) for c, v in zip(chunks, vectors)], EMBED_MODEL_NAME)
        db.set_status(conn, doc_id, "ready")
        rep.stage_ms["persist"] = (time.perf_counter() - t) * 1000
        rep.status = "ready"
        tick("persist")
    except Exception as exc:  # noqa: BLE001 - recorded on the document row and in the report, never swallowed
        conn.rollback()
        rep.status, rep.error = "failed", f"{type(exc).__name__}: {exc}"
        if doc_id is not None:
            db.set_status(conn, doc_id, "failed", rep.error[:500])
        tick("failed")
    return rep
