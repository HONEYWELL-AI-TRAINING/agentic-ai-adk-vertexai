"""Measure tokens, cost, latency and probe accuracy for one arm of the Module 2 experiment.

An *arm* is one version of the agent run against the same inputs:

* ``thread_arm``: replay the 300-message INC-2041 thread into a session (no model
  calls), then ask the opening task T01 and probes C01-C05 in that one session,
  as an on-call engineer would.
* ``memory_arm``: state a preference in one session, seed a team convention
  through the admin path, then ask C06 and C07 in a fresh session the next day.

Every row records the probe's answer, whether it is correct, the model calls,
prompt and cached tokens, cost and wall-clock latency. Module 10 folds the
probes into the golden dataset; Module 12 turns these rows into cost per answer.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Iterable
from pathlib import Path

from google.adk.events import Event
from google.adk.models.llm_request import LlmRequest
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.runners import Runner
from google.adk.sessions import BaseSessionService
from google.genai import types

HERE = Path(__file__).resolve().parent
THREAD = HERE / "data" / "inc-2041-thread.jsonl"
PROBES = HERE / "data" / "probes.jsonl"
USER_ID = "eng-104"
CALLER_STATE = {"user:team": "payments-platform", "user:display_name": "eng-104"}
PREFERENCE = "Format for future answers: three bullets, and always mention the rollback option."
TEAM_CONVENTION = "We prefer a startupProbe over longer readiness timeouts for slow-starting pods."

PLACEHOLDER_PRICES = not (os.environ.get("PRICE_INPUT_PER_MTOK") and os.environ.get("PRICE_OUTPUT_PER_MTOK"))
PRICE_IN = float(os.environ.get("PRICE_INPUT_PER_MTOK") or 1.0)     # USD per 1M input tokens (pricing page)
PRICE_OUT = float(os.environ.get("PRICE_OUTPUT_PER_MTOK") or 4.0)   # USD per 1M output (incl. thinking) tokens
CACHED_DISCOUNT = 0.90                                                # cached input on Gemini 2.5 and later


def load_probes(arm: str | None = None) -> list[dict]:
    """T01 and C01-C07 from data/probes.jsonl, optionally only one arm's ("thread" or "memory")."""
    probes = [json.loads(line) for line in PROBES.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [p for p in probes if arm is None or p["arm"] == arm]


def normalise(text: str) -> str:
    """Lower-case; hyphens and dashes become spaces; '41s' and '41 seconds' become '41 s'."""
    text = re.sub(r"[\-‐–—]+", " ", text.lower())
    text = re.sub(r"(\d)\s*(?:seconds?|secs?|s)\b", r"\1 s", text)
    return " ".join(text.split())


def is_correct(answer: str, expect: list[str]) -> bool | None:
    """True when every expected term (``a|b`` means either) appears; None for tasks with no expectation."""
    if not expect:
        return None
    said = normalise(answer)
    return all(any(normalise(alt) in said for alt in term.split("|")) for term in expect)


def cost_usd(prompt: int, cached: int, output: int) -> float:
    """Input tokens include cached ones; explicit-cache storage is billed separately."""
    fresh = prompt - cached
    return (fresh * PRICE_IN + cached * PRICE_IN * (1 - CACHED_DISCOUNT) + output * PRICE_OUT) / 1e6


async def seed_thread(session_service: BaseSessionService, app_name: str, user_id: str, session_id: str,
                      thread: Path = THREAD, state: dict | None = None):
    """Replay the 300-message thread into a session without calling the model."""
    session = await session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=session_id, state=state or {})
    for m in map(json.loads, thread.read_text(encoding="utf-8").splitlines()):
        await session_service.append_event(session, Event(
            author=m["author"], invocation_id=f"seed-{(m['seq'] + 1) // 2:03d}",
            content=types.Content(role="user" if m["author"] == "user" else "model",
                                  parts=[types.Part(text=m["text"])])))
    return session


def _final_text(event: Event) -> str:
    parts = event.content.parts if event.content and event.content.parts else []
    return "".join(p.text for p in parts if p.text and not p.thought)


async def ask(runner: Runner, user_id: str, session_id: str, text: str) -> str:
    """Send one user message and return the agent's final answer."""
    answer = ""
    message = types.Content(role="user", parts=[types.Part(text=text)])
    async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
        if event.is_final_response():
            answer = _final_text(event) or answer
    return answer


