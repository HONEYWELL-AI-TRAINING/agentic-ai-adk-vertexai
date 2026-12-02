# Lab 01 — Baseline the generalist on two incidents

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~20 minutes |
| **Covers** | H1 (use case) · H2 Step 1 (baseline the generalist) |
| **Guide sections** | §1 · §2.1 · §2.2 · §6.2 · §6.3 · §8.1 · §8.2 Step 1 |
| **Notebook** | [`notebooks/lab-01-baseline-the-generalist.ipynb`](notebooks/lab-01-baseline-the-generalist.ipynb) · solution in [`solutions/`](solutions/lab-01-baseline-the-generalist.ipynb) |
| **You will need** | The Module 6 Solution Build (this folder holds it). No keys: the lab runs on the offline stand-in, or on Gemini when `.env` is set. The notebook starts the mock ticketing API and the Service Desk MCP server itself. |

## Learning objectives

By the end of this lab you will be able to:

1. Describe the two incidents and the three kinds of question each one asks: about a change, about a failure, about a known fix.
2. Count the tool definitions one agent carries, and the characters the model reads on every request.
3. Read a trace and name the first tool the generalist called, and whether it was the right one.
4. Run a routing set through the generalist in fresh sessions and keep the result as the baseline.
5. Say which domains the generalist never reached, and which of wording, catalogue size or permissions explains it.

---

## Part 1 — Two incidents, one overloaded agent (4 min)

It is 07:40 UTC on Saturday 28 November, and the Service Desk Agent has been asked about two incidents at once (guide §1).
Both are in the lab data; every question in this module comes from the routing set in `benchmark/m08_routing.jsonl`.

| | Use case 1: the stalled payments-api rollout | Use case 2: identity-svc restarts after every deploy |
| --- | --- | --- |
| **What happened** | DEP-8812 has been stuck at 0/3 ready pods since 00:55; INC-2041 is open at P2 | INC-2038 is open at P2: pods restart for two minutes after each deploy of DEP-8815 |
| **A change question** | "Is DEP-8812 safe to roll back?" | "Did DEP-8815 change anything that explains the restarts?" |
| **A failure question** | "Why is payments-api stuck at 0/3 ready pods?" | "Why do identity-svc pods restart after every deploy?" |
| **A known-fix question** | "Is there a runbook for readiness probe timeouts?" (KB-0207) | "Has this restart pattern been seen before, and what fixed it?" (KB-0150, INC-1990) |
| **A compound question** | "Why is payments-api failing, and did a change cause it?" | "identity-svc keeps restarting after DEP-8815: diagnose it and give me the documented fix." |

```python
# (notebook)
import routing_harness as rh

cases = rh.load_routing_cases()
for uc, title in USE_CASES.items():
    print(f"{uc}: {title}")
    for case in [c for c in cases if c["use_case"] == uc][:6]:
        print(f"   {case['id']} [{case['category']:<9}] {case['question']}")
```

**Expected:**

```text
UC1: The stalled payments-api rollout (DEP-8812, INC-2041, CR-3318)
   R01 [single   ] Is DEP-8812 safe to roll back?
   R02 [single   ] Why is payments-api stuck at 0/3 ready pods?
   R03 [single   ] Is there a runbook for readiness probe timeouts?
   R04 [multi    ] Why is payments-api failing, and did a change cause it?
   R05 [boundary ] Did DEP-8812 cause INC-2041?
   R06 [single   ] What do the pod logs of DEP-8812 say about the readiness probe?
UC2: identity-svc restarts after every deploy (DEP-8815, INC-2038, KB-0150)
   R11 [single   ] Why do identity-svc pods restart after every deploy?
   ...
26 cases: 19 to tune against, 7 held out
```

The set holds four kinds of case that Module 1's benchmark did not need (guide §6.2): clear single-domain, **boundary**
("Did DEP-8812 cause INC-2041?": change or diagnosis?), **multi-specialist** and **no-route** (an ambiguous question
or a request to change something). Seven cases are `holdout`: you will look at them once, in Lab 03.

> **Common trap:** Counting questions, not kinds of question. Twenty-six cases that all ask "why is it failing?" would
> measure nothing about routing. The mix is the test.

## Part 2 — What the generalist carries (4 min)

The generalist is everything the agent has accumulated: Module 6's Solution Build (change records, diagnostics, the
knowledge base, notes, team memory, three GitHub Actions tools and two ticket tools over MCP) plus the runbook and pod-log
tools Module 2 added. `lab08.inventory` asks ADK what the model is shown.

```python
# (notebook)
generalist = agent_m08.build_generalist()
rows = await lab08.inventory(generalist)
GENERALIST_CHARS = sum(chars for _, chars in rows)
```

**Expected (deterministic: the declarations are fixed):**

```text
  search_changes               966
  run_diagnostic               640
  search_knowledge             888
  save_incident_note           527
  recall_team_conventions      485
  actions_get                1,307
  actions_list               2,881
  get_job_logs               1,298
  get_ticket                 1,478
  search_tickets             1,690
  search_runbook               728
  get_runbook                  454
  fetch_pod_logs               440
  total                     13,782   (13 definitions)
```

