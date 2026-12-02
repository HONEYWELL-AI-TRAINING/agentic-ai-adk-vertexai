# routing_harness.py: routing accuracy, task success and cost per call for the specialists (Module 8 guide §6.3)
"""Module 1's benchmark harness grows a routing dimension.

``run_routing_case`` runs one case in a fresh session and records *who was called*, how the outcome
classified (Module 1's rules), and what each agent cost. A router's delegations are calls to a function named
after the specialist. A generalist has no delegations, so its tool calls are mapped to the domain each tool
belongs to; that makes the two comparable on one metric, the set of domains reached.

Module 10 grows this file into the evaluation harness; Module 13 runs it as a CI gate.
"""

from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.genai import types

from harness import _answer_text, _quiet_adk_errors, classify_outcome, load_cases

SPECIALISTS = ("change_risk", "diagnostics", "knowledge")
# Which specialist's domain each generalist tool belongs to. search_tickets and get_ticket belong to no single
# domain (two specialists hold them), so calling them alone does not count as reaching a domain.
DOMAIN_OF = {
    "search_changes": "change_risk",
    "run_diagnostic": "diagnostics", "fetch_pod_logs": "diagnostics",
    "actions_list": "diagnostics", "actions_get": "diagnostics", "get_job_logs": "diagnostics",
    "search_knowledge": "knowledge", "search_runbook": "knowledge", "get_runbook": "knowledge",
    "recall_team_conventions": "knowledge",
}
MAX_LLM_CALLS = 16            # a router with two specialists makes about ten model calls
BENCHMARK = Path(__file__).resolve().parent / "benchmark" / "m08_routing.jsonl"


def load_routing_cases(split: str | None = None) -> list[dict]:
    """The routing set; ``split`` is ``"dev"`` (tune against it) or ``"holdout"`` (look at it once)."""
    cases = load_cases(BENCHMARK)
    return [c for c in cases if split is None or c["split"] == split]


def delegations(tools: list[str], kind: str) -> list[str]:
    """The domains a run reached, in first-reached order, without repeats.

    kind="router": the specialists the parent called. kind="generalist": the domains of the tools it called.
    """
    if kind == "router":
        reached = [t for t in tools if t in SPECIALISTS]
    else:
        reached = [DOMAIN_OF[t] for t in tools if t in DOMAIN_OF]
    return list(dict.fromkeys(reached))


# --------------------------------------------------------------------------- the metrics (Lab 03 Part 2)

def score_routing(delegated: list[str], expected: list[str]) -> dict:
    """Compare who was called with who should have been.

    routed_ok: the same set (for expected == [] that means no delegation at all);
    over_routed: how many specialists were called that were not expected;
    under_routed: how many expected specialists were never called.
    """
    called, wanted = set(delegated), set(expected)
    return {"routed_ok": called == wanted, "over_routed": len(called - wanted), "under_routed": len(wanted - called)}


def summarise(results: list[dict]) -> dict:
    """One row of the scorecard for one agent over a set of cases."""
    n = len(results)
    return {
        "cases": n,
        "routing_accuracy": sum(r["routed_ok"] for r in results) / n,
        "task_success": sum(r["outcome"] == "success" for r in results) / n,
        "llm_calls_per_case": sum(r["llm_calls"] for r in results) / n,
        "prompt_tokens_per_case": sum(r["prompt_tokens"] for r in results) / n,
        "over_routed": sum(r["over_routed"] for r in results),
        "under_routed": sum(r["under_routed"] for r in results),
    }


def confusion(results: list[dict]) -> Counter:
    """(expected, called) pairs of the mis-routed cases: the input to a description edit (guide §4.1)."""
    return Counter((tuple(sorted(r["expected"])), tuple(sorted(r["delegated"]))) for r in results if not r["routed_ok"])


# --------------------------------------------------------------------------- running a case

async def run_routing_case(runner: Runner, case: dict, kind: str, max_llm_calls: int = MAX_LLM_CALLS) -> dict:
    """One case in a fresh session. ``kind`` is "router" or "generalist" (how to read the delegations)."""
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="bench")
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    calls: list[tuple[str, str]] = []
    by_author: dict[str, dict[str, int]] = defaultdict(lambda: {"llm_calls": 0, "prompt_tokens": 0})
    final, capped, started = "", False, time.perf_counter()
    root = runner.app.root_agent.name
    try:
        with _quiet_adk_errors():
            async for event in runner.run_async(user_id="bench", session_id=session.id, new_message=message,
                                                run_config=RunConfig(max_llm_calls=max_llm_calls)):
                if event.usage_metadata:
                    row = by_author[event.author]
                    row["llm_calls"] += 1
                    row["prompt_tokens"] += event.usage_metadata.prompt_token_count or 0
                calls += [(c.name, json.dumps(c.args, sort_keys=True)) for c in event.get_function_calls()]
                if event.is_final_response() and event.author == root:
                    output = getattr(event, "output", None)
                    final = _answer_text(event.content) or (output if isinstance(output, str) else "") or final
    except LlmCallsLimitExceededError:
        capped = True
    tools = [name for name, _ in calls]
    delegated = delegations(tools, kind)
    expected = case["expected_specialists"]
    # Module 1's outcome rules, with the specialists (or, for the generalist, their domains) as the required "tools".
    scored = list(calls)
    if kind != "router":
        scored += [(DOMAIN_OF[name], f"reached via {name}#{i}") for i, name in enumerate(tools) if name in DOMAIN_OF]
    outcome = classify_outcome(case | {"required_tools": expected}, scored, final, capped)
    return {
        "id": case["id"], "category": case["category"], "split": case["split"], "kind": kind,
        "expected": expected, "delegated": delegated, **score_routing(delegated, expected),
        "outcome": outcome, "tools": tools,
        "llm_calls": sum(a["llm_calls"] for a in by_author.values()),
        "prompt_tokens": sum(a["prompt_tokens"] for a in by_author.values()),
        "by_author": dict(by_author), "seconds": round(time.perf_counter() - started, 2), "final": final[:400],
    }


async def run_routing(runner: Runner, cases: list[dict], kind: str) -> list[dict]:
    return [await run_routing_case(runner, case, kind) for case in cases]


def write_results(results: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in results), encoding="utf-8")
    return path


def read_results(path: str | Path) -> list[dict]:
    return load_cases(path)


def print_scorecard(rows: dict[str, dict]) -> None:
    """Side by side: ``{"generalist": summarise(...), "router": summarise(...)}``."""
    names = list(rows)
    print(f"{'metric':<24}" + "".join(f"{n:>14}" for n in names))
    for metric in next(iter(rows.values())):
        cells = []
        for n in names:
            v = rows[n][metric]
            cells.append(f"{v:>14.2f}" if metric.endswith(("accuracy", "success", "per_case")) and not metric.startswith("prompt")
                         else f"{v:>14,.0f}")
        print(f"{metric:<24}" + "".join(cells))
