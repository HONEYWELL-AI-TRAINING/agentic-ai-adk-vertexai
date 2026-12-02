"""Where the data lives and which model each agent uses."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

MODULE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = MODULE_DIR / "data"
OUTPUT_DIR = MODULE_DIR / "outputs"


@lru_cache(maxsize=None)
def load(name: str) -> Any:
    """Load ``data/<name>`` (JSON), cached. Callers must not mutate the result."""
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def model_for(role: str = "") -> str:
    """The model for an agent: ``<ROLE>_MODEL`` if set, otherwise ``AGENT_MODEL``.

    ``role`` is e.g. ``"DIAGNOSTICS"``. Module 7's tuned model plugs in here without touching the agents.
    """
    return (role and os.getenv(f"{role.upper()}_MODEL")) or os.environ["AGENT_MODEL"]


def latency_scale() -> float:
    """Multiplier for the simulated source latencies in ``workflows.py`` (0 makes the tests instant)."""
    return float(os.getenv("LATENCY_SCALE", "1"))
