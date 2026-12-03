"""Where the data lives and which model the desk agent uses."""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

MODULE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = MODULE_DIR / "data"
OUTPUT_DIR = MODULE_DIR / "outputs"
OFFLINE_MODEL = "offline-desk"


@lru_cache(maxsize=None)
def load(name: str) -> Any:
    """Load ``data/<name>`` (JSON), cached. Callers must not mutate the result."""
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def system_prompt() -> str:
    return (DATA_DIR / "system_prompt.txt").read_text(encoding="utf-8").strip()


def prompt_version() -> str:
    """A short hash of the system prompt: the 'which prompt produced this' field of every audit row."""
    return hashlib.sha256(system_prompt().encode()).hexdigest()[:8]


def model() -> str:
    """The offline stand-in by default; ``DESK_MODEL=<gemini model id>`` runs the same agent on Gemini.

    Credentials come from the shell (an API key or Application Default Credentials), exactly as in Modules 1-10.
    """
    chosen = os.getenv("DESK_MODEL", "").strip()
    if not chosen or chosen.startswith("offline-"):
        return OFFLINE_MODEL
    return chosen
