"""Citations are built only from retrieved records. A model-written id that was not retrieved is discarded."""
from __future__ import annotations

import re
from dataclasses import dataclass

_TAG = re.compile(r"\[S(\d+)\]")


@dataclass(frozen=True)
class Citation:
    tag: str
    filename: str
    page: int | None
    chunk_id: int


def resolve(answer: str, hits: list) -> tuple[list[Citation], list[str]]:
    """Return (valid citations in order of first use, invalid tags the model invented)."""
    valid: list[Citation] = []
    invalid: list[str] = []
    seen: set[int] = set()
    for m in _TAG.finditer(answer):
        n = int(m.group(1))
        if n in seen:
            continue
        seen.add(n)
        if 1 <= n <= len(hits):
            h = hits[n - 1]
            valid.append(Citation(f"S{n}", h.filename, h.page, h.chunk_id))
        else:
            invalid.append(f"S{n}")
    return valid, invalid
