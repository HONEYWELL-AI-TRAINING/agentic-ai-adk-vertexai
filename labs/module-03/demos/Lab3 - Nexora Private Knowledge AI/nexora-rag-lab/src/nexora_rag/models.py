from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Hit:
    chunk_id: int
    filename: str
    page: int | None
    chunk_index: int
    content: str
    distance: float  # cosine distance = 1 - cosine similarity. Lower is closer.
