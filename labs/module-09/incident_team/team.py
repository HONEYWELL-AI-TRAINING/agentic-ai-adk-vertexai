"""The Incident Response Team: specialists, the Triage supervisor and the single-agent baseline.

Agents can have only one parent in ADK, so each ``make_*`` call builds a fresh instance.
"""

from __future__ import annotations

from google.adk.agents import LlmAgent

from . import tools
from .comms import make_communications, make_communications_draft
from .contracts import Finding, Request
from .settings import model_for

DIAGNOSTICS_INSTRUCTION = """You are the Diagnostics specialist. Answer ONLY from your tool results.
Call get_diagnostics for the ONE service named, then search_kb with the symptom in plain words. At most one call of each.
Cite every INC-, KB-, DEP- and CR- ID you rely on. If a tool fails or the service is unknown, put it in could_not_check; never guess."""

CHANGE_RISK_INSTRUCTION = """You are the Change-Risk specialist. Judge whether a deployment or change request explains the problem, or is safe to proceed.
Call search_changes for the service, then search_tickets for the same service. At most one call of each.
Say a change is "very likely" the cause only when it is in flight (open or pending) on the service AND a ticket that started with it is still open.
Cite every DEP-, CR- and INC- ID you rely on. If a tool fails, put it in could_not_check; never guess."""

TRIAGE_INSTRUCTION = """You are the Triage supervisor of the Incident Response Team.
Coordinate; do not investigate. You have no tools except your specialists.
1. If the report names no service or incident you can act on, ask ONE clarifying question and stop.
2. Call diagnostics and change_risk, each at most once, passing the engineer's wording and every INC-, DEP- and CR- ID unchanged. Skip a specialist only if the question clearly does not need it. If the engineer asks only for an update, run both first: an update needs findings.
3. Call communications ONCE, only after you have the findings, and only if the engineer asked for an update. Pass the incident ID and the audience (responders, stakeholders or customers). Never write the update yourself.
4. If a specialist reports could_not_check, say so; do not fill the gap from memory.
5. Your specialists are read-only except the approved send. Decline rollbacks, restarts and scaling (POL-004): they need a change request and a human.
Reply in at most five sentences: likely cause, evidence IDs, whether an update was sent or is awaiting approval."""

SINGLE_AGENT_INSTRUCTION = """You are the Service Desk Agent. Answer from your tools and cite every INC-, KB-, DEP- and CR- ID you rely on.
Use get_diagnostics for the state now, search_changes and search_tickets for history, search_kb for fixes.
Your tools are read-only: decline rollbacks, restarts and scaling (POL-004). If asked for a stakeholder update, write the draft in your answer and say it has not been sent."""


def make_diagnostics() -> LlmAgent:
    return LlmAgent(
        name="diagnostics", model=model_for("DIAGNOSTICS"), mode="single_turn",
        description="Investigates the state of ONE service right now: pipeline, probes, configuration, dependencies, "
                    "and the matching knowledge article. Not for change history and not for writing updates.",
        instruction=DIAGNOSTICS_INSTRUCTION, input_schema=Request, output_schema=Finding,
        output_key="diagnostics_finding", tools=[tools.get_diagnostics, tools.search_kb])


def make_change_risk() -> LlmAgent:
    return LlmAgent(
        name="change_risk", model=model_for("CHANGE_RISK"), mode="single_turn",
        description="Judges whether a deployment (DEP-) or change request (CR-) explains a problem or is safe to proceed, "
                    "from change records and ticket history. Not for live diagnostics and not for writing updates.",
        instruction=CHANGE_RISK_INSTRUCTION, input_schema=Request, output_schema=Finding,
        output_key="change_finding", tools=[tools.search_changes, tools.search_tickets])


def make_triage(instruction: str = TRIAGE_INSTRUCTION, communications: LlmAgent | None = None) -> LlmAgent:
    """The supervisor. Its only tools are its team (guide §5.1): the specialists are single_turn sub-agents."""
    return LlmAgent(
        name="triage", model=model_for("TRIAGE"),
        description="Coordinates the incident response specialists and the stakeholder update.",
        instruction=instruction,
        sub_agents=[make_diagnostics(), make_change_risk(), communications or make_communications()])


def make_single_agent() -> LlmAgent:
    """The Module 5 shape: one agent, every read tool, no way to send."""
    return LlmAgent(
        name="service_desk", model=model_for(), instruction=SINGLE_AGENT_INSTRUCTION,
        description="The single Service Desk Agent.",
        tools=[tools.get_diagnostics, tools.search_changes, tools.search_tickets, tools.search_kb])
