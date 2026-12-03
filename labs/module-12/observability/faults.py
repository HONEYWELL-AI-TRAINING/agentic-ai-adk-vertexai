"""Fault injection for the Module 9 tools (lab infrastructure): slow calls and upstream failures, seeded per run.

A dashboard with no failures teaches nothing about alerting. ``install`` wraps the read tools of ``incident_team.tools`` so
that, for a configurable share of runs, a tool answers slowly or with an ``error_message`` (the convention every Module 9
tool already uses). The decision is a pure function of the run key and the tool name, so a rerun reproduces it.
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
from contextvars import ContextVar
from dataclasses import dataclass, field

from .sims import sim_seconds
from .settings import use_module_paths

use_module_paths()
from incident_team import tools as team_tools  # noqa: E402

run_key: ContextVar[str] = ContextVar("run_key", default="")
TOOLS = ("get_diagnostics", "search_changes", "search_tickets", "search_kb")
BASE_LATENCY = {"get_diagnostics": 2.0, "search_changes": 0.8, "search_tickets": 0.8, "search_kb": 0.5}   # multiples of SIM_LATENCY


@dataclass
class FaultPlan:
    """``fail_rate[tool]``: share of runs where that tool answers with an upstream error. ``slow_rate``: share that is 6x slower."""

    fail_rate: dict[str, float] = field(default_factory=lambda: {"get_diagnostics": 0.12, "search_tickets": 0.05})
    slow_rate: dict[str, float] = field(default_factory=lambda: {"get_diagnostics": 0.10})


def _fraction(*parts: str) -> float:
    return int(hashlib.sha256(":".join(parts).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


_originals: dict[str, object] = {}


def install(plan: FaultPlan | None = None) -> None:
    """Wrap the tools (idempotent). Must run before an agent is built: agents capture the function objects."""
    plan = plan or FaultPlan()
    for name in TOOLS:
        original = _originals.setdefault(name, getattr(team_tools, name))

        def make(fn, tool):
            @functools.wraps(fn)
            async def wrapper(*args, **kwargs):
                key = run_key.get()
                slow = 6.0 if _fraction(key, tool, "slow") < plan.slow_rate.get(tool, 0) else 1.0
                await asyncio.sleep(sim_seconds(1000) * BASE_LATENCY[tool] * slow)
                if _fraction(key, tool, "fail") < plan.fail_rate.get(tool, 0):
                    return {"error_message": f"{tool}: upstream timed out after 5 s (injected fault)"}
                return fn(*args, **kwargs)
            return wrapper

        setattr(team_tools, name, make(original, name))


def uninstall() -> None:
    for name, original in _originals.items():
        setattr(team_tools, name, original)
