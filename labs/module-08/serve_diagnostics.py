# serve_diagnostics.py: expose the Diagnostics specialist over A2A (Module 8 guide §5.2, §7.1)
"""A Starlette app that serves the specialist and its agent card at ``/.well-known/agent-card.json``::

    # (terminal) - from labs/module-08; the desk server and tokens first: python lab08.py serve (one terminal),
    # eval "$(python lab08.py shell-env)" (the one that serves)
    uvicorn serve_diagnostics:app --port 8002

``to_a2a`` runs the agent as a root agent, so the served copy is a chat-mode clone of the single-turn specialist.
The card's ``security_schemes`` would be documentation only (guide §5.3): this server accepts any caller, so keep it
on localhost.
"""

from __future__ import annotations

from google.adk.a2a.utils.agent_to_a2a import to_a2a

from service_desk_agent import specialists

HOST, PORT = "localhost", 8002
_agent = specialists.build_diagnostics()
app = to_a2a(_agent.clone(update={"mode": "chat", "input_schema": None, "output_schema": None}), host=HOST, port=PORT)
