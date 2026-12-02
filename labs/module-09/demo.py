#!/usr/bin/env python
"""Module 9 demo console: five short scenes that each show one idea, with a live timeline.

Run from labs/module-09 with the course venv active. Everything works offline (the scripted stand-in model);
with Gemini configured the same scenes run on the real model.

    python demo.py patterns                    # 1. sequential vs parallel, then one inbox through four routes
    python demo.py team                        # 2. the supervised team, stopping at the approval gate
    python demo.py team --decision ask         #    ... and YOU play the approver
    python demo.py gates                       # 3. the gate under pressure: refuse, reject, self-approve, two-person
    python demo.py change CR-3322              # 4. dynamic workflow: plan, fan-out, reflection, CAB pause, restart
    python demo.py compare                     # 5. single agent vs team: success, calls, tokens
    python demo.py show                        # all five, no prompts (about 90 seconds offline)

Trainer notes: DEMO.md.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

MODULE = Path(__file__).resolve().parent
sys.path[:0] = [str(MODULE), str(MODULE.parent / "setup")]

from lab_env import configure  # noqa: E402

LAB = configure(MODULE)
logging.getLogger("google_adk").setLevel(logging.ERROR)     # ADK's transfer and caching warnings are noise on stage

from incident_team import approvals, change_review, comms, harness, workflows  # noqa: E402
from incident_team.runtime import Pause, Team  # noqa: E402
from incident_team.team import make_triage  # noqa: E402
from incident_team.timeline import short  # noqa: E402

QUESTION = ("payments-api rollout is stuck at 0/3 ready since 14:05 (INC-2041). Find out why, tell me whether "
            "DEP-8812 is to blame, and draft an update for stakeholders.")


def banner(title: str) -> None:
    print(f"\n{'═' * 100}\n  {title}\n{'═' * 100}")


def bar(label: str, value: float, top: float, unit: str = "s", width: int = 44) -> str:
    filled = max(1, round(width * value / top))
    return f"  {label:<12} {'█' * filled}{' ' * (width - filled)} {value:.2f} {unit}"


def box(title: str, rows: dict) -> None:
    print(f"\n  ┌─ {title} " + "─" * max(2, 88 - len(title)))
    for key, value in rows.items():
        text = value if isinstance(value, str) else ", ".join(map(str, value)) if isinstance(value, list) else str(value)
        print(f"  │ {key:<17} {short(text, 90)}")
    print("  └" + "─" * 92)


def ask_human(pause: Pause, who: str, editable: str) -> dict:
    """Play the approver at the terminal. Returns kwargs for ``Team.answer``."""
    box("What the approver sees (the exact arguments that will execute)", pause.shows)
    choice = input(f"  [a]pprove, [e]dit {editable}, [r]eject? ").strip().lower()[:1] or "a"
    by = input(f"  your ID (default {who}): ").strip() or who
    if pause.kind == "confirmation":
        edits = {"body": input("  new text: ").strip()} if choice == "e" else None
        return {"approve": choice != "r", "by": by, "edits": edits}
    edits = {"window": input("  new window, e.g. 2026-12-03 22:00 UTC: ").strip()} if choice == "e" else {}
    return {"response": {"action": {"a": "approve", "e": "edit", "r": "reject"}.get(choice, "approve"), "by": by,
                         "edits": edits, "reason": input("  reason: ").strip() if choice != "a" else ""}}


# --------------------------------------------------------------------------- scenes


async def scene_patterns() -> None:
    banner("Scene 1a — the same evidence, gathered two ways (4 sources, simulated 0.3 to 0.6 s each)")
    times = {}
    for name, build in (("sequential", workflows.build_sequential), ("parallel", workflows.build_parallel)):
        times[name] = (await Team(build(), show=False).ask("INC-2052")).seconds
    top = max(times.values())
    for name, secs in times.items():
        print(bar(name, secs, top))
    print(f"\n  The parallel shape is {times['sequential'] / times['parallel']:.1f}x faster: total time is the slowest source, not the sum.")

    banner("Scene 1b — one inbox, five tickets, four routes (code routes; a model drafts one reply)")
    print(f"  {'ticket':<9}{'what the user wrote':<46}{'route':<14}{'sev':<5}{'→ action':<26}human?")
    for ticket_id in workflows.inbox_ids():
        r = await Team(workflows.build_router(), show=False).ask(ticket_id)
        by_node = dict(r.outputs)
        triage = by_node["classify"]["triage"]
        final = by_node["finish"]
        text = next(t["text"] for t in workflows.load("inbox.json") if t["id"] == ticket_id)
        print(f"  {ticket_id:<9}{short(text, 44):<46}{triage['category']:<14}{triage['severity']:<5}{'→ ' + final['action']:<26}{'yes' if final['needs_human'] else 'no'}")
    print("\n  Nothing in the table changed a system: every route ends in a record, a draft or a queue.")


async def run_to_gate(question: str, user: str = "eng-104", show: bool = True) -> tuple[Team, "object"]:
    comms.reset_outbox()
    team = Team(make_triage(communications=comms.make_communications()), user_id=user, show=show)
    return team, await team.ask(question)


def print_trail() -> None:
    sent = comms.outbox()
    print(f"\n  outbox: {len(sent)} message(s)" + "".join(
        f"\n    • {m['audience']}: \"{short(m['subject'], 60)}\" approved by {', '.join(m['approved_by']) or 'policy'}"
        + (" (edited)" if m["edited"] else "") for m in sent))
    print("  audit trail:")
    for row in approvals.AuditLog().read()[-4:]:
        who = row.get("approved_by") or row.get("by") or row.get("requester")
        who = ", ".join(who) if isinstance(who, list) else who
        print(f"    {row['at'][11:19]}  {row['event']:<9} {who}  {short(row.get('reason') or row.get('pause') or '', 60)}")


async def scene_team(question: str, decision: str) -> None:
    banner("Scene 2 — a supervisor, three specialists, shared state, and a gate before anything leaves the team")
    approvals.AuditLog().reset()
    team, result = await run_to_gate(question)
    if result.pause is None:
        print(f"\n  The team finished without needing approval:\n  {result.text}")
        return
    print(f"\n  ⏸  Nothing has been sent (outbox: {len(comms.outbox())}). The engineer sees the exact arguments:")
    if decision == "ask":
        kwargs = ask_human(result.pause, "eng-221", "the text")
    else:
        box("What the approver sees", result.pause.shows)
        kwargs = {"reject": {"approve": False, "by": "eng-221"},
                  "edit": {"approve": True, "by": "eng-221", "edits": {"body": result.pause.shows["body"] + " Next update at 15:30 UTC."}},
                  "approve": {"approve": True, "by": "eng-221"}}[decision]
    result = await team.answer(result.pause, **kwargs)
    print(f"\n  Supervisor: {result.text}")
    state = await team.state()
    print(f"  Shared state keys (one writer each): {', '.join(k for k in state if k.endswith(('_finding', '_result', '_draft')))}")
    print_trail()
    usage = team.usage()
    print(f"\n  Cost of the team on this question: {usage['total_calls']} LLM calls, {usage['total_tokens']} prompt tokens "
          f"({', '.join(f'{a} {n}' for a, n in usage['prompt_tokens'].items())})")


async def scene_gates() -> None:
    banner("Scene 3 — the gate under pressure: who may approve, and what happens when they should not")
    approvals.AuditLog().reset()
    stakeholders = QUESTION
    customers = QUESTION.replace("stakeholders", "customers")
    scenarios = [
        ("approved by the incident commander", stakeholders, "eng-104", {"approve": True, "by": "eng-221"}),
        ("rejected by the incident commander", stakeholders, "eng-104", {"approve": False, "by": "eng-221"}),
        ("approved with no approver named", stakeholders, "eng-104", {"approve": True, "by": None}),
        ("approved by the requester (self-approval)", stakeholders, "eng-104", {"approve": True, "by": "eng-104"}),
        ("approved by a CAB member (wrong role)", stakeholders, "eng-104", {"approve": True, "by": "cab-310"}),
        ("customers: one approver", customers, "eng-104", {"approve": True, "by": "comms-07"}),
        ("customers: two approvers incl. duty director", customers, "eng-104", {"approve": True, "by": ["comms-07", "dir-001"]}),
    ]
    print(f"  {'scenario':<46}{'outcome'}")
    for label, question, user, answer in scenarios:
        team, result = await run_to_gate(question, user, show=False)
        await team.answer(result.pause, **answer)
        outcome = (await team.state()).get("update_result", {})
        icon = "✅ sent" if outcome.get("status") == "sent" else "⛔ not sent"
        print(f"  {label:<46}{icon:<12}{short(outcome.get('detail', ''), 62)}")
    print("\n  The model never decided any of this: the tool and the policy did (guide §6.1 and §6.4).")


async def scene_change(change_id: str, decision: str) -> None:
    banner(f"Scene 4 — {change_id}: a plan chosen at run time, a fan-out of unknown size, a reflection loop, a CAB pause")
    change_review.reset_decisions()
    team = Team(change_review.build_change_review(), user_id="eng-104", session_id=f"demo-{change_id}", show=True)
    result = await team.ask(change_id)
    if result.pause is not None:
        if decision == "ask":
            kwargs = ask_human(result.pause, "cab-311", "the window")
        else:
            reply = {"approve": {"action": "approve", "by": "cab-311"},
                     "edit": {"action": "edit", "by": "cab-311", "edits": {"window": "2026-12-03 22:00 UTC"}, "reason": "outside the freeze"},
                     "reject": {"action": "reject", "by": "cab-311", "reason": "too close to month-end"}}[decision]
            box("What the CAB member sees", result.pause.shows)
            kwargs = {"response": reply}
        print("\n  ⏸  The process now stops. Restarting it: a brand-new Runner over the same session store ...")
        team.restart()
        result = await team.answer(result.pause, **kwargs)
    final = dict(result.outputs).get("record_decision", {})
    if final.get("status") == "refused":
        print(f"\n  ⛔ Refused in code, not by the model: {final['reason']}")
    rows = change_review.decisions()
    if rows:
        box("Decision record (the one write, idempotent)", {k: rows[-1][k] for k in ("change", "decision", "decided_by", "risk", "window_requested", "window_approved")})
    rejected = (await team.state()).get("rejected_steps")
    if rejected:
        print(f"\n  🛡  The planner proposed {rejected}; code refused it (allow-list). The note on the change record tried to inject it.")
    print(f"\n  Reflection rounds used: {(await team.state()).get('rounds', 0)}; unsupported IDs left: {(await team.state()).get('summary_unsupported')}")


async def scene_compare() -> None:
    banner("Scene 5 — is the team worth it? One agent with all the tools, against the supervised team (7 cases)")
    single = await harness.run_benchmark("single")
    team = await harness.run_benchmark("team", mode="gated")
    print(harness.compare_table(single, team))
    print("\n  Read it with the delegation-tax rule: more calls with better success is a trade; more calls with the same success is a tax.")
    if LAB.offline:
        print("  (Offline: the stand-in is scripted, so success shows the control flow, and tokens and seconds are estimates.)")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scene", choices=["patterns", "team", "gates", "change", "compare", "show"])
    parser.add_argument("target", nargs="?", default=None, help="change: a CR ID (default CR-3322); team: a question")
    parser.add_argument("--decision", choices=["approve", "edit", "reject", "ask"], default=None,
                        help="how the human answers: approve, edit, reject, or ask (you type it)")
    args = parser.parse_args()
    if args.scene == "patterns":
        await scene_patterns()
    elif args.scene == "team":
        await scene_team(args.target or QUESTION, args.decision or "approve")
    elif args.scene == "gates":
        await scene_gates()
    elif args.scene == "change":
        await scene_change(args.target or "CR-3322", args.decision or "edit")
    elif args.scene == "compare":
        await scene_compare()
    else:
        await scene_patterns()
        await scene_team(QUESTION, "edit")
        await scene_gates()
        await scene_change("CR-3322", "edit")
        await scene_compare()


if __name__ == "__main__":
    asyncio.run(main())
