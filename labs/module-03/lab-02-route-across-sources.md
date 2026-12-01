# Lab 02 — Route across sources: retrieval as tools

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~25 minutes |
| **Covers** | H2 (add the pre-built retrieval tool with source routing) |
| **Guide sections** | §2.2–§2.3 · §3.3 · §4.1–§4.2 · §6.1 · §8.2 Step 2 |
| **Notebook** | [`notebooks/lab-02-route-across-sources.ipynb`](notebooks/lab-02-route-across-sources.ipynb) · solution in [`solutions/`](solutions/lab-02-route-across-sources.ipynb) |
| **You will need** | Lab 01. `KB_DSN` optional, as before. |

## Learning objectives

By the end of this lab you will be able to:

1. Call the three kinds of source directly, and say what each one is cited by.
2. Read a routed agent trace: which fact went to which tool, with which arguments.
3. Fix routing by editing a docstring, and explain why a service filter hides a dependency change.
4. Show why "last night" needs a clock in the context, and what happens without one.
5. Compare the routed agent's tools and model calls with the chain's single call.

---

## Part 1 — One tool per kind of source (5 min)

Each kind of source becomes one tool whose docstring says what it holds (guide §2.3, §4.2):

| Source | Changes | Retrieve by | Tool |
| ------ | ------- | ----------- | ---- |
| Knowledge base | Rarely; re-indexed when reviewed | Hybrid search with keywords | `search_knowledge` |
| Change records | Append-only | A UTC window, optionally a service | `search_changes` |
| Tickets | Append-only | Service and days | `search_tickets` (Module 1) |
| Live state | Every few seconds | A direct call | `run_diagnostic` (Module 1) |

Call them directly first. The lab pins the clock with `LAB_NOW` to 07:40 UTC on Saturday 28
November, so "last night" is 18:00 on the 27th until 07:40.

```python
# (notebook)
now = rag_tools.lab_now()
since, until = "2026-11-27T18:00:00Z", now.strftime("%Y-%m-%dT%H:%M:%SZ")     # "last night", resolved by hand
changes = await rag_tools.search_changes(since, until)
```

**Expected:**

```
clock: 2026-11-28T07:40:00+00:00 | window: 2026-11-27T18:00:00Z to 2026-11-28T07:40:00Z
  CR-3309  postgres-payments completed
  DEP-8812 payments-api      stalled at 0/3 ready since 00:55
  CR-3318  payments-api      waiting for CAB approval

live: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container start-up takes 41 s.

knowledge: ['KB-0207', 'RB:payments-api#readiness-and-startup-probes', 'KB-0150', 'RB:payments-api#cache-warm-up', 'RB:payments-api#dashboards-and-alerts']

bad window: {'status': 'error', 'error_message': "since and until must be ISO 8601 UTC times, got since='last night', until='2026-11-28T07:40:00Z'"}
```

Three changes in the window, and only one can be the cause: CR-3309 finished before DEP-8812
started, and CR-3318 is not live. The tool returns an error the model can read for a window it
cannot parse, as Module 1 §4.4 taught.

## Part 2 — Let the agent route (7 min)

`rag_agent` is the Module 2 memory agent with a new static instruction, the four tools and a clock
(guide §6.2). Its planning rules are the routing contract the model reads:

```text
3. Split the question into the facts you need and route each one:
   - what changed and when         -> search_changes (leave service empty to see dependencies)
   - what state it is in right now -> run_diagnostic (at most two diagnostics)
   - incident history              -> search_tickets; check ticket history first when asked why something fails
   - procedures, limits and fixes  -> search_knowledge, with keywords, not the whole question
   Greetings and thanks need no tools.
```

Run Q01 through the agent alone, without Lab 03's self-check, and read the trace:

```python
# (notebook)
routed = agent_m03.build_app(agent_m03.rag_agent)
row = await rag_eval.run_agentic(Q01, routed, verbose=True)
```

**Expected (offline):**

