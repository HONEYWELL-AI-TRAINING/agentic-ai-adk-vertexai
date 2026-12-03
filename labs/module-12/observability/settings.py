"""Paths, pricing and the environment switches of the Module 12 labs."""

from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

MODULE_DIR = Path(__file__).resolve().parent.parent
LABS_DIR = MODULE_DIR.parent
DATA_DIR = MODULE_DIR / "data"
OUTPUT_DIR = MODULE_DIR / "outputs"
OFFLINE_TEAM, OFFLINE_LITE, OFFLINE_DESK = "offline-stand-in", "offline-stand-in-lite", "offline-desk"


def _real(name: str) -> str:
    """``name``'s value from the environment when it is a real model id (not an offline stand-in), else ''."""
    value = os.getenv(name, "").strip()
    return "" if value.startswith("offline-") else value


def team_model() -> str:
    """The Module 9 team's default model: ``AGENT_MODEL`` on Gemini, otherwise the offline stand-in."""
    return _real("AGENT_MODEL") or OFFLINE_TEAM


def cheap_model() -> str:
    """The cheaper tier a routing lever moves a specialist to: ``ROUTE_MODEL`` on Gemini, otherwise the offline lite stand-in."""
    return _real("ROUTE_MODEL") or OFFLINE_LITE


def desk_model() -> str:
    """The desk agent's model: ``DESK_MODEL``, else ``AGENT_MODEL`` on Gemini, else the offline desk stand-in."""
    return _real("DESK_MODEL") or _real("AGENT_MODEL") or OFFLINE_DESK


def live() -> bool:
    return team_model() != OFFLINE_TEAM


@lru_cache(maxsize=None)
def load(name: str) -> Any:
    """Load ``data/<name>`` (JSON), cached. Callers must not mutate the result."""
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def load_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in (DATA_DIR / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def env_flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    return default if value is None or value == "" else value.strip().lower() in {"1", "true", "yes", "on"}


def use_module_paths() -> None:
    """Make Module 9's ``incident_team`` and Module 11's ``desk`` importable (the same trick Module 10's evalkit uses)."""
    for sub in ("module-09", "module-11"):
        path = str(LABS_DIR / sub)
        if path not in sys.path:
            sys.path.append(path)


def price_for(model: str) -> tuple[float, float] | None:
    """USD per million (input, output) tokens for ``model``: the first ``match`` prefix in pricing.json wins.

    Falls back to ``PRICE_INPUT_PER_MTOK`` / ``PRICE_OUTPUT_PER_MTOK``; returns None when neither knows the model
    (a cost you cannot compute is reported as missing, never as zero).
    """
    for row in load("pricing.json")["models"]:
        if model.startswith(row["match"]):
            return row["in"], row["out"]
    price_in, price_out = os.getenv("PRICE_INPUT_PER_MTOK"), os.getenv("PRICE_OUTPUT_PER_MTOK")
    if price_in and price_out:
        return float(price_in), float(price_out)
    return None
