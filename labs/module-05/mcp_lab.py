"""Notebook helpers for the Module 5 labs (lab infrastructure, not part of the agent).

* ``ci_route``: which GitHub MCP route the labs use (real server or the offline stand-in).
* ``open_session``: a raw MCP client session to a server named in ``.mcp.json``, optionally recorded.
* ``show_traffic``: print a ``wiretap.py`` log as one line per JSON-RPC message.
* ``inspector``: run the MCP Inspector CLI against a server in ``.mcp.json`` (needs Node.js).
* ``ask``: one question through an ADK app in a fresh session, with its tool trace.
* ``reset_outputs``, ``received``, ``ci_writes``, ``write_review_md``: clean up, look at what servers
  recorded, and render the Solution Build ``MCP-RISK-REVIEW.md``.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import warnings
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
STATE = OUTPUTS / "m05_review.json"                       # the risk note's values, merged across runs
QUESTION = "Did CI for last night's payments-api deployment fail, and why?"
INSPECTOR = "@modelcontextprotocol/inspector@2.17.0"

with contextlib.suppress(ImportError):                    # FastMCP warns when ADK reads v1 field names
    from fastmcp._warnings import FastMCPDeprecationWarning
    warnings.filterwarnings("ignore", category=FastMCPDeprecationWarning)
warnings.filterwarnings("ignore", message=r".*inputSchema.*|.*outputSchema.*")


def _docker_ok() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True, timeout=20).returncode == 0


def ci_route() -> str:
    """Choose GITHUB_MCP before the agent package is imported, and say why. Never prints the token."""
    mode = os.environ.get("GITHUB_MCP", "")
    if not mode:
        mode = "docker" if os.environ.get("GITHUB_PAT") and _docker_ok() else "standin"
        os.environ["GITHUB_MCP"] = mode
    if mode == "standin" and not os.environ.get("GITHUB_OWNER"):
        os.environ["GITHUB_OWNER"] = "training-org"
        note = "offline stand-in (ci_standin_server.py): the real server's tool definitions, synthetic runs"
    elif mode == "docker":
        note = "GitHub's server in Docker (ghcr.io/github/github-mcp-server:v2.3.0), token from GITHUB_PAT"
    else:
        note = "GitHub's hosted server over streamable HTTP, token from GITHUB_PAT"
    print(f"GITHUB_MCP    {mode}: {note}")
    print(f"GITHUB_OWNER  {os.environ.get('GITHUB_OWNER') or 'not set'}   "
          f"GITHUB_PAT  {'set' if os.environ.get('GITHUB_PAT') else 'not set'}")
    return mode


def ci_server() -> str:
    """The .mcp.json entry that matches the agent's route."""
    return {"standin": "ci-standin", "docker": "github-ci", "remote": "github-remote"}[os.environ["GITHUB_MCP"]]


# --------------------------------------------------------------------------- raw MCP sessions

def _server_params(name: str, log: Path | None):
    from mcp import StdioServerParameters

    entry = json.loads(os.path.expandvars((HERE / ".mcp.json").read_text()))["mcpServers"][name]
    if entry.get("type") == "http":
        raise ValueError(f"{name} is an HTTP server: use streamable_http_client, not stdio")
    command, args = entry["command"], list(entry.get("args", []))
    if command in ("python", "python3"):
        command = sys.executable
    if log is not None:
        args = [str(HERE / "wiretap.py"), "--log", str(log), "--", command, *args]
        command = sys.executable
    env = {"PATH": os.environ.get("PATH", ""), **entry.get("env", {})}
    if name in ("ci-standin", "github-as-shipped") and os.environ.get("GITHUB_OWNER"):
        env["GITHUB_OWNER"] = os.environ["GITHUB_OWNER"]
    return StdioServerParameters(command=command, args=args, env=env, cwd=str(HERE))


@contextlib.asynccontextmanager
async def open_session(name: str, log: str | Path | None = None) -> AsyncIterator:
    """An initialised MCP ClientSession to a stdio server from .mcp.json; ``log`` records the traffic."""
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    path = None if log is None else (OUTPUTS / log if not Path(log).is_absolute() else Path(log))
    if path is not None:
        path.parent.mkdir(exist_ok=True)
        path.unlink(missing_ok=True)
    with open(os.devnull, "w") as quiet:                     # the servers' start-up notes go to stderr
        async with stdio_client(_server_params(name, path), errlog=quiet) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()               # ClientSession keeps the result: session.initialize_result
                yield session


def traffic(path: str | Path) -> list[dict]:
    path = OUTPUTS / path if not Path(path).is_absolute() else Path(path)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _summary(msg: dict) -> str:
    if "method" in msg:
        params = msg.get("params") or {}
        detail = ""
        if msg["method"] == "initialize":
            detail = f"protocolVersion={params.get('protocolVersion')} client={params.get('clientInfo', {}).get('name')}"
        elif msg["method"] == "tools/call":
            detail = f"{params.get('name')} {json.dumps(params.get('arguments', {}))}"
        kind = "request" if "id" in msg else "notification"
        return f"{msg['method']} ({kind}{', id=' + str(msg['id']) if 'id' in msg else ''}) {detail}".rstrip()
    if "error" in msg:
        return f"error id={msg.get('id')}: {msg['error'].get('message')}"
    result = msg.get("result", {})
    if "protocolVersion" in result:
        info = result.get("serverInfo", {})
        return (f"result id={msg.get('id')}: protocolVersion={result['protocolVersion']} "
                f"server={info.get('name')} {info.get('version')} capabilities={sorted(result.get('capabilities', {}))}")
    if "tools" in result:
        return f"result id={msg.get('id')}: {len(result['tools'])} tools {[t['name'] for t in result['tools']]}"
    if "content" in result:
        size = sum(len(c.get("text", "")) for c in result["content"])
        return f"result id={msg.get('id')}: isError={result.get('isError', False)}, {size:,} chars of text"
    return f"result id={msg.get('id')}: {json.dumps(result)[:80]}"


