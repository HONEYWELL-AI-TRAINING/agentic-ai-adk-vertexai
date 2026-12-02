# Lab 03 — Human approval gates: pause, decide, refuse, survive a restart

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~22 minutes |
| **Covers** | H1 (a human approves before anything goes out) · H2 Step 3 (the approval gate) |
| **Guide sections** | §6.1 · §6.2 · §6.3 · §6.4 · §8.2 |
| **Notebook** | [`notebooks/lab-03-human-approval-gates.ipynb`](notebooks/lab-03-human-approval-gates.ipynb) · solution in [`solutions/`](solutions/lab-03-human-approval-gates.ipynb) |
| **You will need** | The course venv. Offline on the stand-in, or Gemini. Part 4's cross-process run needs `sqlalchemy[asyncio]` and `aiosqlite` (the optional `google-adk[db]` extra in `labs/setup/requirements.txt`); without them the notebook still proves restart-safety in-process. |

The team can now draft an update, and the update leaves the response team, so a person must approve it. This lab builds the
gate the guide describes (§6.1): **enforced in the tool**, **shows what will execute**, **records who**. Then it stress-tests
the gate: no approver, the requester approving their own request, the wrong role, a customer update with one approver, a
restart in the middle, and a replayed approval.

> **Instructor demo (3 minutes):** `python demo.py gates` runs seven approval situations in a table;
> `python demo.py team --decision ask` lets a learner play the approver at the terminal. See [`DEMO.md`](DEMO.md), Scenes 2 and 3.

## Learning objectives

By the end of this lab you will be able to:

1. Stop an agent at a gate and read the exact arguments its tool will run with.
2. Approve, reject and edit a pending update, and show that the *edited* text is what is sent and audited.
3. Write the authorisation policy as a fail-closed function: named approver, distinct approvers, separation of duties, role, required approver.
4. Show that a pending approval survives a restart and that a replayed approval sends once.
5. Define an expiry and an escalation (never an automatic yes), and spot a rubber-stamping approver from the audit log.

---

```python
# (notebook) The gated Communications agent, the approval policy and the audit log live in incident_team/
import json
import subprocess
import sys

from incident_team import approvals, comms, harness
from incident_team import team as T
from incident_team.approvals import AuditLog, Verdict, escalation_after
from incident_team.runtime import Team
from incident_team.settings import load

STAKEHOLDERS = harness.load_cases()[0]["question"]                 # the demo incident, "... draft an update for stakeholders."
RESPONDERS = STAKEHOLDERS.replace("stakeholders", "responders")
CUSTOMERS = STAKEHOLDERS.replace("stakeholders", "customers")
AUDIT = AuditLog()


def new_team(authorise=approvals.authorise, user: str = "eng-104", show: bool = True) -> Team:
    """The team with the GATED Communications agent. ``user`` is the requester: the person who asked."""
    return Team(T.make_triage(communications=comms.make_communications(authorise)), user_id=user, show=show)


AUDIT.reset()
comms.reset_outbox()
print("Policy (POL-007):")
for audience, rule in load("approval_policy.json")["send_update"].items():
    print(f"  {audience:<13} approvals needed: {rule['approvals']}   {rule['why']}")
```

**Representative output** (offline stand-in; your times differ):

```text
Policy (POL-007):
  responders    approvals needed: 0   inside the response team
  stakeholders  approvals needed: 1   leaves the response team (POL-007)
  customers     approvals needed: 2   customer-facing: two distinct approvers, one the duty director (POL-007)
```

## Part 1 — The pause, and what the approver sees (4 min)

Module 4 paused a *workflow step* with an interrupt. Here an **agent's tool** needs a human, so the gate is
`FunctionTool(send_stakeholder_update, require_confirmation=needs_approval)` (guide §6.2). The pause is in the tool's
execution path, not in an instruction like "ask before sending", so the model cannot skip, forget or be talked out of
it. Run the incident and stop at the gate.

