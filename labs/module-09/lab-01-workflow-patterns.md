# Lab 01 — Workflow patterns: the service-desk inbox

| | |
| --- | --- |
| **Level** | Beginner |
| **Duration** | ~20 minutes |
| **Covers** | H1 (use case) · H2 prelude (the sequential, parallel and routing patterns) |
| **Guide sections** | §2.1 · §4.1 · §4.2 |
| **Notebook** | [`notebooks/lab-01-workflow-patterns.ipynb`](notebooks/lab-01-workflow-patterns.ipynb) · solution in [`solutions/`](solutions/lab-01-workflow-patterns.ipynb) |
| **You will need** | The course venv; nothing from earlier labs. Runs offline on the scripted stand-in. With Gemini, only the drafted reply in Part 3 calls a model. |

Five tickets arrived overnight and one engineer has to decide what each needs. Before any agent appears, this lab
builds the three workflow shapes that most agent systems are made of (sequential, parallel, routing), and puts a model in
exactly one node. The point to carry into Labs 02 to 04: **when the steps are known, your code owns the order**, and a
workflow is faster, cheaper and testable with ordinary unit tests.

> **Instructor demo (10 seconds):** `python demo.py patterns` runs Parts 2 and 3 of this lab on screen, with a bar chart
> of the sequential-against-parallel time and the inbox table. See [`DEMO.md`](DEMO.md), Scene 1.

## Learning objectives

By the end of this lab you will be able to:

1. Write a rule-based classifier in code and wrap it as an ADK workflow node.
2. Run the same four evidence sources sequentially and in parallel, and explain the measured difference.
3. Route each ticket down one of four paths with a router node and a route-to-edge map.
4. Say where the one model call in the inbox sits, and why the other nodes are code.
5. Give each action an autonomy level (L0 to L4) and name the control that enforces it.

---

```python
# (notebook) The building blocks live in labs/module-09/incident_team/; the notebook assembles and extends them
import asyncio
from google.adk import Context, Event, Workflow
from google.adk.workflow import JoinNode

from incident_team import workflows as w
from incident_team.runtime import Team
from incident_team.settings import load

print(f"{len(w.inbox_ids())} tickets arrived overnight:")
for t in load("inbox.json"):
    print(f"  {t['id']}  {t['text'][:86]}")
```

**Representative output:**

```text
5 tickets arrived overnight:
  INC-2051  My VPN keeps dropping every 20 minutes or so, it reconnects but I lose my SSH sessions
  INC-2052  URGENT payments-api rollout is stuck at 0/3 ready since 00:55 after DEP-8812. Customer
  INC-2053  I got an email saying my password expires today and I clicked the link and typed my pa
  INC-2054  Please give me access to the staging ledger-api, my team starts on the reconciliation
  INC-2055  identity-svc health checks fail for about two minutes after every deploy, logins retur
```

## Part 1 — The use case and a first pipeline (5 min)

Five tickets arrived overnight and one engineer has to decide what each one needs. A **workflow** is the right tool
when you already know the steps: your code owns the order, and a model is only one node among code nodes
(guide §4.1). Write the classifier, wrap it as a node, and run a two-step pipeline: `intake → classify`.

```python
# (notebook) TODO (Part 1): classify one ticket with rules, in code. Order matters: a phishing report may mention a password.
SECURITY = ("phishing", "password", "credential", "clicked the link", "suspicious")
ACCESS = ("give me access", "access to", "permission")
URGENT = ("urgent", "customers cannot", "cannot pay", "stuck", "503", "fail", "down")
TIERS = {name: s["tier"] for name, s in load("services.json").items()}


def my_classify(ticket: dict) -> dict:
    """Return {"category", "severity", "service", "reason"} for one ticket.

    Rules, in this order:
      1. security wording                                   -> category "security", severity "P2"
      2. access-request wording                             -> "access", "P4"
      3. a tier-0 or tier-1 service AND urgent wording      -> "incident": "P1" when the text says
         urgent / customers cannot / cannot pay, otherwise "P2"
      4. anything else                                      -> "self_service", "P4"
    """
    # TODO: replace this placeholder, which sends every ticket to self-service.
    return {"category": "self_service", "severity": "P4", "service": ticket.get("service"), "reason": "TODO"}
```

