"""Compare plain RAG with agentic RAG on the use case's questions (Module 3 guide §8.2 Step 4).

Used by the notebooks and by ``run_rag_benchmark.py``. Each question runs in a fresh
session. A row records the answer, whether it mentions the expected IDs, the tools the
agent called, the model calls and prompt tokens it used, and whether its citations held.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "setup"))
USER_ID = "eng-104"
CALLER_STATE = {"user:team": "payments-platform", "user:display_name": "eng-104"}
BRACKET_ID = re.compile(r"\[([A-Z]{2,3}[-:][^\]]+)\]")


def setup_cli() -> str:
    """Load the repo-root .env and fall back to the offline stand-in when Google Cloud is not set up."""
    from dotenv import find_dotenv, load_dotenv
    from lab_env import cloud_problems

    load_dotenv(find_dotenv(usecwd=True))
    model = os.getenv("AGENT_MODEL", "")
    if not model.startswith("offline-"):
        problems = cloud_problems()
        if problems:
            os.environ["AGENT_MODEL"] = "offline-stand-in"
            print("Google Cloud is not configured (" + "; ".join(problems) + "): using the offline stand-in.")
    return os.environ["AGENT_MODEL"]


def load_jsonl(name: str) -> list[dict]:
    path = HERE / "data" / name
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def mentions(answer: str, expected: list[str]) -> bool:
    return all(term.lower() in answer.lower() for term in expected)


def tools_ok(case: dict, tools: list[str]) -> bool:
    if case.get("expect_no_tools"):
        return not tools
    return set(case.get("required_tools", [])) <= set(tools)


async def run_plain(case: dict) -> dict:
    """One question through the chain: one retrieval, one model call."""
    from service_desk_agent.plain_rag import plain_rag

    result = await plain_rag(case["question"])
    cited = set(BRACKET_ID.findall(result["answer"]))
    return {"id": case["id"], "mode": "plain", "answer": result["answer"],
            "mentions_ok": mentions(result["answer"], case.get("must_mention", [])),
            "tools": ["hybrid_search"], "tools_ok": not case.get("expect_no_tools"),
            "citations_ok": cited <= set(result["retrieved"]),
            "model_calls": 1, "grader_calls": 0, "prompt_tokens": result["prompt_tokens"],
            "revised": False, "retrieved": result["retrieved"]}


def _short(value, width: int = 90) -> str:
    text = json.dumps(value, default=str) if not isinstance(value, str) else value
    return text if len(text) <= width else text[: width - 3] + "..."


def _describe(name: str, response: dict) -> str:
    """One line per tool result: what came back, what grading kept, and any next_step."""
    if response.get("status") == "error":
        return f"error: {_short(response.get('error_message', ''))}"
    parts = []
    for key in ("chunks", "changes", "tickets", "figures"):
        if key in response:
            parts.append(f"{len(response[key])} {key} " + _short([i.get("id") + i.get("cite", "") for i in response[key]], 70))
    if "finding" in response:
        parts.append(f"{response.get('cite', '')} {_short(response['finding'], 70)}")
    if "grading" in response:
        parts.append(f"grading={response['grading']}")
    if response.get("next_step"):
        parts.append(f"next_step={response['next_step'][:40]!r}")
    return "; ".join(parts) or _short(response)


async def run_agentic(case: dict, app=None, *, max_llm_calls: int = 12, artifact_service=None,
                      verbose: bool = False) -> dict:
    """One question through an app (the Solution Build by default) in a fresh session.

    With verbose=True it prints the trace: each tool call, a one-line summary of its result
    (grading, cite numbers, next_step) and any self-check brief.
    """
    from google.adk.agents.run_config import RunConfig
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    from service_desk_agent import agent_m03, grading
    from service_desk_agent.memory_policy import memory_service

    app = app or agent_m03.build_app()
    meter = app.plugins[0]
    runner = Runner(app=app, session_service=InMemorySessionService(), memory_service=memory_service(),
                    artifact_service=artifact_service)
    session = await runner.session_service.create_session(app_name=app.name, user_id=USER_ID, state=CALLER_STATE)
    before_calls, before_grades = len(meter.calls), len(grading.grader_calls)
    tools, answer, revised = [], "", False
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    async for event in runner.run_async(user_id=USER_ID, session_id=session.id, new_message=message,
                                        run_config=RunConfig(max_llm_calls=max_llm_calls)):
        tools += [c.name for c in event.get_function_calls()]
        output = getattr(event, "output", None)
        if isinstance(output, str) and output.startswith("Question:") and "Self-check failed" in output:
            revised = True
            if verbose:
                brief = output.split("Self-check failed: ", 1)[1].split(". Rewrite", 1)[0]
                print(f"   ⟲ REVISE (brief to the agent): self-check failed: {brief}")
        if verbose:
            for call in event.get_function_calls():
                print(f"   → {call.name}({_short(dict(call.args or {}), 100)})")
            for response in event.get_function_responses():
                print(f"   ← {response.name}: {_describe(response.name, dict(response.response or {}))}")
        if event.is_final_response():
            text = "".join(p.text or "" for p in (event.content.parts if event.content and event.content.parts else [])
                           if not p.thought)
            answer = text or (output if isinstance(output, str) else "") or answer
    calls = meter.calls[before_calls:]
    return {"id": case["id"], "mode": "agentic", "answer": answer,
            "mentions_ok": mentions(answer, case.get("must_mention", [])),
            "tools": tools, "tools_ok": tools_ok(case, tools),
            "citations_ok": "(Self-check:" not in answer,
            "model_calls": len(calls), "grader_calls": len(grading.grader_calls) - before_grades,
            "prompt_tokens": sum(c["prompt"] for c in calls) + sum(grading.grader_calls[before_grades:]),
            "revised": revised}


def print_rows(rows: list[dict], width: int = 110) -> None:
    for r in rows:
        mark = "✅" if r["mentions_ok"] and r["tools_ok"] and r["citations_ok"] else "❌"
        tools = ",".join(dict.fromkeys(r["tools"])) or "no tools"
        print(f"{r['id']} {r['mode']:<8} {mark} calls={r['model_calls']}+{r['grader_calls']}g "
              f"tokens={r['prompt_tokens']:>6,}  tools={tools}")
        print(f"    {' '.join(r['answer'].split())[:width]}")


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["mentions_ok"] and r["tools_ok"] and r["citations_ok"]]
    return {"correct": len(ok), "of": len(rows), "model_calls": sum(r["model_calls"] + r["grader_calls"] for r in rows),
            "prompt_tokens": sum(r["prompt_tokens"] for r in rows)}


def write_rows(rows: list[dict], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- RETRIEVAL.md (the Solution Build)

STATE = HERE / "outputs" / "m03_retrieval.json"
DEFAULTS = {
    "rrf_k": 60, "w_vec": "1.0", "w_kw": "1.0", "candidates": 20, "reranker": "Off (not tuned yet)",
    "fusion_evidence": "Default; Lab 04 tunes it", "rerank_evidence": "Lab 04",
    "retrieval_table": "_Lab 04 Part 5 fills this table._", "decision": "_Lab 04 Part 5 records the tuning decision._",
}


def write_retrieval_md(updates: dict) -> Path:
    """Merge ``updates`` into outputs/m03_retrieval.json and render RETRIEVAL.md from the template."""
    from datetime import date

    values = DEFAULTS | (json.loads(STATE.read_text()) if STATE.is_file() else {}) | updates
    values.setdefault("date", date.today().isoformat())
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(values, indent=1, default=str))
    text = (HERE / "templates" / "RETRIEVAL-template.md").read_text(encoding="utf-8")
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)))
    if missing:
        raise KeyError(f"RETRIEVAL.md still has placeholders: {', '.join(missing)}")
    path = HERE / "RETRIEVAL.md"
    path.write_text(text, encoding="utf-8")
    return path
