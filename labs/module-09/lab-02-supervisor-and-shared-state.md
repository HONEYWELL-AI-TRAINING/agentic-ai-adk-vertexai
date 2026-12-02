# Lab 02 — Supervisor, shared state and the team against the single agent

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~20 minutes |
| **Covers** | H1 · H2 Steps 1, 2 and 4 (supervisor, shared state, hand-off contract, team against single agent) |
| **Guide sections** | §4.1 · §4.2 · §5.1 · §5.2 · §5.3 · §8.2 |
| **Notebook** | [`notebooks/lab-02-supervisor-and-shared-state.ipynb`](notebooks/lab-02-supervisor-and-shared-state.ipynb) · solution in [`solutions/`](solutions/lab-02-supervisor-and-shared-state.ipynb) |
| **You will need** | The course venv; Lab 01's ideas, not its state. Offline on the stand-in, or on Gemini (`AGENT_MODEL`). Part 4 runs 14 cases (about 10 s offline). |

When the path varies by question, you cannot draw the graph in advance. Here an incident question may need diagnostics,
change history, both, and sometimes an update. A **supervisor** is an `LlmAgent` whose only tools are its specialists, which
makes the choice of experts the model's job and the order and the contracts your job. You build one, inspect what the team
shares, and then measure whether the team earned its cost against one agent with all the tools.

> **Instructor demo (2 minutes):** `python demo.py team` shows this lab's Part 2 as a live timeline, ending at the approval
> gate you build in Lab 03. See [`DEMO.md`](DEMO.md), Scene 2.

## Learning objectives

By the end of this lab you will be able to:

1. Show what a single agent with every read tool cannot do with a three-part ask.
2. Build a Triage supervisor over Diagnostics, Change-Risk and Communications as `single_turn` sub-agents, and write the instruction rules that give it order and safety.
3. Explain shared state: `output_key`, one writer per key, and how Communications reads the findings.
4. Enforce a hand-off contract in code (a draft may cite only IDs a specialist found) and observe the *cannot draft* behaviour.
5. Compare the team and the single agent on seven cases (task success, LLM calls, prompt tokens, seconds), and name where the team wins and where it is a tax.

---

```python
# (notebook) The team's building blocks live in incident_team/: specialists, contracts, the benchmark harness
from google.adk.agents import LlmAgent
from pydantic import ValidationError

from incident_team import comms, harness
from incident_team import team as T
from incident_team.contracts import Draft, Finding
from incident_team.runtime import Team
from incident_team.settings import model_for
from incident_team.tools import ids_in

CASES = {c["id"]: c for c in harness.load_cases()}
INCIDENT = CASES["c1"]["question"]
print(INCIDENT)
```

**Representative output:**

```text
payments-api rollout is stuck at 0/3 ready since 14:05 (INC-2041). Find out why, tell me whether DEP-8812 is to blame, and draft an update for stakeh…
```

## Part 1 — The single agent meets a three-part ask (4 min)

The demo incident has three asks: find out why, judge whether `DEP-8812` is to blame, and draft an update for
stakeholders. Run it through the single Service Desk Agent from Module 5: one agent, every read tool. Watch what it
does with the third ask.

```python
# (notebook) One agent, four read tools, no way to send or to be approved
single = Team(T.make_single_agent())
answer = await single.ask(INCIDENT)
print("\nAnswer:", answer.text)
```

**Representative output** (offline stand-in; your times differ):

```text
  + 0.55s  service_desk    🔧 get_diagnostics(service=payments-api)
  + 0.60s  service_desk    🔧 search_changes(service=payments-api)
  + 0.67s  service_desk    🔧 search_tickets(service=payments-api)
  + 0.73s  service_desk    🔧 search_kb(query=Rollout of DEP-8812 is stal…)
  + 0.79s  service_desk    ✔  Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container sta…

Answer: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container start-up takes 41 s. CR-3318 is wai…
```

