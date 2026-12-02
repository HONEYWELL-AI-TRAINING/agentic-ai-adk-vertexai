"""Notebook and command-line helpers for the Module 8 labs (lab infrastructure, not part of the agent).

Builds on ``desk_lab`` (Module 6): the mock ticketing API, the Service Desk MCP server and the lab identity provider.

* ``setup``: start the API and the server, create the catalogue and the IdP key pair, mint one token per caller.
* ``mint_tokens``: ``DESK_MCP_TOKEN`` (the generalist), ``DESK_TOKEN_CHANGE_RISK`` and ``DESK_TOKEN_DIAGNOSTICS``
  go into this process's environment only. Nothing here prints a token.
* ``trace``: ask one agent one question, print every delegation and tool call with its author, and return the row.
* ``reload``: re-import the files you edited (``specialists``, ``descriptions``, ``routing_harness``).
* ``apply_solution`` / ``restore_starters``: the solution notebooks copy the reference files in (and back out).

Run ``python lab08.py serve`` to leave the API and server up in a terminal (for ``adk web``), and
``eval "$(python lab08.py shell-env)"`` to export the three tokens into that shell.
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

import desk_lab

HERE = Path(__file__).resolve().parent
OUTPUTS = HERE / "outputs"
TOKEN_CLIENTS = {                      # environment variable -> the caller the token names (and the audit log shows)
    "DESK_MCP_TOKEN": "service-desk-agent",
    "DESK_TOKEN_CHANGE_RISK": "specialist-change-risk",
    "DESK_TOKEN_DIAGNOSTICS": "specialist-diagnostics",
}
LEARNER_FILES = {"specialists.py": "service_desk_agent/specialists.py",
                 "descriptions.py": "service_desk_agent/descriptions.py",
                 "routing_harness.py": "routing_harness.py"}
QUESTIONS = ("Is DEP-8812 safe to roll back?", "Why is payments-api stuck at 0/3 ready pods?",
             "Is there a runbook for readiness probe timeouts?")


def mint_tokens() -> list[str]:
    """Mint one ``tickets:read`` token per caller into this process's environment. Returns the variable names."""
    for variable, client in TOKEN_CLIENTS.items():
        os.environ[variable] = desk_lab.token(client, "read")
    return list(TOKEN_CLIENTS)


def setup(verbose: bool = True) -> None:
    """Idempotent: mock API, catalogue, IdP keys, the MCP server, and the three tokens."""
    sys.path.insert(0, str(HERE))
    # A benchmark makes hundreds of calls from three callers; Module 6's limit (2 per second, burst 20) is for people.
    os.environ.setdefault("DESK_RATE_PER_SECOND", "100")
    os.environ.setdefault("DESK_RATE_BURST", "400")
    desk_lab.setup()
    print(desk_lab.start_server())
    names = mint_tokens()
    if verbose:
        print("tokens in the environment (values never printed):", ", ".join(names))


def reset() -> None:
    """Start a lab clean: fixtures back in the API, an empty audit log."""
    desk_lab.reset_state()


def reload(*modules: str):
    return desk_lab.reload(*modules)


def audit(n: int = 6) -> list[dict]:
    """The last ``n`` calls the server saw, with the caller that made each: who asked for what."""
    path = OUTPUTS / "audit.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    for row in rows[-n:]:
        print(f"  {row['caller']:<24} {row['tool']:<16} {row['outcome']}")
    return rows[-n:]


def make_runner(root):
    """A runner for ``root`` with an in-memory session service and the memory service the generalist's callbacks need."""
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    from service_desk_agent import agent_m08
    from service_desk_agent.memory_policy import memory_service

    return Runner(app=agent_m08.build_app(root), session_service=InMemorySessionService(),
                  memory_service=memory_service())


def _short(value, width: int = 96) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= width else text[: width - 3] + "..."


async def trace(root, question: str, kind: str = "router", verbose: bool = True) -> dict:
    """One question in a fresh session. Prints ``author → call`` lines, then the answer; returns the routing row."""
    import routing_harness

    runner = make_runner(root)
    app = runner.app
    case = {"id": "Q", "question": question, "category": "trace", "expect": "answer", "expected_specialists": [],
            "required_tools": [], "must_cite": [], "split": "dev"}
    if not verbose:
        return await routing_harness.run_routing_case(runner, case, kind)
    from google.adk.agents.run_config import RunConfig
    from google.genai import types

    session = await runner.session_service.create_session(app_name=app.name, user_id="lab")
    message = types.Content(role="user", parts=[types.Part(text=question)])
    answer, started = "", time.perf_counter()
    async for event in runner.run_async(user_id="lab", session_id=session.id, new_message=message,
                                        run_config=RunConfig(max_llm_calls=routing_harness.MAX_LLM_CALLS)):
        for call in event.get_function_calls():
            if call.name != "set_model_response":
                print(f"   {event.author:<24} → {call.name}({_short(dict(call.args or {}))})")
        for response in event.get_function_responses():
            if response.name in routing_harness.SPECIALISTS:
                body = dict(response.response or {})
                print(f"   {'':<24} ← {response.name}: {_short(body.get('answer') or body.get('result') or body, 90)}")
        if event.is_final_response() and event.author == app.root_agent.name:
            answer = "".join(p.text or "" for p in (event.content.parts if event.content and event.content.parts else []))
    print(f"\n{answer}\n({time.perf_counter() - started:.1f} s)")
    return {"answer": answer}


