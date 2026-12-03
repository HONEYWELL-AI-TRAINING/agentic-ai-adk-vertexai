"""The Incident Response Team, shaped for ``adk deploy agent_engine``.

Compare with ``labs/module-09/adk_apps/incident_response/agent.py``: that file finds the team by editing ``sys.path`` to reach
the lab folder. A deployed image has no lab folder, so this one imports ``incident_team`` as an ordinary package. Whoever
deploys must **stage** that package (and the data folder it reads) next to this file: ``release/stage.py`` does it.
"""
from incident_team import comms, team

root_agent = team.make_triage(communications=comms.make_communications())
