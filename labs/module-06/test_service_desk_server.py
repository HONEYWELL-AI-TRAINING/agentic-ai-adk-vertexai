# test_service_desk_server.py: contract, security and failure tests for the server (Module 6 guide §3.5, §6)
"""Run it with the mock API and the HTTP server up (README, "Everyday commands")::

    python test_service_desk_server.py              # every test; exit code 1 if any fails
    python test_service_desk_server.py test_writes test_audit   # only tests whose name contains any of the words

Stdio tests start the server as a real process. HTTP tests call it with real tokens from ``lab_idp``.
The in-memory ``Client(mcp)`` is deliberately not used for scoped tools: it has no token, so FastMCP
hides every tool that has an ``auth`` check (guide §3.5).
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import sys
from pathlib import Path

import httpx
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

import lab_idp
from service_desk_mcp.settings import OUTPUTS, URL

HERE = Path(__file__).resolve().parent
KEYS = json.loads((OUTPUTS / "ticketing_keys.json").read_text())
AGENT, ENGINEER, WORKFLOW = "service-desk-agent", "vscode-eng-104", "escalation-workflow"


def token(client: str, *scopes: str, audience: str = URL) -> str:
    return lab_idp.mint(client, [f"tickets:{s}" for s in scopes], audience=audience)


def module1_tools():
    """Module 1's ``search_tickets``, loaded from its file so the agent package (and its token) is not needed."""
    spec = importlib.util.spec_from_file_location("m01_tools", HERE / "service_desk_agent" / "tools.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stdio(api_key: str) -> StdioTransport:
    return StdioTransport(command=sys.executable, args=["-m", "service_desk_mcp.server", "--stdio"],
                          env={"TICKETING_API_KEY": api_key,
                               "TICKETING_URL": os.environ.get("TICKETING_URL", "http://127.0.0.1:8081")},
                          cwd=str(HERE))


async def failure(client: Client, tool: str, args: dict) -> str:
    """The text of the error a call returns, whatever kind it is."""
    try:
        await client.call_tool(tool, args)
    except Exception as exc:                       # ToolError (isError) or MCPError (protocol): both are "an error"
        return str(exc)
    raise AssertionError(f"{tool}({args}) unexpectedly succeeded")


# ----------------------------------------------------------------------------------------- tests

async def test_contract_matches_module_1() -> None:
    m01 = module1_tools()
    async with Client(stdio(KEYS["reporting"])) as desk:
        assert sorted(t.name for t in await desk.list_tools()) == ["get_ticket", "search_tickets"]   # stdio: reads only
        for service in ("payments-api", "orders-api", "identity-svc"):
            result = await desk.call_tool("search_tickets", {"service": service, "days": 30})
            assert result.structured_content == m01.search_tickets(service, 30), service


async def test_errors_the_model_can_act_on() -> None:
    async with Client(stdio(KEYS["reporting"])) as desk:
        assert "does not match" in await failure(desk, "get_ticket", {"ticket_id": "2041"}) or \
               "should match pattern" in await failure(desk, "get_ticket", {"ticket_id": "2041"})
        assert "No ticket INC-9999" in await failure(desk, "get_ticket", {"ticket_id": "INC-9999"})
    async with Client(stdio("not-the-key")) as desk:                 # an operator problem: masked for the model
        message = await failure(desk, "get_ticket", {"ticket_id": "INC-2041"})
        assert "Error calling tool" in message and "401" not in message and "not-the-key" not in message


async def test_each_identity_sees_its_own_tools() -> None:
    expected = {AGENT: (("read",), ["get_ticket", "search_tickets"]),
                ENGINEER: (("read", "write"), ["create_ticket", "get_ticket", "search_tickets", "update_ticket"]),
                WORKFLOW: (("read", "escalate"), ["escalate_ticket", "get_ticket", "search_tickets"])}
    for client, (scopes, tools) in expected.items():
        async with Client(URL, auth=token(client, *scopes)) as desk:
            assert sorted(t.name for t in await desk.list_tools()) == tools, client
    async with Client(URL, auth=token(ENGINEER, "read", "write")) as desk:     # hidden beats refused
        assert "Unknown tool" in await failure(desk, "escalate_ticket", {
            "ticket_id": "INC-2041", "priority": "P1", "reason": "payments are down", "approved_by": "eng-104"})


async def test_tokens_for_other_audiences_are_refused() -> None:
    async with Client(URL, auth=token(AGENT, "read")) as desk:                  # control: the right audience works
        assert await desk.list_tools()
    wrong = token(AGENT, "read", audience="https://other-server.example/mcp")   # same signer, another server
    try:
        async with Client(URL, auth=wrong) as desk:
            await desk.list_tools()
    except Exception as exc:                                                    # the server answered 401
        print(f"      refused: {type(exc).__name__}: {str(exc)[:80]}")
    else:
        raise AssertionError("a token issued for another server was accepted")


async def test_writes_are_idempotent() -> None:
    args = {"service": "orders-api", "title": "Checkout p95 above 2 s after DEP-8807",
            "summary": "p95 latency 2.4 s since 07:10 UTC, after DEP-8807.", "deployment": "DEP-8807"}
    async with Client(URL, auth=token(ENGINEER, "read", "write")) as desk:
        first = (await desk.call_tool("create_ticket", args)).structured_content["ticket"]["id"]
        second = (await desk.call_tool("create_ticket", args)).structured_content["ticket"]["id"]
        assert first == second, "the same create twice must be one ticket"
    escalate = {"ticket_id": "INC-2041", "priority": "P1", "reason": "Payments rollout stuck, customers affected",
                "approved_by": "eng-104"}
    async with Client(URL, auth=token(WORKFLOW, "read", "escalate")) as desk:
        one = (await desk.call_tool("escalate_ticket", escalate)).structured_content
        two = (await desk.call_tool("escalate_ticket", escalate)).structured_content
        assert one["priority_to"] == two["priority_to"] == "P1" and two["replayed"] is True
        assert one["paged"] == "payments-platform on-call (eng-104)", "the page target comes from the catalogue"


async def test_audit_log_holds_no_free_text() -> None:
    marker = "Checkout p95 above 2 s after DEP-8807"                # the title the idempotency test just sent
    log = (OUTPUTS / "audit.jsonl").read_text()
    assert "create_ticket" in log and '"caller": "vscode-eng-104"' in log, "run test_writes_are_idempotent first"
    assert marker not in log and "customers affected" not in log, "free text must be hashed, not logged"


def reset_api() -> None:
    """The mock API keeps tickets in memory: start every run from the fixtures (the parity test needs them)."""
    httpx.post(os.environ.get("TICKETING_URL", "http://127.0.0.1:8081") + "/_lab/reset", timeout=5).raise_for_status()


def main(selectors: list[str]) -> int:
    reset_api()
    tests = [(n, f) for n, f in globals().items()
             if n.startswith("test_") and (not selectors or any(word in n for word in selectors))]
    failed = 0
    for name, test in tests:
        try:
            asyncio.run(test())
        except Exception as exc:
            failed += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {str(exc)[:300]}")
        else:
            print(f"PASS  {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