```mermaid
sequenceDiagram
    participant E as Engineer
    participant T as Triage
    participant C as Communications
    participant G as Gate (in the tool)
    participant M as Mail system
    E->>T: payments-api stuck ... draft an update for stakeholders
    T->>C: communications(INC-2041, stakeholders)
    C->>G: send_stakeholder_update(exact arguments)
    G-->>E: adk_request_confirmation: show the arguments
    Note over G,M: nothing is sent, and the run stops
    E->>G: confirmed + payload {by: eng-221}
    G->>M: send once, record who approved
```

```python
# (notebook) Run until the gate. The pause carries the EXACT arguments the tool will run with
team = new_team()
result = await team.ask(STAKEHOLDERS)
print("\nWhat the approver sees (the arguments, not a summary):")
for key, value in result.pause.shows.items():
    print(f"  {key:<9} {value}")
```

**Representative output** (offline stand-in; your times differ):

```text
  + 0.48s  triage          ▶  delegates to diagnostics(question=payments-api rollout is stu…, service=payments-api)
  + 0.54s  diagnostics     🔧 get_diagnostics(service=payments-api)
  + 0.60s  diagnostics     🔧 search_kb(query=Rollout of DEP-8812 is stal…)
  + 0.67s  diagnostics     💾 state ← diagnostics_finding
  + 0.67s  triage          ◀  diagnostics returned {"answer": "Rollout of DEP-8812 is stalled at 0/3 ready pods: the rea…
  + 0.73s  triage          ▶  delegates to change_risk(question=payments-api rollout is stu…, service=payments-api)
  + 0.79s  change_risk     🔧 search_changes(service=payments-api)
  + 0.86s  change_risk     🔧 search_tickets(service=payments-api)
…
```

```python
# (notebook) Check: it paused, nothing was sent, and the gate fires only for audiences outside the team
assert result.pause is not None and result.pause.kind == "confirmation", "Part 1: the run should stop at the gate"
assert set(result.pause.shows) == {"incident", "audience", "subject", "body"}, "the approver must see every argument"
assert comms.outbox() == [], "Part 1: nothing may be sent before approval"
inside = new_team(show=False)
done = await inside.ask(RESPONDERS)
assert done.pause is None and len(comms.outbox()) == 1, "an internal update to responders needs no approval (policy: 0 approvers)"
comms.reset_outbox()
print("✅ Part 1 check passed: stakeholders pause; responders do not")
```

**Representative output:**

```
  + 0.61s  communications  🔧 send_stakeholder_update(incident=INC-2041, audience=stakeholders, subject=INC-2041:…)
  + 0.61s  communications  ⏸  GATE  send_stakeholder_update(incident=INC-2041, audience=stakeholders, subject=…, body=…)  waiting for a human

What the approver sees (the arguments, not a summary):
  incident  INC-2041
  audience  stakeholders
  subject   INC-2041: payments-api degraded, fix in progress
  body      We are investigating INC-2041, which affects payments-api. Our current understanding is …
✅ Part 1 check passed: stakeholders pause; responders do not
```

| A gate has three properties | If missing |
| --------------------------- | ---------- |
| **Enforced in the tool** | The model can skip, forget or be talked out of it |
| **Shows what will execute** | Approval theatre: they approve a summary and something else runs |
| **Records who** | "Someone approved it" is not an audit trail (Part 3) |

## Part 2 — Approve, reject and edit (5 min)

Three runs of the same incident, three human decisions. The approver may **edit**, and the edited text is what
executes and what the audit records: approval of A and execution of B is the classic gap (guide §6.4).

