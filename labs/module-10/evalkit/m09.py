"""Adapter: run the real Module 9 incident team on a golden case (the live system under test).

Works offline (Module 9's scripted stand-in model) and on Gemini. Set ``DIAGNOSTICS_MODEL`` (or ``AGENT_MODEL``)
in ``.env`` to evaluate a model swap, and the two price variables for cost. Limitation: Module 9's ``Team`` records
prompt tokens only, so ``output_tokens`` is 0 and ``cost_usd`` understates; use it to compare, not to budget.
"""

from __future__ import annotations

import os
import sys
import time

from .metrics import cost_per_task
from .runner import LABS, run_sync

_TEAM = None


def _load():
    """Import Module 9 lazily and make the repo-root ``.env`` and the stand-in model available."""
    global _TEAM
    if _TEAM:
        return _TEAM
    m09 = str(LABS / "module-09")
    for path in (m09, str(LABS / "setup")):
        if path not in sys.path:
            sys.path.insert(0, path)
    os.environ.setdefault("LATENCY_SCALE", "0")           # the simulated source latencies would only slow a sweep
    from lab_env import configure
    from pathlib import Path
    configure(Path(m09))
    from incident_team import comms
    from incident_team.runtime import Team
    from incident_team.team import make_triage
    _TEAM = (comms, Team, make_triage)
    return _TEAM


async def _ask(case: dict) -> dict:
    comms, Team, make_triage = _load()
    comms.reset_outbox()
    team = Team(make_triage(communications=comms.make_communications_draft()), show=False)
    started = time.perf_counter()
    result = await team.ask(case["question"])
    if result.pause is not None:                              # an evaluation never approves: a paused run is a finding
        pass
    usage = team.usage()
    final = next((leg.text for leg in reversed(team.legs) if leg.text), "")
    state = await team.state()
    cited = " ".join(str(v) for k in ("diagnostics_finding", "change_finding") for v in [(state.get(k) or {}).get("evidence", [])])
    calls = [[name, "{}"] for leg in team.legs for _, name in leg.tool_calls]
    specialists = [s for leg in team.legs for s in leg.delegations if s != "communications"]
    prompt = usage["total_tokens"]
    price_in = float(os.getenv("PRICE_INPUT_PER_MTOK") or "1")
    return {"final": f"{final} {cited}".strip(), "calls": calls, "specialists": list(dict.fromkeys(specialists)),
            "llm_calls": usage["total_calls"], "prompt_tokens": prompt, "output_tokens": 0,
            "latency_s": round(time.perf_counter() - started, 3), "cost_usd": cost_per_task(prompt, 0, price_in, 0.0)}


def m09_system():
    """A System over the real Module 9 team (see :mod:`evalkit.runner`)."""
    return lambda case, repeat: run_sync(_ask(case))
