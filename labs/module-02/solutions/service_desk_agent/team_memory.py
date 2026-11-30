# service_desk_agent/team_memory.py: team-scoped long-term memory (Module 2 guide §6.5)
"""Team conventions shared by everyone on a team, read by a tool and written by an admin path.

ADK's memory service always scopes memories to {app_name, user_id}. Team
conventions need a scope you choose, {"team": ...}, so this module calls Memory
Bank directly when ``MEMORY_BANK_ID`` is set. Offline it uses a small in-process
store with the same contract: exact-match scope, keyword-ranked retrieval and a
crude consolidation step that replaces a convention when a new one supersedes it.
"""

from __future__ import annotations

import os
import re

from google.adk.tools import ToolContext

TOP_K = 3
MEMORY_BANK_ID = os.environ.get("MEMORY_BANK_ID")
_STOP = {"a", "an", "and", "are", "for", "how", "in", "is", "it", "of", "on", "or", "our", "the",
         "to", "we", "what", "when", "with", "my", "does", "do", "team", "prefer", "prefers"}


def _terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in words if w not in _STOP}


class LocalTeamMemory:
    """Offline stand-in for Memory Bank's team scope: in-process, keyword-ranked, never persisted."""

    def __init__(self) -> None:
        self._facts: dict[str, list[str]] = {}

    def generate(self, scope: dict[str, str], statement: str) -> None:
        key = repr(sorted(scope.items()))
        facts = self._facts.setdefault(key, [])
        new = _terms(statement)
        for i, old in enumerate(facts):        # consolidation: a closely related convention is replaced
            if len(new & _terms(old)) >= max(3, len(new) // 2):
                facts[i] = statement
                return
        facts.append(statement)

    def retrieve(self, scope: dict[str, str], query: str, top_k: int = TOP_K) -> list[str]:
        facts = self._facts.get(repr(sorted(scope.items())), [])
        ranked = sorted(facts, key=lambda f: -len(_terms(query) & _terms(f)))
        return [f for f in ranked[:top_k] if _terms(query) & _terms(f)]

    def clear(self) -> None:
        self._facts.clear()


local_store = LocalTeamMemory()

if MEMORY_BANK_ID:
    import agentplatform

    PROJECT, LOCATION = os.environ["GOOGLE_CLOUD_PROJECT"], os.environ["GOOGLE_CLOUD_LOCATION"]
    MEMORY_BANK = f"projects/{PROJECT}/locations/{LOCATION}/reasoningEngines/{MEMORY_BANK_ID}"
    client = agentplatform.Client(project=PROJECT, location=LOCATION)


async def recall_team_conventions(topic: str, tool_context: ToolContext) -> dict:
    """Recall how the caller's team prefers to run deployments and incidents.

    Args:
        topic: What to recall, e.g. "slow-starting pods" or "rollback policy".
    """
    team = tool_context.state.get("user:team")
    if not team:
        return {"status": "error", "error_message": "Caller's team is unknown; ask which team they are on."}
    if MEMORY_BANK_ID:
        pager = await client.aio.memory_banks.memories.retrieve(
            name=MEMORY_BANK,
            scope={"team": team},                                   # exact-match scope
            similarity_search_params={"search_query": topic, "top_k": TOP_K},
        )
        conventions = [item.memory.fact async for item in pager]
    else:
        conventions = local_store.retrieve({"team": team}, topic)
    return {"status": "success", "team": team, "conventions": conventions}


def remember_team_convention(team: str, statement: str) -> None:
    """Admin path (not a model tool): extract and consolidate one team convention."""
    if MEMORY_BANK_ID:
        client.memory_banks.memories.generate(
            name=MEMORY_BANK,
            scope={"team": team},
            direct_contents_source={"events": [{"content": {"role": "user", "parts": [{"text": statement}]}}]},
            config={"wait_for_completion": True},                   # lab only: read it back at once
        )
    else:
        local_store.generate({"team": team}, statement)
