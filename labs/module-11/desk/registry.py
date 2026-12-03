"""A tool registry: a fingerprint of each tool's name and description, checked when the app is built (guide §4.3, §6.1).

A server that changes a description after review (a "rug pull", Module 5) changes the fingerprint.
Regenerate the file only after a person has reviewed the change: ``python -m desk.registry --write``.
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Callable

from .settings import DATA_DIR, load
from .tools import Desk, make_tools

REGISTRY = DATA_DIR / "tool_registry.json"


def fingerprint(tool: Callable) -> str:
    text = f"{tool.__name__}\n{' '.join((tool.__doc__ or '').split())}"
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def current() -> dict[str, str]:
    return {t.__name__: fingerprint(t) for t in make_tools(Desk())}


def mismatches(tools: list[Callable]) -> list[str]:
    """Names of tools that are not in the reviewed registry, or whose description changed since."""
    reviewed = load("tool_registry.json")
    return [t.__name__ for t in tools if reviewed.get(t.__name__) != fingerprint(t)]


if __name__ == "__main__":
    if "--write" in sys.argv:
        REGISTRY.write_text(json.dumps(current(), indent=2) + "\n", encoding="utf-8")
    print(json.dumps(current(), indent=2))
