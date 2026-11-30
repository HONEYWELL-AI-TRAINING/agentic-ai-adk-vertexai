"""Pre-built read-only toolkit for the Service Desk Agent (Module 1 starter code).

Each public function is an ADK function tool. Its name, docstring and type hints
become the declaration the model reads, so treat them as an API contract.

The "backends" are JSON fixtures in the module's ``data/`` folder, so every call
is deterministic and needs no network. A fixed lab clock (``LAB_TODAY``) keeps
"the last 7 days" stable across runs. All data is synthetic.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, timedelta
from functools import cache
from pathlib import Path
from typing import Any, Literal

LAB_TODAY = date(2026, 11, 30)
"""The lab's fixed "today", so ticket searches return the same tickets on every run."""

MAX_TICKETS = 5
MAX_ARTICLES = 3


def _find_data_dir() -> Path:
    """Locate the fixtures: $OPS_DATA_DIR, else the nearest ancestor ``data/`` folder."""
    override = os.environ.get("OPS_DATA_DIR")
    if override:
        return Path(override)
    for parent in Path(__file__).resolve().parents:
        if (parent / "data" / "tickets.json").is_file():
            return parent / "data"
    raise FileNotFoundError("Lab fixtures not found: set OPS_DATA_DIR to the module's data/ folder.")


@cache
def _load(name: str) -> Any:
    return json.loads((_find_data_dir() / name).read_text(encoding="utf-8"))


def _catalogue() -> list[str]:
    return sorted(_load("services.json"))


def _unknown_service(service: str) -> dict:
    return {
        "status": "error",
        "error_message": f"Unknown service '{service}'. Valid services: {', '.join(_catalogue())}.",
    }


def search_tickets(service: str, days: int = 7) -> dict:
    """Return recent incident tickets for one service.

    Args:
        service: Service name exactly as in the service catalogue, e.g. "payments-api".
        days: Days of history to search, between 1 and 30.
    """
    if not 1 <= days <= 30:
        return {"status": "error", "error_message": "days must be between 1 and 30"}
    if service not in _catalogue():
        return _unknown_service(service)
    since = LAB_TODAY - timedelta(days=days)
    tickets = [
        {key: t[key] for key in ("id", "title", "status", "priority", "opened", "deployment", "resolution")}
        for t in _load("tickets.json")
        if t["service"] == service and date.fromisoformat(t["opened"]) >= since
    ]
    tickets.sort(key=lambda t: t["opened"], reverse=True)
    return {"status": "success", "service": service, "days": days, "tickets": tickets[:MAX_TICKETS]}


def _words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2}


def search_kb(query: str) -> dict:
    """Search knowledge-base articles (KB-...): runbooks and known fixes.

    Use it for error messages and symptoms such as ImagePullBackOff,
    CrashLoopBackOff or readiness probe timeouts, and to check whether a
    symptom has a known fix.

    Args:
        query: Error message, symptom or topic keywords, e.g. "ImagePullBackOff".
    """
    terms = _words(query)
    if not terms:
        return {"status": "error", "error_message": "query must contain at least one keyword"}
    scored = []
    for article in _load("kb_articles.json"):
        text = " ".join([article["title"], article["symptoms"], " ".join(article["tags"])])
        score = len(terms & _words(text))
        if score:
            scored.append((score, article))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    articles = [
        {"id": a["id"], "title": a["title"], "fix": a["fix"]} for _, a in scored[:MAX_ARTICLES]
    ]
    result: dict = {"status": "success", "query": query, "articles": articles}
    if not articles:
        result["note"] = "No articles matched. Try an error message or a symptom, e.g. 'ImagePullBackOff'."
    return result


def run_diagnostic(service: str, check: Literal["pipeline", "config", "dependencies"]) -> dict:
    """Run one read-only diagnostic check against a service's latest deployment.

    Args:
        service: Service name exactly as in the service catalogue.
        check: Which check to run: "pipeline", "config" or "dependencies".
    """
    diagnostics = _load("diagnostics.json")
    if service not in diagnostics:
        return _unknown_service(service)
    if check not in ("pipeline", "config", "dependencies"):  # the model can send any string
        return {"status": "error", "error_message": "check must be 'pipeline', 'config' or 'dependencies'"}
    record = diagnostics[service]
    return {
        "status": "success",
        "service": service,
        "deployment": record["deployment"],
        "check": check,
        "finding": record[check],
    }
