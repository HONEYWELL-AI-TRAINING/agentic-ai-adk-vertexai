# langgraph_ci.py: the same MCP server from a LangGraph graph (Module 5 guide §7.3)
"""Stretch. LangChain's MCPAdapter turns MCP tools into LangChain tools, so a LangGraph
ToolNode (or create_agent) runs them like any other tool. Offline: the stand-in server.
"""

import asyncio
import json
import sys

from langchain.mcp import MCPAdapter
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

CONFIG = {"mcpServers": {"ci": {"command": sys.executable, "args": ["ci_standin_server.py"],
                               "env": {"GITHUB_TOOLSETS": "actions", "GITHUB_READ_ONLY": "1"}}}}


async def main() -> None:
    async with MCPAdapter(CONFIG) as adapter:
        tools = await adapter.list_tools()
    print("tools:", [t.name for t in tools])                     # still callable after the block exits

    graph = StateGraph(MessagesState)
    graph.add_node("ci", ToolNode(tools))
    graph.add_edge(START, "ci")
    graph.add_edge("ci", END)
    app = graph.compile()

    call = {"name": "actions_list", "id": "call-1", "args": {
        "method": "list_workflow_runs", "owner": "training-org", "repo": "payments-api", "perPage": 1}}
    result = await app.ainvoke({"messages": [AIMessage(content="", tool_calls=[call])]})
    reply = result["messages"][-1]                               # a ToolMessage with content blocks
    run = json.loads(reply.content[0]["text"])
    print(type(reply).__name__, reply.name, "->", run["workflow_runs"][0]["display_title"],
          run["workflow_runs"][0]["conclusion"])


asyncio.run(main())
