"""The change-window review (a dynamic workflow with a human gate) for ``adk web``.

    adk web adk_apps          # from labs/module-09, then pick "change_review" and send e.g. CR-3322
"""
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(MODULE), str(MODULE.parent / "setup")]

from lab_env import configure  # noqa: E402

configure(MODULE)

from incident_team import change_review  # noqa: E402

app = change_review.build_change_review()
