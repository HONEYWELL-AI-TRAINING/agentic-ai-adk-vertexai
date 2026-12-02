# service_desk_agent/summary_prompt.py: the running-summary prompt (Module 2 guide §5.3)
"""What the compaction summariser must keep. ADK fills in {conversation_history}."""

INCIDENT_SUMMARY_PROMPT = """You maintain the running summary of an incident thread for an on-call agent.
Rewrite one summary from the earlier summary (if present) and the new messages below.
Keep: incident, deployment, ticket, article and change IDs exactly as written; who holds
which role; decisions with their times and reasons; measurements; open actions; team
preferences stated by users; the names of tools called. Drop greetings, status pings and
repeated log lines. At most 250 words.

{conversation_history}"""