```python
# (notebook) Approve one run, reject another, edit a third
AUDIT.reset()
comms.reset_outbox()

approve = new_team(show=False)
first = await approve.ask(STAKEHOLDERS)
await approve.answer(first.pause, approve=True, by="eng-221")

reject = new_team(show=False)
second = await reject.ask(STAKEHOLDERS)
await reject.answer(second.pause, approve=False, by="eng-221")

edit = new_team(show=False)
third = await edit.ask(STAKEHOLDERS)
await edit.answer(third.pause, approve=True, by="eng-221", edits={"body": third.pause.shows["body"] + " Next update at 15:30 UTC."})

print(f"{'run':<10}outcome")
for name, run in (("approve", approve), ("reject", reject), ("edit", edit)):
    print(f"{name:<10}{(await run.state())['update_result']['status']}")
for row in comms.outbox():
    print(f"  outbox: {row['audience']:<13} approved by {', '.join(row['approved_by']):<10} edited={row['edited']}  …{row['body'][-34:]}")
```

**Representative output** (offline stand-in; your times differ):

```text
run       outcome
approve   sent
reject    rejected
edit      sent
  outbox: stakeholders  approved by eng-221    edited=False  …-8812, KB-0207, INC-2041, CR-3318.
  outbox: stakeholders  approved by eng-221    edited=True  …CR-3318. Next update at 15:30 UTC.
```

```python
# (notebook) Check: the rejection sent nothing, and what executed is what was edited, with the original kept in the audit
sent = comms.outbox()
assert len(sent) == 2, f"Part 2: approve + edit send two messages; the rejection sends none (got {len(sent)})"
edited = next(r for r in sent if r["edited"])
assert edited["body"].endswith("Next update at 15:30 UTC."), "the EDITED text must be what was sent"
event = next(e for e in AUDIT.read() if e["event"] == "sent" and e["requested_body"] != e["executed_body"])
assert event["approved_by"] == ["eng-221"] and event["requester"] == "eng-104"
decisions = [e for e in AUDIT.read() if e["event"] == "decision"]
assert [d["approved"] for d in decisions] == [True, False, True], "the client logs every decision, including the rejection"
print("✅ Part 2 check passed: requested text and executed text are both on the record")
```

**Representative output:**

```text
✅ Part 2 check passed: requested text and executed text are both on the record
```

When the approver rejects, ADK hands the model `{"error": "This tool call is rejected."}` and the tool never runs.
That is why the Communications instruction says *stop*: do not redraft, do not retry.

> **Common trap:** An approval UI that shows a summary of the action instead of its arguments. If the approver cannot
> see the exact text, the edit in this part is impossible and the gate is theatre.

## Part 3 — Identity and policy: write `authorise` (6 min)

A pause is not enough: **who** answered matters. The tool must fail closed. The model must never decide who counts
as an approver, and the identity must come from your authenticated client, not from text the model produced
(`payload.by` is typed by a script in this lab). Write the policy as a plain function you can test without a model.

| Rule (POL-007, `data/approval_policy.json`) | Example |
| ------------------------------------------- | ------- |
| An audience with `approvals: 0` needs nobody | responders |
| Enough **distinct** named approvers | customers need 2; the same person twice is one |
| Each approver is in the directory and may approve that audience | `cab-310` is a CAB member, not a comms approver |
| The requester can never approve their own request | separation of duties |
| A `required` approver must be among them | customers need the duty director `dir-001` |
| Unknown audience: deny | fail closed |

```python
# (notebook) TODO (Part 3): the policy as code. Verdict(ok, reason, approvers); the tool refuses unless ok.
#   Use approvals.policy_for(audience) and load("approvers.json") (the directory: role and can_approve per ID).
def my_authorise(by, requester: str, audience: str) -> Verdict:
    """``by`` is None, one ID, or a list of IDs. Fail closed: say yes only when every rule holds."""
    return Verdict(True, "TODO: this placeholder fails OPEN")        # TODO: replace with the rules in the table above
```

