# service_desk_agent/grading.py: grade retrieved chunks, bound re-queries, number the evidence (Module 3 guide §5.1)
"""The grading step, as an ``after_tool_callback``: enforcement, not a request.

The model never sees the items the grader drops. Every result, graded or live, gets a
``cite`` number and an entry in the evidence ledger (``temp:evidence``) that the
self-check in ``agent_m03.py`` verifies against.
"""

from __future__ import annotations

import json
import os
from typing import Any

from google.adk.models.llm_request import LlmRequest
from google.adk.models.registry import LLMRegistry
from google.adk.tools import BaseTool, ToolContext
from google.genai import types
from pydantic import BaseModel

from .rag_tools import lab_now


class ChunkGrade(BaseModel):
    id: str
    relevant: bool


class Grades(BaseModel):
    grades: list[ChunkGrade]


GRADE_PROMPT = """You grade search results for an IT operations question.
Mark a result relevant only if it contains a fact the answer needs: a time, a limit,
a status, a cause or a fix. Same topic is not enough.

Question: {question}
Search: {tool}({args})

Results:
{results}"""

GRADED = {"search_knowledge": "chunks", "search_changes": "changes"}   # tool -> list to grade
MAX_REQUERIES = 2
grader_calls: list[int] = []            # prompt tokens per grader call: plugins never see these calls


async def grade(question: str, tool: str, args: dict, items: list[dict]) -> set[str]:
    """One batched call: which of these items help answer the question?"""
    llm = LLMRegistry.new_llm(os.environ.get("GRADER_MODEL") or os.environ["AGENT_MODEL"])
    listing = "\n".join(f"- id={item['id']} | {json.dumps(item, default=str)[:600]}" for item in items)
    request = LlmRequest(
        model=llm.model,
        contents=[types.Content(role="user", parts=[types.Part(text=GRADE_PROMPT.format(
            question=question, tool=tool, args=json.dumps(args), results=listing))])],
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json",
                                           response_schema=Grades),
    )
    text = ""
    async for response in llm.generate_content_async(request, stream=False):
        if response.content and response.content.parts:
            text += "".join(p.text or "" for p in response.content.parts)
        if response.usage_metadata:
            grader_calls.append(response.usage_metadata.prompt_token_count or 0)
    return {g.id for g in Grades.model_validate_json(text).grades if g.relevant}


def _record(ledger: list[dict], kind: str, ref: str, text: str, as_of: str) -> str:
    ledger.append({"n": len(ledger) + 1, "kind": kind, "ref": ref, "text": text, "as_of": as_of})
    return f"[{len(ledger)}]"


async def grade_and_number(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                           tool_response: dict) -> dict | None:
    """after_tool_callback: drop irrelevant items, steer re-queries, give each piece of evidence a number."""
    if not isinstance(tool_response, dict) or tool_response.get("status") != "success":
        return None
    key = GRADED.get(tool.name)
    # TODO (Lab 03 Part 1): the grading step, then a bounded re-query.
    #   1. If key is set and tool_response[key] is not empty:
    #        question = the user's words: tool_context.user_content.parts[0].text (or "" without user_content)
    #        keep = await grade(question, tool.name, args, tool_response[key])     # a set of item IDs
    #      If grade() raises, fail open: leave the items and set
    #        tool_response["grading"] = f"skipped ({type(exc).__name__})".
    #      Otherwise keep only the items whose "id" is in keep (same order) and set
    #        tool_response["grading"] = {"kept": <number kept>, "dropped": <number dropped>}.
    #   2. If key is set and tool_response[key] is now empty: add 1 to
    #        tool_context.state[f"temp:requeries:{tool.name}"] (missing means 0), then set tool_response["next_step"] to
    #        "Nothing relevant. Rewrite the search once: other keywords, a wider window or another source."
    #      while that count is <= MAX_REQUERIES, and otherwise to
    #        "Still nothing relevant. Do not search this source again; say what you could not find."

    ledger = list(tool_context.state.get("temp:evidence", []))
    now = lab_now().isoformat(timespec="seconds")
    if tool.name == "search_knowledge":
        for c in tool_response["chunks"]:
            c["cite"] = _record(ledger, "knowledge", f"{c['id']} {c['title']}", c["text"], f"updated {c['updated']}")
    elif tool.name == "search_changes":
        for c in tool_response["changes"]:
            c["cite"] = _record(ledger, "changes", f"{c['id']} {c['title']}", json.dumps(c), f"queried {now}")
    elif tool.name == "search_tickets":
        for t in tool_response["tickets"]:
            t["cite"] = _record(ledger, "tickets", t["id"], json.dumps(t), f"queried {now}")
    elif tool.name == "search_figures":                            # Lab 05: figures are documents too
        for f in tool_response["figures"]:
            f["cite"] = _record(ledger, "figure", f"{f['id']} {f['title']}", f["caption"], "figure")
    else:                                                          # a live tool such as run_diagnostic
        call = ", ".join(f'{k}="{v}"' for k, v in args.items())
        tool_response["cite"] = _record(ledger, "live", f"{tool.name}({call})",
                                        json.dumps(tool_response, default=str), f"retrieved {now}")
    tool_context.state["temp:evidence"] = ledger
    return tool_response
