"""Typed hand-offs between the agents and workflow steps (Module 9 guide §5.3).

Each contract is a pydantic model, so a malformed hand-off fails at the boundary instead of three steps later.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ID_PATTERN = r"\b(?:INC|KB|DEP|POL|CR)-\d{3,4}\b"


class Triage(BaseModel):
    """The intake classification (Lab 01)."""

    category: Literal["incident", "self_service", "security", "access"]
    severity: Literal["P1", "P2", "P3", "P4"]
    service: str | None = None
    reason: str = Field(description="One short sentence: which rule or signal decided this")


class Request(BaseModel):
    """What the supervisor sends a specialist."""

    question: str = Field(description="The engineer's wording, with every INC-, DEP- and CR- ID unchanged")
    service: str | None = Field(default=None, description='The service the question is about, e.g. "payments-api"')


class Finding(BaseModel):
    """What a specialist writes to shared state (one writer per key)."""

    answer: str = Field(description="At most three sentences, plain language")
    evidence: list[str] = Field(description="Every INC-, KB-, DEP-, CR- and POL- ID the answer relies on")
    confidence: Literal["high", "medium", "low"]
    could_not_check: list[str] = Field(default_factory=list, description="What you could not check, and why")


class UpdateRequest(BaseModel):
    """The hand-off into Communications: a Literal, so a wrong audience cannot be invented."""

    incident: str = Field(pattern=r"^INC-\d{4}$", description='The incident, e.g. "INC-2041"')
    audience: Literal["responders", "stakeholders", "customers"] = "stakeholders"


class Draft(BaseModel):
    """What Communications produces before anything is sent."""

    incident: str
    audience: str
    subject: str = Field(description="At most 80 characters")
    body: str = Field(description="At most 120 words, plain language, no root cause that is not in the findings")
    cites: list[str] = Field(description="INC-, DEP-, CR- and KB- IDs used; each must appear in a finding")
    status: Literal["awaiting_approval", "cannot_draft"]


class SendResult(BaseModel):
    """What the gated Communications agent reports after the human decided."""

    status: Literal["sent", "rejected", "error"]
    detail: str = Field(description="One sentence: who approved it, or why it did not go out")


class Step(BaseModel):
    """One step of a dynamic plan (Lab 04)."""

    name: str = Field(description="One of the allowed step names")
    why: str = Field(description="One short sentence")


class Plan(BaseModel):
    """A planner's proposal. Code validates it before anything runs (Lab 04 Part 1)."""

    steps: list[Step]