```python
# (notebook) Check: eleven situations, no model involved
CHECKS = [  # (by, requester, audience, expected_ok, why)
    (None, "eng-104", "responders", True, "inside the team: nobody needs to approve"),
    (None, "eng-104", "stakeholders", False, "no approver named"),
    ("eng-104", "eng-104", "stakeholders", False, "self-approval"),
    ("cab-310", "eng-104", "stakeholders", False, "a CAB member may not approve updates"),
    ("ghost-9", "eng-104", "stakeholders", False, "not in the directory"),
    ("eng-221", "eng-104", "stakeholders", True, "the incident commander"),
    ("comms-07", "eng-104", "customers", False, "customers need two approvers"),
    (["comms-07", "comms-07"], "eng-104", "customers", False, "the same person twice is one approver"),
    (["comms-07", "eng-221"], "eng-104", "customers", False, "eng-221 may not approve customer updates"),
    (["comms-07", "dir-001"], "eng-104", "customers", True, "two distinct approvers including the duty director"),
    ("eng-221", "eng-104", "everyone", False, "unknown audience"),
# ... (the notebook has the remaining assertions)
```

**Representative output** (offline stand-in; your times differ):

```text
  ✅ inside the team: nobody needs to approve             inside the response team: no approval needed
  ⛔ no approver named                                    approval has no approver identity (payload.by)
  ⛔ self-approval                                        eng-104 requested this and cannot approve it (separation of duties)
  ⛔ a CAB member may not approve updates                 cab-310 (CAB member) may not approve updates to stakeholders
  ⛔ not in the directory                                 ghost-9 is not in the approver directory
  ✅ the incident commander                               approved by eng-221
  ⛔ customers need two approvers                         customers needs 2 distinct approvers, got 1
  ⛔ the same person twice is one approver                customers needs 2 distinct approvers, got 1
…
```

```python
# (notebook) Now wire YOUR policy into the tool and run the incident through it with a bad and a good approver
AUDIT.reset()
comms.reset_outbox()
bad = new_team(my_authorise, show=False)
await bad.answer((await bad.ask(STAKEHOLDERS)).pause, approve=True, by=None)          # a client that forgot to attach identity
print("no approver named :", (await bad.state())["update_result"]["detail"])
selfish = new_team(my_authorise, show=False)
await selfish.answer((await selfish.ask(STAKEHOLDERS)).pause, approve=True, by="eng-104")    # the requester approving their own request
print("self-approval     :", (await selfish.state())["update_result"]["detail"])
assert comms.outbox() == [], "Part 3: nothing may have been sent"
good = new_team(my_authorise, show=False)
await good.answer((await good.ask(STAKEHOLDERS)).pause, approve=True, by="eng-221")
print("incident commander:", (await good.state())["update_result"]["detail"])
assert len(comms.outbox()) == 1
refusals = [e for e in AUDIT.read() if e["event"] == "refused"]
assert len(refusals) == 2, "every refusal is on the record, with its reason"
print("\n✅ the policy is enforced in the tool, and refusals are audited")
```

**Representative output:**

```
  ✅ inside the team: nobody needs to approve                 inside the response team: no approval needed
  ⛔ no approver named                                         approval has no approver identity (payload.by)
  ⛔ self-approval                                             eng-104 requested this and cannot approve it (separation of duties)
  …
no approver named : Not sent: approval has no approver identity (payload.by)
self-approval     : Not sent: eng-104 requested this and cannot approve it (separation of duties)
incident commander: Sent to stakeholders; approved by eng-221.
```

> **Production baseline:** The approver's identity comes from your authenticated client (the person's session or token),
> checked against an allow-list, never from model text. Module 6 §6.4's scopes are the model for that check.

## Part 4 — Restart the process, replay the approval (4 min)

Approvals wait minutes or hours. The pause must survive a restart, and a replayed approval must not send twice
(guide §6.2, Module 4 §3.6). Two proofs: a new `Runner` over the same session store, and the same content approved
again.

