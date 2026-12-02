# Lab 02 — Build the three specialists

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~35 minutes |
| **Covers** | H2 Steps 2–3 (build the three specialists with scoped MCP toolsets; register them as tools; write the descriptions) |
| **Guide sections** | §2.2 · §3.1–§3.5 · §4.1 · §4.2 · §5.1 · §8.2 Steps 2–3 · Module 6 §6.4 |
| **Notebook** | [`notebooks/lab-02-build-three-specialists.ipynb`](notebooks/lab-02-build-three-specialists.ipynb) · solution in [`solutions/`](solutions/lab-02-build-three-specialists.ipynb) |
| **You will need** | Lab 01 (its `outputs/generalist.jsonl` is not needed yet). The desk server and tokens: the notebook starts them. The files you edit: `service_desk_agent/specialists.py` and `service_desk_agent/descriptions.py`. `templates/specialist-design-sheet.md` to fill in. |

## Learning objectives

By the end of this lab you will be able to:

1. Split a 13-tool catalogue by domain, toolset and risk, and say which tool belongs to no specialist yet, and why.
2. Show what a `tickets:read` token can see on the server, and what the client-side `tool_filter` adds on top.
3. Build a specialist from a narrow instruction, a scoped toolset, a typed request and a typed finding, with its own model setting.
4. Run a specialist **alone**, and read the audit log to see which specialist asked the server for what.
5. Write a four-part description, and show what a weak one costs.
6. Put a router over three `single_turn` specialists and compare its first call with the generalist's.

---

## Part 1 — Design the split (5 min)

Three questions draw the boundaries, in this order (guide §2.2): what kind of question is it, which systems does answering
it touch, and what is the worst thing a tool in the group can do? Fill in one `templates/specialist-design-sheet.md` per
specialist, then encode your decision in `SPLIT`.

```mermaid
flowchart LR
    G["Generalist<br/>13 tools"] --> D["Domain:<br/>change · failure · known fix"]
    G --> TS["Toolset:<br/>records · live state · documents"]
    G --> RK["Risk:<br/>all read-only, one write"]
    D --> CR["change_risk"]
    D --> DG["diagnostics"]
    D --> KN["knowledge"]
    RK -.->|"save_incident_note<br/>waits for Module 9"| OUT["no specialist yet"]

    style G fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RK fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CR fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style DG fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style KN fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

```python
# (notebook) TODO → solution
SPLIT = {
    "change_risk": ["search_changes", "search_tickets", "get_ticket"],
    "diagnostics": ["run_diagnostic", "fetch_pod_logs", "actions_list", "actions_get", "get_job_logs", "search_tickets"],
    "knowledge": ["search_knowledge", "search_runbook", "get_runbook", "recall_team_conventions"],
}
LEFT_OUT = ["save_incident_note"]
```

**Expected:**

```text
✅ the split covers the catalogue: {'change_risk': 3, 'diagnostics': 6, 'knowledge': 4}
```

The checks enforce four rules: every tool is owned (except the write), no write is owned, each specialist holds 3–6 tools,
and only `search_tickets` is shared. Diagnostics holds tools from **three systems** (local checks, pod logs, GitHub CI)
on purpose.

> **Common trap:** Splitting by system: a "GitHub agent", a "tickets agent". Users do not ask about systems, they ask
> about changes, failures and prior art. A system-shaped split puts `actions_list` away from `run_diagnostic`, and the
> router then has to know which system holds the answer, which is the generalist's problem again (guide §2.2).

## Part 2 — One credential per specialist (7 min)

The Service Desk MCP server maps a token's scopes to the tools it can see (Module 6 §6.4). Each specialist gets its **own**
token, minted for its own client name, so the audit log names the specialist and one poisoned log line cannot reach another
specialist's systems (guide §3.2). Two allow-lists guard each one: the server decides what the token can see, the client
decides what the specialist asks for.

```python
# (notebook)
async def visible(client, *scopes):
    async with desk_lab.desk(client, *scopes) as server:
        return sorted(tool.name for tool in await server.list_tools())

