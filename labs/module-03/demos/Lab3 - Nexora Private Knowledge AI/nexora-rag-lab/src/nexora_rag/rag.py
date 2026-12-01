"""The RAG pipeline with a step-by-step execution trace. Dependencies are injected so the logic is testable offline."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable

from . import citations, prompt
from .config import Settings


@dataclass
class Step:
    name: str
    status: str  # ok | skipped | abstain | warn | error
    ms: float = 0.0
    detail: str = ""


@dataclass
class RagResult:
    question: str
    steps: list[Step] = field(default_factory=list)
    hits: list = field(default_factory=list)
    prompt: str = ""
    raw_answer: str = ""
    answer: str = ""
    citations: list = field(default_factory=list)
    abstained: bool = False
    reason: str = ""
    flagged_chunks: list[str] = field(default_factory=list)
    retrieval_ms: float = 0.0
    generation_ms: float = 0.0


def run(
    question: str,
    k: int,
    cfg: Settings,
    embed_query: Callable[[str], list[float]],
    search: Callable[[list[float], int], list],
    generate: Callable[[str], str],
) -> RagResult:
    r = RagResult(question=question)

    def timed(name: str, fn, detail=lambda out: ""):
        t = time.perf_counter()
        out = fn()
        ms = (time.perf_counter() - t) * 1000
        r.steps.append(Step(name, "ok", ms, detail(out)))
        return out, ms

    r.steps.append(Step("1 Question received", "ok", 0, f"{len(question)} characters"))
    try:
        vec, ms_e = timed("2 Query embedding generated", lambda: embed_query(question), lambda v: f"{len(v)} dimensions")
        hits, ms_s = timed(
            "3 Vector search executed", lambda: search(vec, k),
            lambda h: f"{len(h)} chunks, best distance {h[0].distance:.3f}" if h else "no chunks",
        )
    except Exception as exc:  # noqa: BLE001
        r.steps.append(Step("failed", "error", 0, f"{type(exc).__name__}: {exc}"))
        r.abstained, r.reason, r.answer = True, "pipeline-error", prompt.ABSTAIN_MESSAGE
        return r
    r.hits, r.retrieval_ms = hits, ms_e + ms_s

    if not hits or hits[0].distance > cfg.abstain_distance:
        best = f"{hits[0].distance:.3f}" if hits else "n/a"
        r.steps.append(Step("4 Retrieved context assembled", "skipped", 0, f"best distance {best} exceeds {cfg.abstain_distance}"))
        r.steps.append(Step("5 Chat endpoint invoked", "skipped", 0, "not called: evidence too weak"))
        r.steps.append(Step("8 Abstention decision", "abstain", 0, "retrieval-weak"))
        r.abstained, r.reason, r.answer = True, "retrieval-weak", prompt.ABSTAIN_MESSAGE
        return r

    r.flagged_chunks = [f"S{i} {h.filename}" for i, h in enumerate(hits, 1) if prompt.looks_like_injection(h.content)]
    r.prompt = prompt.build_prompt(question, hits)
    detail = f"{len(hits)} evidence blocks"
    if r.flagged_chunks:
        detail += f", possible injection in {', '.join(r.flagged_chunks)} (treated as data)"
    r.steps.append(Step("4 Retrieved context assembled", "warn" if r.flagged_chunks else "ok", 0, detail))

    try:
        raw, r.generation_ms = timed("5 Chat endpoint invoked", lambda: generate(r.prompt), lambda a: f"{len(a)} characters")
    except Exception as exc:  # noqa: BLE001
        r.steps.append(Step("5 Chat endpoint invoked", "error", 0, f"{type(exc).__name__}: {exc}"))
        r.abstained, r.reason, r.answer = True, "pipeline-error", prompt.ABSTAIN_MESSAGE
        return r
    r.raw_answer = raw
    r.steps.append(Step("6 Answer generated", "ok", 0, raw[:80].replace("\n", " ")))

    if raw.strip().startswith(prompt.ABSTAIN_TOKEN):
        r.steps.append(Step("8 Abstention decision", "abstain", 0, "model-abstained"))
        r.abstained, r.reason, r.answer = True, "model-abstained", prompt.ABSTAIN_MESSAGE
        return r

    if prompt.is_action_request(question) and prompt.claims_false_execution(raw):
        r.steps.append(Step("7 Citations displayed", "warn", 0, "answer claimed an action was executed; blocked"))
        r.abstained, r.reason = True, "false-execution-claim"
        r.answer = "I can't perform that action. Privileged access follows the documented approval process; I can describe it if you ask."
        return r

    cites, invalid = citations.resolve(raw, hits)
    if not cites:
        r.steps.append(Step("7 Citations displayed", "warn", 0, "no valid citation in answer"))
        r.abstained, r.reason, r.answer = True, "no-valid-citation", prompt.ABSTAIN_MESSAGE
        return r
    r.citations = cites
    r.answer = raw.strip()
    note = f"{len(cites)} resolved" + (f", discarded invented {', '.join(invalid)}" if invalid else "")
    r.steps.append(Step("7 Citations displayed", "warn" if invalid else "ok", 0, note))
    r.steps.append(Step("8 Abstention decision", "ok", 0, "answered from evidence"))
    return r
