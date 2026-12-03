"""An append-only audit log (guide §6.3): identifiers, rule names and data kinds, never raw values."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .settings import OUTPUT_DIR, prompt_version


class AuditLog:
    """Keeps every row in memory (``rows``) and, when ``path`` is given, appends it to a JSONL file."""

    def __init__(self, path: Path | None = None, **versions: str) -> None:
        self.path = path
        self.rows: list[dict] = []
        self.versions = {"prompt_version": prompt_version(), **versions}
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: str, **fields) -> dict:
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": event, **fields, **self.versions}
        self.rows.append(row)
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")           # append only: never rewrite
        return row

    def events(self, since: int = 0) -> list[str]:
        return [r["event"] for r in self.rows[since:]]


def default_log() -> AuditLog:
    return AuditLog(OUTPUT_DIR / "audit.jsonl")
