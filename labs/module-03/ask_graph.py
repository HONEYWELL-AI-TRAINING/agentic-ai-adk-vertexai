# ask_graph.py: one turn in the INC-2041 thread, through the LangGraph version (Module 3 guide §6.3)
"""Usage, from labs/module-03 with the course venv active:

    python ask_graph.py                                     # the use-case question
    python ask_graph.py "Is payments-api healthy right now?"
"""

import asyncio
import sys

import rag_eval

rag_eval.setup_cli()                       # .env, or the offline stand-in; before rag_graph builds its model

from rag_graph import graph  # noqa: E402

QUESTION = " ".join(sys.argv[1:]) or "Is the payments outage related to last night's change?"


async def main() -> None:
    config = {"configurable": {"thread_id": "INC-2041"}}
    result = await graph.ainvoke({"question": QUESTION, "attempts": 0, "revisions": 0}, config)
    print(result["answer"])


asyncio.run(main())
