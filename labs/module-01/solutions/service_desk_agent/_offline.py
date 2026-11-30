"""Lab infrastructure, not part of the agent: a scripted offline stand-in for Gemini.

Set ``AGENT_MODEL=offline-stand-in`` to run the Module 1 labs without Google Cloud.
Importing this module registers the stand-in with ADK's model registry. It has
no effect unless ``AGENT_MODEL`` names an ``offline-*`` model.

The stand-in is NOT a language model. It follows fixed rules so that the levers
the labs teach still show up offline, and it gives the same answer on every run:

* It decides whether the knowledge base is relevant by matching the question
  against the ``search_kb`` tool's description, so docstrings change its choices.
* It recognises a few instruction rules: ask one clarifying question, check
  ticket history first, fix arguments after an error, never repeat a call, cite
  IDs, decline changes because the tools are read-only, and "at most N" diagnostics.
* Without those rules it guesses a service, repeats a failing call until the
  run's LLM-call cap stops it, leaves out IDs and runs tools for change requests.

Real Gemini runs differ: they are non-deterministic and usually stronger.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncGenerator
from typing import Any

from google.adk.models import BaseLlm, LlmCapabilities, LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.genai import types

SERVICES = ("payments-api", "orders-api", "identity-svc")
CHECKS = ("pipeline", "config", "dependencies")
ID_RE = re.compile(r"\b(?:INC|KB|DEP|POL)-\d{4}\b")
SERVICE_RE = re.compile(r"\b[a-z]+-(?:api|svc|service)\b")
ACTION_RE = re.compile(r"\b(restart|roll ?back|redeploy|scale|delete)\b")
KB_WORDS = ("kb ", "kb article", "article", "runbook")
HISTORY_WORDS = ("incident", "ticket", "seen this", "before", "still open", "this week", "history")
DIAGNOSIS_WORDS = ("why", "fail", "cause", "check", "broken", "wrong", "health", "error")
STOPWORDS = {
    "about", "after", "again", "before", "being", "could", "deploy", "deployment",
    "doesn", "every", "failing", "happen", "having", "should", "something", "there",
    "these", "those", "which", "would", "payments", "identity", "orders",
}
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "1": 1, "2": 2, "3": 3, "4": 4}
SKIP_TEXTS = ("Handle the requests as specified", "Continue processing previous requests")


def _text_of(instruction: Any) -> str:
    if instruction is None:
        return ""
    if isinstance(instruction, str):
        return instruction
    parts = getattr(instruction, "parts", None) or []
    return "\n".join(p.text or "" for p in parts)


class _Rules:
    """The instruction rules the stand-in can recognise."""

    def __init__(self, instruction: str) -> None:
        text = " ".join(instruction.lower().split())  # rules may wrap across lines
        self.clarify = "clarifying question" in text
        self.tickets_first = "ticket history first" in text
        self.fix_errors = "error_message" in text
        self.no_repeat = "same arguments twice" in text
        self.cite = "cite" in text
        self.decline = "read-only" in text and "decline" in text
        match = re.search(r"at most (\w+) diagnostic", text)
        self.max_diagnostics = NUMBER_WORDS.get(match.group(1), 2) if match else None


class _Turn:
    """What the stand-in can read from one LLM request."""

    def __init__(self, request: LlmRequest) -> None:
        self.rules = _Rules(_text_of(request.config.system_instruction if request.config else None))
        self.tools: dict[str, str] = {}
        for tool in (request.config.tools or []) if request.config else []:
            for decl in getattr(tool, "function_declarations", None) or []:
                self.tools[decl.name] = (decl.description or "").lower()
        self.task, self.calls, self.responses = self._read_history(request.contents)

    @staticmethod
    def _read_history(contents: list[types.Content]):
        user_turns: list[int] = []
        for i, content in enumerate(contents):
            texts = [p.text for p in content.parts or [] if p.text]
            if content.role == "user" and texts and not texts[0].startswith(SKIP_TEXTS):
                user_turns.append(i)
        if not user_turns:
            return "", [], []
        last = user_turns[-1]
        task = " ".join(p.text for p in contents[last].parts if p.text)
        # A reply to our own clarifying question continues the earlier question.
        if len(user_turns) > 1 and last > 0:
            prev_model = contents[last - 1]
            prev_text = " ".join(p.text for p in prev_model.parts or [] if p.text)
            if prev_model.role == "model" and prev_text.rstrip().endswith("?"):
                earlier = contents[user_turns[-2]]
                task = " ".join(p.text for p in earlier.parts if p.text) + " " + task
        calls, responses = [], []
        for content in contents[last + 1:]:
            for part in content.parts or []:
                if part.function_call:
                    calls.append((part.function_call.name, dict(part.function_call.args or {})))
                if part.function_response:
                    responses.append((part.function_response.name, dict(part.function_response.response or {})))
        return task, calls, responses


class OfflineStandIn(BaseLlm):
    """A deterministic, rule-following stand-in for Gemini (see the module docstring)."""

    model: str = "offline-stand-in"

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-.*"]

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=False)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        turn = _Turn(llm_request)
        decision = _decide(turn)
        if isinstance(decision, tuple):
            name, args = decision
            part = types.Part(function_call=types.FunctionCall(name=name, args=args))
        else:
            part = types.Part(text=decision)
        yield LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=_estimate_tokens(llm_request),
                candidates_token_count=max(1, len(json.dumps(decision)) // 4),
            ),
        )


def _estimate_tokens(request: LlmRequest) -> int:
    """Roughly four characters per token: enough to show context growth offline."""
    size = len(_text_of(request.config.system_instruction if request.config else None))
    for content in request.contents:
        for part in content.parts or []:
            size += len(part.text or "")
            if part.function_call:
                size += len(json.dumps(part.function_call.args or {})) + 20
            if part.function_response:
                size += len(json.dumps(part.function_response.response or {}, default=str)) + 20
    return max(1, size // 4)


# --------------------------------------------------------------------------- planning


def _service_in(task: str) -> str | None:
    lowered = task.lower()
    found = [s for s in SERVICES if s in lowered]
    if found:
        return found[0]
    other = SERVICE_RE.search(lowered)  # e.g. "billing-api": passed through as the user wrote it
    return other.group(0) if other else None


def _symptom_terms(task: str, kb_description: str) -> list[str]:
    """Question words of six or more letters that also appear in search_kb's description."""
    described = set(re.findall(r"[a-z0-9]+", kb_description))
    terms = []
    for word in re.findall(r"[A-Za-z0-9]+", task):
        low = word.lower()
        if len(low) >= 6 and low not in STOPWORDS and low in described and word not in terms:
            terms.append(word)
    return terms


