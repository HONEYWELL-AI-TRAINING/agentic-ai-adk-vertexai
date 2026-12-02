"""Notebook helpers for the Module 6 labs (lab infrastructure, not part of the server or the agent).

* ``setup``: start the mock ticketing API, build the catalogue database, create the lab IdP's key pair.
* ``start_server`` / ``stop_server`` / ``restart_server``: the Service Desk MCP server over HTTP, as a child process.
* ``start_api`` / ``stop_api``: the mock ticketing API (``delay`` rehearses timeouts).
* ``token``: a lab token for this server; ``desk``: an authenticated client; ``stdio_client``: the stdio variant.
* ``audit_tail``, ``reset_state``, ``review``, ``ask``, ``reload``: look at the audit log, start clean, run the
  review script, ask the agent one question, and re-import the files you edited.
* ``apply_solution`` / ``restore_starters``: the solution notebooks copy the reference files in (and back out).

Nothing here prints a key or a token. Processes started here stop when the notebook's kernel exits.
"""

from __future__ import annotations

import atexit
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

import contextlib
import warnings

with contextlib.suppress(ImportError):                    # ADK reads FastMCP's v1 field names; it only warns
    from fastmcp._warnings import FastMCPDeprecationWarning
    warnings.filterwarnings("ignore", category=FastMCPDeprecationWarning)
warnings.filterwarnings("ignore", message=r".*inputSchema.*|.*outputSchema.*")

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
API_URL = os.environ.get("TICKETING_URL", "http://127.0.0.1:8081")
DESK_URL = os.environ.get("DESK_MCP_URL", "http://127.0.0.1:8765/mcp")
HEALTH = DESK_URL.rsplit("/", 1)[0] + "/health"
QUESTION = "Has payments-api had a rollout stuck like INC-2041 before? Look back 30 days."
LEARNER_FILES = {"server.py": "service_desk_mcp/server.py", "ticketing.py": "service_desk_mcp/ticketing.py",
                 "audit.py": "service_desk_mcp/audit.py", "agent_m06.py": "service_desk_agent/agent_m06.py"}
_procs: dict[str, subprocess.Popen] = {}


def _up(url: str) -> bool:
    try:
        return httpx.get(url, timeout=0.5).status_code == 200
    except httpx.HTTPError:
        return False


def _wait(url: str, what: str, seconds: float = 20) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if _up(url):
            return
        time.sleep(0.2)
    raise RuntimeError(f"{what} did not come up at {url}: read outputs/{what.split()[0].lower()}.log")


def _spawn(name: str, args: list[str], env: dict[str, str]) -> None:
    OUTPUTS.mkdir(exist_ok=True)
    env = {"NO_COLOR": "1", "COLUMNS": "200", **env}                # plain, unwrapped log lines
    log = (OUTPUTS / f"{name}.log").open("w")
    _procs[name] = subprocess.Popen([sys.executable, *args], cwd=HERE, env={**os.environ, **env},
                                    stdout=log, stderr=subprocess.STDOUT)


def _stop(name: str) -> None:
    proc = _procs.pop(name, None)
    if proc is not None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


atexit.register(lambda: [_stop(n) for n in list(_procs)])


# ----------------------------------------------------------------------------------------- the API

def start_api(delay: float | None = None) -> str:
    """Start (or restart, when ``delay`` is given) the mock ticketing API on :8081. Returns what happened."""
    port = API_URL.rsplit(":", 1)[1]
    if _up(f"{API_URL}/health") and delay is None:
        return f"mock ticketing API already running at {API_URL}"
    _stop("api")
    if _up(f"{API_URL}/health"):
        raise RuntimeError("A mock ticketing API you started elsewhere holds the port: stop it (Ctrl+C in its "
                           "terminal) and rerun this cell, or let the notebook start the API for you.")
    _spawn("api", ["-m", "uvicorn", "ticketing_api:app", "--port", port],
           {"TICKETING_DELAY_S": str(delay or 0)})
    _wait(f"{API_URL}/health", "api (mock ticketing)")
    return f"mock ticketing API at {API_URL}" + (f", every read delayed by {delay} s" if delay else "")


def stop_api() -> None:
    _stop("api")


def api_key(account: str) -> str:
    """The mock API's key for a service account. Keep it in memory: never print it or write it elsewhere."""
    return json.loads((OUTPUTS / "ticketing_keys.json").read_text())[account]


def reset_state() -> None:
    """Start a lab clean: fixtures back in the API, an empty audit log, no review locks."""
    httpx.post(f"{API_URL}/_lab/reset", timeout=5).raise_for_status()
    for name in ("audit.jsonl",):
        (OUTPUTS / name).unlink(missing_ok=True)
    for lock in OUTPUTS.glob("*.lock.json"):
        lock.unlink()


# ------------------------------------------------------------------------------------- the server

