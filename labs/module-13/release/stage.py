"""Stage the incident team the way ``--extra_packages`` ships it, then prove the staged copy runs on its own.

``adk deploy agent_engine`` packages the agent folder plus the extra packages you name. The lab's team reads ``data/*.json`` from
the folder *beside* the package, so a staged copy that has only the package fails at the first tool call, not at import.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from .settings import DEPLOY, M09

STAGE_DIRS = ("incident_team", "data")      # what must travel with the agent: the package AND the data it reads
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "outputs")

SMOKE = r"""
import asyncio, json, os, sys
sys.path.insert(0, sys.argv[1])
os.environ["AGENT_MODEL"] = "offline-stand-in"; os.environ["LATENCY_SCALE"] = "0"
from incident_response.agent import root_agent
from incident_team.runtime import Team
result = asyncio.run(Team(root_agent, show=False).ask(sys.argv[2]))
import incident_team
print(json.dumps({"agent": root_agent.name, "text": result.text, "package": incident_team.__file__}))
"""


def stage_team(dest: Path, dirs: tuple[str, ...] = STAGE_DIRS) -> Path:
    """Copy the deploy entry and ``dirs`` (from Module 9) into ``dest``. Returns the agent folder to hand to the CLI."""
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(DEPLOY / "agent_engine_app" / "incident_response", dest / "incident_response", ignore=IGNORE)
    for name in dirs:
        shutil.copytree(M09 / name, dest / name, ignore=IGNORE)
    return dest


def smoke(staged: Path, question: str = "Is orders-api healthy right now?") -> dict:
    """Run one question in a clean interpreter (``-I``: no environment path, no lab folder) against the staged copy.

    Returns ``{"ok": True, "text": ..., "package": ...}`` or ``{"ok": False, "error": <last line of the error>}``.
    """
    proc = subprocess.run([sys.executable, "-I", "-c", SMOKE, str(Path(staged).resolve()), question],
                          capture_output=True, text=True, cwd=str(Path(staged).resolve()), timeout=120)
    if proc.returncode != 0:
        lines = [ln for ln in proc.stderr.strip().splitlines() if ln.strip()]
        return {"ok": False, "error": lines[-1] if lines else "no output"}
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    inside = Path(out["package"]).resolve().is_relative_to(Path(staged).resolve())
    return {"ok": inside and bool(out["text"]), **out}
