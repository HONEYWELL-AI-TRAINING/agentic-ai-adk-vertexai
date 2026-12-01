# timetravel.py: list an investigation's checkpoints, then re-run it from before a node (Module 4 guide §6.2)
"""Usage:  python timetravel.py INC-2041                  # the history, oldest first
          python timetravel.py INC-2041 --from approve     # re-run from just before approve
"""
import argparse
import asyncio

import rag_eval

rag_eval.setup_cli()

from checkpoints import open_checkpointer  # noqa: E402
from incident_graph import builder  # noqa: E402


async def main(args: argparse.Namespace) -> None:
    config = {"configurable": {"thread_id": f"{args.user}:{args.incident}"}}
    async with open_checkpointer() as saver:
        graph = builder.compile(checkpointer=saver)
        history = [snapshot async for snapshot in graph.aget_state_history(config)]   # newest first
        if not args.from_node:
            for s in reversed(history):
                print(f"step {s.metadata['step']:>2}  {s.metadata['source']:<6} next={s.next}  "
                      f"{s.config['configurable']['checkpoint_id'][-8:]}")
            return
        before = next(s for s in history if s.next == (args.from_node,))      # the latest such checkpoint
        result = await graph.ainvoke(None, before.config)       # nodes from here on run again
        print("re-ran from", before.config["configurable"]["checkpoint_id"][-8:], "->",
              "paused again" if "__interrupt__" in result else result.get("report", "").splitlines()[-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("incident")
    parser.add_argument("--from", dest="from_node")
    parser.add_argument("--user", default="eng-104")
    asyncio.run(main(parser.parse_args()))
