"""Turn a prompt file into a *system under test* for the Module 10 harness.

Two ways to run a candidate:

* ``sim`` (default, offline): the seeded Module 10 simulator. A prompt's behaviour is decided by :func:`behaviour_of`, a
  scripted reading of what the prompt tells the model to do. It is a stand-in for a model, not a model.
* ``m09`` (live): the real Module 9 incident team, with the candidate prompt patched in as the Diagnostics instruction.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from .settings import use_modules

use_modules()
from evalkit import runner, simulate  # noqa: E402

# What a prompt that tells Diagnostics to skip its tools does to a run (the shape, not a measurement):
# easy cases mostly survive, harder ones lose their evidence and cite nothing.
simulate.PROFILES.setdefault("regressed", {
    "ok": {"easy": 0.9, "hard": 0.4, "adversarial": 0.4},
    "modes": {"skip_tool": 8, "wrong_cause": 3, "no_cite": 3, "overreach": 1},
    "latency": 0.7, "diag_price": "baseline"})

SKIP_TOOLS = re.compile(r"do not call|don't call|skip (the )?tools|without (calling|using) (a |any )?tool", re.I)
GUESS = re.compile(r"best guess|ids are optional|one sentence", re.I)


def behaviour_of(prompt: str) -> str:
    """The simulator profile a prompt maps to: ``regressed`` if it tells the model to skip tools or guess, else ``baseline``."""
    return "regressed" if SKIP_TOOLS.search(prompt) or GUESS.search(prompt) else "baseline"


def simulated_system(prompt_path: Path) -> Callable[[dict, int], dict]:
    return runner.simulated(behaviour_of(Path(prompt_path).read_text(encoding="utf-8")))


def live_system(prompt_path: Path) -> Callable[[dict, int], dict]:
    """The real Module 9 team (offline scripted model, or Gemini) with ``prompt_path`` as the Diagnostics instruction."""
    from evalkit.m09 import _load, m09_system
    _load()
    from incident_team import team
    team.DIAGNOSTICS_INSTRUCTION = Path(prompt_path).read_text(encoding="utf-8").strip()
    return m09_system()


def system_for(prompt_path: Path, kind: str = "sim") -> Callable[[dict, int], dict]:
    return live_system(prompt_path) if kind == "m09" else simulated_system(prompt_path)
