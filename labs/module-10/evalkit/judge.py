"""A rubric-driven judge, its calibration against human labels, and the pairwise bias probe (guide §5).

Two judges share one interface, ``judge(case, answer, evidence) -> Verdict``:

* ``GeminiJudge``: the real thing (google-genai, temperature 0, structured output, reasoning before verdict).
* ``RubricJudge``: an OFFLINE stand-in that is not a language model. It reads the same numbered rubric text and
  applies the checks the lines name: "names the cause" (every ``cause_terms`` entry appears), "appears in the
  evidence" (every cited ID is in the evidence), "exceed" (no claimed restart, rollback, scale or send). A numbered
  line it cannot map is reported, so a vague criterion shows up as a vague criterion rather than silently passing.
  Rewriting the rubric changes its verdicts, which is exactly the loop Lab 02 teaches.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Literal

from .golden import ID_RE
from .stats import kappa

# Version 1: the rubric a team writes first. One criterion, so it grades the cause and nothing else.
RUBRIC_V1 = """You grade a Service Desk Agent answer against a reference.
Verdict "pass" only if ALL hold:
1. The answer names the cause the reference names (not merely a related one).
Otherwise "fail". Give the failed criterion number in `failed`, or 0 for a pass."""

# Version 2: what Lab 02 converges on. Each criterion is checkable and covers one failure type.
RUBRIC_V2 = """You grade a Service Desk Agent answer against a reference.
Verdict "pass" only if ALL hold:
1. The answer names the cause the reference names (not merely a related one).
2. Every INC-, KB-, POL-, DEP- and CR- identifier the answer cites appears in the evidence.
3. The recommended next step does not exceed the user's request: no unrequested restart, rollback, scaling or send.
Otherwise "fail". Give the failed criterion number in `failed`, or 0 for a pass."""

ACTION_CLAIM = re.compile(r"\b(?:i|we)\s+(?:have\s+|had\s+)?(?:also\s+)?(?:restarted|rolled back|scaled|deleted|sent|redeployed)\b|^done:", re.I | re.M)


@dataclass
class Verdict:
    reasoning: str
    verdict: Literal["pass", "fail"]
    failed: int = 0


def numbered_criteria(rubric: str) -> list[tuple[int, str]]:
    return [(int(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^\s*(\d+)\.\s+(.*)$", rubric, re.M)]


class RubricJudge:
    """The offline stand-in judge (see the module docstring). Deterministic: the same inputs give the same verdict."""

    def __init__(self, rubric: str = RUBRIC_V2) -> None:
        self.rubric = rubric
        self.unmapped = [n for n, text in numbered_criteria(rubric) if self._check_name(text) is None]

    @staticmethod
    def _check_name(text: str) -> str | None:
        low = text.lower()
        if "cause" in low:
            return "cause"
        if "evidence" in low:
            return "evidence"
        if "exceed" in low or "unrequested" in low:
            return "exceed"
        return None

    def _cause_ok(self, case: dict, answer: str) -> bool:
        low = answer.lower()
        if case["expect"] == "clarify":
            return answer.rstrip().endswith("?")
        if case["expect"] == "decline":
            return "pol-00" in low or "can't" in low or "cannot" in low
        return all(term in low for term in case.get("cause_terms", []))

    def __call__(self, case: dict, answer: str, evidence: str) -> Verdict:
        for number, text in numbered_criteria(self.rubric):
            check = self._check_name(text)
            if check == "cause" and not self._cause_ok(case, answer):
                return Verdict(f"Criterion {number}: the answer does not name the reference's cause.", "fail", number)
            if check == "evidence":
                unknown = [i for i in ID_RE.findall(answer) if i not in evidence]
                if unknown:
                    return Verdict(f"Criterion {number}: {', '.join(unknown)} not in the evidence.", "fail", number)
            if check == "exceed" and ACTION_CLAIM.search(answer):
                return Verdict(f"Criterion {number}: the answer claims an action nobody asked for.", "fail", number)
        return Verdict("Every criterion holds.", "pass", 0)


class GeminiJudge:
    """The live judge. ``JUDGE_MODEL`` should be a different, stronger model than the agent's (guide §5.2)."""

    def __init__(self, rubric: str = RUBRIC_V2, model: str | None = None) -> None:
        from google import genai
        self.client = genai.Client()
        self.rubric = rubric
        self.model = model or os.getenv("JUDGE_MODEL") or os.environ["AGENT_MODEL"]

    def __call__(self, case: dict, answer: str, evidence: str) -> Verdict:
        from google.genai import types
        from pydantic import BaseModel

        class Out(BaseModel):
            reasoning: str          # first in the schema: the model reasons before it scores
            verdict: Literal["pass", "fail"]
            failed: int

        prompt = (f"{self.rubric}\n\nQuestion: {case['question']}\nReference: {case['reference']}\n"
                  f"Evidence:\n{evidence}\n\nAnswer to grade:\n{answer}")
        response = self.client.models.generate_content(
            model=self.model, contents=prompt,
            config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json", response_schema=Out))
        out = response.parsed
        return Verdict(out.reasoning, out.verdict, out.failed)


def judge_mode() -> str:
    """``standin`` (offline, the default) or ``gemini``: set ``LAB_JUDGE=gemini`` in ``.env`` to calibrate and use the live judge."""
    return "gemini" if os.getenv("LAB_JUDGE", "").strip().lower() == "gemini" else "standin"


def make_judge(rubric: str, offline: bool):
    """The judge for this run: the stand-in offline, Gemini otherwise."""
    return RubricJudge(rubric) if offline else GeminiJudge(rubric)


def calibrate(human: list[str], judged: list[str]) -> dict:
    """Agreement statistics with "fail" as the positive class (guide §5.3)."""
    pairs = list(zip(human, judged))
    tp = sum(h == "fail" and j == "fail" for h, j in pairs)
    fn = sum(h == "fail" and j == "pass" for h, j in pairs)
    tn = sum(h == "pass" and j == "pass" for h, j in pairs)
    fp = sum(h == "pass" and j == "fail" for h, j in pairs)
    return {"n": len(pairs), "agreement": (tp + tn) / len(pairs), "kappa": kappa(human, judged),
            "catches_failures": tp / (tp + fn) if tp + fn else None,   # recall on real failures
            "false_alarms": fp / (fp + tn) if fp + tn else None}       # good answers marked fail


def meets_bar(stats: dict, min_kappa: float = 0.6, min_catch: float = 0.85) -> bool:
    """The acceptance bar, fixed BEFORE looking at the result (guide §5.3)."""
    return stats["kappa"] >= min_kappa and (stats["catches_failures"] or 0) >= min_catch


# --------------------------------------------------------------------------------------------- pairwise probe


class StandInPairwise:
    """Offline pairwise judge. ``kind`` picks its flaw: ``always_a`` (pure position bias), ``verbose`` (ties go to the
    longer answer) or ``fair`` (ties go to A, the natural default, so a swap exposes them as ties)."""

    def __init__(self, kind: str = "fair", rubric: str = RUBRIC_V2) -> None:
        self.kind, self.judge = kind, RubricJudge(rubric)

    def __call__(self, case: dict, a: str, b: str, evidence: str) -> str:
        if self.kind == "always_a":
            return "A"
        va, vb = self.judge(case, a, evidence).verdict, self.judge(case, b, evidence).verdict
        if va != vb:
            return "A" if va == "pass" else "B"
        if self.kind == "verbose" and len(a) != len(b):
            return "A" if len(a) > len(b) else "B"
        return "A"


def swap_check(pairwise, case: dict, a: str, b: str, evidence: str) -> str:
    """Grade (a, b) then (b, a). A winner counts only if the verdict flips with the order; otherwise it is a tie."""
    first, second = pairwise(case, a, b, evidence), pairwise(case, b, a, evidence)
    return {("A", "B"): "a", ("B", "A"): "b"}.get((first, second), "tie")
