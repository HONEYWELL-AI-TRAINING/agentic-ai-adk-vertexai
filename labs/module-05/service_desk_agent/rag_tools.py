# service_desk_agent/rag_tools.py: one retrieval tool per kind of source, so the agent can route (Module 3 guide §4.2)
"""The knowledge base and the change records as ADK function tools.

The live tool (``run_diagnostic``) and incident history (``search_tickets``) come from
Module 1's ``tools.py``. Each docstring is the routing contract the model reads.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from . import kb

MAX_CHUNKS = 8


def lab_now() -> datetime:
    """The lab pins the clock to Sat 28 Nov 07:40 UTC, so "last night" is the same window on every run."""
    return datetime.fromisoformat(os.environ.get("LAB_NOW", "2026-11-28T07:40:00+00:00"))


async def search_knowledge(query: str, service: str | None = None, top_k: int = 5) -> dict:
    """Hybrid search over runbook sections, KB articles, postmortems and policies.

    Use it for symptoms, procedures, limits and known fixes. It holds no live
    status and no change records.

    Args:
        query: A few keywords in the runbook's vocabulary, e.g. "readiness probe timeout start-up".
        service: Optional catalogue service to filter on, e.g. "payments-api".
        top_k: How many documents to return, between 1 and 8.
    """
    rows = await kb.hybrid_search(query, service=service or "", top=max(1, min(top_k, MAX_CHUNKS)))
    return {"status": "success", "query": query, "chunks": [
        {"id": r["doc_id"], "title": r["title"], "text": r["body"][:1200], "updated": str(r["updated_at"])}
        for r in rows]}


CHANGES_SQL = """
SELECT id, service, title, status, started_at, ended_at
FROM change_records
WHERE started_at >= %(since)s AND started_at < %(until)s
  AND (%(service)s::text IS NULL OR service = %(service)s)
ORDER BY started_at
"""


def _utc(value: str) -> datetime:
    """Parse ISO 8601; a time without an offset is taken as UTC."""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


async def search_changes(since: str, until: str, service: str | None = None) -> dict:
    """Return change records (DEP- releases and CR- change requests) that started in a UTC window.

    Use it for "what changed?" questions. Check each record's status: a change
    that is waiting for approval is not live.

    Args:
        since: Window start, ISO 8601 UTC, e.g. "2026-11-27T18:00:00Z". Turn words such as
            "last night" into times first.
        until: Window end, ISO 8601 UTC.
        service: Optional component that changed. Leave it empty to see changes to
            dependencies such as databases too.
    """
    try:
        window = {"since": _utc(since), "until": _utc(until)}
    except (TypeError, ValueError):
        return {"status": "error", "error_message":
                f"since and until must be ISO 8601 UTC times, got since={since!r}, until={until!r}"}
    if kb.using_postgres():
        async with await kb.connect() as conn:
            rows = await (await conn.execute(CHANGES_SQL, window | {"service": service or None})).fetchall()
    else:                                               # the in-memory copy of the same table
        rows = [r for r in kb.load_changes()
                if window["since"] <= r["started_at"] < window["until"] and (not service or r["service"] == service)]
        rows.sort(key=lambda r: r["started_at"])
    return {"status": "success", "changes": [
        {"id": r["id"], "service": r["service"], "title": r["title"], "status": r["status"],
         "started_at": r["started_at"].isoformat(), "ended_at": r["ended_at"] and r["ended_at"].isoformat()}
        for r in rows]}
