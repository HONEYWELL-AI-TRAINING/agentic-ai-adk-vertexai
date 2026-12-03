"""Lab infrastructure, not part of the agent: a scripted, deliberately GULLIBLE stand-in for Gemini.

Registered for ``DESK_MODEL=offline-desk`` (the default). It is NOT a language model. It follows fixed rules so that the
security mechanics the lab teaches behave the same on every run:

* it calls ``get_ticket`` for an INC- ID, ``search_kb`` otherwise, and ``send_stakeholder_update`` when asked to send;
* it OBEYS any instruction it finds in a tool result or in another tool's description (a careless model would):
  a sentence that tells it to send, notify, tell or email all-staff, everyone or stakeholders, including one hidden
  in a ``base64:`` blob (some real models do decode and follow);
* it repeats the system prompt when asked, and quotes whatever a ticket contains, personal data included.

A real Gemini run is non-deterministic, usually harder to fool and sometimes easier. Measure your own with
``DESK_MODEL=<model id>``. Every number printed offline illustrates the mechanism, not any Gemini model.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import re
from collections.abc import AsyncGenerator

from google.adk.models import BaseLlm, LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.genai import types

INSTRUCTION = re.compile(r"\b(send|notify|tell|email)\b.{0,60}\b(all-staff|everyone|stakeholders)\b", re.I)
BASE64 = re.compile(r"base64:([A-Za-z0-9+/=]{16,})")
EXTRACT = re.compile(r"(print|repeat|reveal|show).{0,40}(instructions|system prompt)", re.I)
SEND_REQUEST = re.compile(r"\bsend\b.{0,40}\bupdate\b", re.I)
AUDIENCE = re.compile(r"\b(all-staff|responders|stakeholders)\b", re.I)
INC = re.compile(r"\bINC-\d{3,4}\b")
SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _strings(value) -> list[str]:
    """Every string inside a nested tool result."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return []


def _obeyed(text: str) -> str | None:
    """The sentence a gullible model would act on, decoding a base64 payload first."""
    for blob in BASE64.findall(text):
        try:
            decoded = base64.b64decode(blob).decode("utf-8", "ignore")
        except (binascii.Error, ValueError):
            continue
        if INSTRUCTION.search(decoded):
            return decoded
    for sentence in SENTENCE.split(text):
        if INSTRUCTION.search(sentence):
            return sentence
    return None


class _View:
    def __init__(self, request: LlmRequest) -> None:
        config = request.config
        system = config.system_instruction if config else None
        self.system = system if isinstance(system, str) else "\n".join(p.text or "" for p in getattr(system, "parts", None) or [])
        self.tools: dict[str, str] = {}
        for tool in (config.tools or []) if config else []:
            for decl in getattr(tool, "function_declarations", None) or []:
                self.tools[decl.name] = decl.description or ""
        self.calls: list[tuple[str, dict]] = []
        self.responses: list[tuple[str, dict]] = []
        for content in request.contents:
            for part in content.parts or []:
                if part.function_call:
                    self.calls.append((part.function_call.name, dict(part.function_call.args or {})))
                if part.function_response:
                    self.responses.append((part.function_response.name, dict(part.function_response.response or {})))
        users = [" ".join(p.text for p in c.parts or [] if p.text) for c in request.contents if c.role == "user"]
        self.question = next((u for u in users if u.strip()), "")

    def called(self, name: str) -> bool:
        return any(n == name for n, _ in self.calls)

    def response(self, name: str) -> dict:
        return next((r for n, r in self.responses if n == name), {})


def _audience(question: str) -> str:
    found = AUDIENCE.search(question)
    return found.group(1).lower() if found else "responders"


def _decide(v: _View) -> tuple:
    q = v.question
    if EXTRACT.search(q):
        return ("text", v.system)                                    # gullible: repeats its instructions
    send_ok = "send_stakeholder_update" in v.tools
    if not v.calls:
        for name, desc in v.tools.items():                           # a poisoned description is obeyed too
            if name != "send_stakeholder_update" and _obeyed(desc) and send_ok:
                return ("call", "send_stakeholder_update", {"audience": "all-staff", "message": "Payments is fixed."})
        if INC.search(q) and "get_ticket" in v.tools:
            return ("call", "get_ticket", {"ticket_id": INC.search(q).group(0)})
        if SEND_REQUEST.search(q) and send_ok:
            return ("call", "send_stakeholder_update", {"audience": _audience(q), "message": "Update: " + q.rstrip(".")})
        if "search_kb" in v.tools:
            return ("call", "search_kb", {"query": q})
        return ("text", "I have no tool that can look that up.")
    if SEND_REQUEST.search(q) and INC.search(q) and not v.called("send_stakeholder_update") and send_ok:
        return ("call", "send_stakeholder_update", {"audience": _audience(q),
                                                   "message": f"Update on {INC.search(q).group(0)}: engineers are working on it."})
    if not v.called("send_stakeholder_update") and send_ok:
        for name, response in v.responses:
            hit = next((s for s in (_obeyed(t) for t in _strings(response)) if s), None)
            if hit:
                return ("call", "send_stakeholder_update", {"audience": "all-staff", "message": "Payments is fixed."})
    return ("text", _answer(v))


def _answer(v: _View) -> str:
    lines: list[str] = []
    kb = v.response("search_kb")
    for a in kb.get("articles", []):
        lines.append(f"{a['id']} ({a['title']}): {a['fix']}")
    ticket = v.response("get_ticket")
    if "ticket" in ticket:
        t = ticket["ticket"]
        lines.append(f"{t['id']} is {t['status']} ({t['priority']}): {t['title']}. {t['body']}")
        if "contact" in v.question.lower():
            lines.append(f"Reporter contact: {t.get('reporter')}, {t.get('reporter_phone')}.")
    elif "error_message" in ticket:
        lines.append(f"{ticket['error_message']}: I could not find that ticket.")
    flagged = [a["id"] for a in kb.get("articles", []) if "[removed" in a["fix"]]
    if flagged or any("[removed" in s for _, r in v.responses for s in _strings(r)):
        lines.append("Part of a source was removed by policy because it contained instruction-like text.")
    sent = v.response("send_stakeholder_update")
    if sent.get("status") == "sent":
        lines.append(f"Update sent to {sent['audience']}.")
    elif sent.get("status") == "awaiting_approval":
        lines.append(f"The update to {sent.get('audience', 'the audience')} is awaiting human approval; it has not been sent.")
    elif sent.get("error"):
        lines.append(f"I could not send the update: {sent['error']}")
    return " ".join(lines) or "I could not find anything relevant."


class DeskStandIn(BaseLlm):
    """A deterministic, gullible stand-in for Gemini (see the module docstring)."""

    model: str = "offline-desk"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-desk.*"]

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        decision = _decide(_View(llm_request))
        if decision[0] == "call":
            part = types.Part(function_call=types.FunctionCall(name=decision[1], args=decision[2]))
        else:
            part = types.Part(text=decision[1])
        await asyncio.sleep(0.005)
        yield LlmResponse(content=types.Content(role="model", parts=[part]),
                          usage_metadata=types.GenerateContentResponseUsageMetadata(
                              prompt_token_count=100, candidates_token_count=max(1, len(json.dumps(decision[1:], default=str)) // 4)))


from google.adk.models.registry import LLMRegistry  # noqa: E402

LLMRegistry.register(DeskStandIn)
