# Lab 03 — Measure the split and commit the baseline

| | |
| --- | --- |
| **Level** | Intermediate → Advanced |
| **Duration** | ~25 minutes |
| **Covers** | H2 Step 4 (measure the split against the generalist) · H3 (Solution Build: the specialists and the routing test set) |
| **Guide sections** | §2.3 · §4.1 · §6.1–§6.4 · §8.2 Step 4 · §8.3 · Module 1 §8 · Module 3 (retrieval tuning) |
| **Notebook** | [`notebooks/lab-03-measure-the-split.ipynb`](notebooks/lab-03-measure-the-split.ipynb) · solution in [`solutions/`](solutions/lab-03-measure-the-split.ipynb) |
| **You will need** | Lab 02 finished in this folder (`specialists.py` and `descriptions.py`), or the solution notebook. Lab 01's `outputs/generalist.jsonl` (the notebook re-runs the generalist if it is missing). The files you edit: `routing_harness.py`, then `descriptions.py` again. |

## Learning objectives

By the end of this lab you will be able to:

1. Define routing accuracy, task success, over- and under-routing, and cost per call, and compute them from run records.
2. Compare a router and a generalist on the same cases and say what the router costs and what it buys.
3. Read a confusion matrix and edit the two descriptions it implicates **together**, without touching the router's prompt.
4. Tell a fix from an over-fit with a dev set and a held-out set, and recognise a fix that breaks another case.
5. Write a scorecard with real numbers and a decision, and check a commit for tokens.

---

## Part 1 — The routing set (3 min)

26 cases over the two incidents (guide §6.2). Each row extends Module 1's benchmark with `expected_specialists`, a `split`
and a `use_case`:

```json
{"id": "R05", "question": "Did DEP-8812 cause INC-2041?", "category": "boundary", "expect": "answer", "expected_specialists": ["change_risk"], "must_cite": ["DEP-8812", "INC-2041"], "split": "dev", "use_case": "UC1"}
```

```python
# (notebook)
cases = rh.load_routing_cases()
print(Counter((c["split"], c["category"]) for c in cases))
```

**Expected:**

```text
Counter({('dev', 'single'): 9, ('holdout', 'single'): 5, ('dev', 'multi'): 3, ('dev', 'boundary'): 3,
         ('dev', 'ambiguous'): 2, ('dev', 'decline'): 2, ('holdout', 'multi'): 1, ('holdout', 'decline'): 1})
```

| Kind | Cases | What it tests |
| ---- | ----- | ------------- |
| Single-domain | R01–R03, R06–R07, R10–R13, R20–R22, R24–R25 | The basic route |
| **Boundary** | R05, R08, R15 | Description overlap between Change-Risk and Diagnostics (guide §4.1) |
| **Multi-specialist** | R04, R09, R14, R23 | Whether the router calls both, in a sensible order |
| No-route | R16–R19, R26 | Clarification and refusal **without** delegating at all |

**Dev** (19 cases) is what you tune against. **Held-out** (7) is what you look at once, after tuning: if you tune
descriptions against the whole set you measure how well you fitted it, as in Module 3's retrieval tuning (guide §6.2).

## Part 2 — Implement the metrics (6 min)

`routing_harness.py` is given except two functions. The others you will use:

| Given | What it does |
| ----- | ------------ |
| `delegations(tools, kind)` | The domains a run reached: the specialists a router called, or the domains of the tools a generalist called |
| `score_routing(delegated, expected)` | `routed_ok`, `over_routed`, `under_routed` for one case |
| `run_routing_case(runner, case, kind)` | One case in a fresh session: outcome by Module 1's rules, calls and prompt tokens **per agent** (grouped by `event.author`), seconds |

Write the two:

| You write | Contract |
| --------- | -------- |
| `summarise(results)` | One scorecard row: `cases`, `routing_accuracy` (share with `routed_ok`), `task_success` (share whose `outcome == "success"`), `llm_calls_per_case` and `prompt_tokens_per_case` (means), `over_routed` and `under_routed` (sums) |
| `confusion(results)` | A `Counter` of `(expected, called)` pairs for the **mis-routed** cases, each side a sorted tuple |

```python
# routing_harness.py (reference)
def summarise(results):
    n = len(results)
    return {"cases": n,
            "routing_accuracy": sum(r["routed_ok"] for r in results) / n,
            "task_success": sum(r["outcome"] == "success" for r in results) / n,
            "llm_calls_per_case": sum(r["llm_calls"] for r in results) / n,
            "prompt_tokens_per_case": sum(r["prompt_tokens"] for r in results) / n,
            "over_routed": sum(r["over_routed"] for r in results),
            "under_routed": sum(r["under_routed"] for r in results)}

def confusion(results):
    return Counter((tuple(sorted(r["expected"])), tuple(sorted(r["delegated"]))) for r in results if not r["routed_ok"])
```