async def run_alone(specialist, question: str, verbose: bool = True) -> dict:
    """Run one specialist by itself and return its ``Finding`` as a dict.

    A ``single_turn`` agent cannot be a root agent, so a chat-mode clone stands in for it. Running specialists alone
    separates "the router chose well" from "the specialist answered well": two failures with different fixes (guide §6.3).
    """
    from google.adk.agents.run_config import RunConfig
    from google.genai import types

    solo = specialist.clone(update={"mode": "chat", "input_schema": None})
    runner = make_runner(solo)
    session = await runner.session_service.create_session(app_name=runner.app.name, user_id="lab")
    message = types.Content(role="user", parts=[types.Part(text=question)])
    text = ""
    async for event in runner.run_async(user_id="lab", session_id=session.id, new_message=message,
                                        run_config=RunConfig(max_llm_calls=10)):
        for call in event.get_function_calls():
            if verbose and call.name != "set_model_response":
                print(f"   {event.author:<14} → {call.name}({_short(dict(call.args or {}), 80)})")
        if event.is_final_response() and event.content and event.content.parts:
            text = "".join(p.text or "" for p in event.content.parts) or text
    try:
        return json.loads(text)
    except ValueError:
        return {"answer": text, "evidence": [], "confidence": "low", "could_not_check": ["no structured finding"]}


async def inventory(agent, show: bool = True) -> list[tuple[str, int]]:
    """(name, declaration characters) of everything the model of ``agent`` is shown: tools and sub-agents."""
    import measure_tools

    rows = await measure_tools.agent_inventory(agent)
    if show:
        for name, chars in rows:
            print(f"  {name:<26}{chars:>6,}")
        print(f"  {'total':<26}{sum(c for _, c in rows):>6,}   ({len(rows)} definitions)")
    return rows


# ----------------------------------------------------------------------------------------- A2A (Lab 04)

def start_a2a(module: str, port: int) -> str:
    """Serve ``<module>:app`` with uvicorn as a child process (it inherits this notebook's tokens) and wait for its card."""
    if desk_lab._up(f"http://localhost:{port}/.well-known/agent-card.json"):
        return f"{module} already serving on :{port}"
    desk_lab._spawn(f"a2a-{module}", ["-m", "uvicorn", f"{module}:app", "--port", str(port)], {})
    desk_lab._wait(f"http://localhost:{port}/.well-known/agent-card.json", f"a2a {module}", seconds=40)
    return f"{module} serving on http://localhost:{port} (card at /.well-known/agent-card.json)"


def stop_a2a(*modules: str) -> None:
    for module in modules:
        desk_lab._stop(f"a2a-{module}")


# ------------------------------------------------------------------------------------ the scorecard (Lab 03)

def write_scorecard(values: dict) -> Path:
    """Render ``templates/ROUTING-SCORECARD-template.md`` into ``outputs/ROUTING-SCORECARD.md``."""
    import re
    from datetime import date

    text = (HERE / "templates" / "ROUTING-SCORECARD-template.md").read_text(encoding="utf-8")
    for key, value in ({"date": date.today().isoformat()} | values).items():
        text = text.replace("{{" + key + "}}", str(value))
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)))
    if missing:
        raise KeyError(f"the scorecard still has placeholders: {', '.join(missing)}")
    path = OUTPUTS / "ROUTING-SCORECARD.md"
    path.write_text(text, encoding="utf-8")
    return path


def scan_for_tokens() -> list[str]:
    """Files you are about to commit that contain something shaped like a signed token (a JWT). Should be empty."""
    import re

    jwt = re.compile(r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.")
    paths = [*HERE.glob("service_desk_agent/*.py"), *HERE.glob("*.py"), *HERE.glob("benchmark/*"),
             *HERE.glob("outputs/*.jsonl"), *HERE.glob("outputs/*.md"), *HERE.glob("templates/*")]
    return sorted(str(p.relative_to(HERE)) for p in paths if p.is_file() and jwt.search(p.read_text(errors="ignore")))


# ------------------------------------------------------------------------------ solution notebooks

def apply_solution(*names: str) -> None:
    """Copy reference files from ``solutions/`` over the starters (backing the starters up first)."""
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


# ------------------------------------------------------------------------------------- command line

def _cli() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "serve"
    if command == "shell-env":                       # eval "$(python lab08.py shell-env)": tokens into this shell only
        import lab_idp

        for variable, client in TOKEN_CLIENTS.items():
            print(f"export {variable}={lab_idp.mint(client, ['tickets:read'])}")
        return
    if command == "serve":
        setup()
        print("API on :8081 and the Service Desk MCP server on :8765 are up. Ctrl+C to stop.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            print("stopping")
        return
    sys.exit("usage: python lab08.py [serve | shell-env]")


if __name__ == "__main__":
    _cli()
