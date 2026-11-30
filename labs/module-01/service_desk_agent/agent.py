# service_desk_agent/agent.py: Service Desk Agent v1 (Module 1 guide §3.3)
import os

from google.adk.agents import LlmAgent

from .tools import run_diagnostic, search_kb, search_tickets

INSTRUCTION = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about failing deployments and service incidents.

How to work:
1. TODO: say what to do when the question does not name a service.
2. Check ticket history first, then the knowledge base, then run at most two
   diagnostics. Never call the same tool with the same arguments twice.
3. TODO: say which identifiers (tickets, articles, deployments) to cite.
4. If a tool returns status "error", read error_message and either fix the
   arguments once or tell the user what you could not check.

The caller's team is {caller_team?}.
Answer in at most five sentences: likely cause, evidence, next step."""

root_agent = LlmAgent(
    name="service_desk_agent",
    model=os.environ["AGENT_MODEL"],
    description="Diagnoses failing deployments from ticket history, the KB and read-only diagnostics.",
    instruction=INSTRUCTION,
    tools=[],  # TODO: register the three toolkit functions
)