```
   → search_changes({"since": "2026-11-27T18:00:00Z", "until": "2026-11-28T07:40:00Z", "service": "payments-api"})
   ← search_changes: 2 changes ["DEP-8812[1]", "CR-3318[2]"]
   → run_diagnostic({"service": "payments-api", "check": "pipeline"})
   ← run_diagnostic: [3] Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness pro...
   → run_diagnostic({"service": "payments-api", "check": "dependencies"})
   ← run_diagnostic: [4] All dependencies are healthy: postgres-payments, ledger-api and ide...
   → search_knowledge({"query": "readiness probe timeout start-up", "service": "payments-api"})
   ← search_knowledge: 5 chunks ["KB-0207[5]", "RB:payments-api#readiness-and-startup-probes[6]", "...

Very likely yes: DEP-8812 (...) started at 00:40, and rollout of DEP-8812 is stalled at 0/3 ready pods ... [1][3]. ...
⚠️  the answer rules out CR-3309, the postgres-payments patch
```

| In the trace | What it shows |
| ------------ | ------------- |
| One call per fact | What changed (`search_changes`), the state now (two diagnostics), the known fix (`search_knowledge`) |
| `since` and `until` are UTC times | The model resolved "last night" from the clock in its instruction |
| The knowledge query is the finding's vocabulary | Implicit planning: the stalled rollout made the agent search for probe settings (guide §4.3) |
| `[1]` … `[5]` after each result | The evidence ledger numbers every result, so the answer only copies numbers (guide §6.1) |
| `"service": "payments-api"` on `search_changes` | **The bug for Part 3** |

## Part 3 — The docstring is the routing contract (TODO, 6 min)

With a service filter, the window holds only payments-api changes. CR-3309 changed
`postgres-payments`, the database payments-api depends on, so it never reached the agent, and the
answer could not rule it out (guide §3.3). Nothing in the tool's docstring told the model not to
filter. ADK turns the docstring into the declaration the model reads, so fix it there:

```python
# (notebook) TODO
OLD_DOC = '''        service: Optional component that changed, e.g. "payments-api".'''
NEW_DOC = OLD_DOC      # TODO: tell the model to leave it empty to see changes to dependencies too

print(patch_file(PKG / "rag_tools.py", OLD_DOC, NEW_DOC))
agent_m03 = fresh_import("service_desk_agent.agent_m03")
```

Write a `service:` line that keeps the same indentation and says *leave it empty* to see changes to
dependencies such as databases. The check cell asserts the docstring, then reruns Q01.

**Expected after the fix (offline):**

```
   → search_changes({"since": "2026-11-27T18:00:00Z", "until": "2026-11-28T07:40:00Z"})
   ← search_changes: 3 changes ["CR-3309[1]", "DEP-8812[2]", "CR-3318[3]"]
   ...
✅ CR-3309 is in the evidence and the answer rules it out
```

```mermaid
flowchart LR
    D["Docstring:<br/>'Optional component<br/>that changed'"] -->|"model filters"| F["service = payments-api"]
    F --> M["CR-3309 (postgres-payments)<br/>never retrieved"]
    D2["Docstring:<br/>'Leave it empty to see<br/>changes to dependencies'"] -->|"model leaves it empty"| W["All of last night's changes"]
    W --> R["CR-3309 ruled out<br/>with evidence"]

    style D fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style F fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style M fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style D2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style W fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

The instruction already said "leave service empty", and the model still filtered. Offline, the
stand-in reads only the docstring for this choice. Gemini weighs both, but a tool's own declaration
is the most local and most reliable place for its usage rules.

> **Common trap:** Filtering change records by the service in the question. For "what changed?",
> leave the service empty and let the agent rule changes out with evidence. A filter that hides a
> dependency change is a silent miss: no error, just a confident, incomplete answer.

## Part 4 — No clock, no window (3 min)

The agent's templated instruction starts with `Current time (UTC): {temp:now}`, and a
`before_agent_callback`, `set_clock`, writes `temp:now` before every turn (guide §4.1). Remove both:

```python
# (notebook)
no_clock = agent_m03.rag_agent.clone(update={
    "instruction": "Caller: {user:display_name?} (team {user:team?}).",
    "before_agent_callback": None,
})
```

**Expected (offline):**

```
   → search_changes({"since": "2025-11-27T18:00:00Z", "until": "2025-11-28T07:40:00Z"})
   ← search_changes: 0 changes []
   ...