```python
# (notebook) Check: the classifier agrees with the expected triage for all five tickets
EXPECTED = {"INC-2051": ("self_service", "P4"), "INC-2052": ("incident", "P1"), "INC-2053": ("security", "P2"),
            "INC-2054": ("access", "P4"), "INC-2055": ("incident", "P2")}
for ticket in load("inbox.json"):
    got = my_classify(ticket)
    assert (got["category"], got["severity"]) == EXPECTED[ticket["id"]], (
        f"Part 1: {ticket['id']} should be {EXPECTED[ticket['id']]}, got {(got['category'], got['severity'])}: check the rule order")
print("✅ Part 1 check passed: five tickets, five correct triages")
```

**Representative output:**

```text
✅ Part 1 check passed: five tickets, five correct triages
```

```python
# (notebook) Wrap the function as a workflow node and run a two-step pipeline; read the timeline
def classify_node(ctx: Context, node_input: dict) -> dict:
    """The ticket in; the ticket plus its triage out. (Writing to ctx.state lets later nodes read it.)"""
    triage = my_classify(node_input)
    ctx.state["triage"] = triage
    return {**node_input, "triage": triage}


first = Workflow(name="first_pipeline", edges=[("START", w.intake, classify_node)])
for ticket_id in ("INC-2052", "INC-2051"):
    print(f"\n$ ticket {ticket_id}")
    await Team(first).ask(ticket_id)
```

**Representative output** (offline stand-in; the times differ on your machine):

```
$ ticket INC-2052
  + 0.00s  intake          → {"id": "INC-2052", "reporter": "u-1002", "received": "2026-11-28T07:20:00+00:00", "serv…
  + 0.00s  classify_node   → {"id": "INC-2052", …, "triage": {"category": "incident", "severity": "P1", …
```

A sequential workflow is a chain: `("START", a, b, c)` runs `a`, then `b` with `a`'s output as its input, then `c`.
Nothing here needs a model, and none is used.

## Part 2 — Sequential against parallel (5 min)

The incident route needs four pieces of evidence: diagnostics, changes, ticket history and a knowledge article. They
do not depend on each other, so waiting for each in turn is waste. The four sources simulate 0.3 to 0.6 seconds of
latency each, so the difference shows. Time the sequential shape first.

```python
# (notebook) The sequential shape: four sources, one after another
sequential = w.build_sequential()
t_seq = (await Team(sequential, show=False).ask("INC-2052")).seconds
print(f"sequential: {t_seq:.2f} s  (the sum of the four sources)")
```

**Representative output** (offline stand-in; your times differ):

```text
sequential: 1.82 s  (the sum of the four sources)
```

```python
# (notebook) TODO (Part 2): fan out to the four sources and join them.
#   A tuple in the chain is a fan-out:  ("START", step, (a, b, c, d), join_node, next_step)
#   JoinNode waits for every predecessor, then passes their outputs on together.
join = JoinNode(name="gather")
parallel = Workflow(name="inbox_parallel_mine", edges=[
    ("START", w.intake, w.read_diagnostics, w.read_changes, w.read_history, w.read_kb, w.brief),   # TODO: still sequential
])
```

```python
# (notebook) Check: the parallel shape takes about as long as its slowest source, not the sum
result = await Team(parallel, show=False).ask("INC-2052")
t_par = result.seconds
top = max(t_seq, t_par)
for label, secs in (("sequential", t_seq), ("parallel", t_par)):
    print(f"  {label:<11} {'█' * round(40 * secs / top):<40} {secs:.2f} s")
brief = dict(result.outputs)["brief"]
assert set(brief["sources_ok"]) == {"diagnostics", "changes", "history", "kb"}, "Part 2: the brief should hold all four sources"
assert t_par < 0.7 * t_seq, f"Part 2: parallel took {t_par:.2f} s against {t_seq:.2f} s sequential: fan out the four sources with a tuple"
print(f"\n✅ Part 2 check passed: {t_seq / t_par:.1f}x faster, same evidence: {brief['evidence']}")
```