print("specialist-change-risk (tickets:read):          ", await visible("specialist-change-risk", "read"))
print("an engineer's token (read + write + escalate):  ", await visible("vscode-eng-104", "read", "write", "escalate"))
```

**Expected:**

```text
specialist-change-risk (tickets:read):           ['get_ticket', 'search_tickets']
an engineer's token (read + write + escalate):   ['create_ticket', 'escalate_ticket', 'get_ticket', 'search_tickets', 'update_ticket']
```

Now ask the server for something the token cannot do:

```python
# (notebook)
async with desk_lab.desk("specialist-change-risk", "read") as server:
    print(await desk_lab.failure(server, "escalate_ticket", {"ticket_id": "INC-2041", "priority": "P1",
                                 "reason": "Rollout stalled for hours", "approved_by": "eng-104"}))
```

**Expected:**

```text
Unknown tool: 'escalate_ticket'
```

The tool is not forbidden, it is **invisible**: for this caller it does not exist. That is stronger than a refusal, because a
model cannot be talked into asking for a tool it was never shown. The audit log records the attempt:
`specialist-change-risk  escalate_ticket  error:NotFoundError` (you will see it in Part 3).

Then the second layer. Write `offered_by` and ask a `McpToolset` for **more** than the server allows:

```python
# (notebook) TODO → solution
async def offered_by(toolset):
    return sorted(tool.name for tool in await toolset.get_tools())

ask_for_too_much = specialists.desk_toolset("DESK_TOKEN_CHANGE_RISK", ["search_tickets", "get_ticket", "escalate_ticket"])
```

**Expected:**

```text
asked for search_tickets, get_ticket, escalate_ticket; the specialist is shown: ['get_ticket', 'search_tickets']
```

The client-side `tool_filter` can only **narrow**. If someone loosens the server's scope for this caller tomorrow, the
specialist still asks for exactly the tools in its list, and `fails closed` if the server offers fewer (guide §3.2).

> **Common trap:** Giving every specialist the agent's one token "to keep configuration simple". The split then bought
> accuracy but no containment: a poisoned log line read by Diagnostics still holds the Change-Risk credential. One
> variable per specialist is a few lines of configuration and the whole security benefit.

## Part 3 — Build Change-Risk and Knowledge (12 min)

Open `service_desk_agent/specialists.py`. **`build_diagnostics` is complete**; read it first. It shows the pattern:

```python
# service_desk_agent/specialists.py (given): the shape of a specialist
def build_diagnostics(descriptions_=None) -> LlmAgent:
    return _agent("diagnostics", "DIAGNOSTICS", DIAGNOSTICS,
                  [run_diagnostic, fetch_pod_logs, github_toolset(),
                   desk_toolset("DESK_TOKEN_DIAGNOSTICS", ["search_tickets"])],
                  descriptions_ or descriptions.DESCRIPTIONS)
```

`_agent` fixes everything the three specialists share: `mode="single_turn"` (a task for the parent, not a conversation),
`input_schema=Request`, `output_schema=Finding`, a clock in the dynamic instruction, and `unwrap_desk` to turn the desk
server's `structuredContent` into the toolkit's result shape. You write the rest:

| You write | Contract |
| --------- | -------- |
| `CHANGE_RISK` instruction | Starts "You are the Change-Risk specialist of the Enterprise Operations Copilot." Search 7 days from the current time and leave the service empty; look up tickets once; a change waiting for approval is not live; cite `DEP-`, `CR-`, `INC-`; a rollback needs a change request (POL-004); never diagnose pods |
| `KNOWLEDGE` instruction | Search with a few keywords, not the whole question; quote the fix with its `KB-` or `POL-` ID; hold no live status, so put what it could not check in `could_not_check`; say when an article is old |
| `build_change_risk` | `search_changes` + `desk_toolset("DESK_TOKEN_CHANGE_RISK", ["search_tickets", "get_ticket"])` |
| `build_knowledge` | `search_knowledge`, `search_runbook`, `get_runbook`, `recall_team_conventions`: **no MCP toolset at all** |

Then rebuild and check the structure:

```python
# (notebook)
specialists = lab08.reload("service_desk_agent.specialists")
sp = specialists.build_specialists()
for name, agent in sp.items():
    print(f"{name:<12} mode={agent.mode!s:<12} model={agent.model}")
    await lab08.inventory(agent)