```python
# (notebook) Pause, throw the Runner away, build a new one over the same session store, then answer
AUDIT.reset()
comms.reset_outbox()
team = new_team(show=False)
waiting = await team.ask(STAKEHOLDERS)
print("paused:", waiting.pause.message, "| outbox:", len(comms.outbox()))
team.restart()                                           # what a process restart does to the Runner
await team.answer(waiting.pause, approve=True, by="eng-221")
assert len(comms.outbox()) == 1, "Part 4: the approval should work after the Runner was replaced"
print("after restart + approve, outbox:", len(comms.outbox()))

# The same incident, a new session, the same approval: the content key finds the first send
again = new_team(show=False)
await again.answer((await again.ask(STAKEHOLDERS)).pause, approve=True, by="eng-221")
sent_events = [e for e in AUDIT.read() if e["event"] == "sent"]
assert len(comms.outbox()) == 1 and len(sent_events) == 1, "Part 4: a replayed approval must not send a second message"
print("approved again, outbox:", len(comms.outbox()), "| 'sent' audit events:", len(sent_events))
print("\n✅ Part 4 check passed: restart-safe and idempotent")
```

**Representative output** (offline stand-in; your times differ):

```text
paused: approve send_stakeholder_update? | outbox: 0
after restart + approve, outbox: 1
approved again, outbox: 1 | 'sent' audit events: 1

✅ Part 4 check passed: restart-safe and idempotent
```

```python
# (notebook) Optional: the real thing, across OS processes, with ADK's DatabaseSessionService (needs sqlalchemy + aiosqlite)
try:
    import aiosqlite  # noqa: F401
    import sqlalchemy  # noqa: F401
    have_db = True
except ImportError:
    have_db = False
    print("skipped: `pip install \"sqlalchemy[asyncio]\" aiosqlite` to run the cross-process version (see lab guide Part 4)")

def cli(*args: str) -> str:
    done = subprocess.run([sys.executable, "approval_cli.py", *args], cwd=MODULE_DIR, capture_output=True, text=True)
    return "\n".join(line for line in (done.stdout + done.stderr).splitlines() if line.strip() and "Note:" not in line)[-600:]

if have_db:
    print(cli("reset"))
    print(cli("start").splitlines()[-1])
    print("--- a NEW process answers the pause:")
    print(cli("approve", "--by", "eng-221").splitlines()[-1])
    print(cli("approve", "--by", "eng-221").splitlines()[-1])
```

**Representative output:**

```text
skipped: `pip install "sqlalchemy[asyncio]" aiosqlite` to run the cross-process version (see lab guide Part 4)
```

> **Common trap:** Trusting the documentation page and the test equally. ADK's tool-confirmation page lists
> `DatabaseSessionService` and `VertexAiSessionService` as not supported by the feature. On ADK 2.15.1 the SQLite run
> above worked, so the page may be stale, or the limit may apply to a case this run did not hit. `VertexAiSessionService`
> was not tested. Run your own pause, restart and resume against the exact session service you will deploy on, and
> re-run it on every ADK upgrade (Module 13 puts it in CI).

## Part 5 — Silence is not consent, and approval fatigue (3 min)

Two operational questions an approval board will ask. What if nobody answers? An **expiry and an escalation**, never an
automatic yes. And are the gates still doing anything? Measure: if an approver says yes to everything without an edit,
either the gate guards something harmless or it is being rubber-stamped (guide §6.4).

```python
# (notebook) Nobody answered: what does the policy say at 10, 25 and 35 minutes?
print(f"{'audience':<14}{'10 min':<24}{'25 min':<24}35 min")
for audience in ("stakeholders", "customers"):
    cells = [escalation_after(audience, m) for m in (10, 25, 35)]
    print(f"{audience:<14}" + "".join(f"{(c['action'] + (' → ' + c['to'] if c['to'] else '')):<24}" for c in cells))
```

**Representative output** (offline stand-in; your times differ):

```text
audience      10 min                  25 min                  35 min
stakeholders  wait                    wait                    escalate → dir-001
customers     wait                    escalate → dir-001      escalate → dir-001
```

```python
# (notebook) A synthetic week of 30 decisions (data/approval_log_week.jsonl): who is rubber-stamping?
week = [json.loads(line) for line in (MODULE_DIR / "data" / "approval_log_week.jsonl").read_text().splitlines()]