| What you see | What it means |
| ------------ | ------------- |
| 13 definitions, about 13,800 characters (about 3,400 tokens) | Every request carries them, used or not: the recurring **prompt cost** (guide §2.1) |
| `actions_list` is the largest at 2,881 characters | One GitHub tool's schema costs more than any four of the lab's own tools together |
| `search_tickets` and `get_ticket` came over MCP | Their definitions are the server's, not yours (Module 6 §2.4) |
| The guide says "about 17" | The guide counts the desk server's three write tools too. This agent's token is `tickets:read`, so the server offers it two. Your count is the one that matters |

`save_incident_note` is on the list and will be on **no** specialist's list in Lab 02: a write belongs behind Module 9's
approval gate. Notice it now.

## Part 3 — Three questions, three traces (5 min)

The trainer asks the room to ask three questions and open each trace (guide §8.1): which tool does the model call
**first**? `lab08.trace` prints one line per tool call with the agent that made it.

```python
# (notebook)
for question in lab08.QUESTIONS:
    print("Q:", question)
    await lab08.trace(generalist, question, kind="generalist")
```

**Expected (offline stand-in):**

```text
Q: Is DEP-8812 safe to roll back?

Which service is this about: payments-api, orders-api or identity-svc?
(0.1 s)

Q: Why is payments-api stuck at 0/3 ready pods?
   service_desk_generalist  → search_tickets({"service": "payments-api"})
   service_desk_generalist  → run_diagnostic({"service": "payments-api", "check": "pipeline"})

Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and
container start-up takes 41 s (DEP-8812 [3], INC-2041 [1]). Next step: compare the failing deployment's settings
with the last good release.

Q: Is there a runbook for readiness probe timeouts?
   service_desk_generalist  → search_knowledge({"query": "readiness probe timeouts"})

KB-0207 recommends: add a startupProbe that covers the measured start-up time, ... [1].
```

The first question gets **no tool call at all**: the generalist does not connect "safe to roll back" with `search_changes`,
and DEP-8812 alone does not name a service, so it asks. The other two are routed well, which is why a few hand-picked
questions flatter a generalist (guide §6.4). Your job is to measure, not to pick.

Now write `first_domain_tool`, the small function that turns a run into "which domain did it reach first":

```python
# (notebook) TODO → solution
def first_domain_tool(tools: list[str]) -> str | None:
    return next((name for name in tools if name in rh.DOMAIN_OF), None)
```

`routing_harness.DOMAIN_OF` maps each generalist tool to the specialist that will own it. `search_tickets` and
`get_ticket` are deliberately missing from it: two specialists will hold them, so calling them alone does not reach a domain.

**Expected:**

```text
✅ first_domain_tool works
❌ Is DEP-8812 safe to roll back?                             first domain tool: None  (needed search_changes)
✅ Why is payments-api stuck at 0/3 ready pods?               first domain tool: run_diagnostic  (needed run_diagnostic)
✅ Is there a runbook for readiness probe timeouts?           first domain tool: search_knowledge  (needed search_knowledge)
```

> **Common trap:** Treating the first call as the answer. A generalist can call `run_diagnostic` first and still reach
> the right domain later. The routing metric in Part 4 looks at every call, the first call is only for the trace you read.

## Part 4 — Baseline the routing set (5 min)

Run all 26 cases in fresh sessions. `rh.run_routing_case` (given) records who was reached, the outcome by Module 1's
rules (`classify_outcome`), and what the run cost. For a generalist, "who was reached" is the domain of each tool it called.

```python
# (notebook)
runner = lab08.make_runner(generalist)
generalist_results = await rh.run_routing(runner, cases, kind="generalist")
rh.write_results(generalist_results, MODULE_DIR / "outputs" / "generalist.jsonl")
harness.print_report(generalist_results)
```

**Expected (offline stand-in, exact):**

```text
success 15/26   {'success': 15, 'wrong_tool': 10, 'weak_answer': 1}
  R01  wrong_tool   tools=[]
  R04  wrong_tool   tools=['search_tickets', 'run_diagnostic']
  R05  wrong_tool   tools=[]
  R09  wrong_tool   tools=['search_knowledge']
  R12  weak_answer  tools=['search_tickets', 'search_knowledge']
  R13  wrong_tool   tools=[]
  R14  wrong_tool   tools=[]
  R15  wrong_tool   tools=[]
  R22  wrong_tool   tools=['search_tickets']
  R23  wrong_tool   tools=['search_tickets', 'run_diagnostic']
  R24  wrong_tool   tools=[]
saved: outputs/generalist.jsonl
```

**With Gemini** the failures differ: a real model will reach `search_changes` more often than this stand-in, and fail in
other places. Whatever it prints is **your** baseline; the lab's argument (measure, then split) does not depend on the
number.