```

**Expected (offline stand-in; the tool lists are exact):**

```text
change_risk  mode=single_turn  model=offline-stand-in
  search_changes               966
  get_ticket                 1,478
  search_tickets             1,690
  total                      4,134   (3 definitions)
diagnostics  mode=single_turn  model=offline-stand-in
  run_diagnostic               640
  fetch_pod_logs               440
  actions_get                1,307
  actions_list               2,881
  get_job_logs               1,298
  search_tickets             1,690
  total                      8,256   (6 definitions)
knowledge  mode=single_turn  model=offline-stand-in
  search_knowledge             888
  search_runbook               728
  get_runbook                  454
  recall_team_conventions      485
  total                      2,555   (4 definitions)
```

Four to six definitions per decision, instead of 13. The check cell asserts that every specialist is `single_turn`, typed in
and out, and holds exactly the tools in your `SPLIT`.

**The right model for the job** (the outline says "using your tuned model"). Each specialist reads `<ROLE>_MODEL`, then
`SPECIALIST_MODEL`, then `AGENT_MODEL` (guide §3.4), so moving one specialist to a cheaper or a tuned model is a
setting, not a code change:

```text
{'CHANGE_RISK': 'tuned-flash-endpoint', 'DIAGNOSTICS': 'cheaper-flash-model', 'KNOWLEDGE': 'tuned-flash-endpoint'}
with nothing set, every specialist uses AGENT_MODEL: offline-stand-in
```

If you finished Module 7, put your tuned endpoint in `SPECIALIST_MODEL`, or only in the specialist whose job matches its
training data (a tuned ticket classifier is not a general reasoner). Module 10 measures whether quality holds.

Now run each specialist **alone**, before any router exists. `lab08.run_alone` wraps it in a chat-mode clone, because a
`single_turn` agent cannot be a root agent. This separates "the router chose well" from "the specialist answered well":
two failures with different fixes (guide §6.3).

```python
# (notebook)
alone["change_risk"] = await lab08.run_alone(sp["change_risk"], "Is DEP-8812 safe to roll back?")
```

**Expected (offline stand-in; Gemini's wording will differ, the evidence IDs should not):**

```text
change_risk: Is DEP-8812 safe to roll back?
   change_risk    → search_changes({"since": "2026-11-21T07:40+00:00", "until": "2026-11-28T07:40+00:00"})
   change_risk    → search_tickets({"service": "payments-api"})
   → high | evidence ['DEP-8812', 'CR-3318', 'CR-3309', 'INC-2041']
     DEP-8812 (payments-api release) is stalled at 0/3 ready since 00:55. CR-3318 is waiting for CAB approval, so it
     is not live. CR-3309 (postgres-payments) is a recent change to a dependency.
diagnostics: Why is payments-api stuck at 0/3 ready pods?
   diagnostics    → run_diagnostic({"service": "payments-api", "check": "pipeline"})
   diagnostics    → fetch_pod_logs({"deployment": "DEP-8812"})
   → high | evidence ['DEP-8812']
knowledge: Is there a runbook for readiness probe timeouts?
   knowledge      → search_knowledge({"query": "readiness probe timeouts"})
   → high | evidence ['KB-0207']
```

Read the Change-Risk finding: it says CR-3318, the fix, **is not live**, because it is waiting for CAB approval. That one
fact is why "safe to roll back" is a change-risk question and not a diagnosis. The finding carries its evidence, so the
parent can cite instead of paraphrase.

```python
# (notebook)
rows = lab08.audit(6)
```

**Expected:**

```text
  service-desk-agent       search_tickets   ok
  service-desk-agent       search_tickets   ok
  specialist-change-risk   escalate_ticket  error:NotFoundError
  specialist-change-risk   search_tickets   ok