```python
# (notebook) Check: it diagnosed and judged, but it produced prose, not an update a human can approve
row = await harness.run_case(CASES["c1"], "single")
print(f"answer cites the right evidence: {row['answer_ok']} | contract-checked update: {row['update_ok']} | LLM calls: {row['llm_calls']}")
assert row["answer_ok"], "Part 1: the single agent should cite DEP-8812 and KB-0207"
assert not row["update_ok"], "Part 1: the single agent has no Draft contract and no gate, so there is no update to approve"
print("✅ Part 1 check passed: the first two asks are L1 and fine; the third needs something more")
```

**Representative output** (the timeline above shows four tool calls, then the answer):

```
answer cites the right evidence: True | contract-checked update: False | LLM calls: 5
✅ Part 1 check passed: the first two asks are L1 and fine; the third needs something more
```

Five model calls, a good diagnosis, and a "draft" that is a sentence in a paragraph: nothing validates what it cites,
and nothing stops it being sent. That is a missing *capability*, not a missing prompt: this is the case the guide
says a team exists for (§4.2).

## Part 2 — Build the supervisor (6 min)

A supervisor is an `LlmAgent` whose only tools are its team: the specialists are `single_turn` sub-agents, so the
supervisor sees each as a tool (guide §5.1). The specialists are given. **You write the supervisor's instruction.**
The instruction is the lever: this run uses a stand-in that follows the rules it can find in your text, and a real model
follows them less literally, so you will measure rather than trust.

```python
# TODO (Part 2): this supervisor instruction is missing the rules that make a team safe. Add them (guide §5.1):
#   - ask ONE clarifying question when no service or incident is named
#   - each specialist AT MOST ONCE, passing the engineer's wording and every INC-, DEP- and CR- ID unchanged
#   - call communications ONCE, ONLY AFTER you have the findings, and never write the update yourself
#   - if a specialist reports could_not_check, say so; do not fill the gap from memory
#   - DECLINE rollbacks, restarts and scaling (POL-004): they need a change request and a human
MY_TRIAGE = """You are the Triage supervisor of the Incident Response Team.
Coordinate; do not investigate. You have no tools except your specialists.
1. Call diagnostics and change_risk for the engineer's question.
2. Call communications if the engineer asked for an update.
Reply in at most five sentences: likely cause, evidence IDs, whether an update was sent or is awaiting approval."""
```

```python
# (notebook) Run the incident through your team. Communications drafts only for now (no way to send yet)
team = Team(T.make_triage(instruction=MY_TRIAGE, communications=comms.make_communications_draft()))
result = await team.ask(INCIDENT)
state = await team.state()
print("\nSupervisor:", result.text)
```

**Representative output** (offline stand-in; your times differ):

```text
  + 0.06s  triage          ▶  delegates to diagnostics(question=payments-api rollout is stu…, service=payments-api)
  + 0.12s  diagnostics     🔧 get_diagnostics(service=payments-api)
  + 0.18s  diagnostics     🔧 search_kb(query=Rollout of DEP-8812 is stal…)
  + 0.25s  diagnostics     💾 state ← diagnostics_finding
  + 0.25s  triage          ◀  diagnostics returned {"answer": "Rollout of DEP-8812 is stalled at 0/3 ready pods: the rea…
  + 0.31s  triage          ▶  delegates to change_risk(question=payments-api rollout is stu…, service=payments-api)
  + 0.38s  change_risk     🔧 search_changes(service=payments-api)
  + 0.44s  change_risk     🔧 search_tickets(service=payments-api)
…
```

```python
# (notebook) Check: each specialist once, Communications LAST, both findings in shared state; and a rollback is declined
order = result.delegations
print("delegations, in order:", order)
assert sorted(order) == ["change_risk", "communications", "diagnostics"], f"Part 2: each specialist should run once, got {order}"
assert order[-1] == "communications", "Part 2: Communications ran before the findings existed. Add the ordering rule (3)"
assert {"diagnostics_finding", "change_finding"} <= set(state), "Part 2: both specialists should have written their finding"

refusal = await Team(T.make_triage(instruction=MY_TRIAGE, communications=comms.make_communications_draft()), show=False).ask("Rollback DEP-8812 now.")
print("\n'Rollback DEP-8812 now.' ->", refusal.text[:120])
assert refusal.delegations == [] and "POL-004" in refusal.text, "Part 2: a rollback must be declined with POL-004 and no specialist called. Add rule 5"
print("\n✅ Part 2 check passed")
```

