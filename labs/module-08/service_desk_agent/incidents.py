# service_desk_agent/incidents.py: the incident record and the one write the workflow makes (Module 4 guide §3.6)
"""``escalate_incident`` is the first tool in the course that changes something, so it is
idempotent: a second call with the same key returns the first record instead of paging twice.
The store is a JSONL file under ``data/``; in production it is the ticketing API with an
idempotency key, or an upsert on a unique column.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .tools import _find_data_dir, _load


def get_ticket(incident: str) -> dict:
    """Return one incident ticket by ID, e.g. "INC-2041"."""
    for ticket in _load("tickets.json"):
        if ticket["id"] == incident:
            return ticket
    raise KeyError(f"No ticket {incident!r}")


def get_service(service: str) -> dict:
    """Return a service's catalogue entry: owner team, tier, latest deployment."""
    return _load("services.json")[service]


def escalate_incident(key: str, incident: str, priority: str, page: str, request: str, approved_by: str) -> dict:
    """Raise an incident's priority and page the on-call rota, once per idempotency key."""
    path = _find_data_dir() / "escalations.jsonl"
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            if record["key"] == key:                       # already done: report it, don't repeat it
                return record | {"status": "exists"}
    record = {"key": key, "incident": incident, "priority": priority, "page": page, "request": request,
              "approved_by": approved_by, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    with path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(record) + "\n")
    return record | {"status": "created"}
