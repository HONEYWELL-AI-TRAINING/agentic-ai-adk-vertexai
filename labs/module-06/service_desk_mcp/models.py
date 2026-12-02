# service_desk_mcp/models.py: typed inputs and structured outputs, the server's contract (Module 6 guide §3.2)
"""Reusable constraints and result models. FastMCP turns these into ``inputSchema`` and
``outputSchema`` and validates every call against them before any tool code runs."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Service = Literal["payments-api", "orders-api", "identity-svc"]          # the service catalogue
TicketId = Annotated[str, Field(pattern=r"^INC-\d{4}$", description='Ticket ID, e.g. "INC-2041"')]
DeploymentId = Annotated[str, Field(pattern=r"^DEP-\d{4}$", description='Deployment ID, e.g. "DEP-8812"')]
EngineerId = Annotated[str, Field(pattern=r"^eng-\d{3}$", description='The approving engineer, e.g. "eng-104"')]


class TicketSummary(BaseModel):
    """The seven fields Module 1's ``search_tickets`` returned: the contract the agent depends on."""

    id: str
    title: str
    status: str
    priority: str
    opened: str
    deployment: str | None
    resolution: str | None


class TicketSearch(BaseModel):
    status: Literal["success"] = "success"
    service: str
    days: int
    tickets: list[TicketSummary]


class Note(BaseModel):
    at: str
    author: str
    note: str


class Ticket(BaseModel):
    id: str
    service: str
    title: str
    summary: str
    status: str
    priority: str
    opened: str
    deployment: str | None
    resolution: str | None
    created_by: str
    notes: list[Note] = []


class TicketResult(BaseModel):
    status: Literal["success"] = "success"
    ticket: Ticket


class EscalationResult(BaseModel):
    status: Literal["success"] = "success"
    ticket: str
    priority_from: str
    priority_to: str
    paged: str
    replayed: bool