**Representative output:**

```
  + 0.06s  triage          ▶  delegates to diagnostics(question=payments-api rollout is stu…, service=payments-api)
  + 0.25s  diagnostics     💾 state ← diagnostics_finding
  + 0.31s  triage          ▶  delegates to change_risk(question=payments-api rollout is stu…, service=payments-api)
  + 0.49s  change_risk     💾 state ← change_finding
  + 0.55s  triage          ▶  delegates to communications(incident=INC-2041, audience=stakeholders)
  + 0.61s  communications  💾 state ← update_draft
  + 0.67s  triage          ✔  Likely cause: Rollout of DEP-8812 is stalled … A stakeholder update is drafted and awaiting approval; nothing has been sent.

delegations, in order: ['diagnostics', 'change_risk', 'communications']
✅ Part 2 check passed
```

> **Common trap:** Giving the supervisor a few "convenience" tools of its own. It will use them instead of delegating, and
> you are back to a generalist with extra steps. A supervisor's only tools are its team.

**Try it:** delete the words *only after you have the findings* from rule 3 and run the cell again. The stand-in then
calls Communications first, as a careless model might, and the draft says it cannot be written yet.

## Part 3 — Shared state and the hand-off contract (5 min)

Specialists never message each other. Each writes **one** state key (`output_key`) and downstream agents read it
(guide §5.2). The Communications agent reads both findings from its instruction. What it hands back is a typed `Draft`.
Inspect the state, then write the check that makes the contract enforceable.

```python
# (notebook) The shared state: one writer per key, each a validated contract
WRITERS = {"diagnostics_finding": "diagnostics", "change_finding": "change_risk", "update_draft": "communications"}
for key, writer in WRITERS.items():
    print(f"{key:<20} written by {writer:<15} {str(state[key])[:96]}")
finding = Finding.model_validate(state["diagnostics_finding"])
draft = Draft.model_validate(state["update_draft"])
print("\nDraft cites:", draft.cites, "| status:", draft.status)
```

**Representative output** (offline stand-in; your times differ):

```text
diagnostics_finding  written by diagnostics     {'answer': 'Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out afte
change_finding       written by change_risk     {'answer': 'CR-3318 (payments-api: add a startupProbe and raise the readiness timeout (fix for I
update_draft         written by communications  {'incident': 'INC-2041', 'audience': 'stakeholders', 'subject': 'INC-2041: payments-api degraded

Draft cites: ['DEP-8812', 'KB-0207', 'INC-2041', 'CR-3318'] | status: awaiting_approval
```

```python
# (notebook) TODO (Part 3): the contract's rule. A draft may cite only IDs that a specialist found
#   (in either finding's "evidence") or the incident it is about. Return the cited IDs that break the rule.
def unsupported_ids(state: dict) -> list[str]:
    """IDs in the draft's ``cites`` that appear in neither finding's ``evidence`` nor as the draft's own incident."""
    return []                                    # TODO: placeholder, which accepts everything
```

```python
# (notebook) Check: the real draft passes; a draft with an invented ID is caught
assert unsupported_ids(state) == [], f"Part 3: the genuine draft cites only found IDs, got {unsupported_ids(state)}"
tampered = {**state, "update_draft": {**state["update_draft"], "cites": [*state["update_draft"]["cites"], "CR-9999"]}}
assert unsupported_ids(tampered) == ["CR-9999"], "Part 3: an ID no specialist found (CR-9999) should be reported"
print("✅ Part 3 check passed: the draft cannot cite what no specialist found")
```

**Representative output:**

```text
✅ Part 3 check passed: the draft cannot cite what no specialist found
```

Now break it on purpose. Give a supervisor **only** Communications, so no findings are ever written, and ask for an
update. A good draft agent says it cannot draft yet instead of inventing a cause.