def start_server(api_key_override: str | None = None) -> str:
    """Start the Service Desk MCP server over streamable HTTP, with its own API key in its environment only.

    ``api_key_override`` starts it with a wrong key, to rehearse an operator error (Lab 01 Part 3).
    """
    if _up(HEALTH):
        return f"Service Desk MCP server already running at {DESK_URL}"
    _spawn("server", ["-m", "service_desk_mcp.server"],
           {"TICKETING_API_KEY": api_key_override or api_key("service-desk-mcp")})
    _wait(HEALTH, "server (Service Desk MCP)")
    return f"Service Desk MCP server at {DESK_URL}"


def stop_server() -> None:
    _stop("server")
    for _ in range(50):                                        # wait for the port to free up
        if not _up(HEALTH):
            return
        time.sleep(0.1)


def restart_server() -> str:
    """After you edit service_desk_mcp/*.py: the running process still has the old code."""
    stop_server()
    return start_server()


def setup() -> None:
    """The one-time set-up from the README, idempotent: API, catalogue database, lab IdP key pair."""
    sys.path.insert(0, str(HERE))
    print(start_api())
    from service_desk_mcp import catalogue

    if not catalogue.DB.is_file():
        catalogue.build()
    import lab_idp

    lab_idp.key_pair()
    print("catalogue.db and the lab IdP key pair are in outputs/ (git-ignored)")


# ----------------------------------------------------------------------------------------- clients

def token(client: str, *scopes: str, audience: str | None = None) -> str:
    """A lab token: ``token("vscode-eng-104", "read", "write")``. Keep it in a variable, never print it."""
    import lab_idp

    return lab_idp.mint(client, [f"tickets:{s}" for s in scopes], **({"audience": audience} if audience else {}))


def desk(client: str, *scopes: str, audience: str | None = None):
    """An authenticated FastMCP client: ``async with desk("service-desk-agent", "read") as d: ...``."""
    from fastmcp import Client

    return Client(DESK_URL, auth=token(client, *scopes, audience=audience))


def stdio_transport(account: str = "reporting", **env: str):
    """The stdio variant of the server as a child process, with the API key of ``account`` (default: read-only)."""
    from fastmcp.client.transports import StdioTransport

    return StdioTransport(command=sys.executable, args=["-m", "service_desk_mcp.server", "--stdio"],
                          env={"TICKETING_API_KEY": api_key(account), "TICKETING_URL": API_URL, **env},
                          cwd=str(HERE))


async def failure(client, tool: str, args: dict) -> str:
    """The text of the error a call returns, whatever kind it is; raises if the call succeeds."""
    try:
        await client.call_tool(tool, args)
    except Exception as exc:
        return str(exc)
    raise AssertionError(f"{tool}({args}) unexpectedly succeeded")


def audit_tail(n: int = 5, width: int = 230) -> list[dict]:
    """The last ``n`` audit records, one line each."""
    path = OUTPUTS / "audit.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    for row in rows[-n:]:
        line = json.dumps({k: row[k] for k in ("caller", "tool", "args", "outcome")})
        print(line if len(line) <= width else line[: width - 3] + "...")
    return rows[-n:]


def reload(*modules: str):
    """Re-import modules from disk after you edited them (and the packages they live in)."""
    import importlib

    out = []
    for name in modules:
        package = name.split(".")[0]
        for loaded in [m for m in sys.modules if m == package or m.startswith(package + ".")]:
            del sys.modules[loaded]
        importlib.invalidate_caches()
        out.append(importlib.import_module(name))
    return out[0] if len(out) == 1 else out


def review(*args: str) -> int:
    """``python review_server.py <args>`` in a new process; prints its report and returns its exit code."""
    result = subprocess.run([sys.executable, str(HERE / "review_server.py"), *args], capture_output=True,
                            text=True, cwd=HERE, timeout=120, env=os.environ.copy())
    print("\n".join(line for line in result.stdout.splitlines()).rstrip())
    return result.returncode


# ------------------------------------------------------------------------------------- the agent

async def ask(app, question: str = QUESTION, verbose: bool = True) -> dict:
    """One question in a fresh session; prints the tool trace and the answer."""
    import rag_eval

    row = await rag_eval.run_agentic({"id": "Q", "question": question}, app=app, verbose=verbose)
    print("\n" + row["answer"])
    return row


async def close_toolsets(agent) -> None:
    for tool in getattr(agent, "tools", []):
        if hasattr(tool, "close"):
            await tool.close()


# ------------------------------------------------------------------------------ solution notebooks

def apply_solution(*names: str) -> None:
    """Copy reference files from ``solutions/`` over the starters (backing the starters up first).

    Only the solution notebooks call this. ``restore_starters()`` puts your own files back.
    """
    backup = OUTPUTS / "starter-backup"
    for name in names:
        target = HERE / LEARNER_FILES[name]
        saved = backup / name
        if not saved.exists():
            backup.mkdir(parents=True, exist_ok=True)
            shutil.copy(target, saved)
        shutil.copy(HERE / "solutions" / name, target)
    print("applied the reference solution for:", ", ".join(names), "(starters saved in outputs/starter-backup/)")


def restore_starters() -> None:
    backup = OUTPUTS / "starter-backup"
    for name, rel in LEARNER_FILES.items():
        if (backup / name).is_file():
            shutil.copy(backup / name, HERE / rel)
            (backup / name).unlink()
    print("starter files restored")
