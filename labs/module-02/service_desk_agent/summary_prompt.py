# service_desk_agent/summary_prompt.py: the running-summary prompt (Module 2 guide §5.3)
"""What the compaction summariser must keep. ADK fills in {conversation_history}."""

# TODO (Lab 02 Part 4): replace None with your incident summary prompt, a string that contains
# {conversation_history} exactly once and no other braces. Say what to keep (IDs exactly as
# written, roles, decisions with times and reasons, measurements, open actions, team preferences,
# tool names), what to drop, and a word limit. None keeps ADK's built-in summary prompt.
#
# A skeleton to start from:
#   """You maintain the running summary of an incident thread for an on-call agent.
#   Rewrite one summary from the earlier summary (if present) and the new messages below.
#   Keep: ...
#   Drop: ...
#   At most ... words.
#
#   {conversation_history}"""
INCIDENT_SUMMARY_PROMPT = None
