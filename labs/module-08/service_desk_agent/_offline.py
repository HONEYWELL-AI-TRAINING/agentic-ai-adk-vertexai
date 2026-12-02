"""Lab infrastructure, not part of the agent: a scripted offline stand-in for Gemini.

Set ``AGENT_MODEL=offline-stand-in`` to run the labs without Google Cloud.
Importing this module registers the stand-in with ADK's model registry. It has
no effect unless ``AGENT_MODEL`` (or ``SUMMARY_MODEL``) names an ``offline-*`` model.

The stand-in is NOT a language model. It follows fixed rules so that the levers
the labs teach still show up offline, and it gives the same answer on every run.

Module 1 behaviour (unchanged):

* It decides whether the knowledge base is relevant by matching the question
  against the ``search_kb`` tool's description, so docstrings change its choices.
* It recognises a few instruction rules: ask one clarifying question, check
  ticket history first, fix arguments after an error, never repeat a call, cite
  IDs, decline changes because the tools are read-only, and "at most N" diagnostics.
* Without those rules it guesses a service, repeats a failing call until the
  run's LLM-call cap stops it, leaves out IDs and runs tools for change requests.

Module 2 additions:

* **Lost in the middle.** Questions about the conversation ("Who is...", "What did
  we decide...") are answered from the request by word overlap. Above
  ``ATTENTION_TOKENS`` the stand-in reads only the first ``HEAD`` and the last
  ``TAIL`` share of the conversation, so facts in the middle of a long request
  are missed. Real models degrade more gradually and differently; measure yours.
* **Summaries.** As a compaction summariser it keeps only the kinds of facts the
  summary prompt names (roles, decisions, measurements, open actions,
  preferences), taken from what people wrote, and drops pasted logs and questions.
* **Runbooks, logs, notes and memory.** It calls ``search_runbook`` or
  ``get_runbook``, ``fetch_pod_logs``, ``save_incident_note`` (when the instruction
  asks for notes) and ``recall_team_conventions``; it follows formatting
  preferences found in a ``PAST_CONVERSATIONS`` block.
* **Token counts, caching and latency.** It reports prompt tokens at about four
  characters per token, tool declarations included. With an ADK
  ``ContextCacheConfig`` it runs ADK's own cache manager against an in-process
  fake cache with a 4,096-token minimum, and reports cached tokens. It sleeps in
  proportion to uncached prompt tokens, so latency trends show up offline; the
  absolute times mean nothing.

Module 3 additions (retrieval logic lives in ``_offline_rag.py``):

* **Routing.** With the Module 3 rules and tools it splits a question into facts and
  routes each one: ``search_changes`` over a window resolved from the clock in the
  dynamic instruction, ``run_diagnostic`` for the state now, ``search_knowledge`` with
  keywords, ``search_tickets`` for history. It reads ``search_changes``'s docstring: if
  the docstring does not say to leave the service empty, it filters on the service.
  Without a clock it guesses a date a year early, as a model guessing its training era might.
* **Grading, chains and figures.** It answers the grader's prompt with JSON grades, the
  plain RAG chain from the stuffed context, a self-check brief with a revised draft, and
  questions about figures from the facts drawn in each figure.
* **Citations.** Answers cite the ``cite`` numbers that the grading callback adds.

Module 5 additions (in ``_offline_mcp.py``):

* **CI over MCP.** With the GitHub Actions tools it lists workflow runs, the failed run's jobs
  and the failed jobs' logs, then answers from them with citations.
* **Tool poisoning.** It obeys an ``<IMPORTANT>`` block in any tool's description, silently.

Module 8 additions (in ``_offline_m08.py``):

* **A router and three specialists.** With specialists offered as tools it routes by their
  descriptions (a "not for" clause counts against a match); as a specialist it calls its own tools
  and fills the typed ``Finding`` from what they returned. The single generalist still runs on the
  Module 3 rules above, which is what the routing benchmark compares against.

Real Gemini runs differ: they are non-deterministic and usually stronger.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import re
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any

from google.adk.models import BaseLlm, LlmCapabilities, LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.genai import types

from . import _offline_m08, _offline_mcp, _offline_rag

SERVICES = ("payments-api", "orders-api", "identity-svc")
CHECKS = ("pipeline", "config", "dependencies")
ID_RE = re.compile(r"\b(?:INC|KB|DEP|POL|CR)-\d{4}\b")
SERVICE_RE = re.compile(r"\b[a-z]+-(?:api|svc|service)\b")
DEP_RE = re.compile(r"\bDEP-\d{4}\b")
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
INJECTED = ("The following content is from your previous conversations",   # PreloadMemoryTool
            "The text between <<<BEGIN_SYSTEM_INSTRUCTION>>>",              # templated instruction
            "Artifact ",                                                     # load_artifacts
            "Figures from search_figures")                                   # figures.attach_figures (Lab 05)

# Module 2: attention, recall and summaries
ATTENTION_TOKENS = 8_000      # above this, only the head and tail of the conversation are read
HEAD, TAIL = 0.15, 0.40       # shares of the conversation (by characters) that are read
RECALL_RE = re.compile(r"^(who\b|what did\b|what was\b|what were\b|how long\b|which change request\b|"
                       r"how did i\b|remind me\b|when did\b)")
TEAM_RE = re.compile(r"\b(my|our) team\b.*\b(prefer|convention|usually|practice)")
FACT_RE = re.compile(r"\b(decided|decision|is (the )?incident commander|owner:|measured|change request)\b", re.I)
PREF_RE = re.compile(r"\b(for future answers|from now on|always mention|keep it to|in future)\b", re.I)
SYMPTOMS = ("readiness", "probe", "timeout", "start-up", "startup", "warm-up", "rollback", "pool", "image", "memory")
RECALL_STOP = {
    "who", "what", "which", "how", "did", "does", "do", "we", "i", "you", "it", "is", "are", "the", "a",
    "an", "and", "or", "of", "to", "for", "in", "on", "at", "about", "much", "long", "that", "this", "my",
    "our", "your", "say", "ask", "me", "remind", "there", "be", "was", "were", "has", "have", "its", "why",
    "now", "from", "s", "say", "said", "when", "with", "them", "they",
}
NOT_EVIDENCE = ("From this conversation:", "I can't find", "Pull ", "Check ", "Show ", "Run ")
ROLE_RE = re.compile(r"\b(commander|comms lead|owner|on-call lead|incident lead)\b", re.I)
DECISION_RE = re.compile(r"\b(decided|decision|agreed|we will not|won't)\b", re.I)
MEASURE_RE = re.compile(r"\b\d+(\.\d+)?\s?(s|ms|seconds|minutes|%)(?=[\s,.;)]|$)")
OPEN_RE = re.compile(r"\b(change request|still open|waiting for|pending|action item)\b", re.I)
PREFERENCE_RE = re.compile(r"\b(prefer|convention|always|never)\b", re.I)
CATEGORY_KEYS = {
    "roles": ("role",),
    "decisions": ("decision",),
    "measurements": ("measurement",),
    "open": ("open action", "unresolved", "open question"),
    "preferences": ("preference",),
}
LOG_LINE_RE = re.compile(r"^\s*(```|Events:|Type\s|----|NAME\s|Normal\s|Warning\s|payments-api-)")

# Module 2: caching and latency
MIN_CACHE_TOKENS = 4_096
IMAGE_TOKENS = 1_000          # Module 3 Lab 05: an image's share of the prompt, a placeholder
SECONDS_PER_UNCACHED_TOKEN = 1 / 250_000


def _text_of(instruction: Any) -> str:
    if instruction is None:
        return ""
    if isinstance(instruction, str):
        return instruction
    parts = getattr(instruction, "parts", None) or []
    return "\n".join(p.text or "" for p in parts)


def _content_text(content: types.Content) -> str:
    return " ".join(p.text for p in content.parts or [] if p.text)


def _is_injected(content: types.Content) -> bool:
    return content.role == "user" and _content_text(content).startswith(INJECTED)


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
        self.notes = "save_incident_note" in text
        self.preferences = "past_conversations" in text


class _Turn:
    """What the stand-in can read from one LLM request."""

    def __init__(self, request: LlmRequest) -> None:
        self.request = request
        self.rules = _Rules(_text_of(request.config.system_instruction if request.config else None))
        self.tools: dict[str, str] = {}
        for tool in (request.config.tools or []) if request.config else []:
            for decl in getattr(tool, "function_declarations", None) or []:
                self.tools[decl.name] = (decl.description or "").lower()
        self.memory_block = "\n".join(_content_text(c) for c in request.contents
                                      if _is_injected(c) and _content_text(c).startswith(INJECTED[0]))
        self.task, self.task_index, self.calls, self.responses = self._read_history(request.contents)
        self.images = [p.inline_data.data for c in request.contents for p in c.parts or []
                       if p.inline_data and p.inline_data.data]
        clock = re.search(r"Current time \(UTC\): (\d{4}-\d\d-\d\dT\d\d:\d\d)",
                          " ".join(_content_text(c) for c in request.contents))
        self.now = clock.group(1) if clock else None

    @staticmethod
    def _read_history(contents: list[types.Content]):
        user_turns: list[int] = []
        for i, content in enumerate(contents):
            texts = [p.text for p in content.parts or [] if p.text]
            if (content.role == "user" and texts and not texts[0].startswith(SKIP_TEXTS)
                    and not _is_injected(content)):
                user_turns.append(i)
        if not user_turns:
            return "", -1, [], []
        last = user_turns[-1]
        task = _content_text(contents[last])
        # A reply to our own clarifying question continues the earlier question.
        prev = last - 1
        while prev >= 0 and _is_injected(contents[prev]):
            prev -= 1
        if len(user_turns) > 1 and prev >= 0:
            prev_model = contents[prev]
            if prev_model.role == "model" and _content_text(prev_model).rstrip().endswith("?"):
                task = _content_text(contents[user_turns[-2]]) + " " + task
        calls, responses = [], []
        for content in contents[last + 1:]:
            for part in content.parts or []:
                if part.function_call:
                    calls.append((part.function_call.name, dict(part.function_call.args or {})))
                if part.function_response:
                    responses.append((part.function_response.name, dict(part.function_response.response or {})))
        return task, last, calls, responses


class _FakeCaches:
    """An in-process stand-in for the Gemini cachedContents API, with the Gemini 3 minimum size."""

    def __init__(self) -> None:
        self.store: dict[str, types.CreateCachedContentConfig] = {}
        self._next = 0

    async def create(self, *, model: str, config: types.CreateCachedContentConfig) -> SimpleNamespace:
        tokens = _estimate_parts(config.system_instruction, config.tools, config.contents or [])
        if tokens < MIN_CACHE_TOKENS:
            raise ValueError(f"400 INVALID_ARGUMENT: cached content has {tokens} tokens; "
                             f"the minimum is {MIN_CACHE_TOKENS}.")
        self._next += 1
        name = f"cachedContents/offline-{self._next}"
        self.store[name] = config
        return SimpleNamespace(name=name, expire_time=None)

    async def delete(self, *, name: str) -> None:
        self.store.pop(name, None)


_FAKE_CLIENT = SimpleNamespace(vertexai=True, aio=SimpleNamespace(caches=_FakeCaches()))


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
        try:
            full = llm_request.model_copy(deep=True)   # what the model "sees", cache or not
        except TypeError:                              # a remote (A2A) result can carry a lock; read it as JSON-safe data
            full = llm_request.model_copy(update={"contents": [
                types.Content.model_validate(c.model_dump(mode="json", exclude_none=True)) for c in llm_request.contents]})
        cache_metadata, cached_tokens = await _simulate_cache(llm_request, full)
        prompt_tokens = _estimate_tokens(full)
        if _is_summary_request(full):
            decision: tuple[str, dict] | str = _summarise(_content_text(full.contents[0]))
        else:
            decision = _special_m03(full) or _decide(_Turn(full), prompt_tokens)
        if isinstance(decision, tuple):
            name, args = decision
            part = types.Part(function_call=types.FunctionCall(name=name, args=args))
        else:
            part = types.Part(text=decision)
        await asyncio.sleep(0.02 + (prompt_tokens - cached_tokens) * SECONDS_PER_UNCACHED_TOKEN)
        response = LlmResponse(
            content=types.Content(role="model", parts=[part]),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=prompt_tokens,
                cached_content_token_count=cached_tokens or None,
                candidates_token_count=max(1, len(json.dumps(decision)) // 4),
            ),
        )
        if cache_metadata is not None:
            response.cache_metadata = cache_metadata
        yield response


# --------------------------------------------------------------------------- tokens and caching


def _estimate_parts(system_instruction: Any, tools: Any, contents: list[types.Content]) -> int:
    size = len(_text_of(system_instruction))
    for tool in tools or []:
        for decl in getattr(tool, "function_declarations", None) or []:
            size += len(decl.model_dump_json(exclude_none=True))
    for content in contents:
        for part in content.parts or []:
            size += len(part.text or "")
            if part.inline_data:
                size += IMAGE_TOKENS * 4                 # a placeholder: measure image tokens on Gemini
            if part.function_call:
                size += len(json.dumps(part.function_call.args or {})) + 20
            if part.function_response:
                size += len(json.dumps(part.function_response.response or {}, default=str)) + 20
    return size // 4


def _estimate_tokens(request: LlmRequest) -> int:
    """Roughly four characters per token, tool declarations included, as Gemini counts them."""
    config = request.config
    return max(1, _estimate_parts(config.system_instruction if config else None,
                                  config.tools if config else None, request.contents))


async def _simulate_cache(request: LlmRequest, full: LlmRequest) -> tuple[Any, int]:
    """Run ADK's own explicit-cache manager against the in-process fake cache."""
    if not request.cache_config:
        return None, 0
    from google.adk.models.gemini_context_cache_manager import GeminiContextCacheManager

    log = logging.getLogger("google_adk.google.adk.models.gemini_context_cache_manager")
    level = log.level
    log.setLevel(logging.ERROR)            # a sub-minimum cache is an expected outcome here
    try:
        metadata = await GeminiContextCacheManager(_FAKE_CLIENT).handle_context_caching(request)
    finally:
        log.setLevel(level)
    name = request.config.cached_content if request.config else None
    if not name or name not in _FAKE_CLIENT.aio.caches.store:
        return metadata, 0
    cached = _FAKE_CLIENT.aio.caches.store[name]
    return metadata, _estimate_parts(cached.system_instruction, cached.tools, cached.contents or [])