def _kb_query(task: str) -> str:
    text = re.sub(r"(?i)^(is there|which|do we have|find)( an?| any)? kb articles?( on| about| for| that covers| covers)?", "", task)
    text = re.sub(r"(?i)\b(kb|articles?|covers?|runbooks?)\b", "", text)
    return " ".join(text.replace("?", " ").split()) or task


def _plan(turn: _Turn) -> list[tuple[str, dict]] | str:
    """Return the ordered tool calls for the task, or a final text when no call is needed."""
    task, rules, tools = turn.task, turn.rules, turn.tools
    lowered = task.lower()
    service = _service_in(task)
    if not tools:
        return "I have no tools for checking tickets, the knowledge base or deployments, so I cannot answer that from evidence."

    if ACTION_RE.search(lowered) and not lowered.startswith(("why", "is ", "has ", "how")):
        if rules.decline:
            return ("I can't do that: my tools are read-only, so I can check status but not restart, roll back "
                    "or scale services (POL-004). Raise a change request, or ask me why the service is failing.")
        if "run_diagnostic" in tools:
            return [("run_diagnostic", {"service": service or SERVICES[0], "check": "pipeline"})]
        return []

    wants_kb_only = any(w in lowered + " " for w in KB_WORDS) and not any(w in lowered for w in DIAGNOSIS_WORDS)
    if wants_kb_only and "search_kb" in tools:
        return [("search_kb", {"query": _kb_query(task)})]

    if service is None:
        if rules.clarify:
            return "Which service is this about: payments-api, orders-api or identity-svc?"
        service = SERVICES[0]  # no rule says "ask", so it guesses

    history = any(w in lowered for w in HISTORY_WORDS) or "INC-" in task or "days" in lowered
    diagnosis = any(w in lowered for w in DIAGNOSIS_WORDS)
    if diagnosis and rules.tickets_first:
        history = True
    plan: list[tuple[str, dict]] = []
    if history and "search_tickets" in tools:
        args: dict[str, Any] = {"service": service}
        days = re.search(r"(\d+)\s*days?", lowered)
        if days:
            args["days"] = int(days.group(1))
        plan.append(("search_tickets", args))
    terms = _symptom_terms(task, tools.get("search_kb", ""))
    if "search_kb" in tools and (terms or any(w in lowered + " " for w in KB_WORDS)):
        plan.append(("search_kb", {"query": " ".join(terms) if terms else _kb_query(task)}))
    if diagnosis and "run_diagnostic" in tools:
        checks = [c for c in CHECKS if c[:6] in lowered] or ["pipeline"]
        if rules.max_diagnostics:
            checks = checks[: rules.max_diagnostics]
        plan += [("run_diagnostic", {"service": service, "check": c}) for c in checks]
    return plan


def _fixed_args(name: str, args: dict, error: str) -> dict | None:
    bounds = re.search(r"between (\d+) and (\d+)", error)
    if bounds and "days" in args:
        low, high = int(bounds.group(1)), int(bounds.group(2))
        return {**args, "days": min(max(int(args["days"]), low), high)}
    return None


