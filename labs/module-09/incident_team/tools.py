"""Read-only tools over the synthetic scenario data (the same systems as Modules 3 to 8).

Every tool returns a dict and never raises for a bad argument: it returns ``error_message`` so an agent
can correct itself (Module 1 §4). Nothing here writes anything.
"""

from __future__ import annotations

import re

from .settings import load

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "of", "to", "and", "is", "in", "on", "after", "for", "with", "it", "my", "this", "that", "why", "how", "what"}


def _known(service: str) -> bool:
    return service in load("services.json")


def get_service(service: str) -> dict:
    """Return a service's catalogue entry: owner team, tier, latest deployment and what it depends on."""
    if not _known(service):
        return {"error_message": f"Unknown service {service!r}. Known: {', '.join(load('services.json'))}"}
    return {"service": service, **load("services.json")[service]}


def get_diagnostics(service: str) -> dict:
    """Run the pipeline, configuration and dependency checks for ONE service, e.g. "payments-api".

    Use for the state right now: why a rollout is stuck, whether a service is healthy, what its probes say.
    Not for history (use search_changes or search_tickets) and not for how-to guidance (use search_kb).
    """
    if not _known(service):
        return {"error_message": f"Unknown service {service!r}. Known: {', '.join(load('services.json'))}"}
    return {"service": service, **load("diagnostics.json")[service]}


def search_changes(service: str = "") -> dict:
    """List deployments and change requests (DEP- and CR- IDs), newest first, optionally for one service.

    Use for "what changed", "is DEP-8812 to blame", "is CR-3318 safe". Leave service empty to search all services.
    """
    if service and not _known(service):
        return {"error_message": f"Unknown service {service!r}. Known: {', '.join(load('services.json'))}"}
    rows = [c for c in load("changes.json") if not service or c["service"] == service]
    rows.sort(key=lambda c: c["started_at"] or "9999", reverse=True)
    return {"service": service or "all", "changes": rows}


def search_tickets(service: str) -> dict:
    """List incident tickets (INC- IDs) for ONE service, with status and resolution, newest first.

    Use to find out whether this has happened before and how it was fixed.
    """
    if not _known(service):
        return {"error_message": f"Unknown service {service!r}. Known: {', '.join(load('services.json'))}"}
    rows = sorted((t for t in load("tickets.json") if t["service"] == service), key=lambda t: t["opened"], reverse=True)
    return {"service": service, "tickets": rows}


def search_kb(query: str) -> dict:
    """Search the knowledge base (KB- IDs) for fixes and how-to articles. Use plain keywords from the symptom."""
    words = {w for w in _WORD.findall(query.lower()) if w not in _STOP and len(w) > 2}
    scored = []
    for article in load("kb_articles.json"):
        haystack = set(_WORD.findall(" ".join([article["title"], article["symptoms"], *article["tags"]]).lower()))
        score = len(words & haystack)
        if score:
            scored.append((score, article))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    return {"query": query, "articles": [a for _, a in scored[:2]]}


def get_dependencies(service: str) -> dict:
    """Return the services that DEPEND ON ``service`` (its dependents) and the ones it depends on, one hop."""
    if not _known(service):
        return {"error_message": f"Unknown service {service!r}. Known: {', '.join(load('services.json'))}"}
    services = load("services.json")
    return {"service": service, "depends_on": services[service]["depends_on"],
            "dependents": sorted(name for name, s in services.items() if service in s["depends_on"])}


def ids_in(text: str) -> list[str]:
    """Every INC-, KB-, DEP-, POL- and CR- ID in ``text``, in order of first appearance."""
    return list(dict.fromkeys(re.findall(r"\b(?:INC|KB|DEP|POL|CR)-\d{3,4}\b", text)))