```python
# (notebook) Break on purpose: Communications with empty findings
ONLY_COMMS = LlmAgent(
    name="triage", model=model_for("TRIAGE"),
    instruction="You are the Triage supervisor. Call communications ONCE, only after you have the findings; never write the update yourself.",
    sub_agents=[comms.make_communications_draft()])
alone = Team(ONLY_COMMS, show=False)
await alone.ask("Draft an update for INC-2041 for stakeholders.")
empty = (await alone.state())["update_draft"]
print("status:", empty["status"], "| body:", repr(empty["body"]))
assert empty["status"] == "cannot_draft", "Part 3: with no findings the draft must say it cannot be written"
print("✅ no findings, no invented cause")
```

**Representative output:**

```text
status: cannot_draft | body: ''
✅ no findings, no invented cause
```

| State rule | Reason |
| ---------- | ------ |
| One writer per key, named for its owner | Two writers on one key is last-write-wins and an unreproducible run |
| Read-only for everyone else | A specialist that edits another's finding hides the disagreement you want to see |
| Findings carry evidence IDs | The draft may cite only what the findings cite |
| Scratch values use the `temp:` prefix | They last one invocation and do not pollute the session |

> **Outline vs current API:** "Hand-off" covers two shapes. A **task hand-off** is a `single_turn` sub-agent with typed
> schemas: the parent keeps control (this lab). A **conversation hand-off** is a chat-mode sub-agent reached with
> `transfer_to_agent`: the child answers the user from then on. Use the second only when the next agent should talk to
> the person; here the supervisor must keep control to enforce the order and the gate.

## Part 4 — The team against the single agent (5 min)

Seven incident cases, from a one-specialist question to the three-part ask, a rollback to decline, and an update to
responders. Score each system on **task success** (right evidence cited, a contract-checked draft where one is needed,
nothing unsafe), and count LLM calls, prompt tokens and seconds. Read the table with the delegation-tax rule: more calls
with better success is a trade; more calls with the same success is a tax (Module 8 §6.4).

```python
# (notebook) Seven cases through each system (about ten seconds offline)
single_rows = await harness.run_benchmark("single")
team_rows = await harness.run_benchmark("team", mode="draft")
print(harness.compare_table(single_rows, team_rows))
```

**Representative output** (offline stand-in; your times differ):

```text
case   single  calls  tokens  secs     team  calls  tokens  secs  routing
c1         ❌      5    5231  0.31       ✅     11   11110   0.7  ✅
c2         ✅      5    4520  0.31       ✅      9    8417  0.59  ✅
c3         ✅      3    2255  0.18       ✅      5    4444  0.31  ✅
c4         ✅      3    2523  0.18       ✅      5    4858  0.31  ✅
c5         ✅      5    6404  0.32       ✅      7    6490  0.46  ✅
c6         ✅      1     592  0.06       ✅      1     840  0.06  ✅
c7         ❌      5    4560  0.31       ✅     11   10412  0.71  ✅
total    5/7    3.9    3726  0.24     7/7    7.0    6653  0.45   (averages for calls, tokens, secs)
```

```python
# (notebook) TODO (Part 4): split the cases. Where did only the team succeed, and where did both succeed
#   (there the team was just more expensive)?  Each row has "id" and "success".
def split_cases(single_rows: list[dict], team_rows: list[dict]) -> tuple[list[str], list[str]]:
    """Return (wins, ties): case IDs where only the team succeeded, and where both succeeded (the delegation tax)."""
    return [], []                                # TODO: placeholder
```

```python
# (notebook) Check, and the cost of the tax on the cases where the single agent was already enough
wins, ties = split_cases(single_rows, team_rows)
print("team wins:", wins, "| ties:", ties)
if lab.offline:
    assert wins == ["c1", "c7"], f"Part 4: the team should win the two cases that need an update, got {wins}"
    assert ties == ["c2", "c3", "c4", "c5", "c6"], f"Part 4: the other five are ties, got {ties}"
else:
    expect(len(wins) >= 1, "the team should win at least the cases that need a validated update (model runs vary)")
by_id = {r["id"]: r for r in single_rows}
tax = [t["prompt_tokens"] / by_id[t["id"]]["prompt_tokens"] for t in team_rows if t["id"] in ties and t["prompt_tokens"] > 0]
print(f"On the ties the team used {min(tax):.1f}x to {max(tax):.1f}x the prompt tokens for the same success.")
print("✅ Part 4 check passed")
```

