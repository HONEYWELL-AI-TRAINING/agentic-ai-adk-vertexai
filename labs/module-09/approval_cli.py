#!/usr/bin/env python
"""Pause in one process, answer from another (Lab 03 Part 5, guide §6.2): the approval survives a restart.

    python approval_cli.py start                    # runs the team until the gate, then the process EXITS
    python approval_cli.py status                   # a new process reads the pause from the session store
    python approval_cli.py approve --by eng-221     # a new process answers it; the update is sent once
    python approval_cli.py reject  --by eng-221
    python approval_cli.py reset                    # delete the session store and the outbox

The session store is a SQLite file (ADK's DatabaseSessionService), so this needs ``sqlalchemy[asyncio]`` and
``aiosqlite`` (the optional ``google-adk[db]`` extra in labs/setup/requirements.txt).
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parent
sys.path[:0] = [str(MODULE), str(MODULE.parent / "setup")]

from lab_env import configure  # noqa: E402

configure(MODULE)
logging.getLogger("google_adk").setLevel(logging.ERROR)

from incident_team import comms  # noqa: E402
from incident_team.runtime import Team  # noqa: E402
from incident_team.settings import OUTPUT_DIR  # noqa: E402
from incident_team.team import make_triage  # noqa: E402

QUESTION = ("payments-api rollout is stuck at 0/3 ready since 14:05 (INC-2041). Find out why, tell me whether "
            "DEP-8812 is to blame, and draft an update for stakeholders.")
DB = OUTPUT_DIR / "m09_sessions.db"
SESSION = "INC-2041-update"


def open_team() -> Team:
    try:
        from google.adk.sessions import DatabaseSessionService
        import aiosqlite  # noqa: F401
    except ImportError:
        sys.exit("This needs `pip install \"sqlalchemy[asyncio]\" aiosqlite` (the optional google-adk[db] extra).")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    service = DatabaseSessionService(db_url=f"sqlite+aiosqlite:///{DB}")
    return Team(make_triage(communications=comms.make_communications()), user_id="eng-104", session_id=SESSION,
                session_service=service, show=True)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["start", "status", "approve", "reject", "reset"])
    parser.add_argument("--by", default=None, help="the approver's ID (attached by your client in production)")
    args = parser.parse_args()
    if args.command == "reset":
        DB.unlink(missing_ok=True)
        comms.reset_outbox()
        print("Session store and outbox deleted.")
        return
    team = open_team()
    if args.command == "start":
        result = await team.ask(QUESTION)
        print(f"\nPaused: {result.pause.message if result.pause else 'no approval was needed'}. Outbox: {len(comms.outbox())} message(s). "
              "This process now exits; the pause is in the session store.")
        return
    pause = await team.pending()
    if pause is None:
        sys.exit("Nothing is waiting for approval in this session (run `start` first, or it was already answered).")
    if args.command == "status":
        print("Waiting for approval of:", pause.shows)
        return
    result = await team.answer(pause, approve=args.command == "approve", by=args.by)
    print(f"\n{result.text}\nOutbox: {len(comms.outbox())} message(s).")


if __name__ == "__main__":
    asyncio.run(main())
