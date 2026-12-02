"""Module 2 additions to the toolkit: runbooks, pod logs and incident notes.

``get_runbook`` and raw ``fetch_pod_logs`` are what a naive agent is given: they
return everything. ``search_runbook`` returns only the sections that match a
symptom (select), and ``save_incident_note`` writes durable facts to session
state (write). Like ``tools.py``, every tool reads synthetic fixtures under
``data/`` and never changes anything.
"""

from __future__ import annotations

import re
from pathlib import Path

from google.adk.tools import ToolContext

from .tools import _find_data_dir

MAX_SECTION_CHARS = 1500
MAX_NOTES = 12


def _data() -> Path:
    return _find_data_dir()


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def get_runbook(service: str) -> dict:
    """Return the full operations runbook for a service.

    Args:
        service: Service name exactly as in the service catalogue, e.g. "payments-api".
    """
    path = _data() / "runbooks" / f"{service}.md"
    if not path.is_file():
        return {"status": "error", "error_message": f"No runbook for '{service}'."}
    return {"status": "success", "service": service, "runbook": path.read_text(encoding="utf-8")}


def search_runbook(service: str, query: str, max_sections: int = 2) -> dict:
    """Return only the runbook sections that match a symptom or task.

    Args:
        service: Service name exactly as in the service catalogue.
        query: The symptom or task, e.g. "readiness probe timeout" or "rollback".
        max_sections: How many sections to return, between 1 and 3.
    """
    path = _data() / "runbooks" / f"{service}.md"
    if not path.is_file():
        return {"status": "error", "error_message": f"No runbook for '{service}'."}
    terms = _words(query)
    scored = []
    for section in re.split(r"(?m)^## ", path.read_text(encoding="utf-8"))[1:]:   # one per heading
        heading, _, body = section.partition("\n")
        score = 2 * len(terms & _words(heading)) + len(terms & _words(body))
        if score:
            scored.append((score, heading.strip(), body.strip()[:MAX_SECTION_CHARS]))
    scored.sort(key=lambda s: -s[0])
    hits = [{"heading": h, "text": t} for _, h, t in scored[: max(1, min(max_sections, 3))]]
    return {"status": "success", "service": service, "sections": hits,
            **({} if hits else {"note": "No section matched; try a symptom such as 'probe' or 'rollback'."})}


def fetch_pod_logs(deployment: str) -> dict:
    """Return the recent pod logs for a deployment's new pods.

    Args:
        deployment: Deployment ID, e.g. "DEP-8812".
    """
    path = _data() / "logs" / f"{deployment}.log"
    if not path.is_file():
        return {"status": "error", "error_message": f"No logs for '{deployment}'. Use a DEP- ID from a ticket."}
    return {"status": "success", "deployment": deployment,
            "lines": path.read_text(encoding="utf-8").splitlines()}


def save_incident_note(note: str, tool_context: ToolContext) -> dict:
    """Record one durable fact about the current incident: a decision, owner, measurement or open action.

    Args:
        note: One short sentence with any IDs, e.g. "02:10 decided not to roll back DEP-8812 (month-end)".
    """
    notes = tool_context.state.get("incident_notes", "").splitlines()[-(MAX_NOTES - 1):] + [f"- {note}"]
    tool_context.state["incident_notes"] = "\n".join(notes)   # session state: survives compaction
    return {"status": "success", "notes_kept": len(notes)}
