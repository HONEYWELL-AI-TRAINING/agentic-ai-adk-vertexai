"""The Communications agent and its gated tool (Module 9 guide §5.3 and §6.2).

``send_stakeholder_update`` is the only tool in the team that changes anything. The pause lives in the
tool's execution path (``FunctionTool(require_confirmation=...)``), not in an instruction the model could
skip. The tool then checks WHO approved (``approvals.authorise``) and sends once per content.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool, ToolContext

from . import approvals
from .contracts import Draft, SendResult, UpdateRequest
from .settings import OUTPUT_DIR, model_for

OUTBOX = OUTPUT_DIR / "outbox.jsonl"          # stands in for the mail system; one row per message sent
AUDIT = approvals.AuditLog()


def reset_outbox() -> None:
    OUTBOX.unlink(missing_ok=True)


def outbox() -> list[dict]:
    if not OUTBOX.is_file():
        return []
    return [json.loads(line) for line in OUTBOX.read_text(encoding="utf-8").splitlines() if line.strip()]


def needs_approval(incident: str, audience: str, subject: str, body: str, **_) -> bool:
    """The gate's predicate. It receives the tool's arguments plus ADK's own keyword arguments, so ``**_`` is required."""
    return approvals.needs_approval(audience)


def make_send_tool(authorise: Callable[..., approvals.Verdict] = approvals.authorise) -> Callable[..., dict]:
    """Build ``send_stakeholder_update`` around an ``authorise(by, requester, audience)`` function.

    Lab 03 passes your own ``authorise``; the default is the reference in ``approvals.py``.
    """

    def send_stakeholder_update(incident: str, audience: str, subject: str, body: str, tool_context: ToolContext) -> dict:
        """Send the incident update. For stakeholders and customers it runs only after a human approved it."""
        confirmation = tool_context.tool_confirmation
        payload = (confirmation.payload or {}) if confirmation else {}
        requester = tool_context.user_id
        verdict = authorise(payload.get("by"), requester, audience)
        if not verdict.ok:                                              # fail closed: no valid approval, no send
            AUDIT.record("refused", incident=incident, audience=audience, requester=requester, reason=verdict.reason)
            return {"status": "error", "error_message": verdict.reason}
        edits = payload.get("edits") or {}
        sent_subject, sent_body = edits.get("subject", subject), edits.get("body", body)    # the EDITED text is what executes
        key = hashlib.sha256(f"{incident}|{audience}|{sent_body}".encode()).hexdigest()[:16]
        for row in outbox():
            if row["key"] == key:                                       # a resume must not send twice (Module 4 §3.6)
                return row | {"replayed": True}
        row = {"key": key, "status": "sent", "incident": incident, "audience": audience, "subject": sent_subject,
               "body": sent_body, "approved_by": list(verdict.approvers), "requester": requester,
               "edited": bool(edits)}
        OUTBOX.parent.mkdir(parents=True, exist_ok=True)
        with OUTBOX.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
        AUDIT.record("sent", incident=incident, audience=audience, approved_by=list(verdict.approvers), requester=requester,
                     edited=bool(edits), requested_body=body, executed_body=sent_body)
        return row

    return send_stakeholder_update


COMMUNICATIONS_DESCRIPTION = (
    "Drafts, and for stakeholders sends after human approval, the incident update from the findings. Needs an "
    "incident ID and an audience. Not for investigating.")

DRAFT_INSTRUCTION = """You are the Communications agent. Write a short plain-language update for the incident.
Findings so far: diagnostics: {diagnostics_finding?} change risk: {change_finding?}
1. Use only facts and IDs that appear in the findings above. If they are empty, report status cannot_draft.
2. Keep the subject under 80 characters and the body under 120 words. No jargon, no root cause that is not in the findings.
3. You cannot send anything. Report status awaiting_approval with the draft."""

SEND_INSTRUCTION = """You are the Communications agent. Write a short plain-language update for the incident.
Findings so far: diagnostics: {diagnostics_finding?} change risk: {change_finding?}
1. Use only facts and IDs that appear in the findings above. If they are empty, say you cannot draft yet and stop.
2. Keep the subject under 80 characters and the body under 120 words. No jargon, no root cause that is not in the findings.
3. Call send_stakeholder_update exactly once with your draft. The tool asks a human to approve it first.
4. If the tool reports that the call was rejected or refused, say so and stop. Do not redraft or retry."""


def make_communications_draft() -> LlmAgent:
    """Draft only (Lab 02): returns a ``Draft`` and has no way to send anything."""
    return LlmAgent(name="communications", model=model_for("COMMUNICATIONS"), mode="single_turn",
                    description=COMMUNICATIONS_DESCRIPTION, instruction=DRAFT_INSTRUCTION,
                    input_schema=UpdateRequest, output_schema=Draft, output_key="update_draft")


def make_communications(authorise: Callable[..., approvals.Verdict] = approvals.authorise) -> LlmAgent:
    """The gated Communications agent (Lab 03): drafts, then calls the gated send tool."""
    tool = FunctionTool(make_send_tool(authorise), require_confirmation=needs_approval)
    return LlmAgent(name="communications", model=model_for("COMMUNICATIONS"), mode="single_turn",
                    description=COMMUNICATIONS_DESCRIPTION, instruction=SEND_INSTRUCTION,
                    input_schema=UpdateRequest, output_schema=SendResult, output_key="update_result", tools=[tool])