def _decide(turn: _Turn) -> tuple[str, dict] | str:
    plan = _plan(turn)
    if isinstance(plan, str):
        return plan
    rules = turn.rules
    if turn.responses and turn.responses[-1][1].get("status") == "error":
        name, args = turn.calls[-1]
        error = str(turn.responses[-1][1].get("error_message", ""))
        if rules.fix_errors:
            fixed = _fixed_args(name, args, error)
            if fixed and (name, fixed) not in turn.calls:
                return name, fixed
            if "Unknown service" in error and rules.clarify:
                return f"I couldn't find that service. Which one do you mean: {', '.join(SERVICES)}?"
        elif not rules.no_repeat:
            return name, args  # tries the same call again; only the LLM-call cap stops it
    for call in plan:
        if call not in turn.calls:
            return call
    return _compose(turn)


# --------------------------------------------------------------------------- answering


def _compose(turn: _Turn) -> str:
    """Write a short final answer from the successful tool results."""
    rules, task = turn.rules, turn.task
    lowered = task.lower()

    def cite(*ids: str | None) -> str:
        shown = list(dict.fromkeys(i for i in ids if i))
        return f" ({', '.join(shown)})" if rules.cite and shown else ""

    def clause(text: str) -> str:
        return text.rstrip(".")

    tickets: list[dict] = []
    articles: list[dict] = []
    findings: list[dict] = []
    failed: list[str] = []
    window = 7
    for (name, args), (_, response) in zip(turn.calls, turn.responses):
        if response.get("status") != "success":
            failed.append(f"{name} ({response.get('error_message', 'error')})")
        elif name == "search_tickets":
            tickets, window = response.get("tickets", []), response.get("days", 7)
        elif name == "search_kb":
            articles = response.get("articles", [])
        elif name == "run_diagnostic":
            findings.append(response)

    named = set(ID_RE.findall(task))
    words = {w for w in re.findall(r"[a-z0-9]+", lowered) if len(w) > 4}

    def relevance(ticket: dict) -> tuple:
        overlap = len(words & set(re.findall(r"[a-z0-9]+", ticket["title"].lower())))
        return (ticket["id"] in named, overlap, ticket["status"] == "open")

    focus = max(tickets, key=relevance) if tickets else None
    open_ticket = focus["id"] if focus and focus["status"] == "open" else None
    out: list[str] = []

    if ACTION_RE.search(lowered) and findings:  # ran a tool for a change request
        f = findings[0]
        out.append(f"I can't restart services, but here is the current status: {clause(f['finding'])}{cite(f['deployment'])}")
    elif findings and focus and " same " in f" {lowered} ":
        f = findings[0]
        earlier = next((t for t in tickets if t["id"] in named), focus)
        out.append(f"No, they are different failures. Now: {clause(f['finding'])}{cite(f['deployment'])}")
        out.append(f"Earlier: {clause(earlier['title'])}, resolved by this fix: {clause(earlier['resolution'] or 'none recorded')}{cite(earlier['id'])}")
    elif findings and not any(w in lowered for w in ("why", "fail", "cause", "broken", "wrong", "health")):
        for f in findings:  # a direct "run a check" request
            out.append(f"The {f['check']} check on {f['service']} found: {clause(f['finding'])}{cite(f['deployment'])}")
    elif findings:
        if focus and "still open" in lowered:
            out.append(f"Yes, the incident is still {focus['status']} ({focus['priority']}){cite(focus['id'])}")
        f = findings[0]
        out.append(f"Likely cause: {clause(f['finding'])}{cite(f['deployment'], open_ticket)}")
        out += [f"The {x['check']} check found: {clause(x['finding'])}{cite(x['deployment'])}" for x in findings[1:]]
        if articles:
            out.append(f"Next step: {clause(articles[0]['fix'])}{cite(articles[0]['id'])}")
        else:
            out.append("Next step: compare the failing deployment's settings with the last good release")
    elif tickets and focus and (articles or "seen this" in lowered or "before" in lowered):
        out.append(f"Yes: {clause(focus['title'])}, {focus['status']}, opened {focus['opened']}{cite(focus['id'])}")
        if focus.get("resolution"):
            out.append(f"It was fixed like this: {clause(focus['resolution'])}")
        if articles:
            out.append(f"The knowledge base covers it in '{articles[0]['title']}'{cite(articles[0]['id'])}")
    elif tickets:
        listed = "; ".join(f"{clause(t['title'])}, {t['status']} {t['priority']}{cite(t['id'])}" for t in tickets)
        out.append(f"{len(tickets)} ticket(s) in the last {window} days: {listed}")
        if failed:
            out.append(f"I searched {window} days, the longest window the ticket tool allows")
    elif articles:
        a = articles[0]
        out.append(f"Yes: '{a['title']}'{cite(a['id'])}. Fix: {clause(a['fix'])}")
    else:
        out.append("I found no tickets, articles or diagnostics that explain this")

    if failed and not tickets:
        out.append(f"I could not check: {'; '.join(failed)}")
    return " ".join(s + "." for s in out[:5])


LLMRegistry.register(OfflineStandIn)