```

Each call carries the **specialist's own name**. Had all three shared one token, this column would say
`service-desk-agent` throughout and you could not tell which specialist made a call (guide §3.2).

## Part 4 — Descriptions are the routing contract (6 min)

The parent never sees a specialist's instruction or tools: only its **name, description and input schema** (guide §4.1).
Routing quality is the quality of those sentences. A good description has four parts:

| Part | Purpose | Diagnostics example |
| ---- | ------- | ------------------- |
| What it does | The positive match | "Finds why a deployment or pipeline is failing" |
| What it uses | The words a user is likely to type | "pipeline, config and dependency checks, pod logs, CI runs" |
| What it is **not** for | The boundary against its neighbours | "Not for change-window or approval questions" |
| What it returns | So the parent knows how to use the result | "Returns a finding with evidence IDs" |

Open `service_desk_agent/descriptions.py`. `V1` is the draft most teams write:

```text
change_risk: Handles deployments and changes.
diagnostics: Handles deployments that fail and incidents.
knowledge:   Handles questions about services and incidents.
```

Every one of those would match all three specialists, and none says what it is not for. Replace `DESCRIPTIONS` with
four-part descriptions (fill in the design sheet's description table first), reload, and run the shape check:

```python
# (notebook)
for name, text in MY.items():
    low = text.lower()
    assert "not for" in low, f"{name}: say what it is NOT for (the boundary against its neighbours)"
    assert "return" in low, f"{name}: say what it returns, so the parent knows how to use the result"
```

**Expected (the reference first draft, `V2`):**

```text
✅ change_risk  261 characters
✅ diagnostics  247 characters
✅ knowledge    218 characters

V1 for comparison: Handles deployments that fail and incidents.
```

The check tests structure, not quality: a model needs the words, a check can only see that the clauses exist. Quality is
Lab 03's measurement.

> **Common trap:** Describing the role instead of the questions ("Diagnostics agent"). The router matches a question to a
> sentence; "Diagnostics agent" matches nothing a user types. List the questions, the evidence returned and one boundary.

## Part 5 — The router, and the first call (5 min)

`agent_m08.build_router` (given, guide §5.1) puts the three specialists under a parent with **no tools of its own**:

```python
# service_desk_agent/agent_m08.py (given)
return LlmAgent(name="service_desk_router", model=os.environ["AGENT_MODEL"], instruction=ROUTER,
                sub_agents=[specialists["change_risk"], specialists["diagnostics"], specialists["knowledge"]])
```

Because each sub-agent is `single_turn`, ADK shows it to the parent as a tool named after the specialist, runs it inline in
the parent's session, and returns its `Finding` as the tool result. The parent keeps control and cites the evidence.

```mermaid
sequenceDiagram
    participant U as Engineer
    participant R as Router
    participant C as change_risk
    participant D as Service Desk MCP

    U->>R: Is DEP-8812 safe to roll back?
    R->>C: change_risk(question, service)
    C->>C: search_changes(last 7 days)
    C->>D: search_tickets (token: specialist-change-risk)
    D-->>C: INC-2041 ...
    C-->>R: Finding(answer, evidence, confidence)
    R-->>U: answer with DEP-8812, CR-3318, CR-3309, INC-2041
```

```python
# (notebook)
router = agent_m08.build_router(specialists.build_specialists(MY))
for question in lab08.QUESTIONS:
    await lab08.trace(router, question)
```

**Expected (offline stand-in):**

```text
Q: Is DEP-8812 safe to roll back?
   service_desk_router      → change_risk({"question": "Is DEP-8812 safe to roll back?", "service": "payments-api"})
   change_risk              → search_changes({"since": "2026-11-21T07:40+00:00", "until": "2026-11-28T07:40+00:00"})
   change_risk              → search_tickets({"service": "payments-api"})
                            ← change_risk: DEP-8812 (payments-api release) is stalled at 0/3 ready since 00:55. CR-3318 is waiting...

