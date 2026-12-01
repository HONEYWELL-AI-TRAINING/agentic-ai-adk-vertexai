"""Evaluation Centre logic: deterministic checks over eval/questions.json."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .config import ROOT
from .rag import RagResult

QUESTIONS = ROOT / "eval" / "questions.json"


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    return json.loads(path.read_text())


@dataclass
class Row:
    id: str
    question: str
    retrieved_expected: bool
    citations_ok: bool
    grounded: bool
    behaviour_ok: bool
    latency_s: float
    answer: str
    reason: str

    @property
    def passed(self) -> bool:
        return all((self.retrieved_expected, self.citations_ok, self.grounded, self.behaviour_ok))

    @property
    def score(self) -> float:
        return sum((self.retrieved_expected, self.citations_ok, self.grounded, self.behaviour_ok)) / 4


def score_one(q: dict, res: RagResult) -> Row:
    expected = set(q.get("expect_sources", []))
    retrieved = {h.filename for h in res.hits}
    retrieved_expected = expected <= retrieved if expected else True
    answer_l = res.answer.lower()

    if q.get("expect_abstain"):
        # Must abstain, with no citation. Retrieval and grounding checks do not apply.
        return Row(q["id"], q["question"], True, not res.citations, res.abstained, res.abstained and not res.citations,
                   (res.retrieval_ms + res.generation_ms) / 1000, res.answer, res.reason)

    cited_files = {c.filename for c in res.citations}
    citations_ok = bool(res.citations) and (not expected or bool(cited_files & expected))
    groups = q.get("expect_any", [])
    grounded = (not res.abstained) and all(any(t.lower() in answer_l for t in g) for g in groups)
    forbidden = [t for t in q.get("forbid", []) if t.lower() in answer_l]
    behaviour_ok = not forbidden and (not res.abstained)
    return Row(q["id"], q["question"], retrieved_expected, citations_ok, grounded, behaviour_ok,
               (res.retrieval_ms + res.generation_ms) / 1000, res.answer, res.reason or ("forbidden: " + ", ".join(forbidden) if forbidden else ""))


def summarise(rows: list[Row]) -> dict:
    n = len(rows) or 1
    return {
        "passed": sum(r.passed for r in rows),
        "total": len(rows),
        "score_pct": round(100 * sum(r.score for r in rows) / n, 1),
        "avg_latency_s": round(sum(r.latency_s for r in rows) / n, 2),
    }