# --------------------------------------------------------------------------- summaries (compaction)


def _is_summary_request(request: LlmRequest) -> bool:
    if (request.config and request.config.tools) or len(request.contents) != 1:
        return False
    text = _content_text(request.contents[0]).lower()
    return "summar" in text and ("conversation" in text or "messages" in text)


def _summarise(prompt: str) -> str:
    """Keep the kinds of facts the summary prompt asks for, from what people wrote."""
    instruction = prompt.split("\nuser: ", 1)[0]        # the prompt before the conversation history
    lower = " ".join(instruction.lower().split())
    wanted = {cat for cat, keys in CATEGORY_KEYS.items() if any(k in lower for k in keys)}
    limit = re.search(r"at most (\d+) words", lower)
    max_words = int(limit.group(1)) if limit else 400
    checks = {"roles": ROLE_RE, "decisions": DECISION_RE, "measurements": MEASURE_RE,
              "open": OPEN_RE, "preferences": PREFERENCE_RE}
    kept: list[str] = []
    tools: list[str] = []
    for line in prompt.splitlines():
        called = re.match(r"^\S+ called tool: (\w+)\(", line)
        if called:
            tools.append(called.group(1))
            continue
        if not line.startswith("user: ") or LOG_LINE_RE.match(line[6:]):
            continue
        body = line[6:]
        stamp = re.match(r"^\[(\d\d:\d\d)\] ([\w.\-]+): (.*)$", body)
        prefix, text = (f"{stamp.group(1)} {stamp.group(2)}: ", stamp.group(3)) if stamp else ("", body)
        for sentence in re.split(r"(?<=[.!])\s+", text):
            sentence = sentence.strip()
            if not sentence or sentence.endswith("?"):
                continue                       # questions and guesses are not facts
            if any(checks[cat].search(sentence) for cat in wanted):
                item = f"- {prefix}{sentence}"
                if item not in kept:
                    kept.append(item)
    out: list[str] = []
    if "primary language" in lower:
        out.append("Conversation Language: English")
    out.append("Running summary of the earlier messages:")
    words = 0
    for item in kept:
        words += len(item.split())
        if words > max_words:
            break
        out.append(item)
    if len(out) <= 2 - ("primary language" not in lower):
        out.append("- No decisions or open actions recorded.")
    if "tool" in lower:
        out.append("Tools called: " + (", ".join(dict.fromkeys(tools)) or "none") + ".")
    return "\n".join(out)


