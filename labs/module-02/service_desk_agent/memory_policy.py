# service_desk_agent/memory_policy.py: what goes to long-term memory, and where (Module 2 guide §6.4)
"""User-scoped long-term memory.

``memory_service()`` picks Memory Bank when ``MEMORY_BANK_ID`` is set, and ADK's
in-memory keyword store otherwise (offline). ``remember_user_turns`` is the
agent's after_agent_callback: it sends only the user's own words to memory.
"""

from __future__ import annotations

import os

from google.adk.agents.callback_context import CallbackContext
from google.adk.memory import BaseMemoryService, InMemoryMemoryService


def memory_service() -> BaseMemoryService:
    """Memory Bank when MEMORY_BANK_ID is set; otherwise an in-process keyword store."""
    if os.environ.get("MEMORY_BANK_ID"):
        from google.adk.memory import VertexAiMemoryBankService

        return VertexAiMemoryBankService(
            project=os.environ["GOOGLE_CLOUD_PROJECT"],
            location=os.environ["GOOGLE_CLOUD_LOCATION"],
            agent_engine_id=os.environ["MEMORY_BANK_ID"],     # the ID only, e.g. "456", not the full name
        )
    return InMemoryMemoryService()                           # offline: keyword match, no extraction


async def remember_user_turns(callback_context: CallbackContext) -> None:
    """after_agent_callback: send only the user's own words to long-term memory."""
    # TODO (Lab 03 Part 2): send only the user's own recent words to long-term memory.
    #   1. From callback_context.session.events[-6:], keep the events whose author is "user" and
    #      that have content (compaction events are authored "user" too, but carry no content).
    #   2. If any remain, await callback_context.add_events_to_memory(events=...) and pass
    #      custom_metadata={"wait_for_completion": True}, so the lab can read the memory back at once.
    return None
