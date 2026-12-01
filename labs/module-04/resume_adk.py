# resume_adk.py: start the ADK escalation, then answer its pause from a new process (Module 4 guide §6.3)
"""Usage, from labs/module-04:  python resume_adk.py start   then, from a new process:  python resume_adk.py approve"""
import asyncio
import sys

import rag_eval

rag_eval.setup_cli()                                 # .env (the agent package reads AGENT_MODEL on import)

from google.adk.runners import Runner  # noqa: E402
from google.adk.sessions import DatabaseSessionService  # noqa: E402
from google.genai import types  # noqa: E402

from adk_escalation import app  # noqa: E402

SESSIONS = DatabaseSessionService(db_url="sqlite+aiosqlite:///./adk_sessions.db")   # survives restarts


async def answer_pause(runner: Runner, decision: dict) -> types.Content:
    session = await runner.session_service.get_session(app_name="escalation", user_id="eng-104", session_id="INC-2041")
    ask = next(c for e in reversed(session.events) for c in e.get_function_calls() if c.name == "adk_request_input")
    return types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        id=ask.id, name="adk_request_input", response=decision))])            # the id is the interrupt id


async def main(step: str) -> None:
    runner = Runner(app=app, session_service=SESSIONS)
    if step == "start":
        await SESSIONS.create_session(app_name="escalation", user_id="eng-104", session_id="INC-2041")
        message = types.Content(role="user", parts=[types.Part(text="Investigate INC-2041")])
    else:
        message = await answer_pause(runner, {"action": "approve", "by": "eng-104"})
    async for event in runner.run_async(user_id="eng-104", session_id="INC-2041", new_message=message):
        if event.output is not None or event.long_running_tool_ids:
            print(f"{event.node_name or '-'}: {event.output or 'paused for input'}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
