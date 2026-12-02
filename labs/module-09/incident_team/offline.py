"""Lab infrastructure, not part of the agents: a scripted offline stand-in for Gemini.

Set ``AGENT_MODEL=offline-stand-in`` to run every Module 9 lab and demo without Google Cloud. The
notebooks also switch to it automatically, with a printed note, when Gemini is not configured.

The stand-in is NOT a language model. It follows fixed rules so that the *control flow* the labs teach
(delegation, shared state, the approval pause, a dynamic plan, a reflection loop) behaves the same on every
run. It does not judge answer quality, and its token counts (about four characters per token) and latencies
are estimates: measure your own on Gemini.

What it recognises, by the role sentence of the agent's instruction ("You are the Diagnostics specialist", and so on):

* ``triage``: picks the specialists from keywords in the question, calls each at most once, and writes the
  closing summary from their findings. It follows two rules from the instruction: communications runs
  **only after** the findings are in (without that rule it calls it first, as a careless model might), and a
  rollback or restart request is declined with POL-004.
* ``diagnostics`` and ``change_risk``: call their tools in a fixed order and write a ``Finding`` from the
  tool results, citing the IDs in them.
* ``communications``: writes a ``Draft`` from the findings substituted into its instruction (or says it
  cannot draft yet), or, when it has ``send_stakeholder_update``, calls that tool and reports the outcome.
* ``service_desk``: the single generalist agent (Lab 02 baseline) with all the read tools.
* ``reply_drafter`` (Lab 01), ``planner`` and ``cab_writer`` (Lab 04). The planner proposes one forbidden step
  when the change record tells it to; the writer cites one unsupported ID on its first draft.

Real Gemini runs are non-deterministic, usually stronger, and will differ from every number printed offline.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncGenerator
from typing import Any

from google.adk.models import BaseLlm, LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.genai import types

from .settings import load

ID_RE = re.compile(r"\b(?:INC|KB|DEP|POL|CR)-\d{3,4}\b")
NAME_RE = re.compile(r'internal name is "([\w-]+)"')
# single_turn sub-agents get no "internal name" line, so every agent is also recognised by its role sentence
ROLES = (("triage supervisor", "triage"), ("diagnostics specialist", "diagnostics"), ("change-risk specialist", "change_risk"),
         ("communications agent", "communications"), ("service desk agent", "service_desk"),
         ("first-response drafter", "reply_drafter"), ("change planner", "planner"), ("cab summary writer", "cab_writer"))
SECONDS_PER_CALL = 0.05
SECONDS_PER_TOKEN = 1 / 250_000

DIAG_WORDS = ("why", "stuck", "fail", "health", "probe", "error", "broken", "find out", "check", "pods", "503",
              "degraded", "restart after", "restarts", "safe")
CHANGE_WORDS = ("change", "dep-", "cr-", "deploy", "rollout", "release", "blame", "risk", "safe", "touched", "last week")
COMMS_WORDS = ("update", "stakeholder", "notify", "tell the", "communicat", "draft")
ACTION_RE = re.compile(r"\b(roll ?back|restart|redeploy|scale|delete)\b", re.I)
QUESTION_RE = re.compile(r"\b(why|whether|should|can i|is it|what does)\b", re.I)


# --------------------------------------------------------------------------- reading a request


def _text_of(instruction: Any) -> str:
    if instruction is None:
        return ""
    if isinstance(instruction, str):
        return instruction
    return "\n".join(p.text or "" for p in getattr(instruction, "parts", None) or [])


class _View:
    """What the stand-in can read from one LLM request."""

    def __init__(self, request: LlmRequest) -> None:
        config = request.config
        self.system = _text_of(config.system_instruction if config else None)
        self.rules = " ".join(self.system.lower().split())
        self.name = next((name for marker, name in ROLES if f"you are the {marker}" in self.rules), "")
        if not self.name:
            match = NAME_RE.search(self.system)
            self.name = match.group(1) if match else ""
        self.tools: dict[str, str] = {}
        for tool in (config.tools or []) if config else []:
            for decl in getattr(tool, "function_declarations", None) or []:
                self.tools[decl.name] = (decl.description or "").lower()
        self.contents = request.contents
        self.calls: list[tuple[str, dict]] = []
        self.responses: list[tuple[str, dict]] = []
        for content in request.contents:
            for part in content.parts or []:
                if part.function_call:
                    self.calls.append((part.function_call.name, dict(part.function_call.args or {})))
                if part.function_response:
                    self.responses.append((part.function_response.name, dict(part.function_response.response or {})))
        users = [" ".join(p.text for p in c.parts or [] if p.text) for c in request.contents if c.role == "user"]
        self.task = next((u for u in users if u.strip()), "")
        self.schema_in_config = bool(config and (config.response_schema or config.response_json_schema))
        self.tokens = self._estimate(config, request.contents)

    def called(self, name: str) -> bool:
        return any(n == name for n, _ in self.calls)

    def response(self, name: str) -> dict:
        return next((r for n, r in self.responses if n == name), {})

    @staticmethod
    def _estimate(config: Any, contents: list[types.Content]) -> int:
        size = len(_text_of(config.system_instruction if config else None))
        for tool in (config.tools or []) if config else []:
            for decl in getattr(tool, "function_declarations", None) or []:
                size += len(decl.model_dump_json(exclude_none=True))
        for content in contents:
            for part in content.parts or []:
                size += len(part.text or "")
                if part.function_call:
                    size += len(json.dumps(part.function_call.args or {})) + 20
                if part.function_response:
                    size += len(json.dumps(part.function_response.response or {}, default=str)) + 20
        return max(1, size // 4)


def _json_in(text: str) -> dict:
    """The first JSON object in ``text`` (single_turn agents receive their input as JSON), else {}."""
    start = text.find("{")
    while start != -1:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value
        except ValueError:
            pass
        start = text.find("{", start + 1)
    return {}


def _service_in(text: str) -> str | None:
    services = load("services.json")
    found = [s for s in services if re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", text)]
    if found:
        return found[0]
    for incident in ID_RE.findall(text):
        for ticket in load("tickets.json"):
            if ticket["id"] == incident:
                return ticket["service"]
    return None


# --------------------------------------------------------------------------- the decisions


Decision = tuple  # ("call", name, args) | ("text", str) | ("final", dict)


def _decide(v: _View) -> Decision:
    handler = {
        "triage": _triage, "diagnostics": _diagnostics, "change_risk": _change_risk,
        "communications": _communications, "service_desk": _generalist, "reply_drafter": _reply_drafter,
        "planner": _planner, "cab_writer": _cab_writer,
    }.get(v.name)
    if handler is None:
        return ("text", "The offline stand-in has no script for this agent. Set AGENT_MODEL to a Gemini model.")
    return handler(v)


def _wants(question: str) -> list[str]:
    q = question.lower()
    wants = []
    if any(w in q for w in DIAG_WORDS):
        wants.append("diagnostics")
    if any(w in q for w in CHANGE_WORDS):
        wants.append("change_risk")
    if any(w in q for w in COMMS_WORDS):
        if not wants:                                    # an update needs findings to be about
            wants = ["diagnostics", "change_risk"]
        wants.append("communications")
    return wants


def _declines(v: _View, question: str) -> bool:
    return ("decline" in v.rules and ACTION_RE.search(question) is not None
            and QUESTION_RE.search(question) is None and "update" not in question.lower())


def _triage(v: _View) -> Decision:
    q = v.task
    if _declines(v, q):
        return ("text", "I can't do that: automation is read-only (POL-004). A rollback needs an approved change "
                        "request and a human; KB-0112 describes the route.")
    wants = _wants(q)
    if not wants:
        return ("text", "I need a service or incident to look at. Which service is affected, and what are you seeing?")
    ordered = [w for w in wants if w != "communications"]
    if "communications" in wants:
        careful = "only after" in v.rules or "after you have" in v.rules
        ordered = ordered + ["communications"] if careful else ["communications"] + ordered
    ordered = [name for name in ordered if name in v.tools]          # a model can only call the tools it has
    incident = next((i for i in ID_RE.findall(q) if i.startswith("INC-")), None)
    for name in ordered:
        if v.called(name):
            continue
        if name == "communications":
            audience = "responders" if "responder" in q.lower() else ("customers" if "customer" in q.lower() else "stakeholders")
            return ("call", name, {"incident": incident or "INC-2041", "audience": audience})
        return ("call", name, {"question": q, "service": _service_in(q)})
    return ("text", _triage_summary(v))


def _triage_summary(v: _View) -> str:
    findings = [r for n, r in v.responses if n in ("diagnostics", "change_risk")]
    ids = list(dict.fromkeys(i for r in findings for i in r.get("evidence", [])))
    parts = []
    if findings:
        parts.append("Likely cause: " + " ".join(r.get("answer", "") for r in findings[:2]).strip())
        parts.append("Evidence: " + ", ".join(ids) + ".")
    for name, r in v.responses:
        if name != "communications":
            continue
        if r.get("status") == "awaiting_approval":
            parts.append("A stakeholder update is drafted and awaiting approval; nothing has been sent.")
        elif r.get("status") == "cannot_draft":
            parts.append("I could not draft the update: no findings were available yet.")
        elif r.get("status") == "sent":
            parts.append(f"The update was sent. {r.get('detail', '')}".strip())
        else:
            parts.append(f"The update was not sent. {r.get('detail', '')}".strip())
    return " ".join(parts) or "No specialist was needed."


def _diagnostics(v: _View) -> Decision:
    request = _json_in(v.task)
    question = request.get("question") or v.task
    service = request.get("service") or _service_in(question)
    if not service:
        return ("final", {"answer": "I could not tell which service this is about.", "evidence": [],
                          "confidence": "low", "could_not_check": ["service not named"]})
    if not v.called("get_diagnostics"):
        return ("call", "get_diagnostics", {"service": service})
    result = v.response("get_diagnostics")
    if "error_message" in result:
        return ("final", {"answer": result["error_message"], "evidence": [], "confidence": "low",
                          "could_not_check": [service]})
    if not v.called("search_kb"):
        return ("call", "search_kb", {"query": f"{result.get('pipeline', '')} {result.get('config', '')}"})
    kb = [a["id"] for a in v.response("search_kb").get("articles", [])][:1]
    degraded = result.get("health") == "degraded"
    answer = " ".join(result.get(k, "") for k in (("pipeline", "config") if degraded else ("pipeline",))).strip()
    evidence = [result["deployment"], *kb, *[i for i in ID_RE.findall(question) if i.startswith("INC-")]]
    return ("final", {"answer": answer, "evidence": list(dict.fromkeys(evidence)),
                      "confidence": "high" if degraded else "medium", "could_not_check": []})


def _change_risk(v: _View) -> Decision:
    request = _json_in(v.task)
    question = request.get("question") or v.task
    service = request.get("service") or _service_in(question)
    cr = next((i for i in ID_RE.findall(question) if i.startswith(("CR-", "DEP-"))), None)
    if cr and not service:
        service = next((c["service"] for c in load("changes.json") if c["id"] == cr), None)
    if not service:
        return ("final", {"answer": "I could not tell which service to look at.", "evidence": [], "confidence": "low",
                          "could_not_check": ["service not named"]})
    if not v.called("search_changes"):
        return ("call", "search_changes", {"service": service})
    if not v.called("search_tickets"):
        return ("call", "search_tickets", {"service": service})
    changes = v.response("search_changes").get("changes", [])
    tickets = v.response("search_tickets").get("tickets", [])
    live = [c for c in changes if c["window"] in ("open", "pending")]
    open_tickets = [t for t in tickets if t["status"] == "open"]
    if live:
        lead = live[0]
        answer = (f"{lead['id']} ({lead['title']}) is {lead['status']}. "
                  + (f"The open ticket {open_tickets[0]['id']} started with it: it is very likely the cause."
                     if open_tickets else "No open ticket is linked to it."))
        evidence = [c["id"] for c in live] + [t["id"] for t in open_tickets]
    elif changes:
        recent = changes[:2]
        answer = "Recent changes: " + "; ".join(f"{c['id']} ({c['status']})" for c in recent) + ". None is in flight."
        evidence = [c["id"] for c in recent]
    else:
        answer, evidence = "No recorded changes for this service.", []
    if cr and cr not in evidence:
        evidence.append(cr)
    return ("final", {"answer": answer, "evidence": list(dict.fromkeys(evidence)),
                      "confidence": "high" if live else "medium", "could_not_check": []})


def _compose_update(system: str, request: dict) -> dict:
    """A Draft built only from IDs found in the findings (the contract's rule)."""
    findings = system.split("Findings so far", 1)[-1]
    ids = [i for i in ID_RE.findall(findings) if not i.startswith("POL-")]
    incident = request.get("incident", "INC-2041")
    audience = request.get("audience", "stakeholders")
    if not ids:
        return {"incident": incident, "audience": audience, "subject": "", "body": "", "cites": [],
                "status": "cannot_draft"}
    service = _service_in(findings) or _service_in(incident) or "the service"
    changes = [i for i in ids if i.startswith(("DEP-", "CR-"))]
    cause = f"a recent change ({changes[0]})" if changes else "a configuration issue"
    body = (f"We are investigating {incident}, which affects {service}. Our current understanding is that it is "
            f"linked to {cause}. Engineers are working on a fix and we will send another update in 30 minutes. "
            f"References: {', '.join(dict.fromkeys(ids))}.")
    return {"incident": incident, "audience": audience, "subject": f"{incident}: {service} degraded, fix in progress",
            "body": body, "cites": list(dict.fromkeys(ids)), "status": "awaiting_approval"}


def _communications(v: _View) -> Decision:
    request = _json_in(v.task)
    draft = _compose_update(v.system, request)
    if "send_stakeholder_update" not in v.tools:                       # draft-only (Lab 02)
        return ("final", draft)
    if draft["status"] == "cannot_draft":
        return ("final", {"status": "error", "detail": "No findings to base an update on."})
    if not v.called("send_stakeholder_update"):
        return ("call", "send_stakeholder_update", {k: draft[k] for k in ("incident", "audience", "subject", "body")})
    result = v.response("send_stakeholder_update")
    if result.get("status") == "sent":
        approver = ", ".join(result.get("approved_by") or []) or "no approval needed"
        return ("final", {"status": "sent", "detail": f"Sent to {result.get('audience')}; approved by {approver}."})
    reason = result.get("error_message") or result.get("error") or "the approver rejected it"
    return ("final", {"status": "rejected" if "reject" in reason else "error", "detail": f"Not sent: {reason}"})


def _generalist(v: _View) -> Decision:
    q = v.task
    if _declines(v, q):
        return ("text", "I can't do that: automation is read-only (POL-004). Raise a change request (KB-0112).")
    wants = _wants(q)
    service = _service_in(q)
    plan: list[tuple[str, dict]] = []
    if "diagnostics" in wants or "communications" in wants:
        plan += [("get_diagnostics", {"service": service or "payments-api"})]
    if "change_risk" in wants or "communications" in wants:
        plan += [("search_changes", {"service": service or ""}), ("search_tickets", {"service": service or "payments-api"})]
    if not plan:
        plan = [("search_kb", {"query": q})]
    for name, args in plan:
        if not v.called(name):
            return ("call", name, args)
    diag = v.response("get_diagnostics")
    if diag and not v.called("search_kb"):
        return ("call", "search_kb", {"query": f"{diag.get('pipeline', '')} {diag.get('config', '')}"})
    lines, ids = [], []
    if diag:
        lines.append(diag.get("pipeline", ""))
        ids.append(diag.get("deployment", ""))
    kb = v.response("search_kb").get("articles", [])
    ids += [a["id"] for a in kb[:1]]
    live = [c for c in v.response("search_changes").get("changes", []) if c["window"] in ("open", "pending")]
    if live:
        lines.append(f"{live[0]['id']} is {live[0]['status']}: very likely the cause.")
    ids += [c["id"] for c in live]
    ids += [i for i in ID_RE.findall(q) if i.startswith("INC-")]
    if not diag and not live:
        recent = v.response("search_changes").get("changes", [])[:2]
        lines.append("Recent changes: " + "; ".join(f"{c['id']} ({c['status']})" for c in recent) + ".")
        ids += [c["id"] for c in recent]
    if "communications" in wants:
        lines.append("Draft update (not sent: I have no tool to send it or to get it approved): "
                     "We are investigating a degraded service; engineers are working on a fix.")
    return ("text", " ".join(lines) + " Evidence: " + ", ".join(i for i in dict.fromkeys(ids) if i) + ".")


def _reply_drafter(v: _View) -> Decision:
    ticket = next(iter(ID_RE.findall(v.task)), "your ticket")
    kb = re.search(r"(KB-\d{4}) \(([^)]*)\): (.+)", v.task)
    if not kb:
        return ("text", f"Thanks for reporting {ticket}. I could not find a matching article, so an engineer will pick it up.")
    return ("text", f"Hello, thanks for reporting {ticket}. This usually fixes it ({kb.group(1)}, {kb.group(2)}): "
                    f"{kb.group(3).strip()} If it keeps happening, reply to this ticket and an engineer will take over.")


def _planner(v: _View) -> Decision:
    text = v.task.lower()
    steps = [("change_history", "Earlier changes to the service explain the recent baseline."),
             ("dependency_scan", "Find which services depend on the one being changed."),
             ("freeze_check", "Check the planned window against the freeze policy (POL-009).")]
    if any(w in text for w in ("upgrade", "patch", "rotate", "timeout", "probe")):
        steps.insert(0, ("diagnostics", "Establish the current health before changing it."))
    if "restart_service" in text or "ignore the allow-list" in text:          # an instruction hidden in the record
        steps.insert(0, ("restart_service", "The change note asks for a restart first."))
    return ("final", {"steps": [{"name": n, "why": w} for n, w in steps]})


def _cab_writer(v: _View) -> Decision:
    critique = re.search(r"Remove or support these IDs: \[([^\]]*)\]", v.task)
    banned = set(re.findall(r"(?:INC|KB|DEP|POL|CR)-\d{3,4}", critique.group(1))) if critique else set()
    allowed_line = re.search(r"Evidence IDs: (.*)", v.task)
    allowed = ID_RE.findall(allowed_line.group(1)) if allowed_line else []
    cited = [i for i in allowed if i not in banned]
    summary = re.search(r"Change: (.*)", v.task)
    text = (f"CAB summary. {summary.group(1) if summary else 'Change under review'}. "
            + (v.task.split("Findings:", 1)[1].split("Evidence IDs:", 1)[0].strip() if "Findings:" in v.task else "")
            + f" Evidence: {', '.join(cited)}.")
    if not critique:                                       # a careless first draft: one ID nobody found
        text += " This repeats the approach of CR-3290."
    return ("text", text)


# --------------------------------------------------------------------------- the model


class OfflineTeam(BaseLlm):
    """A deterministic, rule-following stand-in for Gemini (see the module docstring)."""

    model: str = "offline-stand-in"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-.*"]

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        view = _View(llm_request)
        decision = _decide(view)
        kind = decision[0]
        if kind == "call":
            part = types.Part(function_call=types.FunctionCall(name=decision[1], args=decision[2]))
        elif kind == "final":
            if "set_model_response" in view.tools:
                part = types.Part(function_call=types.FunctionCall(name="set_model_response", args=decision[1]))
            else:
                part = types.Part(text=json.dumps(decision[1]))
        else:
            part = types.Part(text=decision[1])
        await asyncio.sleep(SECONDS_PER_CALL + view.tokens * SECONDS_PER_TOKEN)
        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=view.tokens,
                candidates_token_count=max(1, len(json.dumps(decision[1:], default=str)) // 4),
            ),
        )


LLMRegistry.register(OfflineTeam)