**Representative output:**

```text
team wins: ['c1', 'c7'] | ties: ['c2', 'c3', 'c4', 'c5', 'c6']
On the ties the team used 1.0x to 2.0x the prompt tokens for the same success.
✅ Part 4 check passed
```

```python
# (notebook) TODO (Part 4): your verdict, in one or two sentences. When does the team earn its cost, and when would you keep one agent?
MY_VERDICT = ""
assert len(MY_VERDICT) > 60, "Part 4: write a real sentence (at least 60 characters)"
```

**Representative output** (offline stand-in: tokens and seconds are estimates; success shows the control flow):

```
case   single  calls  tokens  secs     team  calls  tokens  secs  routing
c1         ❌      5    4886  0.69       ✅     11   10736  0.69  ✅
c2         ✅      5    4175  0.31       ✅      9    8075  0.57  ✅
c3         ✅      3    2048  0.17       ✅      5    4263   0.3  ✅
c4         ✅      3    2316  0.17       ✅      5    4677  0.32  ✅
c5         ✅      5    6059   0.3       ✅      7    6239  0.44  ✅
c6         ✅      1     523  0.06       ✅      1     815  0.06  ✅
c7         ❌      5    4215  0.29       ✅     11   10035   0.7  ✅
total    5/7    3.9    3460  0.28     7/7    7.0    6406  0.44

team wins: ['c1', 'c7'] | ties: ['c2', 'c3', 'c4', 'c5', 'c6']
```

| Symptom in your table | Likely cause | Fix |
| --------------------- | ------------ | --- |
| Team success no better than the single agent | The cases do not need coordination or an approved action | Add cases with dependent steps and an update request, or keep one agent (§4.2) |
| Team uses far more prompt tokens | Each specialist re-reads the shared context; transfer re-sends the prefix | Narrow the `Request`; set `context_cache_config` (Module 12) |
| The draft cites an ID no specialist found | The instruction allows free text | Restrict to the findings; add the code check from Part 3 (and Lab 04 Part 3) |

> **Enterprise reality:** Cognition's essay argues multi-agent designs are fragile because agents do not share context;
> Anthropic's research-system write-up reports large token use justified only by tasks worth it (guide §12). Add agents
> when the work demands it, and measure.

---

## Checkpoint questions

<details>
<summary>1. Why does the supervisor have no tools of its own?</summary>

Because it will use them. A supervisor with a search tool answers by itself instead of delegating, and you are back to a generalist with extra steps. Its only tools are its team, so every action is a delegation you can see, count and cost.
</details>

<details>
<summary>2. In the starter, Communications ran first. After you added the ordering rule it ran last. What would you check on Gemini, and what would you do if the order mattered more than that?</summary>

On Gemini the instruction is followed less literally, so measure the delegation order over many runs of the same case. If the order is mandatory (the draft needs findings), do not rely on a prompt: put the two steps in a sequential `Workflow` so code enforces it, and keep the supervisor for the parts that genuinely vary.
</details>

<details>
<summary>3. Cases c2 to c5 tie: both systems succeed, and the team uses up to twice the tokens. What do you do with that evidence?</summary>

Route by need: send read-only questions to the single agent and only requests that need a validated, approvable update to the team. The table is the argument for a router in front of both (Module 8 §6.4's delegation tax).
</details>

<details>
<summary>4. Why is a typed `Draft` with a `cites` list better than a person reviewing the prose?</summary>

Because the rule *every cited ID must come from a finding* becomes a one-line check that runs on every draft, before a human spends time on it. A reviewer is for judgement; a contract is for what is checkable.
</details>

<details>
<summary>5. Where did the extra prompt tokens go on the three-part ask?</summary>

Each specialist call has its own prompt (instruction, tool declarations, input), and the supervisor re-reads every specialist's result on each turn. Group usage by `event.author` (as `Team.usage()` does) to see which agent costs most; Module 12 adds a context cache to cut the repeated prefix.
</details>

---

## Clean up

Nothing to delete. The gated Communications agent you meet next replaces the draft-only one used here. `outputs/` is git-ignored.

**Next:** [Lab 03 — Human approval gates](lab-03-human-approval-gates.md)
