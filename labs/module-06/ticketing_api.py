# ticketing_api.py: the mock ticketing REST API behind the Service Desk MCP server (Module 6 guide §4.1)
"""Lab infrastructure, not MCP: the system of record the server wraps.

Run it from ``labs/module-06``::

    uvicorn ticketing_api:app --port 8081

* **Synthetic data.** Tickets come from ``data/tickets.json``; new ones and notes live in memory
  and vanish when the process stops.
* **One API key per service account**, generated on first start and kept in
  ``outputs/ticketing_keys.json`` (git-ignored) across restarts; delete the file to rotate them. ``service-desk-mcp`` may read, write and
  escalate; ``reporting`` may only read. Nobody holds ``admin``, so ``DELETE`` always answers 403.
* **``Idempotency-Key``** on ``POST /v1/tickets`` and ``POST /v1/tickets/{id}/escalations``: a repeated
  key returns the first result (marked ``replayed`` on escalations) instead of acting twice.
* **``TICKETING_DELAY_S``** slows every read, to rehearse timeouts (Lab 01 Part 4).
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
KEYS_FILE = HERE / "outputs" / "ticketing_keys.json"
LAB_TODAY = date(2026, 11, 30)                         # the same fixed "today" as Module 1's tools

ACCOUNTS: dict[str, set[str]] = {
    "service-desk-mcp": {"read", "write", "escalate"},  # what the server's tools need, and no more
    "reporting": {"read"},                             # the key the stdio variant runs with
}
PRIORITY_RANK = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}

state: dict = {"keys": {}, "tickets": [], "created": {}, "escalations": {}}


def load_fixtures() -> None:
    """Pristine tickets, no created tickets, no escalations."""
    state["tickets"] = [{**t, "created_by": "import", "notes": []}
                        for t in json.loads((HERE / "data" / "tickets.json").read_text(encoding="utf-8"))]
    state["created"], state["escalations"] = {}, {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the fixtures and mint one random key per account."""
    load_fixtures()
    KEYS_FILE.parent.mkdir(exist_ok=True)
    if KEYS_FILE.is_file():                                   # keep the keys across restarts: the server holds one
        stored = json.loads(KEYS_FILE.read_text())
    else:
        stored = {name: secrets.token_urlsafe(24) for name in ACCOUNTS}
        KEYS_FILE.write_text(json.dumps(stored, indent=1))
    state["keys"] = {key: name for name, key in stored.items()}
    yield


app = FastAPI(title="Mock ticketing API", version="1.0.0", lifespan=lifespan)


def account(scope: str):
    """Dependency: the caller's bearer key must belong to an account that holds ``scope``."""
    def check(authorization: Annotated[str | None, Header()] = None) -> str:
        key = (authorization or "").removeprefix("Bearer ").strip()
        name = state["keys"].get(key)
        if name is None:
            raise HTTPException(401, "Invalid or missing API key")
        if scope not in ACCOUNTS[name]:
            raise HTTPException(403, f"Account {name} lacks the {scope} permission")
        return name
    return check


async def slow() -> None:
    """Optional delay on reads, from TICKETING_DELAY_S."""
    await asyncio.sleep(float(os.environ.get("TICKETING_DELAY_S", "0") or 0))


def find(ticket_id: str) -> dict:
    for ticket in state["tickets"]:
        if ticket["id"] == ticket_id:
            return ticket
    raise HTTPException(404, f"No ticket {ticket_id}")


class NewTicket(BaseModel):
    service: str
    title: str = Field(min_length=1)
    summary: str = ""
    priority: Literal["P1", "P2", "P3", "P4"] = "P3"      # the API accepts any priority; the MCP tool does not
    deployment: str | None = None


class TicketPatch(BaseModel):
    note: str = Field(min_length=1, max_length=2000)
    status: Literal["open", "investigating", "mitigated", "resolved"] | None = None
    author: str = "unknown"


class Escalation(BaseModel):
    priority: Literal["P1", "P2"]
    page: str
    reason: str
    approved_by: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/_lab/reset", status_code=204)
async def lab_reset() -> None:
    """Lab only: put the fixtures back, so tests and labs can be re-run without restarting the mock. Keys stay."""
    load_fixtures()


@app.get("/v1/tickets")
async def list_tickets(
    service: str, days: int = Query(7, ge=1, le=365), limit: int = Query(5, ge=1, le=50),
    status: str | None = None, who: str = Depends(account("read")),
) -> dict:
    await slow()
    since = LAB_TODAY - timedelta(days=days)
    rows = [t for t in state["tickets"] if t["service"] == service and date.fromisoformat(t["opened"]) >= since
            and (status is None or t["status"] == status)]
    rows.sort(key=lambda t: t["opened"], reverse=True)
    return {"items": rows[:limit], "total": len(rows)}


@app.get("/v1/tickets/{ticket_id}")
async def get_ticket(ticket_id: str, who: str = Depends(account("read"))) -> dict:
    await slow()
    return find(ticket_id)


@app.post("/v1/tickets", status_code=201)
async def create_ticket(body: NewTicket, idempotency_key: Annotated[str | None, Header()] = None,
                        who: str = Depends(account("write"))) -> dict:
    if idempotency_key and idempotency_key in state["created"]:
        return find(state["created"][idempotency_key])        # the first result, not a second ticket
    number = max(int(t["id"].removeprefix("INC-")) for t in state["tickets"]) + 1
    ticket = {"id": f"INC-{number}", "service": body.service, "title": body.title, "status": "open",
              "priority": body.priority, "opened": LAB_TODAY.isoformat(), "deployment": body.deployment,
              "summary": body.summary, "resolution": None, "created_by": who, "notes": []}
    state["tickets"].append(ticket)
    if idempotency_key:
        state["created"][idempotency_key] = ticket["id"]
    return ticket


@app.patch("/v1/tickets/{ticket_id}")
async def patch_ticket(ticket_id: str, body: TicketPatch, who: str = Depends(account("write"))) -> dict:
    ticket = find(ticket_id)                                  # every call adds a note: not idempotent
    ticket["notes"].append({"at": f"{LAB_TODAY.isoformat()}T07:40:00Z", "author": body.author, "note": body.note})
    if body.status:
        ticket["status"] = body.status
    return ticket


@app.post("/v1/tickets/{ticket_id}/escalations", status_code=201)
async def escalate(ticket_id: str, body: Escalation, idempotency_key: Annotated[str | None, Header()] = None,
                   who: str = Depends(account("escalate"))) -> dict:
    ticket = find(ticket_id)
    if idempotency_key and idempotency_key in state["escalations"]:
        return {**state["escalations"][idempotency_key], "replayed": True}
    if PRIORITY_RANK[ticket["priority"]] <= PRIORITY_RANK[body.priority]:
        raise HTTPException(409, f"{ticket_id} is already {ticket['priority']}; escalate to a higher priority")
    record = {"ticket": ticket_id, "from": ticket["priority"], "to": body.priority, "paged": body.page,
              "reason": body.reason, "approved_by": body.approved_by, "replayed": False}
    ticket["priority"] = body.priority
    if idempotency_key:
        state["escalations"][idempotency_key] = record
    return record


@app.delete("/v1/tickets/{ticket_id}", status_code=204)
async def delete_ticket(ticket_id: str, who: str = Depends(account("admin"))) -> None:
    state["tickets"].remove(find(ticket_id))                  # unreachable: no account holds admin