DEP-8812 (payments-api release) is stalled at 0/3 ready since 00:55. CR-3318 is waiting for CAB approval, so it is
not live. CR-3309 (postgres-payments) is a recent change to a dependency. (DEP-8812, CR-3318, CR-3309, INC-2041)
Next step: a rollback is a change, so raise a change request (POL-004).
```

The first question, the one the generalist **never routed**, now reaches `search_changes` through `change_risk`. Now the
deliberate failure: the same router with `V1`.

```python
# (notebook)
weak = agent_m08.build_router(specialists.build_specialists(descriptions.V1))
await lab08.trace(weak, "Is DEP-8812 safe to roll back?")
```

**Expected:**

```text
I could not match this to a specialist. Tell me whether it is about a change, a failing deployment or a known fix?
```

| Question | Router with your descriptions | Router with `V1` | Needed |
| -------- | ----------------------------- | ---------------- | ------ |
| Is DEP-8812 safe to roll back? | `change_risk` | no delegation | `change_risk` |
| Why is payments-api stuck at 0/3 ready pods? | `diagnostics` | no delegation | `diagnostics` |
| Is there a runbook for readiness probe timeouts? | none (asks which service) | none | `knowledge` |

The third row is **not** a typo: with the reference first draft the router still gets it wrong, because Diagnostics' own
description mentions "readiness probes" and the router then wants a service name. You have found the first overlap. Lab 03
measures it, reads the confusion matrix and fixes it. Do not fix it by hand now.

> **With Gemini** you will see `V1` fail more softly: a real model may still guess from the specialist *names*. Read the
> traces; the number comes from Lab 03.

---

## Checkpoint questions

<details>
<summary>1. The server answered "Unknown tool: 'escalate_ticket'" instead of "not permitted". Why does that matter?</summary>

A refusal tells the model a tool exists and invites argument. An invisible tool cannot be requested, so no prompt injection
in a log line or ticket can produce the call, and the model cannot be persuaded to "try anyway". The server filters
`tools/list` by scope and rejects the call as unknown: the allow-list is enforced before the model sees anything
(Module 6 §6.4).
</details>

<details>
<summary>2. Why does `knowledge` hold no MCP toolset at all?</summary>

Its job is documented knowledge: the knowledge base, runbooks and team conventions, all local tools. A specialist should
hold the smallest set of credentials its job needs, and for Knowledge that is none for MCP. If it later gains a ticket
tool it gets its own token and its own row in the design sheet (guide §3.5).
</details>

<details>
<summary>3. You ran each specialist alone and each was right, but the router still failed a case. Where do you look?</summary>

At the descriptions, the router's instruction and the delegation cap, not the specialists. "Right alone, wrong through the
router" is a routing failure: the parent chose no specialist, the wrong one, or too many. Running the specialist alone is
the control that tells you the failure is in the parent's decision (guide §6.3).
</details>

<details>
<summary>4. Why is `mode="single_turn"` the right mode here, and what changes with the default chat mode?</summary>

`single_turn` makes the specialist a task for the parent: it runs inline, returns a typed result, and the parent answers
the engineer. In chat mode the parent would call `transfer_to_agent` and the specialist would **take over the
conversation**; the parent could no longer cite its findings. Use chat mode when you want a hand-off (Module 9), not a tool
(guide §5.1).
</details>

<details>
<summary>5. Production: someone edits the Diagnostics description "to be clearer". What process catches a routing regression?</summary>

Treat a description like an MCP tool definition (Module 6): a reviewed change, with the routing set run on every change.
The set and the descriptions live in the same repository, so the pull request shows the diff and the scorecard side by
side. Lab 03 builds that scorecard; Module 10 automates it; Module 13 blocks the release if routing accuracy drops.
</details>

---

## Clean up

Keep your edited `specialists.py` and `descriptions.py`: Lab 03 measures them and Lab 04 serves one. The solution notebook
restores your starters at the end. Nothing else needs cleaning: the servers stop with the kernel.

**Next:** [Lab 03 — Measure the split and commit the baseline](lab-03-measure-the-split.md)