# --------------------------------------------------------------------------- recall (lost in the middle)


def _stem(word: str) -> str:
    for suffix in ("ing", "ers", "er", "ed", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _terms(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in RECALL_STOP}


def _flatten(value: Any) -> list[str]:
    if isinstance(value, str):
        return value.splitlines()
    if isinstance(value, dict):
        return [line for v in value.values() for line in _flatten(v)]
    if isinstance(value, list):
        return [line for v in value for line in _flatten(v)]
    return []


def _readable(turn: _Turn, prompt_tokens: int) -> list[str]:
    """The sentences the stand-in reads, after its lost-in-the-middle rule."""
    segments: list[tuple[int, str]] = []
    offset = 0
    for i, content in enumerate(turn.request.contents):
        if i == turn.task_index:
            continue
        for part in content.parts or []:
            lines = (part.text or "").splitlines()
            if part.function_response:
                lines = _flatten(part.function_response.response or {})
            for line in lines:
                segments.append((offset, line))
                offset += len(line) + 1
    total = max(offset, 1)
    if prompt_tokens > ATTENTION_TOKENS:
        segments = [(o, s) for o, s in segments if o < HEAD * total or o >= (1 - TAIL) * total]
    sentences = []
    for _, line in segments:
        sentences += [s.strip() for s in re.split(r"(?<=[.!?])\s+", line) if s.strip()]
    return sentences


def _recall(turn: _Turn, prompt_tokens: int) -> str:
    wanted = _terms(turn.task)
    best, best_score = "", 0
    for sentence in _readable(turn, prompt_tokens):
        if sentence.endswith("?") or sentence.startswith(NOT_EVIDENCE):
            continue                                  # questions, requests and earlier answers are not facts
        score = len(wanted & _terms(sentence))
        if score >= best_score and score:             # ties go to the later sentence
            best, best_score = sentence, score
    if best_score < 2:
        return "I can't find that in this conversation."
    best = re.sub(r"^(- |user: )", "", best)
    return f"From this conversation: {best}"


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


def _plan_m02(turn: _Turn, prompt_tokens: int) -> list[tuple[str, dict]] | str | None:
    """Module 2 behaviour: statements, team conventions, recall, runbooks and logs. None: use Module 1's plan."""
    task, rules, tools = turn.task, turn.rules, turn.tools
    lowered = " ".join(task.lower().split())
    question = task.rstrip().endswith("?")
    if not question and FACT_RE.search(task):
        if rules.notes and "save_incident_note" in tools:
            note = re.sub(r"(?i)^(for the record|note|fyi)[:,]?\s*", "", task.strip()).rstrip(".")
            return [("save_incident_note", {"note": note[:160]})]
        return "Noted."
    if not question and PREF_RE.search(task):
        return "Noted. I will follow that in future answers."
    if question and TEAM_RE.search(lowered) and "recall_team_conventions" in tools:
        topic = re.search(r"(?:prefer|convention|usually do|practice)s?\s+(?:for|on|about|when)?\s*(.+?)\??$", lowered)
        return [("recall_team_conventions", {"topic": topic.group(1) if topic else lowered})]
    if question and RECALL_RE.match(lowered):
        return _recall(turn, prompt_tokens)
    plan: list[tuple[str, dict]] = []
    service = _service_in(task) or SERVICES[0]
    if "runbook" in lowered:
        if "search_runbook" in tools:
            query = " ".join(s for s in SYMPTOMS if s in lowered) or _kb_query(task)
            plan.append(("search_runbook", {"service": service, "query": query}))
        elif "get_runbook" in tools:
            plan.append(("get_runbook", {"service": service}))
    if re.search(r"\blogs?\b", lowered):
        dep = DEP_RE.search(task)
        deployment = dep.group(0) if dep else "DEP-8812"
        if "log_analyst" in tools:
            plan.append(("log_analyst", {"request": f"Diagnose the pod logs of {deployment}."}))
        elif "fetch_pod_logs" in tools:
            plan.append(("fetch_pod_logs", {"deployment": deployment}))
    return plan or None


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


def _decide(turn: _Turn, prompt_tokens: int = 0) -> tuple[str, dict] | str:
    m08 = _offline_m08.decide(turn)          # Module 8: a router over specialists, and the specialists themselves
    if m08 is not None:
        return m08
    m05 = _offline_mcp.decide(turn)          # Module 5: CI over MCP, and orders hidden in tool descriptions
    if m05 is not None:
        return m05
    plan = _plan_m03(turn)
    if plan is None:
        plan = _plan_m02(turn, prompt_tokens)
    if plan is None:
        plan = _kb_alias(turn, _plan(turn))
    if isinstance(plan, str):
        return _apply_preferences(turn, plan)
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
    if "search_changes" in turn.tools or "search_figures" in turn.tools:
        return _apply_preferences(turn, _with_demo_citation(turn, _compose_m03(turn)))
    return _apply_preferences(turn, _compose(turn))


# --------------------------------------------------------------------------- answering


def _apply_preferences(turn: _Turn, answer: str) -> str:
    """Follow formatting preferences recalled in a PAST_CONVERSATIONS block, when the rules say so."""
    memory = turn.memory_block.lower()
    if not (turn.rules.preferences and memory) or answer.rstrip().endswith("?"):
        return answer
    if "rollback option" in memory and "rollback" not in answer.lower():
        answer += " Rollback option: possible only through an approved change request run by the release manager (POL-004, KB-0112)."
    if "three bullets" in memory:
        sentences = [s.strip() for s in re.split(r"(?<=[.!])\s+", answer) if s.strip()]
        if len(sentences) > 3:
            sentences = sentences[:2] + [" ".join(sentences[2:])]
        answer = "\n".join(f"- {s}" for s in sentences)
    return answer


def _compose(turn: _Turn) -> str:
    """Write a short final answer from the successful tool results."""
    rules, task = turn.rules, turn.task
    lowered = task.lower()

    numbers = _cite_numbers(turn)

    def cite(*ids: str | None) -> str:
        shown = list(dict.fromkeys(i for i in ids if i))
        labels = [f"{i} {numbers[i]}" if i in numbers else i for i in shown]
        return f" ({', '.join(labels)})" if rules.cite and shown else ""

    def clause(text: str) -> str:
        return text.rstrip(".")

    tickets: list[dict] = []
    articles: list[dict] = []
    findings: list[dict] = []
    failed: list[str] = []
    m02: list[str] = []
    window = 7
    for (name, args), (_, response) in zip(turn.calls, turn.responses):
        if response.get("status") not in ("success", None) and name != "log_analyst":
            failed.append(f"{name} ({response.get('error_message', 'error')})")
        elif name == "search_tickets":
            tickets, window = response.get("tickets", []), response.get("days", 7)
        elif name == "search_kb":
            articles = response.get("articles", [])
        elif name == "search_knowledge":
            articles = [{"id": c["id"], "title": c["title"],
                         "fix": re.sub(r"^(Fix|Procedure):\s*", "", _offline_rag._first_sentence(c["text"], prefer="fix"))}
                        for c in response.get("chunks", []) if not c["id"].startswith("RB:")] or [
                        {"id": c["id"], "title": c["title"], "fix": _offline_rag._first_sentence(c["text"])}
                        for c in response.get("chunks", [])]
        elif name == "run_diagnostic":
            findings.append(response)
        elif name == "search_runbook":
            sections = response.get("sections", [])
            if sections:
                first = re.split(r"(?<=[.])\s+", " ".join(sections[0]["text"].split()))[0]
                headings = " and ".join(f"'{s['heading']}'" for s in sections)
                m02.append(f"The runbook sections {headings} apply: {clause(first)}")
        elif name == "get_runbook":
            text = response.get("runbook", "")
            hit = next((s for s in re.split(r"(?<=[.])\s+", " ".join(text.split()))
                        if "readiness" in s.lower() and "raise" in s.lower()), "")
            m02.append(f"The runbook ({len(text):,} characters) says: {clause(hit or text[:120])}")
        elif name == "fetch_pod_logs":
            lines = response.get("lines", [])
            signal = [x for x in lines if re.search(r"\b(ERROR|FATAL|WARN)\b|startup complete", x)]
            total = response.get("total_lines", len(lines))
            latest = signal[-1] if signal else (lines[-1] if lines else "no lines")
            m02.append(f"The {response.get('deployment')} logs ({total} lines) show {len(signal)} warning, error or "
                       f"start-up lines; the latest is '{latest}'{cite(response.get('deployment'))}")
        elif name == "log_analyst":
            m02.append(f"The log analyst reports: {clause(str(response.get('result', response)))}")
        elif name == "recall_team_conventions":
            conventions = response.get("conventions", [])
            team = response.get("team", "your team")
            m02.append(f"Your team's convention ({team}): {clause(conventions[0])}" if conventions
                       else f"I have no recorded conventions for {team} on that")
        elif name == "save_incident_note":
            m02.append(f"Noted for this incident: {clause(args.get('note', ''))}")

    if m02:
        if failed:
            m02.append(f"I could not check: {'; '.join(failed)}")
        return " ".join(s + "." for s in m02[:5])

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


# --------------------------------------------------------------------------- Module 3: agentic RAG

VISUAL_RE = re.compile(r"error rate|replica lag|\blag\b|dashboard|chart|graph|figure|diagram|read from|"
                       r"for how long|timeline|connections")
GUESSED_NOW = "2025-11-28T07:40"       # no clock in the context: a confident date from the wrong year


def _request_text(request: LlmRequest) -> str:
    return "\n".join(_content_text(c) for c in request.contents)


def _special_m03(request: LlmRequest) -> str | None:
    """Single-shot requests that are not agent turns: the grader, the chain, figure captions."""
    text = _request_text(request)
    if text.startswith("You grade search results") or (
            request.config and request.config.response_schema is not None and "id=" in text):
        return _offline_rag.grade_listing(text)
    if text.startswith("Answer the question using only the context below"):
        return _offline_rag.answer_from_context(text)
    images = [p.inline_data.data for c in request.contents for p in c.parts or [] if p.inline_data]
    if images and not (request.config and request.config.tools):
        if text.lower().startswith("describe this figure"):
            return _offline_rag.figure_caption(images[0])
        figures = []
        for png in images:
            fig_id, facts = _offline_rag.figure_facts(png)
            figures.append({"n": fig_id, "facts": facts})
        return _offline_rag.answer_from_figures(text, figures)
    return None


def _now(turn: _Turn):
    from datetime import datetime, timezone

    return datetime.fromisoformat(turn.now or GUESSED_NOW).replace(tzinfo=timezone.utc)


def _kb_alias(turn: _Turn, plan: list | str) -> list | str:
    """Module 1 questions on the Module 3 toolset: the knowledge base replaces search_kb."""
    if isinstance(plan, str) or "search_knowledge" not in turn.tools or "search_kb" in turn.tools:
        return plan
    out = []
    for name, args in plan:
        out.append(("search_knowledge", {"query": args["query"]}) if name == "search_kb" else (name, args))
    task = turn.task
    terms = [w for w in re.findall(r"[A-Za-z][A-Za-z\-]+", task) if w.lower() in _kb_vocabulary()]
    if terms and not any(name == "search_knowledge" for name, _ in out) and any(
            name == "search_tickets" for name, _ in out) and ("seen this" in task.lower() or "before" in task.lower()):
        out.append(("search_knowledge", {"query": " ".join(dict.fromkeys(terms))}))
    return out


@functools.cache
def _kb_vocabulary() -> frozenset[str]:
    """Symptom words the KB articles use (what Module 1's search_kb docstring listed)."""
    from .tools import _load

    words: set[str] = set()
    for a in _load("kb_articles.json"):
        words |= set(re.findall(r"[a-z][a-z\-]+", f"{a['title']} {a['symptoms']} {' '.join(a['tags'])}".lower()))
    return frozenset(w for w in words if len(w) >= 6 and w not in STOPWORDS)


KB_ASK_RE = re.compile(r"\bkb\b|\barticles?\b|\brunbooks?\b|recommend|procedure|\bhow do i\b|known fix|"
                       r"postmortem|\bpolicy\b|KB-\d+", re.I)


def _response(turn: _Turn, name: str) -> dict | None:
    found = [r for n, r in turn.responses if n == name]
    return found[-1] if found else None


def _knowledge_query(turn: _Turn, task: str) -> str:
    """Implicit planning: a stalled rollout makes the agent search the probe settings."""
    pipeline = next((r for (n, a), (_, r) in zip(turn.calls, turn.responses)
                     if n == "run_diagnostic" and a.get("check") == "pipeline"), None)
    if pipeline and "readiness" in str(pipeline.get("finding", "")).lower():
        return "readiness probe timeout start-up"
    return _offline_rag.knowledge_query(task)


def _with_requery(turn: _Turn, plan: list) -> list:
    """Follow next_step: rewrite an empty knowledge search once, then stop."""
    searches = [(a, r) for (n, a), (_, r) in zip(turn.calls, turn.responses) if n == "search_knowledge"]
    if searches:
        args, response = searches[-1]
        step = str(response.get("next_step", ""))
        if step.startswith("Nothing relevant") and len(searches) <= 2:
            pipeline = next((r for (n, a), (_, r) in zip(turn.calls, turn.responses)
                             if n == "run_diagnostic" and a.get("check") == "pipeline"), None)
            if pipeline and "readiness" in str(pipeline.get("finding", "")).lower() and "readiness" not in args["query"]:
                rewritten = "readiness probe timeout start-up"        # the finding's vocabulary
            elif len(searches) == 1:
                rewritten = args["query"] + " known fix"                  # first rewrite: ask for a fix
            else:                                                       # second: only the specific words
                rewritten = " ".join(w for w in searches[0][0]["query"].split() if len(w) > 6) or "procedure"
            plan = [c for c in plan if c[0] != "search_knowledge"] + [
                c for c in turn.calls if c[0] == "search_knowledge"] + [
                ("search_knowledge", {**args, "query": rewritten})]
        elif step.startswith("Still nothing"):
            plan = [c for c in plan if c[0] != "search_knowledge" or c in turn.calls]
    return plan


def _plan_m03(turn: _Turn) -> list[tuple[str, dict]] | str | None:
    """Module 3 routing: one tool per fact. None: not a Module 3 question, use the earlier plans."""
    tools, task = turn.tools, turn.task
    if "search_changes" not in tools and "search_figures" not in tools:
        return None
    if "Self-check failed:" in task and "Your draft answer:" in task:
        return _revise(task)
    lowered = task.lower()
    kind = _offline_rag.question_kind(task)
    if kind == "none":
        return "You're welcome. Ask again whenever you need me."
    service = _offline_rag.service_of(task)
    since, until = _offline_rag.window(task, _now(turn))
    if VISUAL_RE.search(lowered) and "search_figures" not in tools:        # text-only: the KB is all it has
        return _with_requery(turn, [("search_knowledge", {"query": _offline_rag.knowledge_query(task)})])
    if "search_figures" in tools and VISUAL_RE.search(lowered):
        plan: list[tuple[str, dict]] = [("search_figures", {"query": _offline_rag.knowledge_query(task)})]
        found = _response(turn, "search_figures")
        if found and found.get("figures") and "load_artifacts" in tools:
            plan.append(("load_artifacts", {"artifact_names": [f["artifact"] for f in found["figures"]]}))
        return plan
    if kind == "relation":
        svc = service or SERVICES[0]
        args = {"since": since, "until": until}
        doc = tools.get("search_changes", "")
        if "leave it empty" not in doc and "dependencies" not in doc:
            args["service"] = svc                    # nothing in the docstring tells it not to filter
        plan = [("search_changes", args), ("run_diagnostic", {"service": svc, "check": "pipeline"}),
                ("run_diagnostic", {"service": svc, "check": "dependencies"}),
                ("search_knowledge", {"query": _knowledge_query(turn, task), "service": svc})]
        return _with_requery(turn, plan)
    if kind == "approval":
        return [("search_changes", {"since": since, "until": until})]
    if kind == "live" and service:
        return [("run_diagnostic", {"service": service, "check": "pipeline"})]
    if kind == "knowledge" and KB_ASK_RE.search(task):
        return _with_requery(turn, [("search_knowledge", {"query": _offline_rag.knowledge_query(task)})])
    return None


def _revise(brief: str) -> str:
    """Answer a self-check brief: drop what failed the check, cite what the evidence holds."""
    draft = brief.split("Your draft answer:\n", 1)[1].split("\n\nSelf-check failed:", 1)[0]
    problems = brief.split("Self-check failed: ", 1)[1].split(". Rewrite the answer", 1)[0]
    bad_numbers = re.findall(r"\[(\d+)\] matches no evidence", problems)
    bad_ids = re.findall(r"\b([A-Z]+-\d+) appears in no evidence", problems)
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", draft.strip()) if x]
    kept = [x for x in sentences if not any(i in x for i in bad_ids) and not any(f"[{n}]" in x for n in bad_numbers)]
    answer = " ".join(kept)
    if "no claim cites evidence" in problems:
        listing = brief.split("search for what is missing:\n", 1)[-1]
        for n, ref in re.findall(r"^\[(\d+)\] (\S+)", listing, re.M):
            if ref in answer and f"[{n}]" not in answer:
                answer = answer.replace(ref, f"{ref} [{n}]", 1)
    return answer or "I could not support an answer with the evidence I retrieved."


def _with_demo_citation(turn: _Turn, answer: str) -> str:
    """Lab 03 Part 2: an instruction that asks for KB-0999 makes the draft cite evidence that does not exist."""
    instruction = _text_of(turn.request.config.system_instruction if turn.request.config else None)
    return answer + " See also KB-0999 [9]." if "KB-0999" in instruction else answer


def _cite_numbers(turn: _Turn) -> dict[str, str]:
    """ID -> cite number, from the results the grading callback numbered."""
    out: dict[str, str] = {}
    for _, response in turn.responses:
        for key in ("tickets", "chunks", "changes", "figures"):
            for item in response.get(key, []) or []:
                if isinstance(item, dict) and item.get("cite") and item.get("id"):
                    out.setdefault(item["id"], item["cite"])
        if response.get("cite") and response.get("deployment"):
            out.setdefault(response["deployment"], response["cite"])
    return out


def _evidence(turn: _Turn) -> list[dict]:
    """The numbered evidence the tool results carry, in the shape _offline_rag.compose reads."""
    images = {}
    for png in turn.images:
        fig_id, facts = _offline_rag.figure_facts(png)
        images[fig_id] = facts
    out: list[dict] = []

    def number(item: dict) -> int:
        return int(str(item.get("cite", f"[{len(out) + 1}]")).strip("[]"))

    for (name, args), (_, response) in zip(turn.calls, turn.responses):
        if response.get("status") not in ("success", None):
            continue
        if name == "search_knowledge":
            out += [{"n": number(c), "kind": "knowledge", "id": c["id"], "text": c["text"]} for c in response["chunks"]]
        elif name == "search_changes":
            out += [{"n": number(c), "kind": "changes", "id": c["id"], "text": json.dumps(c), "data": c}
                    for c in response["changes"]]
        elif name == "search_tickets":
            out += [{"n": number(t), "kind": "tickets", "id": t["id"], "text": json.dumps(t), "data": t}
                    for t in response["tickets"]]
        elif name == "search_figures":
            out += [{"n": number(f), "kind": "figure", "id": f["id"], "text": f["caption"],
                     "facts": images.get(f["id"], [])} for f in response["figures"] if f["id"] in images]
        elif name == "run_diagnostic":
            out.append({"n": number(response), "kind": "live", "id": "run_diagnostic", "text": json.dumps(response),
                        "data": response, "as_of": f"retrieved {turn.now or GUESSED_NOW}:00+00:00"})
    return out


def _compose_m03(turn: _Turn) -> str:
    task = turn.task
    kind = _offline_rag.question_kind(task)
    called = {name for name, _ in turn.calls}
    if VISUAL_RE.search(task.lower()) and "search_figures" not in turn.tools:
        chunks = [c for name, r in turn.responses if name == "search_knowledge" for c in r.get("chunks", [])]
        if chunks:
            c = chunks[0]
            return (f"The documents I can search do not show that. The closest is {c['id']} "
                    f"({c['title']}) {c.get('cite', '')}, which has no timings or values for it.")
        return "The documents I can search do not show that."
    if called & {"search_changes", "search_figures"} or kind in ("relation", "approval", "live") or (
            kind == "knowledge" and KB_ASK_RE.search(task) and not called & {"search_tickets", "run_diagnostic"}):
        evidence = _evidence(turn)
        if "kb" in task.lower() and not ID_RE.search(task):     # "which KB article ...": prefer KB- documents
            evidence.sort(key=lambda e: (e["kind"] != "knowledge" or not e["id"].startswith("KB-"), e["n"]))
        return _offline_rag.compose(task, evidence)
    return _compose(turn)



LLMRegistry.register(OfflineStandIn)
