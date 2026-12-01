# investigate.py: start, inspect, resume and decide one durable investigation (Module 4 guide §4.1, §6.1)
"""Usage, from labs/module-04 with the course venv active (CHECKPOINT_DSN set, or the SQLite fallback):

    python investigate.py start INC-2041                 # runs until it needs the on-call engineer
    python investigate.py status INC-2041                # where it stopped, and why
    python investigate.py resume INC-2041                # after a crash: carry on from the last checkpoint
    python investigate.py approve INC-2041               # or: edit INC-2041 --set page="payments-platform on-call; release manager"
    python investigate.py reject INC-2041 --reason "CAB already convened"
"""

import argparse
import asyncio

import rag_eval

rag_eval.setup_cli()                                 # .env, or the offline stand-in, before the model is built

from langgraph.types import Command  # noqa: E402

from checkpoints import open_checkpointer  # noqa: E402
from incident_graph import builder  # noqa: E402

QUESTION = "Is the payments outage related to last night's change?"


def command_input(args: argparse.Namespace):
    if args.command == "start":
        return {"incident": args.incident, "question": QUESTION}
    if args.command == "resume":
        return None                                  # no new input: continue from the last checkpoint
    decision = {"action": args.command, "by": args.user}
    if args.command == "edit":
        decision["edits"] = dict(item.split("=", 1) for item in args.set)
    if args.command == "reject":
        decision["reason"] = args.reason
    return Command(resume=decision)


async def main(args: argparse.Namespace) -> None:
    config = {"configurable": {"thread_id": f"{args.user}:{args.incident}"}}   # one thread per incident
    async with open_checkpointer() as saver:
        graph = builder.compile(checkpointer=saver)
        snapshot = await graph.aget_state(config)
        if args.command == "status":
            print(f"next: {snapshot.next or 'finished'}  ·  evidence: {len(snapshot.values.get('evidence', []))}"
                  f"  ·  checkpoint: {snapshot.created_at}")
            for item in snapshot.interrupts:
                print(f"waiting for a decision on: {item.value['request']} ({item.value['priority']})")
            return
        if args.command == "start" and snapshot.values:
            raise SystemExit(f"{args.incident} already has a thread: use status, resume or a decision.")
        if args.command in ("approve", "edit", "reject") and not snapshot.interrupts:
            raise SystemExit(f"{args.incident} is not waiting for a decision (next: {snapshot.next or 'finished'}).")
        async for mode, chunk in graph.astream(command_input(args), config, durability=args.durability,
                                               stream_mode=["updates", "custom"]):
            if mode == "custom":
                print(f"  gathered {chunk['source']:<12} {chunk['items']} items")
            elif "__interrupt__" in chunk:
                p = chunk["__interrupt__"][0].value
                print(f"PAUSED: escalate {p['incident']} {p['from']} -> {p['priority']}, page {p['page']}, "
                      f"request {p['request']}?")
            elif "gather" not in chunk:                  # five gather updates: the custom events cover them
                print("  done:", ", ".join(chunk))
        final = await graph.aget_state(config)
        if not final.next:
            print("\n" + final.values["report"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["start", "status", "resume", "approve", "edit", "reject"])
    parser.add_argument("incident")
    parser.add_argument("--user", default="eng-104")
    parser.add_argument("--set", action="append", default=[], help="edit: key=value")
    parser.add_argument("--reason", default="")
    parser.add_argument("--durability", choices=["sync", "async", "exit"], default="sync",
                        help="when checkpoints are written (guide §3.3); the lab compares sync and exit")
    asyncio.run(main(parser.parse_args()))