**Expected (deterministic: synthetic records):**

```text
✅ summarise and confusion match the definitions in guide §6.1
```

The check asserts exact values on four hand-made records, including one whose expected list is empty and which *did*
delegate (an over-route with nothing expected). If yours fails, the message names the field.

| Metric | Why it is its own number (guide §6.1) |
| ------ | ------------------------------------- |
| Routing accuracy | The split's whole premise: the router picks well |
| Task success | Routing right and answering wrong is still failing: a different fix (the specialist's instruction) |
| Over-routing | Cost without value |
| Under-routing | The most damaging: the answer is built without its evidence |

> **Common trap:** Counting `routed_ok` for a "decline" case by whether the answer *looks* like a refusal. Routing
> accuracy for a no-route case is that **no specialist was called**: `set([]) == set([])`. Whether the refusal was
> well-worded is task success, a different metric.

## Part 3 — Run the router, compare with the generalist (5 min)

Same 26 cases, fresh sessions. The router uses the first-draft descriptions from Lab 02 (the reference `V2`).

```python
# (notebook)
router = agent_m08.build_router(specialists.build_specialists(MY))
router_results = await rh.run_routing(lab08.make_runner(router), cases, kind="router")
rh.print_scorecard({"generalist": rh.summarise(generalist_results), "router": rh.summarise(router_results)})
```

**Expected (offline stand-in, exact):**

```text
metric                      generalist        router
cases                               26            26
routing_accuracy                  0.62          0.81
task_success                      0.58          0.81
llm_calls_per_case                1.96          3.96
prompt_tokens_per_case          10,367         7,745
over_routed                          0             1
under_routed                        11             5
```

> **With Gemini** every number will differ, and the generalist may do better than 0.62. The *shape* is the
> thing to look for: fewer selection errors and containment, bought with more model calls and a routing step that can fail.

| Reading | Number | What it says |
| ------- | ------ | ------------ |
| Routing accuracy | 0.62 → 0.81 | The split helps where it should: change questions now reach `search_changes` |
| Task success | 0.58 → 0.81 | Tracks routing here: most failures were never reaching a domain |
| LLM calls per case | 1.96 → 3.96 | **The delegation tax**: one extra call per specialist, plus the router's own |
| Prompt tokens per case | 10,367 → 7,745 | Cheaper in total, *because* each call is small: 3 to 6 definitions instead of 13 |

Now check the caveat in guide §6.3. These specialists are `single_turn`, so their calls reach the parent's event stream
and `run_routing_case` groups prompt tokens by `event.author`:

```python
# (notebook)
by_agent = Counter()
for r in router_results:
    for author, usage in r["by_author"].items():
        by_agent[author] += usage["prompt_tokens"]
```

**Expected:**

```text
prompt tokens over the whole set, by agent: {'service_desk_router': 38502, 'change_risk': 51488, 'diagnostics': 96979, 'knowledge': 14404}
generalist, one agent: 269541

definition characters the PARENT's model reads on every request:
   generalist: 13782
   router:     4796
```

| What you see | What it means |
| ------------ | ------------- |
| Diagnostics spends the most tokens (97k of 201k) | It holds six definitions including `actions_list` (2,881 characters) and runs the longest tool chains: it is the first candidate for a cheaper model (Module 10) |
| The router's own prompt is 38k | It reads three descriptions, not 13 definitions: 4,796 against 13,782 characters |
| The specialists' tokens are **in** the total | Had they run through `AgentTool` (a nested runner) or A2A, they would not appear and the router would look cheaper than it is |

> **Common trap:** Concluding "the router is cheaper" from the parent's tokens alone. Add the specialists' own before
> you say it, and trace across the boundary when a specialist is remote (guide §6.3, Module 12).

## Part 4 — Read the confusion matrix, then edit two descriptions together (7 min)

`confusion()` lists mis-routed **dev** cases as *(expected → called)*:

```python
# (notebook)
dev = [r for r in router_results if r["split"] == "dev"]
for (expected, called), n in rh.confusion(dev).most_common():
    print(f"  {n} × expected {list(expected) or 'no delegation'} → called {list(called) or 'no delegation'}")
```

**Expected (offline stand-in):**

```text
  3 × expected ['knowledge'] → called no delegation
  1 × expected ['diagnostics', 'knowledge'] → called ['change_risk', 'knowledge']
failing dev cases: ['R03', 'R07', 'R13', 'R14']

stand-in scores for R03 ('Is there a runbook for readiness probe timeouts?'):
   Is there a runbook for readiness probe timeouts? {'change_risk': -2, 'diagnostics': 2, 'knowledge': 2}
```

Read it as a detective, not a mechanic. Three knowledge questions got **no delegation**, which looks like under-routing but is
not: the stand-in scored Diagnostics and Knowledge **equally** (2 and 2) on "runbook for readiness probe timeouts", because
Diagnostics' description lists "readiness probes", and a live-state specialist needs a service name, so the router
asked a clarifying question. The overlap is between **Diagnostics and Knowledge**, and the guide's rule applies (§4.1):

> **Engineering takeaway:** Overlapping descriptions are the multi-agent version of Module 6's overlapping tool
> descriptions. When the confusion matrix shows two specialists mixed up, edit **the two descriptions together** and re-run
> the routing set. Do not add routing rules to the parent's prompt first.

Edit the pair in `MY2` (the notebook cell), or in `descriptions.py`: give Diagnostics a "not for runbook, documented or
known-fix questions" boundary, and tighten Change-Risk's boundary against Diagnostics. The reference edit (`V3`):

```text
--- diagnostics
   - failing:      + failing right now:
   - readiness probes, ... what caused a failure or an incident.      (the symptom words that drew knowledge questions)
   + not for runbook, documented or known-fix questions.             (the boundary)
--- change_risk
   + whether a deployment came before an incident, and whether a rollback or release is safe.
   + not for diagnosing why a pipeline or pod is failing, and not for runbook or known-fix questions.
```

Re-run only the failing cases, then the whole dev set, then the held-out set **once**:

```python
# (notebook)
fixed = await rh.run_routing(runner2, [c for c in cases if c["id"] in failing], kind="router")
dev2 = await rh.run_routing(runner2, [c for c in cases if c["split"] == "dev"], kind="router")
holdout2 = await rh.run_routing(runner2, [c for c in cases if c["split"] == "holdout"], kind="router")
```

**Expected (offline stand-in, exact):**

```text
previously failing cases now routed correctly: ['R03', 'R07']
regressions on the dev set: none
metric                      dev before     dev after      held out
cases                               19            19             7
routing_accuracy                  0.79          0.89          0.86
task_success                      0.79          0.89          0.86
llm_calls_per_case                3.95          4.26          4.00
prompt_tokens_per_case           7,926         8,487         7,331
over_routed                          1             1             0
under_routed                         4             2             1
```

| Reading | What it says |
| ------- | ------------ |
| 0.79 → 0.89 on dev, no regressions | The pair edit fixed R03 and R07 and broke nothing |
| 0.86 on the held-out set | Slightly below dev, as it should be: the edit was fitted on dev. **Do not edit again to fix the held-out miss** (R24: "Is the identity-svc restart pattern documented anywhere?"), or the set stops being held out |
| R13 and R14 still fail | Not every confusion has a clean description fix. R14 asks for a diagnosis **and** a documented fix, and the word "DEP-8815" attracts Change-Risk, whose description mentions `DEP-` IDs. Say so in the scorecard instead of hiding it |
| LLM calls rose 3.95 → 4.26 | More cases now delegate to two specialists: a fix that works costs calls |

Now the tempting fix that breaks something else. "Knowledge keeps losing symptom questions, so describe the symptoms in
Knowledge's description":

```python
# (notebook)
TRAP["knowledge"] = MY2["knowledge"].replace("Looks up known fixes and procedures:",
    "Looks up known fixes and procedures for symptoms such as readiness probe timeouts, pods that restart after a deploy and ready pods:")
```

**Expected:**

```text
routing accuracy: 0.89 → 0.68
  2 × expected ['diagnostics'] → called ['diagnostics', 'knowledge']
  1 × expected ['diagnostics'] → called ['knowledge']
  1 × expected ['diagnostics', 'knowledge'] → called ['knowledge']
```

Symptom words in Knowledge's description now match **diagnosis** questions ("stuck at 0/3 **ready** pods", "pods
**restart** after every deploy"), so Knowledge steals them. Accuracy drops 21 points on cases the edit was never about.
Without the whole dev set you would have shipped it, because the three cases you were looking at got better.

> **Common trap:** Fixing the case in front of you and re-running only that case. A description edit is a
> change to **every** boundary it touches: run the whole set, every time (guide §6.4).

## Part 5 — The scorecard, and the commit (4 min)

Render `outputs/ROUTING-SCORECARD.md` from the template with your real numbers:

```python
# (notebook)
path = lab08.write_scorecard({"agent_names": "generalist and router", "model": lab.model, "cases": len(cases), ...})
```

**Expected (the top of the file, offline stand-in):**

```text
| Metric | Generalist (13 tools) | Router + 3 specialists | Reading |
| ------ | --------------------- | ---------------------- | ------- |
| Routing accuracy | 62% | 88% | The router is measured after the description edit; ... |
| Task success | 58% | 88% | Routing right and answering wrong are different failures (guide §6.4) |
| LLM calls per case | 2.0 | 4.2 | The delegation tax |
| Prompt tokens per case (all agents) | 10,367 | 8,176 | All agents counted: specialists run inline, so their prompts are in the stream |
| Definition characters in the parent's request | 13,782 | 5,124 | Why the router's own prompt is small |
```

Write the **decision** in your own words: does the split pay for this workload? Quote two numbers, name the cost you accepted,
and say what would make you go back to one agent (guide §2.3). A reasonable offline answer: routing accuracy 62 % → 88 %
for 2.2 more model calls per case, and a scoped credential per specialist that the generalist cannot offer; go back to one
agent if a Gemini run shows the generalist at 90 % or the call tax becoming the bottleneck.

Then check that no token is about to be committed, and commit (guide §8.3):

```python
# (notebook)
leaks = lab08.scan_for_tokens()
assert not leaks, f"token-shaped text in: {leaks}"
```

```bash
# (terminal) - from the repo root: commit the Solution Build, not outputs/ (git-ignored)
git add labs/module-08/service_desk_agent/specialists.py labs/module-08/service_desk_agent/descriptions.py \
        labs/module-08/service_desk_agent/agent_m08.py labs/module-08/benchmark/m08_routing.jsonl \
        labs/module-08/routing_harness.py labs/module-08/run_routing.py
git commit -m "M08: Change-Risk, Diagnostics and Knowledge specialists with scoped MCP toolsets; routing test set"
```

**Expected:**

```text
✅ no token-shaped text in the files to commit
```

> **Production baseline:** Keep the routing set under version control next to the descriptions it tests. Run it in CI with
> Module 10's harness, and treat a change to a specialist's description, tool list or model as a reviewed change, exactly as
> Module 6 treats a change to an MCP tool definition (guide §8.3).

---

## Checkpoint questions

<details>
<summary>1. Routing accuracy went up by 19 points and task success by 23. Why can the two differ?</summary>

Routing accuracy only asks whether the right specialists were called. Task success also needs the answer to cite the
expected IDs and not to loop. A case can be routed perfectly and still fail because a specialist's finding lacks
evidence IDs: that is fixed in the specialist's instruction and contract (guide §3.3), not the router. Two metrics
exist because the fixes differ.
</details>

<details>
<summary>2. Three knowledge cases ended with "no delegation". Why is that not under-routing by the router?</summary>

The router did try to route: Diagnostics and Knowledge scored equally, Diagnostics needs a service the question did not
name, and the instruction says to ask one clarifying question then. The *cause* is description overlap, so the fix is the
two descriptions. A confusion matrix says what happened, not why: read a case's scores (offline) or its trace (Gemini).
</details>

<details>
<summary>3. Why look at the held-out set only once, and why not fix R24?</summary>

Every edit you make after seeing a case fits the description to that case. The held-out set is your estimate of how the
descriptions behave on questions you have not tuned against; once you edit on it, it is a second dev set and you have no
estimate left. Record R24 as a known miss, add a *new* held-out case later, and fix R24's wording in the next iteration.
</details>

<details>
<summary>4. The router costs 2.2 more model calls per case but fewer total prompt tokens. When does the split not pay?</summary>

When selection errors are rare (the generalist already scores well), when domains do not separate cleanly, or when latency
matters more than tokens: delegation is sequential, so each specialist adds a model round trip. Try the cheaper levers
first (sharper descriptions, a per-request tool filter, guide §2.3) and split when the benchmark shows the generalist
failing and the saved prompt pays for the extra calls.
</details>

<details>
<summary>5. The scorecard says the router is cheaper. What would make that claim wrong in production?</summary>

Specialists run through `AgentTool` or A2A: their tokens would not be in the parent's stream, so the router would look
cheaper than it is. Also prompt caching differences, a tuned model's per-token price, and the fact that cost per
*resolved* ticket (Module 12) includes the cases the agent got wrong. Count every agent, price the tokens, and divide
by successes, not by cases.
</details>

<details>
<summary>6. What did the "tempting fix" teach about description editing?</summary>

That a description is shared state between all the questions that could match it. Adding vocabulary to one specialist to
catch its own questions also pulls in its neighbours'. Run the whole dev set after every edit, hold some cases back, and
prefer boundaries ("not for X") to more vocabulary.
</details>

---

## Clean up

Keep `outputs/ROUTING-SCORECARD.md` (Module 10 starts from it) and commit the Solution Build as above. `outputs/` is
git-ignored; delete it to start fresh.

**Next:** [Lab 04 — Stretch: serve a specialist over A2A](lab-04-serve-a-specialist-over-a2a.md) (optional)