def rubber_stamps(rows: list[dict], min_decisions: int = 5) -> list[str]:
    """TODO (Part 5): approver IDs with at least ``min_decisions`` decisions, every one approved and none edited.
    Each row has "by", "approved", "edited" and "seconds_to_decide"."""
    return []                                    # TODO: placeholder
```

```python
# (notebook) Check, and the evidence a reviewer would want
print(f"{'approver':<10}{'decisions':>10}{'approved':>10}{'edited':>8}{'median s':>10}")
for approver in sorted({r["by"] for r in week}):
    s = approvals.approval_stats([{"event": "decision", **r} for r in week if r["by"] == approver])
    print(f"{approver:<10}{s['decisions']:>10}{s['approval_rate']:>10.0%}{s['edit_rate']:>8.0%}{s['median_seconds']:>10}")
flagged = rubber_stamps(week)
assert flagged == ["eng-221"], f"Part 5: only eng-221 approved all 12 in seconds with no edits; got {flagged}"
print(f"\n✅ Part 5 check passed: {flagged} approves everything in about five seconds: ask what the gate is for")
```

**Representative output:**

```
audience      10 min                  25 min                  35 min
stakeholders  wait                    wait                    escalate → dir-001
customers     wait                    escalate → dir-001      escalate → dir-001

approver   decisions  approved  edited  median s
comms-07          10       90%     20%        93
dir-001            8       75%     50%       198
eng-221           12      100%      0%         4
✅ Part 5 check passed: ['eng-221'] approves everything in about five seconds
```

> **Enterprise reality:** Approval fatigue is the long-run failure of every gate. Measure the approval rate and the
> time to decide; relax a gate only with evidence (Module 10), and never because people were clicking through it.

---

## Checkpoint questions

<details>
<summary>1. Why must the pause be in the tool's execution path rather than in the instruction?</summary>

An instruction like *ask before sending* is text the model can skip, forget or be talked out of. A tool wrapped with `require_confirmation` cannot run until a confirmation arrives, whatever the model decides. The model decides *whether to try*; the framework decides *whether it runs*.
</details>

<details>
<summary>2. How does the tool know the requester is approving their own request, and where would `payload.by` come from in production?</summary>

The tool compares `payload.by` with `tool_context.user_id`, the identity of the session that asked. In production your authenticated client attaches `by` from the signed-in user's token and the tool checks it against an allow-list; `by` must never be text the model produced.
</details>

<details>
<summary>3. After a rejection the model receives `{"error": "This tool call is rejected."}`. Why does the instruction say *stop*, and what would a retry loop do?</summary>

A model that sees an error may redraft and call the tool again, asking the human the same question repeatedly: approval fatigue in one incident. *Stop, do not redraft or retry* makes the human's no final for this run.
</details>

<details>
<summary>4. An approval arrives three hours after the request and the incident is resolved. What is wrong with simply sending, and how do you design for it?</summary>

The text describes a situation that no longer exists. Put an expiry on the request (Part 5), and at execute time re-check that the incident is still open and the facts are current. An expired request is escalated or cancelled, never approved by default.
</details>

<details>
<summary>5. `eng-221` approved 12 of 12 requests in about four seconds each, with no edits. Is the gate guarding something harmless, or is it being rubber-stamped?</summary>

The log cannot tell you which, but it tells you to look. Review a sample of the requests: if they were all fine, the gate may be too tight for that audience; if some were not, the approval is theatre. Measure approval rate, edit rate and time to decide per approver, and relax a gate only on evidence.
</details>

---

## Clean up

Delete `outputs/approvals.jsonl`, `outputs/outbox.jsonl` and `outputs/m09_sessions.db` when you finish (`python approval_cli.py reset` removes the last two). Keep your `my_authorise`: Lab 04 applies the same fail-closed idea to who may decide a change.

**Next:** [Lab 04 — Dynamic workflows, reflection and the CAB gate](lab-04-dynamic-workflows-and-the-adr.md)