| Outcome | Meaning (Module 1 §8) | Count here |
| ------- | --------------------- | ---------- |
| `success` | Right domains reached, every required ID cited, no loop | 15 |
| `wrong_tool` | A required domain was never reached | 10 |
| `weak_answer` | Reached them all but an expected ID is missing from the answer | 1 |

The generalist succeeds on 15 of 26 (58 %). Routing accuracy, the share of cases where the **set** of domains reached
equals the expected set, is 62 % (Lab 03 computes it). Six of the ten `wrong_tool` cases never call a tool at all.

## Part 5 — Read the failures (2 min)

For each failing case: which domain was expected and never reached? `missed_domains` answers it for the whole run.

```python
# (notebook) TODO → solution
def missed_domains(results: list[dict]) -> dict[str, list[str]]:
    return {r["id"]: sorted(set(r["expected"]) - set(r["delegated"])) for r in results if r["outcome"] != "success"}
```

**Expected:**

```text
outcomes: {'wrong_tool': 10, 'success': 15, 'weak_answer': 1}
domains never reached: {'change_risk': 6, 'diagnostics': 2, 'knowledge': 3}
  R01: ['change_risk']
  R04: ['change_risk']
  R05: ['change_risk']
  R09: ['diagnostics']
  R12: reached them all (weak answer)
  R13: ['knowledge']
  R14: ['diagnostics', 'knowledge']
  R15: ['change_risk']
  R22: ['change_risk']
  R23: ['change_risk']
  R24: ['knowledge']
✅ missed_domains works
```

Six of the eleven missed domains are **change-risk**: `search_changes` exists and is described ("Use it for 'what changed?'
questions") but a question like "is it safe to roll back?" does not say "what changed". That is a *selection* error among
13 candidates. Now decide, in the write-up cell, which of the three causes in guide §2.1 explains it:

| Cause | Evidence in this lab | Fixable by a better description? |
| ----- | -------------------- | -------------------------------- |
| **Wording** | `search_changes`'s description says "what changed?"; the questions say "safe", "caused", "approve" | Partly: Module 6 §2.4 |
| **Catalogue size** | 13 definitions and 13,782 characters in every request | No: only fewer candidates per decision |
| **Permissions** | The generalist's one token reaches tickets and every other system | No: a description cannot scope a credential |

> **Engineering takeaway:** The baseline is a number, not an opinion: 58 % success, 62 % routing accuracy, 2.0 model calls
> and about 10,400 prompt tokens per case (offline). Lab 03 puts the router next to it. If the split cannot beat it on the
> same cases, you keep one agent (guide §2.3).

---

## Checkpoint questions

<details>
<summary>1. The generalist made no tool call on "Is DEP-8812 safe to roll back?". Is that a bug in the agent?</summary>

Not in the code: the instruction told it to ask one clarifying question when no service is named, and a DEP- ID alone does
not name one. It is a **selection and grounding** failure: nothing in the prompt connects "safe to roll back" to
`search_changes` or an ID to a service. A specialist whose whole job is change risk, with a description that says so,
removes that ambiguity instead of hoping the model infers it from one of 13 tools.
</details>

<details>
<summary>2. Why does `DOMAIN_OF` leave out `search_tickets` and `get_ticket`?</summary>

Two specialists will hold them (Change-Risk and Diagnostics), so a call to `search_tickets` tells you nothing about which
domain the question was in. Counting it would let a generalist "reach" a domain by searching tickets and inflate its routing
accuracy. The metric has to be one you could also compute for the router, where the question is "which specialist did it
call?".
</details>

<details>
<summary>3. The generalist got 58 % task success on 26 cases. Why not just test it on the three trainer questions?</summary>

Two of the three are routed correctly, so the generalist would look 67 % reliable and the failing kinds (change,
compound, boundary) would never appear. Module 13's CI gate exists for the same reason: "it looks fine on three tickets" is
not evidence (guide §6.4). The cost of 26 cases is seconds offline.
</details>

<details>
<summary>4. Production: how would you keep this baseline honest as the catalogue grows?</summary>

Keep `m08_routing.jsonl` under version control next to the descriptions and tool lists, run the generalist and the
router on every change, and add a case for every real mis-route you meet. Re-baseline when the catalogue or the model
changes, and store the result with the commit so the next comparison is against the same measurement, not a memory.
</details>

<details>
<summary>5. The guide says "about 17 tools" and you counted 13. Which is right?</summary>

Both, for different agents. The guide counts the desk server's write tools; this agent's token is `tickets:read`, so
the server offers two ticket tools, not five. That difference is itself the module's point about **blast radius**: a
generalist holding the write scopes would carry 16 definitions and every credential. Always quote your own
`inventory`, not a number from a document.
</details>

---

## Clean up

Keep `outputs/generalist.jsonl`: Lab 03 compares the router against it (and re-runs the generalist if it is missing). The
mock API and the desk server stay up for Lab 02; they stop when the kernel does.

**Next:** [Lab 02 — Build the three specialists](lab-02-build-three-specialists.md)
