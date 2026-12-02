"""Who may approve what: the approval policy as code, plus the audit log (Module 9 guide §6.4).

Everything here is plain Python so it can be tested without a model. The gate in ``comms.py`` calls
``authorise``; Lab 03 has you write it, and this module's version is the reference.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .settings import OUTPUT_DIR, load


@dataclass(frozen=True)
class Verdict:
    """The outcome of an authorisation check."""

    ok: bool
    reason: str
    approvers: tuple[str, ...] = field(default=())


def policy_for(audience: str) -> dict | None:
    """The approval policy for an audience, or None when the audience is unknown (callers must then deny)."""
    return load("approval_policy.json")["send_update"].get(audience)


def needs_approval(audience: str) -> bool:
    """True unless the policy says the audience is inside the response team. Unknown audiences need approval."""
    policy = policy_for(audience)
    return True if policy is None else policy["approvals"] > 0


def authorise(by: str | list[str] | None, requester: str, audience: str) -> Verdict:
    """Fail closed: say yes only when every rule holds.

    Rules (data/approval_policy.json, POL-007): the audience is known; enough DISTINCT named approvers;
    each is in the directory, may approve this audience, and is not the requester; a ``required`` approver
    (the duty director for customers) is among them.
    """
    policy = policy_for(audience)
    if policy is None:
        return Verdict(False, f"unknown audience {audience!r}")
    if policy["approvals"] == 0:
        return Verdict(True, "inside the response team: no approval needed")
    names = [by] if isinstance(by, str) else list(by or [])
    names = [n for n in dict.fromkeys(names) if n]
    if not names:
        return Verdict(False, "approval has no approver identity (payload.by)")
    if len(names) < policy["approvals"]:
        return Verdict(False, f"{audience} needs {policy['approvals']} distinct approvers, got {len(names)}")
    directory = load("approvers.json")
    for name in names:
        if name not in directory:
            return Verdict(False, f"{name} is not in the approver directory")
        if name == requester:
            return Verdict(False, f"{name} requested this and cannot approve it (separation of duties)")
        if audience not in directory[name]["can_approve"]:
            return Verdict(False, f"{name} ({directory[name]['role']}) may not approve updates to {audience}")
    for required in policy.get("required", []):
        if required not in names:
            return Verdict(False, f"{audience} updates need {required} ({directory[required]['role']}) among the approvers")
    return Verdict(True, f"approved by {', '.join(names)}", tuple(names))


def escalation_after(audience: str, minutes_waiting: float) -> dict:
    """What to do with an approval nobody has answered: wait, or escalate. Never an automatic yes (guide §6.4)."""
    policy = policy_for(audience) or {}
    limit = policy.get("expires_minutes")
    if limit is not None and minutes_waiting >= limit:
        return {"action": "escalate", "to": policy.get("escalate_to"), "waited_minutes": minutes_waiting}
    return {"action": "wait", "to": None, "waited_minutes": minutes_waiting}


class AuditLog:
    """An append-only JSONL log of approval events: requested, decided, sent, refused."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else OUTPUT_DIR / "approvals.jsonl"

    def record(self, event: str, **fields) -> dict:
        row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event, **fields}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, default=str) + "\n")
        return row

    def read(self) -> list[dict]:
        if not self.path.is_file():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def reset(self) -> None:
        self.path.unlink(missing_ok=True)


def approval_stats(rows: list[dict]) -> dict:
    """Approval fatigue indicators over ``decision`` events: approval rate, edit rate and median seconds to decide."""
    decisions = [r for r in rows if r.get("event") == "decision"]
    if not decisions:
        return {"decisions": 0}
    counts = Counter("approved" if r["approved"] else "rejected" for r in decisions)
    edited = sum(1 for r in decisions if r.get("edited"))
    seconds = sorted(r.get("seconds_to_decide", 0) for r in decisions)
    return {"decisions": len(decisions), "approval_rate": round(counts["approved"] / len(decisions), 2),
            "edit_rate": round(edited / len(decisions), 2), "median_seconds": seconds[len(seconds) // 2]}


def authorise_change(by: str | None, requester: str, risk: str) -> Verdict:
    """Who may decide a change request (Lab 04): a CAB member, never the requester; high risk needs the CAB chair."""
    directory = load("approvers.json")
    if not by:
        return Verdict(False, "decision has no approver identity (by)")
    if by not in directory or "change" not in directory[by]["can_approve"]:
        return Verdict(False, f"{by} is not a CAB member")
    if by == requester:
        return Verdict(False, f"{by} requested this and cannot decide it (separation of duties)")
    if risk == "high" and by != "cab-311":
        return Verdict(False, "a high-risk change needs the CAB chair (cab-311)")
    return Verdict(True, f"decided by {by}", (by,))