I found no change records in the window I searched, so I cannot link the outage to a change. Right now: Rollout of DEP-8812 is stalled at 0/3 ready pods ... [1].
```

The offline stand-in guesses a date a year early on purpose. Gemini without a clock tends to pick a
date from its training era, or an earlier date in the conversation. Either way, `search_changes`
runs with a confident, wrong window, and no grading step can repair a search that never asked the
right question.

> **Common trap:** Letting the model guess the current date. Put the clock in the context,
> explicitly, on every turn. In production it is `datetime.now(timezone.utc)`; in the lab it is
> `LAB_NOW`, so every run resolves the same window.

## Part 5 — Route the five questions (4 min)

```python
# (notebook)
routed_rows = [await rag_eval.run_agentic(q, agent_m03.build_app(agent_m03.rag_agent)) for q in QUESTIONS]
rag_eval.print_rows(routed_rows)
```

**Expected (offline):**

```
Q01 agentic  ✅ calls=5+0g tokens=10,172  tools=search_changes,run_diagnostic,search_knowledge
Q02 agentic  ✅ calls=2+0g tokens= 4,176  tools=search_knowledge
Q03 agentic  ✅ calls=2+0g tokens= 3,159  tools=run_diagnostic
Q04 agentic  ✅ calls=2+0g tokens= 3,348  tools=search_changes
Q05 agentic  ✅ calls=1+0g tokens= 1,535  tools=no tools

routed: {'correct': 5, 'of': 5, 'model_calls': 12, 'prompt_tokens': 22390}
```

There are no grader calls yet (`+0g`): Lab 03 adds the grading step. Compare with Lab 01's chain:
5 model calls and 5,480 prompt tokens for 1 correct answer, against 12 calls and about 22,000 tokens
for 5. Q05 shows the agent deciding *not* to retrieve; Q02 shows it paying three times the chain's
cost for the same answer.

**Representative on Gemini:** the same tools for Q01, sometimes with the two diagnostics in one
parallel step (the tools are `async`), and wording that differs from run to run.

---

## Checkpoint questions

<details>
<summary>1. The instruction said "leave service empty", yet the agent filtered until you fixed the docstring. What does that tell you about where routing rules belong?</summary>

The model reads the tool declaration exactly when it fills in that tool's arguments, so a rule about
an argument is most reliable in the argument's own description. Keep the instruction for the plan
(which tool for which fact) and the docstring for how to call the tool. Then measure: routing is model
behaviour, not code.
</details>

<details>
<summary>2. Why does the evidence ledger number live diagnostics with a retrieval time, and documents with a review date?</summary>

They are true in different ways. A runbook paragraph stays true until someone edits it. "Stalled at
0/3 ready" read at 07:40 may be false at 07:52. The citation has to carry when the source said it, or
stale status is presented as current (guide §6.1).
</details>

<details>
<summary>3. Without a clock the agent searched 2025. Would a grading step have caught it?</summary>

No. The search returned nothing, so there was nothing to grade, and an empty window looks like "no
changes". A wrong window is a silent miss. The fix is upstream: an explicit clock in the context, and
code (not the model) owning what "now" means.
</details>

<details>
<summary>4. When would you replace the agent's implicit routing with an explicit planner?</summary>

When most questions produce the same plan. One structured call that returns all sub-queries, run in
parallel by code, is cheaper, faster and testable without running a search (guide §4.3). Keep the
implicit agent when one result changes what to ask next, such as a stalled rollout leading to the probe
settings.
</details>

<details>
<summary>5. In production, `search_changes` would call a change-management API instead of PostgreSQL. What must stay the same?</summary>

The contract the model reads: the tool name, the docstring (including "leave it empty"), the argument
types and the error message for a bad window. The ledger needs the same fields back (ID, title, status,
times). Modules 5–6 put such tools behind MCP servers with exactly this kind of contract.
</details>

---

## Clean up

Your `rag_tools.py` now has the fixed docstring. Keep it: Labs 03–05 rely on it.

**Next:** [Lab 03 — Grade and self-correct: the Solution Build](lab-03-grade-and-self-correct.md)
