"""Page-aware text chunking. Every chunk keeps the page it came from so citations stay honest."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    index: int
    page: int | None
    text: str


def clean(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_units(text: str, size: int) -> list[str]:
    """Paragraphs first; a paragraph longer than `size` is split on sentence ends, then hard-cut."""
    units: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = " ".join(para.split())
        if not para:
            continue
        if len(para) <= size:
            units.append(para)
            continue
        for sent in re.split(r"(?<=[.!?])\s+", para):
            while len(sent) > size:
                units.append(sent[:size])
                sent = sent[size:]
            if sent:
                units.append(sent)
    return units


def chunk_pages(pages: list[tuple[int | None, str]], size: int = 900, overlap: int = 150) -> list[Chunk]:
    if overlap >= size:
        raise ValueError("overlap must be smaller than size")
    chunks: list[Chunk] = []
    for page_no, raw in pages:
        text = clean(raw)
        if not text:
            continue
        current = ""
        for unit in _split_units(text, size):
            if current and len(current) + 1 + len(unit) > size:
                chunks.append(Chunk(len(chunks), page_no, current))
                tail = current[-overlap:] if overlap else ""
                # start the next chunk at a word boundary inside the overlap
                tail = tail.split(" ", 1)[1] if " " in tail and len(current) > overlap else tail
                current = (tail + " " + unit).strip()
            else:
                current = (current + " " + unit).strip()
        if current:
            chunks.append(Chunk(len(chunks), page_no, current))
    return chunks
