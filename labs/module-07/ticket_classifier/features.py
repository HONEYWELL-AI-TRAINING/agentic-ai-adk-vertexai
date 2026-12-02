"""Hashed bag-of-words features: a small, deterministic stand-in for a model's text representation."""

from __future__ import annotations

import re
import zlib

import numpy as np

DIM = 4096
_TOKEN = re.compile(r"[a-z][a-z0-9_.]{1,}")
STOP = {"the", "and", "for", "are", "was", "has", "have", "with", "from", "that", "this", "not", "but", "our", "please", "advise",
        "thanks", "advance", "seen", "logs", "attached", "usual", "place", "call", "can", "reported", "traceback", "file", "line"}


def tokens(text: str) -> list[str]:
    words = [w for w in _TOKEN.findall(text.lower()) if w not in STOP]
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]      # unigrams and bigrams


def vectorise(texts: list[str], dim: int = DIM) -> np.ndarray:
    """Return an ``(n, dim)`` float32 matrix of L2-normalised, sub-linear term counts (crc32 hashing: stable across runs)."""
    x = np.zeros((len(texts), dim), dtype=np.float32)
    for i, text in enumerate(texts):
        for tok in tokens(text):
            x[i, zlib.crc32(tok.encode()) % dim] += 1.0
    x = np.log1p(x)
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(norms == 0, 1.0, norms)
