# service_desk_agent/descriptions.py: the routing contract of each specialist (Module 8 guide §4.1)
"""What the parent's model reads about a specialist: its name, this description and its input schema.
Nothing else about the specialist reaches the router, so routing quality is the quality of these sentences.

A good description has four parts: what it does, the words a user is likely to use, what it is **not**
for (the boundary against its neighbours), and what it returns.

* ``V1``: the first draft most teams write. Lab 02 Part 3 shows what it costs.
* ``DESCRIPTIONS``: what the router uses. You write it in Lab 02 Part 3 and edit it in Lab 03 Part 4.
"""

from __future__ import annotations

V1 = {
    "change_risk": "Handles deployments and changes.",
    "diagnostics": "Handles deployments that fail and incidents.",
    "knowledge": "Handles questions about services and incidents.",
}

# TODO (Lab 02 Part 3): replace V1 with four-part descriptions (what it does, the words users use, what it is NOT for,
#   what it returns). Use templates/specialist-design-sheet.md. Lab 03 Part 4 edits them again after the confusion matrix.
DESCRIPTIONS = dict(V1)          # the router reads this dictionary; keep it under version control next to the routing set
