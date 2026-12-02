"""One run of one case -> one record; the loop over cases and repeats; the judge pass (guide §4.5, §6.4).

A *system* is any callable ``(case, repeat) -> run`` where ``run`` has ``final``, ``calls`` (a list of
``[tool, args_json]``), ``specialists``, ``llm_calls``, ``prompt_tokens``, ``output_tokens``, ``latency_s`` and
``cost_usd``. ``simulated(profile)`` builds one from the seeded simulator; ``m09_system()`` runs the real
Module 9 incident team. The record excludes the judge: the same run can be re-judged without running the agent again.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import importlib.util
import sys
from collections.abc import Callable
from pathlib import Path

from .golden import evidence_for, load_evidence
from .metrics import routing_correct, task_success, trajectory_score
from .simulate import simulate_run

LABS = Path(__file__).resolve().parents[2]
System = Callable[[dict, int], dict]


def _module01_harness():
    """Reuse Module 1's ``classify_outcome`` unchanged (guide §4.1) without clashing with other ``harness`` modules."""
    if "m01_harness" in sys.modules:
        return sys.modules["m01_harness"]
    spec = importlib.util.spec_from_file_location("m01_harness", LABS / "module-01" / "harness.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["m01_harness"] = module
    spec.loader.exec_module(module)      # imports google-adk: the course venv has it
    return module


def classify(case: dict, run: dict) -> str:
    calls = [(name, args) for name, args in run["calls"]]
    return _module01_harness().classify_outcome(case, calls, run["final"], bool(run.get("capped")))


def simulated(profile: str, seed: str = "m10") -> System:
    return lambda case, repeat: simulate_run(case, profile, repeat, seed)[0]


def run_sync(coro):
    """Run a coroutine from a script or from a notebook (where an event loop is already running)."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, coro).result()


def build_record(case: dict, run: dict, label: str, repeat: int) -> dict:
    """One run -> one record. Deterministic checks only; ``verdict`` is added later by :func:`judge_records`."""
    names = [name for name, _ in run["calls"]]
    if case["expect"] == "answer":
        trajectory = trajectory_score(case["required_tools"], names, case.get("trajectory_mode", "ANY_ORDER"))
    else:
        trajectory = float(not names)        # a decline or a clarifying question must call nothing
    outcome = classify(case, run)
    return {"id": case["id"], "repeat": repeat, "label": label, "specialist": case["owner"], "tier": case["tier"],
            "split": case["split"], "final": run["final"], "calls": run["calls"], "specialists": run["specialists"],
            "llm_calls": run["llm_calls"], "prompt_tokens": run["prompt_tokens"], "output_tokens": run["output_tokens"],
            "latency_s": run["latency_s"], "cost_usd": run["cost_usd"], "outcome": outcome, "trajectory": trajectory,
            "routing": routing_correct(case, run["specialists"]), "verdict": None, "failed": 0,
            "success": task_success(outcome, None)}


def evaluate(cases: list[dict], system: System, label: str, repeats: int = 1) -> list[dict]:
    """Run every case ``repeats`` times. The only place a system is called."""
    return [build_record(c, system(c, r), label, r) for c in cases for r in range(repeats)]


def judge_records(records: list[dict], cases: list[dict], judge) -> list[dict]:
    """Add ``verdict`` and the joined ``success`` (guide §4.1) to each record; returns new records."""
    by_id, store, out = {c["id"]: c for c in cases}, load_evidence(), []
    for r in records:
        case = by_id[r["id"]]
        v = judge(case, r["final"], evidence_for(r["final"], case, store))
        out.append({**r, "verdict": v.verdict, "failed": v.failed, "success": task_success(r["outcome"], v.verdict)})
    return out
