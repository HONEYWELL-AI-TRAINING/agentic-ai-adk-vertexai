# service_desk_agent/agent_m02.py: the naive, engineered and memory Service Desk Agents (Module 2 guide §7.3)
"""Three agents, one per layer of the experiment, and ``build_app`` for each arm.

* ``naive_agent``: Module 1 v1 plus the raw runbook and log tools. Everything in, nothing out.
* ``engineered_agent``: a stable prefix, a templated suffix, selected and trimmed tool output,
  a request budget and incident notes (Lab 02).
* ``memory_agent``: the engineered agent plus user and team long-term memory (Lab 03).
"""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from .agent import INSTRUCTION as M01_INSTRUCTION
from .context_meter import ContextMeter
from .context_policy import caching, enforce_budget, make_compaction, trim_tool_output
from .memory_policy import remember_user_turns
from .ops_tools import fetch_pod_logs, get_runbook, save_incident_note, search_runbook
from .summary_prompt import INCIDENT_SUMMARY_PROMPT
from .team_memory import recall_team_conventions
from .tools import run_diagnostic, search_kb, search_tickets

MODEL = os.environ["AGENT_MODEL"]
APP_NAME = "service_desk_agent"          # matches the folder name, so adk web finds its sessions

# --- naive: everything in, nothing out ---------------------------------------
naive_agent = LlmAgent(
    name="service_desk_agent", model=MODEL, instruction=M01_INSTRUCTION,
    tools=[search_tickets, search_kb, run_diagnostic, get_runbook, fetch_pod_logs],
)

# --- engineered: stable prefix, templated suffix, budgeted tools --------------
STATIC_RULES = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about failing deployments and service incidents.

How to work:
1. If the question does not name a service you can act on, ask ONE clarifying
   question and stop. Do not guess a service name.
2. Check ticket history first, then the knowledge base, then run at most two
   diagnostics. Never call the same tool with the same arguments twice.
3. Cite every ticket (INC-...), article (KB-...) and deployment (DEP-...) you rely on.
4. If a tool returns status "error", read error_message and either fix the
   arguments once or tell the user what you could not check.
5. Your tools are read-only (POL-004). If asked to change something (restart,
   roll back, scale), decline in one sentence and call no tools.
6. For runbooks, call search_runbook with the symptom. Logs arrive trimmed to the
   signal lines; do not fetch the same deployment's logs twice.
7. The conversation may begin with a summary of earlier messages. Trust it for
   decisions and IDs; if it lacks something you need, say so instead of guessing.
   When a decision, owner, measurement or open action is stated, save it with
   save_incident_note.

Answer in at most five sentences: likely cause, evidence, next step."""

DYNAMIC_CONTEXT = """Caller: {user:display_name?} (team {user:team?}).
Incident notes so far: {incident_notes?}"""

engineered_agent = LlmAgent(
    name="service_desk_agent", model=MODEL,
    static_instruction=STATIC_RULES,          # identical on every call: cacheable prefix
    instruction=DYNAMIC_CONTEXT,              # templated per session; sent after the prefix
    tools=[search_tickets, search_kb, run_diagnostic, search_runbook, fetch_pod_logs, save_incident_note],
    after_tool_callback=trim_tool_output,
    before_model_callback=enforce_budget,
)

# --- memory: the engineered agent plus user and team long-term memory --------
MEMORY_RULES = """
Memory:
8. Past preferences may appear in a PAST_CONVERSATIONS block. Follow them unless
   the user overrides them now.
9. For how the caller's team prefers to run deployments and incidents, call
   recall_team_conventions. POL- policies outrank team conventions, and team
   conventions outrank the knowledge base."""

memory_agent = engineered_agent.clone(update={
    "static_instruction": STATIC_RULES + "\n" + MEMORY_RULES,
    "tools": [*engineered_agent.tools, PreloadMemoryTool(), recall_team_conventions],
    "after_agent_callback": remember_user_turns,
})


def build_app(agent: LlmAgent = memory_agent, *, compact: bool = True, cache: bool = False,
              summary_prompt: str | None = INCIDENT_SUMMARY_PROMPT) -> App:
    """One App per experiment arm; each gets its own ContextMeter (``app.plugins[0]``)."""
    return App(
        name=APP_NAME,
        root_agent=agent,
        plugins=[ContextMeter(), ReflectAndRetryToolPlugin(max_retries=2)],
        events_compaction_config=make_compaction(summary_prompt) if compact else None,
        context_cache_config=caching if cache else None,
    )


app = build_app()                          # the Module 2 Solution Build: what adk web serves
