# edit_proposal.py: change what the engineer is asked to approve, then ask again (Module 4 guide §4.3)
from langgraph.types import Command


async def edit_proposal(graph, config: dict, **changes) -> dict:
    snapshot = await graph.aget_state(config)
    edited = snapshot.values["proposal"] | changes
    await graph.aupdate_state(config, Command(update={"proposal": edited}, goto="approve"), as_node="propose")
    return await graph.ainvoke(None, config)         # approve runs again and pauses on the edited proposal