async def run_arm(arm: str, runner: Runner, meter, probes: list[dict], user_id: str, session_id: str) -> list[dict]:
    """Ask every probe in one long-running session and return one measured row per probe."""
    rows, counted = [], set()
    for probe in probes:
        meter.calls.clear()
        started = time.perf_counter()
        answer = await ask(runner, user_id, session_id, probe["question"])
        latency = time.perf_counter() - started
        calls = list(meter.calls)
        session = await runner.session_service.get_session(
            app_name=runner.app_name, user_id=user_id, session_id=session_id)
        for e in session.events:            # summariser calls bypass plugins: read their usage here
            if e.actions.compaction and e.usage_metadata and e.id not in counted:
                counted.add(e.id)
                calls.append({"agent": "summariser", "prompt": e.usage_metadata.prompt_token_count or 0,
                              "cached": 0, "output": e.usage_metadata.candidates_token_count or 0})
        rows.append({
            "arm": arm, "id": probe["id"], "position": probe["position"],
            "correct": is_correct(answer, probe["expect"]),
            "model_calls": len(calls),
            "prompt_tokens": sum(c["prompt"] for c in calls),
            "cached_tokens": sum(c["cached"] for c in calls),
            "cache_hits": sum(1 for c in calls if c["cached"]),
            "max_request": max((c["prompt"] for c in calls), default=0),
            "cost_usd": round(sum(cost_usd(c["prompt"], c["cached"], c["output"]) for c in calls), 5),
            "latency_s": round(latency, 2),
            "answer": answer[:240],
        })
    return rows


async def thread_arm(arm: str, app, memory_service, probes: list[dict] | None = None,
                     session_service: BaseSessionService | None = None) -> list[dict]:
    """Seed the thread into a fresh session, then run T01 and C01-C05 (or ``probes``) in it."""
    from google.adk.sessions import InMemorySessionService

    sessions = session_service or InMemorySessionService()
    runner = Runner(app=app, session_service=sessions, memory_service=memory_service)
    await seed_thread(sessions, app.name, USER_ID, f"{arm}-thread", state=CALLER_STATE)
    return await run_arm(arm, runner, app.plugins[0], probes or load_probes("thread"), USER_ID, f"{arm}-thread")


async def memory_arm(arm: str, app, memory_service, *, seed_team: bool = True,
                     probes: list[dict] | None = None) -> list[dict]:
    """Session 1 states a preference; the admin path seeds a team convention; session 2 asks C06 and C07."""
    from google.adk.sessions import InMemorySessionService

    from service_desk_agent.team_memory import remember_team_convention

    sessions = InMemorySessionService()
    runner = Runner(app=app, session_service=sessions, memory_service=memory_service)
    await sessions.create_session(app_name=app.name, user_id=USER_ID, session_id=f"{arm}-prefs", state=CALLER_STATE)
    await ask(runner, USER_ID, f"{arm}-prefs", PREFERENCE)      # after_agent_callback writes the memory
    if seed_team:
        remember_team_convention(CALLER_STATE["user:team"], TEAM_CONVENTION)
    await sessions.create_session(app_name=app.name, user_id=USER_ID, session_id=f"{arm}-next-day")
    return await run_arm(arm, runner, app.plugins[0], probes or load_probes("memory"), USER_ID, f"{arm}-next-day")


async def compaction_summaries(session_service: BaseSessionService, session_id: str,
                               app_name: str = "service_desk_agent", user_id: str = USER_ID) -> list[str]:
    """The running summaries that compaction wrote into a session, oldest first."""
    session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    return ["".join(p.text or "" for p in e.actions.compaction.compacted_content.parts or [])
            for e in session.events if e.actions.compaction and e.actions.compaction.compacted_content]


def tool_result_statuses(contents) -> list[str]:
    """The "status" of every tool result in a list of contents: "elided" marks a masked one."""
    return [str((p.function_response.response or {}).get("status")) for c in contents if c
            for p in c.parts or [] if p.function_response]


def summarise(rows: Iterable[dict]) -> list[dict]:
    """One line per arm: probes correct, prompt tokens, cost and latency (T01 counted in tokens, not in score)."""
    out: dict[str, dict] = {}
    for r in rows:
        s = out.setdefault(r["arm"], {"arm": r["arm"], "correct": 0, "probes": 0, "prompt_tokens": 0,
                                      "cached_tokens": 0, "cache_hits": 0, "max_request": 0, "cost_usd": 0.0,
                                      "latency_s": 0.0,
                                      "failed": []})
        if r["correct"] is not None:
            s["probes"] += 1
            s["correct"] += bool(r["correct"])
            if not r["correct"]:
                s["failed"].append(r["id"])
        s["prompt_tokens"] += r["prompt_tokens"]
        s["cached_tokens"] += r["cached_tokens"]
        s["cache_hits"] += r.get("cache_hits", 0)
        s["max_request"] = max(s["max_request"], r["max_request"])
        s["cost_usd"] += r["cost_usd"]
        s["latency_s"] += r["latency_s"]
    return list(out.values())