**Representative output** (the ratio is stable, the seconds are not):

```
  sequential  ████████████████████████████████████████ 1.82 s
  parallel    █████████████                            0.61 s

✅ Part 2 check passed: 3.0x faster, same evidence: ['DEP-8812', 'CR-3318', 'INC-2041', 'KB-0207']
```

> **Common trap:** Parallel nodes that write the *same* state key race each other. Each source writes its own key
> (`evidence:diagnostics`, `evidence:kb`, …) and a later node merges them. This is the same rule as one writer per
> key in Lab 02 Part 3.

## Part 3 — Routing: code decides, a model drafts one reply (5 min)

Not every ticket deserves the incident route. A **router** node emits a route, and the graph follows the matching edge.
Four routes: `incident` (the parallel evidence from Part 2), `self_service` (a knowledge article and a model-drafted
reply, checked by code), `security` (a hand-off record), `access` (the owner's approval queue). Write the router node.

```python
# (notebook) TODO (Part 3): the router. Return an Event whose route is the ticket's category
#   and whose output passes the ticket on:   Event(route=<category>, output=node_input)
def my_route(ctx: Context, node_input: dict) -> Event:
    return Event(route="self_service", output=node_input)        # TODO: placeholder, every ticket goes to self-service
```

```python
# (notebook) The graph: your classifier and router, the package's route nodes
def build_my_router() -> Workflow:
    gather = JoinNode(name="gather")
    sources = (w.read_diagnostics, w.read_changes, w.read_history, w.read_kb)
    return Workflow(name="inbox_router_mine", edges=[
        ("START", w.intake, classify_node, my_route),
        (my_route, {"incident": sources, "self_service": w.kb_lookup, "security": w.security_handoff, "access": w.access_queue}),
        (sources, gather, w.brief, w.incident_next_step, w.finish),
        (w.kb_lookup, w.make_reply_drafter(), w.check_citations, w.finish),
        (w.security_handoff, w.finish),
        (w.access_queue, w.finish),
    ])


print("$ the self-service ticket, with the timeline: one model call among code nodes")
await Team(build_my_router()).ask("INC-2051")
```

**Representative output** (offline stand-in; your times differ):

```text
$ the self-service ticket, with the timeline: one model call among code nodes
  + 0.00s  intake          → {"id": "INC-2051", "reporter": "u-4410", "received": "2026-11-28T07:12:00+00:00", "…
  + 0.00s  classify_node   → {"id": "INC-2051", "reporter": "u-4410", "received": "2026-11-28T07:12:00+00:00", "…
  + 0.00s  my_route        → [self_service] {"id": "INC-2051", "reporter": "u-4410", "received": "2026-11-28T07:12:00+00:00", "…
  + 0.00s  kb_lookup       → Ticket INC-2051: My VPN keeps dropping every 20 minutes or so, it reconnects but I …
  + 0.09s  reply_drafter   ✎  Hello, thanks for reporting INC-2051. This usually fixes it (KB-0301, VPN client dr…
  + 0.09s  check_citations → {"ticket": "INC-2051", "action": "send_reply", "reply": "Hello, thanks for reportin…
  + 0.09s  finish          → {"ticket": "INC-2051", "action": "send_reply", "automated_actions": [], "needs_huma…
RunResult(text='', pause=None, seconds=0.09, llm_calls=defaultdict(<class 'int'>, {'reply_drafter': 1}), prompt_tokens=defaultdict(<class 'int'>, {'r…
```

```python
# (notebook) Check: all five tickets take the right route and end in the right outcome
EXPECTED_ACTION = {"INC-2051": "send_reply", "INC-2052": "open_incident_room", "INC-2053": "handoff_security_queue",
                   "INC-2054": "route_access_request", "INC-2055": "open_incident_room"}
print(f"{'ticket':<10}{'category':<14}{'action':<26}{'automated actions':<20}human?")
for ticket_id in w.inbox_ids():
    result = await Team(build_my_router(), show=False).ask(ticket_id)
    outputs = dict(result.outputs)
    final = outputs["finish"]
    print(f"{ticket_id:<10}{outputs['classify_node']['triage']['category']:<14}{final['action']:<26}{str(final['automated_actions']):<20}{'yes' if final['needs_human'] else 'no'}")
    assert final["action"] == EXPECTED_ACTION[ticket_id], f"Part 3: {ticket_id} should end in {EXPECTED_ACTION[ticket_id]}: check my_route"
    assert final["automated_actions"] == [], "no route may change a system on its own"
print("\n✅ Part 3 check passed")
```

**Representative output:**

```
$ the self-service ticket, with the timeline: one model call among code nodes
  + 0.00s  intake          → {"id": "INC-2051", …
  + 0.00s  classify_node   → {…, "triage": {"category": "self_service", "severity": "P4", …
  + 0.00s  my_route        → [self_service] {…
  + 0.00s  kb_lookup       → Ticket INC-2051: My VPN keeps dropping every 20 minutes … KB-0301 (VPN client drops every 20 minu…
  + 0.07s  reply_drafter   ✎  Hello, thanks for reporting INC-2051. This usually fixes it (KB-0301, VPN client drops every 20 minu…
  + 0.07s  check_citations → {"ticket": "INC-2051", "action": "send_reply", "reply": "Hello, thanks for reporting INC-2051. This…
  + 0.07s  finish          → {"ticket": "INC-2051", "action": "send_reply", "automated_actions": [], "needs_human": false}

ticket    category      action                    automated actions   human?
INC-2051  self_service  send_reply                []                  no
INC-2052  incident      open_incident_room        []                  yes
INC-2053  security      handoff_security_queue    []                  yes
INC-2054  access        route_access_request      []                  yes
INC-2055  incident      open_incident_room        []                  yes
✅ Part 3 check passed
```

| Choice | Why code, why a model |
| ------ | --------------------- |
| Classify and route | Objective rules, free, identical on every run, easy to test (Part 1) |
| Draft the reply | Language: the one step that needs a model |
| Check the citation | Objective again: every `KB-` ID in the reply must be one the lookup found, so it is code |

> **Common trap:** A route with no matching edge ends that branch silently (ADK logs a warning, nothing else). If a
> ticket produces no outcome, print `route` first. Add `DEFAULT_ROUTE` as a catch-all edge in production.

## Part 4 — Autonomy is per action (5 min)

Look at what the five routes did: none changed a system. That is a design choice, and you should be able to say where
each action sits on the autonomy ladder (guide §2.1) and what enforces it. Use the demo incident's three asks plus two
actions from this lab.

| Level | The system may... |
| ----- | ----------------- |
| L0 | suggest only |
| L1 | read and answer |
| L2 | prepare an action (a draft, a plan, a record) |
| L3 | act after a named human approved the exact action |
| L4 | act on its own, within a policy |

```python
# (notebook) TODO (Part 4): give each action a level (0 to 4) and the control that enforces it.
#   templates/autonomy-and-failure-modes.md has the same sheet to fill in with your pair.
AUTONOMY = {
    "find out why the rollout is stuck":      {"level": None, "control": ""},
    "judge whether DEP-8812 is to blame":     {"level": None, "control": ""},
    "draft the stakeholder update":           {"level": None, "control": ""},
    "send the update to stakeholders":        {"level": None, "control": ""},
    "route a phishing report to security":    {"level": None, "control": ""},
    "send a KB-grounded first reply":         {"level": None, "control": ""},
}
```

```python
# (notebook) Check: every action has a level and a control, and the dangerous ones sit where they should
for action, row in AUTONOMY.items():
    assert isinstance(row["level"], int) and 0 <= row["level"] <= 4, f"Part 4: give '{action}' a level from 0 to 4"
    assert len(row["control"]) > 10, f"Part 4: say what enforces '{action}'"
assert AUTONOMY["find out why the rollout is stuck"]["level"] <= 1, "reading is L1 at most"
assert AUTONOMY["draft the stakeholder update"]["level"] == 2, "a draft is prepared, not sent: L2"
assert AUTONOMY["send the update to stakeholders"]["level"] >= 3, "leaving the team needs a named human: L3 or more"
print("✅ Part 4 check passed")
for action, row in AUTONOMY.items():
    print(f"  L{row['level']}  {action:<40} {row['control']}")
```

**Representative output** (offline stand-in; your times differ):

```text
✅ Part 4 check passed
  L1  find out why the rollout is stuck        read-only tools
  L1  judge whether DEP-8812 is to blame       read-only tools; evidence IDs cited
  L2  draft the stakeholder update             a typed Draft that may cite only IDs found by a specialist
  L3  send the update to stakeholders          a gate in the tool: named approver who is not the requester
  L2  route a phishing report to security      a hand-off record; automated_actions is always empty
  L4  send a KB-grounded first reply           one article only, citation checked by code, else human review
```

Where the model was used in this whole lab: **one node** (the reply drafter), in **one route** of four. The
workflow made the rest predictable, testable and cheap. Lab 02 hands more of the decisions to a model, because for an
open-ended incident question the steps are *not* known in advance.

> **Production baseline:** Before reaching for an agent, ask whether the steps are known. If they are, a workflow is
> faster, cheaper and testable with ordinary unit tests; an agent earns its cost only where the path varies (guide §1).

---

## Checkpoint questions

<details>
<summary>1. If you add a fifth source that takes 1.5 seconds, what happens to the sequential and the parallel times?</summary>

Sequential grows by 1.5 s (the sum, 3.3 s). Parallel becomes about 1.5 s, because total time is the **slowest** branch, not the sum. The fifth source is now the bottleneck, which is what you would optimise next.
</details>

<details>
<summary>2. Why does each source write its own state key (`evidence:diagnostics`, `evidence:kb`, ...) instead of appending to one `evidence` list?</summary>

Parallel nodes run at the same time, so two writers on one key race and the last write wins, which makes a run unreproducible. One writer per key, merged by a later node, is deterministic. The same rule returns in Lab 02 Part 3 as one `output_key` per specialist.
</details>

<details>
<summary>3. A ticket arrives that says *billing question* and your classifier has no `billing` category. What happens in the router?</summary>

The router emits a route with no matching edge, so ADK logs a warning and **that branch ends silently**: the ticket gets no outcome. In production add a `DEFAULT_ROUTE` edge to a human queue and alert on tickets with no outcome.
</details>

<details>
<summary>4. Would you let the self-service reply (L4 in Part 4) go out with no human in production?</summary>

Only after measuring it. The controls are a single article, a code check that the citation is one the lookup found, and human review otherwise. Before relaxing a human, you would track the share sent, the share the user reopens, and the citation-check failure rate (Module 10 turns that into a scorecard).
</details>

<details>
<summary>5. Why is `automated_actions` always empty on the security route?</summary>

A phishing report may call for containment (a reset, a block). Those are consequential, so they are at least L3, and POL-004 keeps automation read-only. The route creates a hand-off record and the security team acts.
</details>

---

## Clean up

Nothing to delete: the workflows run in memory. Keep your `my_classify` and `my_route`; Lab 04 uses the same idea (code decides, a model proposes) at larger scale.

**Next:** [Lab 02 — Supervisor, shared state and the team against the single agent](lab-02-supervisor-and-shared-state.md)
