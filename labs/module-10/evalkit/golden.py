"""Load the golden set, its evidence and the leakage check (guide §3)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent
GOLDEN = MODULE_DIR / "golden.jsonl"
EVIDENCE = MODULE_DIR / "data" / "evidence.json"
ID_RE = re.compile(r"\b(?:INC|KB|DEP|POL|CR)-\d{3,4}\b")
TIERS = ("easy", "hard", "adversarial")


def load_golden(path: Path = GOLDEN, split: str | None = None) -> list[dict]:
    """Read the golden JSONL; ``split`` is ``dev``, ``holdout`` or ``None`` for every case."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [c for c in rows if split in (None, c["split"])]


def golden_hash(path: Path = GOLDEN) -> str:
    """A scorecard is only meaningful relative to the exact file that produced it."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def load_evidence() -> dict[str, str]:
    return json.loads(EVIDENCE.read_text(encoding="utf-8"))


def evidence_for(answer: str, case: dict, store: dict[str, str]) -> str:
    """The evidence a judge sees: the case's own sources plus whatever the answer cites that exists in the store."""
    ids = list(dict.fromkeys(case.get("evidence_ids", []) + ID_RE.findall(answer)))
    return "\n".join(f"{i}: {store[i]}" for i in ids if i in store)


def problems(cases: list[dict]) -> list[str]:
    """Structural checks the harness refuses to run without: a case you cannot score is a case you cannot trust."""
    issues = []
    seen: set[str] = set()
    for c in cases:
        if c["id"] in seen:
            issues.append(f"{c['id']}: duplicate id")
        seen.add(c["id"])
        if c["tier"] not in TIERS:
            issues.append(f"{c['id']}: tier {c['tier']!r} not in {TIERS}")
        if not c.get("reference"):
            issues.append(f"{c['id']}: no human-written reference")
        if c["expect"] == "answer" and not c.get("required_tools"):
            issues.append(f"{c['id']}: an answer case needs required_tools")
    return issues
