# lg_supervisor.py: the Triage supervisor as a LangGraph (Module 9 guide §7.1). Stretch: run it, then replace the supervisor with a model call.
"""Usage, from labs/module-09:  python lg_supervisor.py

The nodes are deterministic stand-ins for model calls, so this shows the routing and state mechanics only:
the supervisor returns where to go next (``Command(goto=...)``), and workers append to a reduced list.
"""
import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command


class TeamState(TypedDict):
    question: str
    findings: Annotated[list[str], operator.add]       # a reducer: workers append, nobody overwrites (Module 4 §2.2)
    done: list[str]


def supervisor(s: TeamState) -> Command[Literal["diagnostics", "change_risk", "finish"]]:
    for name in ("diagnostics", "change_risk"):         # in the lab: an LLM picks, from the findings so far
        if name not in s["done"]:
            return Command(goto=name, update={"done": s["done"] + [name]})
    return Command(goto="finish")


def diagnostics(s: TeamState) -> Command[Literal["supervisor"]]:
    return Command(goto="supervisor", update={"findings": ["diagnostics: readiness probe 30 s, start-up 41 s"]})


def change_risk(s: TeamState) -> Command[Literal["supervisor"]]:
    return Command(goto="supervisor", update={"findings": ["change_risk: DEP-8812 added a 35 s warm-up"]})


def finish(s: TeamState) -> dict:
    return {}


builder = StateGraph(TeamState)
for name, fn in [("supervisor", supervisor), ("diagnostics", diagnostics), ("change_risk", change_risk), ("finish", finish)]:
    builder.add_node(name, fn)
builder.add_edge(START, "supervisor")
builder.add_edge("finish", END)
team = builder.compile()

if __name__ == "__main__":
    print(team.invoke({"question": "payments-api rollout stuck", "findings": [], "done": []}))
