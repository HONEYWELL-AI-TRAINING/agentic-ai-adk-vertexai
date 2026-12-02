# cards.py: the card ADK builds for a specialist, and the one you write by hand (Module 8 guide §4.3)
"""Print the builder-generated agent card of a specialist, then list what a router would read from it.

    python cards.py                 # needs the three tokens in the environment: eval "$(python lab08.py shell-env)"
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from a2a.types import AgentCard
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.protobuf.json_format import MessageToDict


async def builder_card(agent, url: str = "http://localhost:8002/") -> dict:
    """The draft ADK derives from an agent: every tool becomes a skill (guide §4.3)."""
    card: AgentCard = await AgentCardBuilder(agent=agent, rpc_url=url).build()
    return MessageToDict(card)


def router_view(card: dict) -> list[str]:
    """What a router sees in a card: the description and one line per skill."""
    return [f"description: {card['description'][:100]}"] + [
        f"skill {s['id']}: {s['description'][:70]}" for s in card.get("skills", [])]


if __name__ == "__main__":
    import lab08
    from service_desk_agent import specialists

    lab08.setup(verbose=False)
    card = asyncio.run(builder_card(specialists.build_diagnostics()))
    print(json.dumps(card, indent=1)[:1500])
    print("\n".join(router_view(card)))
