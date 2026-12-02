"""Redact personal data and secrets before a ticket can enter a tuning file (guide §4.3)."""

from __future__ import annotations

import re
from collections import Counter

PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "CARD": re.compile(r"\b(?:\d[ -]?){13,16}\b"),
    "TOKEN": re.compile(r"\btok_(?:live|test)_[0-9a-f]{8,}\b"),
    "PHONE": re.compile(r"\+\d{1,3}[ \d]{8,14}\d"),
}


def redact(text: str) -> tuple[str, Counter]:
    """Replace each match with ``<KIND>``; return the clean text and a count per kind."""
    counts: Counter = Counter()
    for kind, pattern in PATTERNS.items():          # CARD before PHONE: a card is not a phone number
        text, n = pattern.subn(f"<{kind}>", text)
        counts[kind] += n
    return text, +counts


def find_pii(text: str) -> list[str]:
    """The kinds still present in ``text``; the build fails if this is not empty."""
    return [kind for kind, pattern in PATTERNS.items() if pattern.search(text)]
