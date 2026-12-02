# measure_tools.py: how much of every request is tool definitions (Module 8 guide §2.1)
"""Characters of tool declarations the model reads on every request, per agent.

``_get_declaration()`` is ADK's internal hook, not a public contract: it is fine for a measurement like this
one, never for production logic. Divide characters by about four to get tokens, as the lab's stand-in does.
"""

from __future__ import annotations

from google.adk.tools import AgentTool, FunctionTool


async def declarations(tools: list) -> list[tuple[str, int]]:
    """(tool name, characters of its declaration) for functions, toolsets and agents."""
    rows: list[tuple[str, int]] = []
    for tool in tools:
        if hasattr(tool, "get_tools"):                                   # an McpToolset or other toolset: ask it
            rows += [(t.name, len(str(t._get_declaration()))) for t in await tool.get_tools()]
        elif hasattr(tool, "_get_declaration"):
            rows.append((tool.name, len(str(tool._get_declaration()))))
        elif hasattr(tool, "sub_agents") or hasattr(tool, "instruction"):  # an agent offered as a tool
            declared = AgentTool(agent=tool)._get_declaration()
            rows.append((tool.name, len(str(declared))))
        else:
            rows.append((tool.__name__, len(str(FunctionTool(tool)._get_declaration()))))
    return rows


async def definition_chars(tools: list) -> int:
    return sum(chars for _, chars in await declarations(tools))


async def agent_inventory(agent) -> list[tuple[str, int]]:
    """What the model of ``agent`` is shown: its tools, and its sub-agents as tools."""
    tools = [t for t in agent.tools if type(t).__name__ != "PreloadMemoryTool"]
    return await declarations([*tools, *[a for a in agent.sub_agents]])


async def close_toolsets(agent) -> None:
    for tool in getattr(agent, "tools", []):
        if hasattr(tool, "close"):
            await tool.close()
