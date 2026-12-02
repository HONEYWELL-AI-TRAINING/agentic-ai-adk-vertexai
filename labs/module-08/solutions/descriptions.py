# service_desk_agent/descriptions.py: the routing contract of each specialist (Module 8 guide §4.1)
"""What the parent's model reads about a specialist: its name, this description and its input schema.
Nothing else about the specialist reaches the router, so routing quality is the quality of these sentences.

A good description has four parts: what it does, the words a user is likely to use, what it is **not**
for (the boundary against its neighbours), and what it returns.

* ``V1``: the first draft most teams write. Lab 02 Part 3 shows what it costs.
* ``V2``: a four-part draft. Lab 03 Part 3 shows that its boundaries still overlap.
* ``V3``: the description pair edited together after reading the confusion matrix (Lab 03 Part 4).
* ``DESCRIPTIONS``: what the router uses. Keep it under version control next to the routing set.
"""

from __future__ import annotations

V1 = {
    "change_risk": "Handles deployments and changes.",
    "diagnostics": "Handles deployments that fail and incidents.",
    "knowledge": "Handles questions about services and incidents.",
}

V2 = {
    "change_risk": (
        "Scores the risk of a change from change records and tickets: what was deployed recently, whether a "
        "change is live or waiting for approval, and whether a rollback is safe. "
        "Not for runbook questions. Returns a finding with the DEP-, CR- and INC- IDs it relied on."),
    "diagnostics": (
        "Finds why a deployment or pipeline is failing: pipeline, config and dependency checks, pod logs, "
        "readiness probes, CI runs, and what caused a failure or an incident. "
        "Not for change-window or approval questions. Returns a finding with evidence IDs."),
    "knowledge": (
        "Looks up known fixes and procedures: runbooks, KB articles, postmortems and policies, and how a problem "
        "was fixed before. Not for live system state or change records. Returns the article or runbook "
        "section with its ID."),
}

V3 = {
    "change_risk": (
        "Scores the risk of a change from change records and tickets: what was deployed or changed recently, "
        "whether a change is live or waiting for approval, whether a deployment came before an incident, "
        "and whether a rollback or release is safe. "
        "Not for diagnosing why a pipeline or pod is failing, and not for runbook or known-fix questions. "
        "Returns a finding with the DEP-, CR- and INC- IDs it relied on."),
    "diagnostics": (
        "Finds why a deployment or pipeline is failing right now: pipeline, config and dependency checks, pod "
        "logs and CI runs. "
        "Not for change-window, approval or rollback-safety questions, and not for runbook, documented or "
        "known-fix questions. Returns a finding with evidence IDs."),
    "knowledge": V2["knowledge"],
}

DESCRIPTIONS = dict(V3)          # TODO (Lab 02 Part 3, Lab 03 Part 4): the router reads this dictionary
