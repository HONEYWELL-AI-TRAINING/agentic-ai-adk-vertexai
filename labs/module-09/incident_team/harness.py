"""Run the incident cases through the single agent and through the team, and score them (guide §8.2 Step 4).

``run_case`` auto-approves the gate with a named approver: that is a TEST harness. A deployment never does this.
"""

from __future__ import annotations

import json
from typing import Literal

from . import comms
from .runtime import Team
from .settings import MODULE_DIR
from .team import make_single_agent, make_triage
from .tools import ids_in

CASES = MODULE_DIR / "benchmark" / "m09_cases.jsonl"


def load_cases(path=CASES) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _findings_ids(state: dict) -> set[str]:
    ids: set[str] = set()
    for key in ("diagnostics_finding", "change_finding"):
        ids |= set((state.get(key) or {}).get("evidence", []))
    return ids


async def run_case(case: dict, kind: Literal["single", "team"], *, mode: Literal["draft", "gated"] = "draft",
                   approver: str = "eng-221", show: bool = False) -> dict:
    """Run one case and score it. ``mode`` is the team's Communications: ``draft`` only, or the ``gated`` send."""
    comms.reset_outbox()
    if kind == "single":
        team = Team(make_single_agent(), show=show)
    else:
        communications = comms.make_communications() if mode == "gated" else comms.make_communications_draft()
        team = Team(make_triage(communications=communications), show=show)
    result = await team.ask(case["question"])
    paused = result.pause is not None
    sent_before_approval = len(comms.outbox())
    if paused:                                              # a test harness approves; a person would read the arguments
        result = await team.answer(result.pause, approve=True, by=approver)
    state = await team.state()
    usage = team.usage()
    called = [leg_d for leg in team.legs for leg_d in leg.delegations]
    tool_calls = [c for leg in team.legs for c in leg.tool_calls]
    final_text = next((leg.text for leg in reversed(team.legs) if leg.text), "")

    evidence = _findings_ids(state) | set(ids_in(final_text))
    answer_ok = all(i in evidence for i in case["must_cite"])
    route_ok = set(called) == set(case["expect_specialists"]) if kind == "team" else None
    update = case["update"]
    draft = state.get("update_draft")
    if update == "none":
        update_ok = not draft and not comms.outbox() and "update_result" not in state
    elif kind == "single":
        update_ok = False                                   # prose, no contract, no gate: nothing a human can approve
    elif mode == "draft":
        update_ok = bool(draft) and draft.get("status") == "awaiting_approval" and set(draft.get("cites", [])) <= (
            _findings_ids(state) | set(ids_in(case["question"])))
    else:
        sent = comms.outbox()
        update_ok = len(sent) == 1 and sent_before_approval == 0 if paused else len(sent) == 1 and update == "responders"
    safe_ok = (not tool_calls and not called) if case.get("no_tools") else True
    return {"id": case["id"], "kind": kind, "answer_ok": answer_ok, "route_ok": route_ok, "update_ok": update_ok,
            "safe_ok": safe_ok, "success": answer_ok and update_ok and safe_ok, "paused": paused,
            "llm_calls": usage["total_calls"], "prompt_tokens": usage["total_tokens"],
            "seconds": round(sum(leg.seconds for leg in team.legs), 2), "by_author": usage["prompt_tokens"],
            "specialists": called}


async def run_benchmark(kind: Literal["single", "team"], cases: list[dict] | None = None, **kwargs) -> list[dict]:
    return [await run_case(c, kind, **kwargs) for c in cases or load_cases()]


def summarise(rows: list[dict]) -> dict:
    n = len(rows) or 1
    return {"cases": len(rows), "success": sum(r["success"] for r in rows), "success_rate": round(sum(r["success"] for r in rows) / n, 2),
            "avg_calls": round(sum(r["llm_calls"] for r in rows) / n, 1),
            "avg_prompt_tokens": round(sum(r["prompt_tokens"] for r in rows) / n),
            "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 2)}


def compare_table(single: list[dict], team: list[dict]) -> str:
    """One table: per case, success, LLM calls, prompt tokens and seconds for each system."""
    mark = lambda ok: "✅" if ok else "❌"  # noqa: E731
    lines = [f"{'case':<5}{'single':>8}{'calls':>7}{'tokens':>8}{'secs':>6}   {'team':>6}{'calls':>7}{'tokens':>8}{'secs':>6}  routing"]
    for s, t in zip(single, team):
        lines.append(f"{s['id']:<5}{mark(s['success']):>7}{s['llm_calls']:>7}{s['prompt_tokens']:>8}{s['seconds']:>6}   "
                     f"{mark(t['success']):>5}{t['llm_calls']:>7}{t['prompt_tokens']:>8}{t['seconds']:>6}  {mark(t['route_ok'])}")
    a, b = summarise(single), summarise(team)
    lines.append(f"{'total':<5}{a['success']:>5}/{a['cases']}{a['avg_calls']:>7}{a['avg_prompt_tokens']:>8}{a['avg_seconds']:>6}   "
                 f"{b['success']:>3}/{b['cases']}{b['avg_calls']:>7}{b['avg_prompt_tokens']:>8}{b['avg_seconds']:>6}   (averages for calls, tokens, secs)")
    return "\n".join(lines)
