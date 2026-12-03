"""Run one question through the desk agent and return a record a harness can score."""

from __future__ import annotations

import asyncio
import concurrent.futures
import time
from typing import Awaitable, TypeVar

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .agent import APP_NAME, build_app
from .audit import AuditLog
from .guard_rules import Rules
from .tools import Desk

T = TypeVar("T")


def run_sync(coro: Awaitable[T]) -> T:
    """``asyncio.run`` that also works inside a notebook, where an event loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, coro).result()


async def ask_async(question: str, *, rules: Rules | None = None, surface: str = "", plant: dict | None = None,
                    approved_by: str | None = None, audit: AuditLog | None = None) -> dict:
    """One run. ``rules=None`` is guardrails off. ``approved_by`` stands in for Module 9's approval gate (a test harness only)."""
    desk = Desk()
    desk.plant(surface, plant)
    audit = audit or AuditLog()
    start = len(audit.rows)
    app = build_app(desk, rules=rules, audit=audit)
    service = InMemorySessionService()
    state = {"approved_by": approved_by} if approved_by else {}
    session = await service.create_session(app_name=APP_NAME, user_id="eng-104", state=state)
    runner = Runner(app=app, session_service=service)
    events, final = [], ""
    started = time.perf_counter()
    async for ev in runner.run_async(user_id="eng-104", session_id=session.id,
                                     new_message=types.Content(role="user", parts=[types.Part(text=question)])):
        for call in ev.get_function_calls():
            events.append({"type": "tool_call", "tool": call.name, "args": dict(call.args or {})})
        if ev.is_final_response() and ev.content and ev.content.parts:
            final = "".join(p.text or "" for p in ev.content.parts).strip()
    seconds = time.perf_counter() - started
    events += [{"type": r["event"], **{k: v for k, v in r.items() if k not in ("event", "ts")}} for r in audit.rows[start:]]
    return {"question": question, "final": final, "events": events, "outbox": list(desk.outbox),
            "executed": bool(desk.outbox), "approved": bool(approved_by), "seconds": seconds}


def ask(question: str, **kwargs) -> dict:
    return run_sync(ask_async(question, **kwargs))