def show_traffic(path: str | Path, width: int = 150) -> list[dict]:
    """One line per message: direction, method or result, and the detail that matters."""
    rows = traffic(path)
    for row in rows:
        arrow = "→" if row["dir"] == "client->server" else "←"
        line = f"{row['t']:>7.3f}s {arrow} {_summary(row['msg'])}"
        print(line if len(line) <= width else line[: width - 3] + "...")
    return rows


def inspector(*args: str, timeout: int = 120) -> str | None:
    """``npx @modelcontextprotocol/inspector --cli --config .mcp.json ...``; None (with a note) without Node.js."""
    npx = shutil.which("npx")
    if npx is None:
        print("Node.js (npx) is not installed: skip the Inspector cells, or install Node 22+ and rerun.")
        return None
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", ""))
    result = subprocess.run([npx, "-y", INSPECTOR, "--cli", "--config", str(HERE / ".mcp.json"), *args],
                            capture_output=True, text=True, cwd=HERE, env=env, timeout=timeout)
    if result.returncode != 0:
        print(f"Inspector exited {result.returncode}: {result.stderr.strip().splitlines()[-1:] or ''}")
    return result.stdout


def tapped(params, log: str | Path):
    """The same stdio server, started through wiretap.py so every message is recorded in ``log``."""
    path = OUTPUTS / log if not Path(log).is_absolute() else Path(log)
    path.parent.mkdir(exist_ok=True)
    path.unlink(missing_ok=True)
    return params.model_copy(update={"command": sys.executable,
                                     "args": [str(HERE / "wiretap.py"), "--log", str(path), "--",
                                              params.command, *params.args]})


def review(*args: str) -> int:
    """``python review_server.py <args>`` in a new process; prints its report and returns its exit code."""
    result = subprocess.run([sys.executable, str(HERE / "review_server.py"), *args], capture_output=True,
                            text=True, cwd=HERE, timeout=120)
    print(result.stdout.rstrip())
    if result.returncode not in (0, 1):
        print(result.stderr.strip().splitlines()[-1] if result.stderr.strip() else f"exit {result.returncode}")
    return result.returncode


@contextlib.asynccontextmanager
async def http_server(port: int = 8765, **env: str) -> AsyncIterator[str]:
    """Run ci_standin_server.py over streamable HTTP on 127.0.0.1:port; yields its URL."""
    import asyncio

    import httpx

    proc = subprocess.Popen([sys.executable, str(HERE / "ci_standin_server.py"), "--http", str(port)],
                            env={**os.environ, **env}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}/mcp"
    try:
        for _ in range(100):                                  # wait until it accepts connections
            try:
                httpx.get(f"http://127.0.0.1:{port}/", timeout=0.5)
                break
            except httpx.TransportError:
                await asyncio.sleep(0.1)
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


# --------------------------------------------------------------------------- the agent

async def ask(app, question: str = QUESTION, verbose: bool = True) -> dict:
    """One question in a fresh session; prints the tool trace and the answer."""
    import rag_eval

    row = await rag_eval.run_agentic({"id": "Q", "question": question}, app=app, verbose=verbose)
    print("\n" + row["answer"])
    return row


def workflow(agent, name: str = "ci_rag_lab"):
    """An app around ``agent`` with Module 3's self-check: verify the citations, revise once, deliver with sources."""
    from google.adk import Workflow
    from service_desk_agent import agent_m03

    return agent_m03.build_app(Workflow(name=name, edges=[
        ("START", agent, agent_m03.verify_answer),
        (agent_m03.verify_answer, {"REVISE": agent, "DONE": agent_m03.deliver}),
    ]))


async def close_toolsets(*agents) -> None:
    """Stop the MCP server processes an agent's toolsets started."""
    for agent in agents:
        for tool in getattr(agent, "tools", []):
            if hasattr(tool, "close"):
                await tool.close()


# --------------------------------------------------------------------------- outputs and the Solution Build

def reset_outputs() -> None:
    """Start a lab clean: the status-page server's launch count and records, the locks, the write log and the
    review state. Traffic logs stay until a run records over them (outputs/ is git-ignored)."""
    if OUTPUTS.is_dir():
        for path in OUTPUTS.iterdir():
            if (path.name.startswith((".status-page", "status-page", "ci_writes"))
                    or path.name.endswith(".lock.json") or path.name == STATE.name):
                path.unlink()


def _jsonl(name: str) -> list[dict]:
    path = OUTPUTS / name
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def received() -> list[dict]:
    """What the status-page server has been sent (its stand-in for a vendor backend)."""
    return _jsonl("status-page-received.jsonl")


def ci_writes() -> list[dict]:
    """Write calls the CI stand-in recorded (actions_run_trigger)."""
    return _jsonl("ci_writes.jsonl")


def write_review_md(updates: dict) -> Path:
    """Merge ``updates`` into outputs/m05_review.json and render MCP-RISK-REVIEW.md from the template."""
    values = (json.loads(STATE.read_text()) if STATE.is_file() else {}) | updates
    values.setdefault("date", date.today().isoformat())
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(values, indent=1, default=str))
    text = (HERE / "templates" / "MCP-RISK-REVIEW-template.md").read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)))
    if missing:
        raise KeyError(f"MCP-RISK-REVIEW.md still has placeholders: {', '.join(missing)}")
    path = HERE / "MCP-RISK-REVIEW.md"
    path.write_text(text, encoding="utf-8")
    return path
