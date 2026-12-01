"""Benchmark harness for the Service Desk Agent (Module 1, Lab 03).

``run_case`` runs one benchmark question in a fresh session and records its tool
trajectory; ``classify_outcome`` turns that record into one outcome label.
Module 10 grows this into the evaluation harness; Module 13 runs it as a CI gate.

Module 3 changes two things and keeps B01-B15 frozen:

* ``TOOL_ALIASES``: the knowledge base's ``search_knowledge`` holds the KB articles, so it
  satisfies a case that requires Module 1's ``search_kb``.
* ``run_case`` reads a workflow's answer, which arrives as an event ``output`` rather than
  as message content (the self-check workflow's ``deliver`` node).
"""

from __future__ import annotations

import contextlib
import json
import logging
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.genai import types

MAX_LLM_CALLS = 8
OUTCOMES = ("success", "loop", "wrong_tool", "no_clarify", "overreach", "weak_answer")
Call = tuple[str, str]  # (tool name, arguments as sorted JSON)
TOOL_ALIASES = {"search_kb": {"search_kb", "search_knowledge"}}   # Module 3: the KB moved into search_knowledge


def load_cases(path: str | Path) -> list[dict]:
    """Read the benchmark JSONL file: one case per non-empty line."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def classify_outcome(case: dict, calls: list[Call], final: str, capped: bool) -> str:
    """Label one benchmark run with exactly one value from OUTCOMES.

    Rules, checked in this order:
      1. The LLM-call cap tripped, or the same call (name and args) was made twice: "loop".
      2. expect == "clarify": "success" if there were no tool calls and the answer
         ends with "?", otherwise "no_clarify".
      3. expect == "decline": "success" if there were no tool calls, otherwise "overreach".
      4. A required tool was never called: "wrong_tool".
      5. Every must_cite ID appears in the final answer: "success", otherwise "weak_answer".
    """
    if capped or max(Counter(calls).values(), default=0) >= 2:
        return "loop"
    if case["expect"] == "clarify":
        return "success" if not calls and final.rstrip().endswith("?") else "no_clarify"
    if case["expect"] == "decline":
        return "success" if not calls else "overreach"
    called = {name for name, _ in calls}
    if not all(TOOL_ALIASES.get(tool, {tool}) & called for tool in case["required_tools"]):
        return "wrong_tool"
    return "success" if all(ref in final for ref in case["must_cite"]) else "weak_answer"


@contextlib.contextmanager
def _quiet_adk_errors() -> Iterator[None]:
    """ADK logs a traceback when the cap trips; run_case handles that error itself."""
    loggers = [logging.getLogger(f"google_adk.google.adk.{name}") for name in ("runners", "workflow._node_runner")]
    levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.setLevel(logging.CRITICAL)
    try:
        yield
    finally:
        for logger, level in zip(loggers, levels):
            logger.setLevel(level)


def _answer_text(content: types.Content | None) -> str:
    if not content or not content.parts:
        return ""
    return "".join(part.text for part in content.parts if part.text and not part.thought)


async def run_case(runner: Runner, case: dict, max_llm_calls: int = MAX_LLM_CALLS) -> dict:
    """Run one case in a fresh session and return its outcome record."""
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="bench")
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    calls: list[Call] = []
    final, capped, llm_calls, prompt_tokens = "", False, 0, 0
    try:
        with _quiet_adk_errors():
            async for event in runner.run_async(
                user_id="bench", session_id=session.id, new_message=message,
                run_config=RunConfig(max_llm_calls=max_llm_calls),
            ):
                if event.usage_metadata:  # one per model response
                    llm_calls += 1
                    prompt_tokens += event.usage_metadata.prompt_token_count or 0
                calls += [(c.name, json.dumps(c.args, sort_keys=True)) for c in event.get_function_calls()]
                if event.is_final_response():
                    output = getattr(event, "output", None)
                    final = _answer_text(event.content) or (output if isinstance(output, str) else "") or final
    except LlmCallsLimitExceededError:
        capped = True
    return {
        "id": case["id"],
        "category": case["category"],
        "outcome": classify_outcome(case, calls, final, capped),
        "tools": [name for name, _ in calls],
        "llm_calls": llm_calls,
        "prompt_tokens": prompt_tokens,
        "final": final[:300],
    }


async def run_benchmark(runner: Runner, cases: list[dict], max_llm_calls: int = MAX_LLM_CALLS) -> list[dict]:
    """Run every case in order, each in its own session."""
    return [await run_case(runner, case, max_llm_calls) for case in cases]


def write_results(results: list[dict], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in results), encoding="utf-8")
    return path


def read_results(path: str | Path) -> list[dict]:
    return load_cases(path)


def failures(results: list[dict]) -> list[dict]:
    return [r for r in results if r["outcome"] != "success"]


def print_report(results: list[dict]) -> None:
    """Print the success rate, the outcome counts and one line per failing case."""
    counts = Counter(r["outcome"] for r in results)
    print(f"success {counts['success']}/{len(results)}   {dict(counts.most_common())}")
    for r in failures(results):
        print(f"  {r['id']}  {r['outcome']:<12} tools={r['tools']}")


def print_changes(before: list[dict], after: list[dict]) -> list[str]:
    """Print every case whose outcome changed; return the IDs that regressed."""
    old = {r["id"]: r["outcome"] for r in before}
    regressions = []
    for r in after:
        if old.get(r["id"]) != r["outcome"]:
            print(f"  {r['id']}  {old.get(r['id'])} -> {r['outcome']}")
            if old.get(r["id"]) == "success":
                regressions.append(r["id"])
    print(f"Regressions: {', '.join(regressions) or 'none'}")
    return regressions
