"""The Incident Response Team for ``adk web``: a Triage supervisor over three specialists, with the approval gate.

    adk web adk_apps          # from labs/module-09, then pick "incident_response"
"""
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(MODULE), str(MODULE.parent / "setup")]

from lab_env import configure  # noqa: E402

configure(MODULE)

from incident_team import comms, team  # noqa: E402

root_agent = team.make_triage(communications=comms.make_communications())
