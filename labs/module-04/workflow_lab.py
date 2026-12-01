"""Notebook helpers for the Module 4 labs (lab infrastructure, not part of the workflow).

* ``load_graph``: a fresh import of ``incident_graph`` (and ``approval``), yours or the reference in ``solutions/``.
* ``run``: stream one start, resume or decision in this process, printing what ``investigate.py`` prints.
* ``cli`` and ``start_and_kill``: run ``investigate.py`` in a separate process, and kill it mid-run.
* ``reset``, ``checkpoint_rows``, ``escalations``: clean up and look inside the checkpoint store.
"""

from __future__ import annotations

import importlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTION = "Is the payments outage related to last night's change?"
ESCALATIONS = HERE / "data" / "escalations.jsonl"


def load_graph(reference: bool = False):
    """Import incident_graph and approval fresh from disk: yours, or the reference in solutions/."""
    for name in ("incident_graph", "approval"):
        sys.modules.pop(name, None)
    importlib.invalidate_caches()
    importlib.import_module("rag_graph")             # imported first: it puts this folder at the front of sys.path
    folder = str(HERE / "solutions") if reference else str(HERE)
    sys.path.insert(0, folder)
    try:
        return importlib.import_module("incident_graph")
    finally:
        sys.path.remove(folder)


def config(incident: str = "INC-2041", user: str = "eng-104") -> dict:
    return {"configurable": {"thread_id": f"{user}:{incident}"}}


def start_input(incident: str = "INC-2041") -> dict:
    return {"incident": incident, "question": QUESTION}


async def run(graph, value, cfg: dict, durability: str = "sync") -> dict:
    """Stream a start (dict), a resume (None) or a decision (Command); return the latest state values."""
    async for mode, chunk in graph.astream(value, cfg, durability=durability, stream_mode=["updates", "custom"]):
        if mode == "custom":
            print(f"  gathered {chunk['source']:<12} {chunk['items']} items")
        elif "__interrupt__" in chunk:
            p = chunk["__interrupt__"][0].value
            print(f"PAUSED: escalate {p['incident']} {p['from']} -> {p['priority']}, page {p['page']}, "
                  f"request {p['request']}?")
        elif "gather" not in chunk:
            print("  done:", ", ".join(chunk))
    snapshot = await graph.aget_state(cfg)
    if not snapshot.next and "report" in snapshot.values:
        print("\n" + snapshot.values["report"])
    return snapshot.values


async def reset(*thread_ids: str) -> None:
    """Delete threads from the checkpoint store, so a lab can start them again."""
    from checkpoints import open_checkpointer

    async with open_checkpointer() as saver:
        for thread_id in thread_ids:
            await saver.adelete_thread(thread_id)


def reset_escalations() -> None:
    ESCALATIONS.unlink(missing_ok=True)


def escalations() -> list[dict]:
    if not ESCALATIONS.is_file():
        return []
    return [json.loads(line) for line in ESCALATIONS.read_text(encoding="utf-8").splitlines() if line.strip()]


async def checkpoint_rows(thread_id: str) -> dict[str, int]:
    """Rows the thread holds in each checkpoint table (PostgreSQL or the SQLite fallback)."""
    from checkpoints import SQLITE_PATH

    if os.environ.get("CHECKPOINT_DSN"):
        import psycopg

        async with await psycopg.AsyncConnection.connect(os.environ["CHECKPOINT_DSN"]) as conn:
            out = {}
            for table in ("checkpoints", "checkpoint_blobs", "checkpoint_writes"):
                row = await (await conn.execute(f"SELECT count(*) FROM {table} WHERE thread_id = %s", [thread_id])).fetchone()
                out[table] = row[0]
            return out
    with sqlite3.connect(SQLITE_PATH) as conn:
        return {table: conn.execute(f"SELECT count(*) FROM {table} WHERE thread_id = ?", [thread_id]).fetchone()[0]
                for table in ("checkpoints", "writes")}


def _env(extra: dict | None) -> dict:
    env = os.environ | {"PYTHONUNBUFFERED": "1"}
    return env | {k: str(v) for k, v in (extra or {}).items()}


def cli(*args: str, script: str = "investigate.py", env: dict | None = None, timeout: int = 180) -> str:
    """Run ``python investigate.py <args>`` (or another script) in a new process; return what it printed."""
    result = subprocess.run([sys.executable, "-u", script, *args], cwd=HERE, env=_env(env),
                            capture_output=True, text=True, timeout=timeout)
    lines = [line for line in (result.stdout + result.stderr).splitlines()
             if line.strip() and "Warning" not in line and "warnings.warn" not in line]
    return "\n".join(lines)


def start_and_kill(incident: str = "INC-2041", *, after: int = 4, delay_s: int = 20, durability: str = "sync",
                   user: str = "eng-104") -> str:
    """Start an investigation in a new process and kill it (SIGKILL on Linux and macOS) once
    ``after`` sources have reported, while the slow logs source is still sleeping."""
    proc = subprocess.Popen([sys.executable, "-u", "investigate.py", "start", incident, "--user", user,
                             "--durability", durability], cwd=HERE, env=_env({"LOGS_DELAY_S": delay_s}),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    seen, gathered = [], 0
    deadline = time.monotonic() + 120
    while gathered < after and time.monotonic() < deadline:
        line = proc.stdout.readline()
        if not line:
            break
        if line.strip() and "Warning" not in line and "warnings.warn" not in line:
            seen.append(line.rstrip())
        gathered += line.strip().startswith("gathered")
    time.sleep(0.5)                                   # let the last task's writes reach the store
    proc.kill()
    proc.wait()
    seen.append(f"# killed process {proc.pid} after {gathered} sources (exit code {proc.returncode})")
    return "\n".join(seen)


def write_workflow_md(values: dict) -> Path:
    """Render templates/WORKFLOW-template.md into WORKFLOW.md (the Solution Build's write-up)."""
    import re
    from datetime import date

    text = (HERE / "templates" / "WORKFLOW-template.md").read_text(encoding="utf-8")
    for key, value in ({"date": date.today().isoformat()} | values).items():
        text = text.replace("{{" + key + "}}", str(value))
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)))
    if missing:
        raise KeyError(f"WORKFLOW.md still has placeholders: {', '.join(missing)}")
    path = HERE / "WORKFLOW.md"
    path.write_text(text, encoding="utf-8")
    return path
