# service_desk_agent/mcp_evidence.py: MCP results join the Module 3 evidence ledger (Module 5 guide §5.4)
"""An MCP tool returns a ``CallToolResult`` (``content``, ``isError``), not the toolkit's
``{"status": ...}`` dict, so Module 3's ``grade_and_number`` would skip it and the answer
could not cite it. This callback converts at the boundary: errors become the toolkit's error
shape, and successes become numbered live evidence, capped in size.
"""

from __future__ import annotations

from typing import Any

from google.adk.tools import BaseTool, ToolContext
from google.adk.tools.mcp_tool import McpTool

from .grading import _record, grade_and_number
from .rag_tools import lab_now

MAX_CHARS = 4000                                   # a job log can run to megabytes
CALL_KEYS = ("method", "repo", "resource_id", "run_id", "job_id")


def _text(result: dict) -> str:
    return "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")


async def number_evidence(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                          tool_response: Any) -> dict | None:
    """after_tool_callback: number MCP results as live evidence; native tools go to Module 3's grader."""
    if not isinstance(tool, McpTool):
        return await grade_and_number(tool, args, tool_context, tool_response)
    if "error" in tool_response or tool_response.get("isError"):    # ADK's error dict, or the server's
        message = tool_response.get("error") or _text(tool_response)
        return {"status": "error", "error_message": message[:500]}
    text = _text(tool_response)
    if len(text) > MAX_CHARS:
        text = "[truncated]\n" + text[-MAX_CHARS:]                  # keep the tail: errors are at the end
    ledger = list(tool_context.state.get("temp:evidence", []))
    call = ", ".join(f'{k}="{v}"' for k, v in args.items() if k in CALL_KEYS)
    cite = _record(ledger, "live", f"github {tool.name}({call})", text,
                   f"retrieved {lab_now().isoformat(timespec='seconds')}")
    tool_context.state["temp:evidence"] = ledger
    return {"status": "success", "cite": cite, "result": text}
