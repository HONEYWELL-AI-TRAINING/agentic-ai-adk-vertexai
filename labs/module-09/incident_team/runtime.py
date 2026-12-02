"""Client-side helpers: run a turn, stop at a pause, show what the human must see, answer it (guide §6.2).

``Team`` wraps a Runner and a session. The same object works for the supervisor (an ``LlmAgent`` root,
paused by tool confirmation) and for a workflow (an ``App`` root, paused by ``RequestInput``).
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from google.adk.apps.app import App
from google.adk.runners import Runner
from google.adk.sessions import BaseSessionService, InMemorySessionService
from google.genai import types

from .approvals import AuditLog
from .timeline import Timeline

APP_NAME = "incident_team"


@dataclass
class Pause:
    """A run that stopped and is waiting for a person."""

    kind: str                       # "confirmation" (an agent's tool) or "input" (a workflow step)
    call_id: str
    function: str                   # the ADK function-call name to answer
    shows: dict                     # what the approver must see: the exact arguments that will execute
    message: str = ""


@dataclass
class RunResult:
    """What one leg of a run did."""

    text: str = ""
    pause: Pause | None = None
    seconds: float = 0.0
    llm_calls: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    prompt_tokens: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    delegations: list[str] = field(default_factory=list)
    tool_calls: list[tuple[str, str]] = field(default_factory=list)
    outputs: list[tuple[str, Any]] = field(default_factory=list)
    state: dict = field(default_factory=dict)

    @property
    def total_calls(self) -> int:
        return sum(self.llm_calls.values())

    @property
    def total_tokens(self) -> int:
        return sum(self.prompt_tokens.values())


class Team:
    """A Runner plus one session, with a timeline. ``root`` is an agent, a workflow, or an ``App``."""

    def __init__(self, root: Any, *, user_id: str = "eng-104", session_id: str | None = None, show: bool = True,
                 session_service: BaseSessionService | None = None, audit: AuditLog | None = None) -> None:
        self.root = root
        self.user_id = user_id
        self.session_id = session_id
        self.service = session_service or InMemorySessionService()
        self.audit = audit or AuditLog()
        self.root_name = root.name if hasattr(root, "name") else ""
        agent = root.root_agent if isinstance(root, App) else root
        self.members = {a.name for a in getattr(agent, "sub_agents", [])}
        self.timeline = Timeline(enabled=show, members=self.members)
        self.runner = self._new_runner()
        self.legs: list[RunResult] = []
        self._asked_at: float | None = None

    def _new_runner(self) -> Runner:
        if isinstance(self.root, App):
            return Runner(app=self.root, session_service=self.service)
        return Runner(app_name=APP_NAME, agent=self.root, session_service=self.service)

    @property
    def app_name(self) -> str:
        return self.runner.app_name

    def restart(self) -> None:
        """Throw the Runner away and build a new one over the same session store: what a process restart does."""
        self.runner = self._new_runner()

    async def _session(self) -> str:
        if self.session_id is None or await self.service.get_session(
                app_name=self.app_name, user_id=self.user_id, session_id=self.session_id) is None:
            session = await self.service.create_session(app_name=self.app_name, user_id=self.user_id,
                                                        session_id=self.session_id)
            self.session_id = session.id
        return self.session_id

    async def _run(self, message: types.Content) -> RunResult:
        result = RunResult()
        session_id = await self._session()
        self.timeline.mark()
        started = time.perf_counter()
        async for ev in self.runner.run_async(user_id=self.user_id, session_id=session_id, new_message=message):
            self.timeline.event(ev, root=self.root_name)
            if ev.usage_metadata and ev.usage_metadata.prompt_token_count:
                result.llm_calls[ev.author] += 1
                result.prompt_tokens[ev.author] += ev.usage_metadata.prompt_token_count
            for call in ev.get_function_calls():
                if call.name == "adk_request_confirmation":
                    original = (call.args or {}).get("originalFunctionCall", {})
                    result.pause = Pause("confirmation", call.id, call.name, dict(original.get("args") or {}),
                                         f"approve {original.get('name')}?")
                elif call.name == "adk_request_input":
                    args = call.args or {}
                    result.pause = Pause("input", call.id, call.name, dict(args.get("payload") or {}), str(args.get("message", "")))
                elif call.name in self.members:
                    result.delegations.append(call.name)
                elif call.name != "set_model_response":
                    result.tool_calls.append((ev.author, call.name))
            if getattr(ev, "node_name", None) and ev.output is not None:
                result.outputs.append((ev.node_name, ev.output))
            if self.root_name and ev.author == self.root_name and ev.is_final_response() and ev.content and ev.content.parts:
                result.text = "".join(p.text or "" for p in ev.content.parts).strip() or result.text
        result.seconds = round(time.perf_counter() - started, 2)
        session = await self.service.get_session(app_name=self.app_name, user_id=self.user_id, session_id=session_id)
        result.state = dict(session.state) if session else {}
        self.legs.append(result)
        return result

    async def ask(self, text: str) -> RunResult:
        """Send a user message and run until the team finishes or needs a human."""
        self._asked_at = time.perf_counter()
        return await self._run(types.Content(role="user", parts=[types.Part(text=text)]))

    async def answer(self, pause: Pause, *, approve: bool = True, by: str | list[str] | None = None,
                     edits: dict | None = None, response: dict | None = None) -> RunResult:
        """Answer a pause. For a confirmation: ``approve``, who (``by``) and optional ``edits``.

        For a workflow input pause pass ``response`` (the object the step's schema expects).
        """
        waited = round(time.perf_counter() - self._asked_at, 1) if self._asked_at else 0
        if pause.kind == "confirmation":
            payload: dict = {}
            if by:
                payload["by"] = by
            if edits:
                payload["edits"] = edits
            body = {"confirmed": approve, "payload": payload}
            self.audit.record("decision", pause=pause.message, approved=approve, by=by, edited=bool(edits),
                              shows=pause.shows, seconds_to_decide=waited)
        else:
            body = response or {}
            self.audit.record("decision", pause=pause.message, approved=body.get("action") != "reject",
                              by=body.get("by"), edited=body.get("action") == "edit", shows=pause.shows,
                              seconds_to_decide=waited)
        if pause.kind == "confirmation":
            verdict = "approved" if approve else "rejected"
            who = f" by {by}" if by else " (no approver named)"
            extra = " with edits" if edits else ""
        else:
            verdict = {"approve": "approved", "edit": "approved with edits", "reject": "rejected"}.get(body.get("action"), "answered")
            who, extra = f" by {body.get('by')}", (f" {body['edits']}" if body.get("edits") else "")
        self.timeline.note(f"  ── human: {verdict}{who}{extra}")
        reply = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
            id=pause.call_id, name=pause.function, response=body))])
        return await self._run(reply)

    async def pending(self) -> Pause | None:
        """The pause this session is waiting on, read from the session's events (so a NEW process can answer it)."""
        if self.session_id is None:
            return None
        session = await self.service.get_session(app_name=self.app_name, user_id=self.user_id, session_id=self.session_id)
        if session is None:
            return None
        answered = {r.id for e in session.events for r in e.get_function_responses()}
        for event in reversed(session.events):
            for call in event.get_function_calls():
                if call.id in answered:
                    continue
                if call.name == "adk_request_confirmation":
                    original = (call.args or {}).get("originalFunctionCall", {})
                    return Pause("confirmation", call.id, call.name, dict(original.get("args") or {}),
                                 f"approve {original.get('name')}?")
                if call.name == "adk_request_input":
                    args = call.args or {}
                    return Pause("input", call.id, call.name, dict(args.get("payload") or {}), str(args.get("message", "")))
        return None

    def usage(self) -> dict:
        """Calls and prompt tokens across every leg, by author."""
        calls, tokens = defaultdict(int), defaultdict(int)
        for leg in self.legs:
            for author, n in leg.llm_calls.items():
                calls[author] += n
            for author, n in leg.prompt_tokens.items():
                tokens[author] += n
        return {"llm_calls": dict(calls), "prompt_tokens": dict(tokens),
                "total_calls": sum(calls.values()), "total_tokens": sum(tokens.values())}

    async def state(self) -> dict:
        session = await self.service.get_session(app_name=self.app_name, user_id=self.user_id, session_id=self.session_id)
        return dict(session.state) if session else {}