def print_summary(rows: Iterable[dict]) -> None:
    for s in summarise(rows):
        failed = f"  failed {','.join(s['failed'])}" if s["failed"] else ""
        cached = f"  cached {s['cached_tokens']:>8,}" if s["cached_tokens"] else ""
        print(f"{s['arm']:<17} correct {s['correct']}/{s['probes']}  prompt tokens {s['prompt_tokens']:>8,}{cached}  "
              f"largest request {s['max_request']:>6,}  cost ${s['cost_usd']:.4f}  latency {s['latency_s']:.1f}s{failed}")
    if PLACEHOLDER_PRICES:
        print("(cost uses placeholder prices of 1 and 4 USD per 1M input and output tokens: "
              "set PRICE_INPUT_PER_MTOK and PRICE_OUTPUT_PER_MTOK in .env)")


def print_rows(rows: Iterable[dict]) -> None:
    """One line per probe: correctness, tokens and the start of the answer."""
    for r in rows:
        mark = {True: "✅", False: "❌", None: "··"}[r["correct"]]
        print(f"{r['arm']:<13} {r['id']} {mark} {r['position']:<11} calls {r['model_calls']}  "
              f"prompt {r['prompt_tokens']:>7,}  {r['answer'][:90]!r}")


class RequestRecorder(BasePlugin):
    """Keeps a copy of every model request, so you can see what was sent."""

    def __init__(self) -> None:
        super().__init__(name="request_recorder")
        self.requests: list[LlmRequest] = []

    async def before_model_callback(self, *, callback_context, llm_request: LlmRequest):
        self.requests.append(llm_request.model_copy(deep=True))
        return None


def record_requests(app) -> RequestRecorder:
    """Attach a RequestRecorder to an App before you build its Runner."""
    recorder = RequestRecorder()
    app.plugins.append(recorder)
    return recorder


def _tokens(chars: int) -> int:
    return chars // 4


def breakdown(request: LlmRequest) -> dict[str, int]:
    """Approximate tokens per context component of one request (four characters per token)."""
    config = request.config
    parts = {"system instruction": 0, "tool declarations": 0, "summary": 0, "conversation": 0,
             "tool calls and results": 0, "memory preload": 0, "templated instruction": 0, "latest message": 0}
    if config and config.system_instruction:
        text = config.system_instruction if isinstance(config.system_instruction, str) else \
            " ".join(p.text or "" for p in getattr(config.system_instruction, "parts", []) or [])
        parts["system instruction"] = _tokens(len(text))
    for tool in (config.tools or []) if config else []:
        for decl in getattr(tool, "function_declarations", None) or []:
            parts["tool declarations"] += _tokens(len(decl.model_dump_json(exclude_none=True)))
    contents = request.contents
    last_user = max((i for i, c in enumerate(contents) if c.role == "user"
                     and any(p.text for p in c.parts or [])
                     and not (c.parts[0].text or "").startswith(("The following content is from your previous",
                                                                   "The text between <<<BEGIN_SYSTEM"))), default=-1)
    for i, content in enumerate(contents):
        for part in content.parts or []:
            if part.function_call or part.function_response:
                size = len(json.dumps(part.function_call.args if part.function_call
                                      else part.function_response.response, default=str))
                parts["tool calls and results"] += _tokens(size)
                continue
            text = part.text or ""
            if text.startswith("The following content is from your previous"):
                key = "memory preload"
            elif text.startswith("The text between <<<BEGIN_SYSTEM"):
                key = "templated instruction"
            elif i == last_user:
                key = "latest message"
            elif i == 0 and content.role == "model" and "summary" in text[:200].lower():
                key = "summary"
            else:
                key = "conversation"
            parts[key] += _tokens(len(text))
    parts["total"] = sum(parts.values())
    return parts


def print_breakdown(request: LlmRequest, title: str = "") -> None:
    rows = breakdown(request)
    if title:
        print(title)
    for key, value in rows.items():
        bar = "█" * min(40, value // 1500) if key != "total" else ""
        print(f"  {key:<24} {value:>7,}  {bar}")


def write_rows(rows: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def read_rows(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
