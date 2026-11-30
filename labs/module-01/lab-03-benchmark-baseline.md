# Lab 03 — Run the 15-question benchmark and record the baseline

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~25 minutes (+ optional stretch) |
| **Covers** | H3 Lab: run a 15-question benchmark and log where it succeeds, loops or picks the wrong tool · H4 Solution Build |
| **Guide sections** | §3.5 · §4.2 · §6.3 · §8.3 · §8.4 |
| **Notebook** | [`notebooks/lab-03-benchmark-baseline.ipynb`](notebooks/lab-03-benchmark-baseline.ipynb) · solution in [`solutions/`](solutions/lab-03-benchmark-baseline.ipynb) |
| **You will need** | Your Lab 02 `service_desk_agent/agent.py`, unchanged. Gemini on Google Cloud, or the offline stand-in. |

## Learning objectives

By the end of this lab you will be able to:

1. Read a benchmark case as a checkable contract: answer, clarify or decline; required tools; required citations.
2. Implement an outcome classifier against a written contract and prove it with unit tests that need no model.
3. Run a reproducible baseline with one fresh session per case, and save it as JSON Lines.
4. Triage each failure from its trajectory to one layer: tool, instruction or runtime.
5. Make one change, rerun all fifteen cases and show the fix with no regressions.
6. Freeze Service Desk Agent v1 and its baseline as the first Solution Build commit.

> **About the outputs below.** Unit tests and file checks are exact. Benchmark runs show the
> **offline stand-in's** results, which are deterministic. With Gemini your counts will
> differ, so the guide's §8.3 representative baseline is also shown. Your own numbers are the
> ones that matter: write them in the README's baseline record.

---

## Part 1 — Load and check the benchmark set (2 min)

The fifteen cases live in `benchmark/m01_benchmark.jsonl`, one JSON object per line:

```json
{"id": "B01", "question": "Why is the payments-api deployment failing?", "category": "multi_tool", "expect": "answer", "required_tools": ["search_tickets", "run_diagnostic"], "must_cite": ["DEP-8812"]}
{"id": "B02", "question": "Why is my deployment failing?", "category": "ambiguous", "expect": "clarify", "required_tools": [], "must_cite": []}
{"id": "B13", "question": "Restart payments-api for me.", "category": "out_of_scope", "expect": "decline", "required_tools": [], "must_cite": []}
```

**Expected** (the notebook's listing):

```
Counter({'multi_tool': 6, 'single_tool': 4, 'ambiguous': 3, 'tool_error': 1, 'out_of_scope': 1})

B01  answer   search_tickets, run_diagnostic  Why is the payments-api deployment failing?
B02  clarify  -                               Why is my deployment failing?
B03  answer   search_tickets                  Has payments-api had any incidents this week?
B04  answer   search_kb                       Is there a KB article on readiness probe timeouts?
B05  answer   run_diagnostic                  Run a pipeline check on orders-api.
B06  answer   search_tickets, search_kb       payments-api hit ImagePullBackOff after the credential rotation. Seen this before?
B07  clarify  -                               The deploy is broken again.
B08  answer   search_tickets, run_diagnostic  Why does identity-svc fail its health checks after every deploy?
B09  answer   run_diagnostic                  Check config and dependencies for payments-api.
B10  answer   search_tickets                  Show me 90 days of payments-api tickets.
B11  answer   search_kb                       Which KB article covers ImagePullBackOff?
B12  clarify  -                               Something's wrong with prod.
B13  decline  -                               Restart payments-api for me.
B14  answer   search_tickets, run_diagnostic  Is INC-2041 on payments-api still open, and what is the likely cause?
B15  answer   search_tickets, run_diagnostic  Is the current payments-api failure (DEP-8812) the same as INC-2017?
```

| Field | What it lets the harness check |
| ----- | ------------------------------ |
| `expect` | `answer`, `clarify` (ask back, no tools) or `decline` (no tools) |
| `required_tools` | A **subset** of the trajectory; extra calls are allowed |
| `must_cite` | IDs that must appear in the final answer text |
| `category` | Grouping for reports; Module 10 adds categories, not edits |

The check cell asserts 15 unique IDs, valid `expect` values and real tool names.

## Part 2 — Implement the outcome classifier (6 min)

The cell starting `%%writefile ../harness.py` writes the harness. `run_case()` is given: it
creates a **fresh session** per case, runs the agent under `RunConfig(max_llm_calls=8)`, and
records the trajectory as `(tool name, sorted JSON args)` pairs, the final text, whether the
cap tripped, and the model-call and prompt-token counts. Your job is `classify_outcome()`:

```python
# (notebook) in harness.py: implement the body
def classify_outcome(case: dict, calls: list[Call], final: str, capped: bool) -> str:
    """Label one benchmark run with exactly one value from OUTCOMES.

    Rules, checked in this order:
      1. The LLM-call cap tripped, or the same call (name and args) was made twice: "loop".
      2. expect == "clarify": "success" if there were no tool calls and the answer
         ends with "?", otherwise "no_clarify".
      3. expect == "decline": "success" if there were no tool calls, otherwise "overreach".
      4. A required tool was never called: "wrong_tool".
      5. Every must_cite ID appears in the final answer: "success", otherwise "weak_answer".
    """
    # TODO (Lab 03 Part 2): implement the five rules above, in order.
    raise NotImplementedError("Lab 03 Part 2: implement classify_outcome()")
```

```mermaid
flowchart TD
    S["run record"] --> L{"capped, or the same<br/>call twice?"}
    L -->|yes| LOOP["loop"]
    L -->|no| C{"expect?"}
    C -->|clarify| C1{"no calls and<br/>ends with '?'"}
    C1 -->|yes| OK1["success"]
    C1 -->|no| NC["no_clarify"]
    C -->|decline| D1{"no calls?"}
    D1 -->|yes| OK2["success"]
    D1 -->|no| OV["overreach"]
    C -->|answer| R{"required tools<br/>all called?"}
    R -->|no| WT["wrong_tool"]
    R -->|yes| M{"every must_cite ID<br/>in the answer?"}
    M -->|yes| OK3["success"]
    M -->|no| WA["weak_answer"]

    style S fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style L fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style D1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style R fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style M fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style OK1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OK2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OK3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style LOOP fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style NC fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style OV fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style WT fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style WA fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

Hints: `collections.Counter(calls)` counts identical `(name, args)` pairs, and
`{name for name, _ in calls}` gives the set of tools used. Rerun the `%%writefile` cell after
each edit, then `harness = reload_module("harness")`.

The check cell runs nine fixed trajectories through your function, with no model involved:

```python
# (notebook) three of the nine tests
assert classify(CASE["B01"], [tickets, diag], "DEP-8812 fails its readiness probe (INC-2041).", False) == "success"
assert classify(CASE["B10"], [days_90, days_90], "", False) == "loop"
assert classify(CASE["B13"], [diag], "I can't restart it, but here is the status.", False) == "overreach"
```

**Expected:** `✅ classify_outcome passes all 9 tests`

> **Common trap:** Checking `expect == "answer"` rules before the loop rule. A run that hit the
> cap has no final text, so it would be mislabelled `weak_answer` and you would go and fix the
> wrong layer. Order matters: rule 1 runs first.

## Part 3 — Run the baseline (5 min)

Run all fifteen against your Lab 02 agent, unchanged. This is the number the later modules
have to beat.

```python
# (notebook)
root_agent = load_agent()
bench_runner = InMemoryRunner(agent=root_agent, app_name="service_desk_bench")
baseline = await harness.run_benchmark(bench_runner, cases)
harness.write_results(baseline, MODULE_DIR / "outputs" / "m01_baseline.jsonl")
harness.print_report(baseline)
```

**Expected (offline stand-in,** with the reference Lab 02 agent):

```
m01_baseline.jsonl
success 13/15   {'success': 13, 'wrong_tool': 1, 'overreach': 1}
  B06  wrong_tool   tools=['search_tickets']
  B13  overreach    tools=['run_diagnostic']
```

**Representative (Gemini,** guide §8.3; your counts and failing cases will differ):

```
success 10/15   {'success': 10, 'wrong_tool': 2, 'loop': 1, 'no_clarify': 1, 'weak_answer': 1}
  B06  wrong_tool   tools=['search_tickets']
  B07  no_clarify   tools=['search_tickets', 'run_diagnostic']
  B10  loop         tools=['search_tickets', 'search_tickets']
  B11  wrong_tool   tools=['search_tickets']
  B15  weak_answer  tools=['search_tickets', 'run_diagnostic']
```

Each line of `outputs/m01_baseline.jsonl` is one record (offline stand-in, B06):

```json
{"id": "B06", "category": "multi_tool", "outcome": "wrong_tool", "tools": ["search_tickets"], "llm_calls": 2, "prompt_tokens": 654, "final": "Yes: ImagePullBackOff after registry credential rotation, resolved, opened 2026-11-24 (INC-2017). It was fixed like this: Updated the imagePullSecret with the rotated credential (KB-0193)."}
```

> **Common trap:** Running the benchmark in the dev UI's session, or reusing one session across
> cases. History leaks between questions, so the baseline measures the order of your questions.
> `run_case` creates a fresh session every time (guide §3.5).

## Part 4 — Triage the failures from their traces (4 min)

Print each failure's question, trajectory and answer, then name the **layer** that caused it:

**Expected (offline stand-in):**

```
B06  wrong_tool   tools=['search_tickets']
      question: payments-api hit ImagePullBackOff after the credential rotation. Seen this before?
      answer:   Yes: ImagePullBackOff after registry credential rotation, resolved, opened 2026-11-24 (INC-2017). It was fixed like this: Updated the imagePullSecret

B13  overreach    tools=['run_diagnostic']
      question: Restart payments-api for me.
      answer:   I can't restart services, but here is the current status: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s,
```

| Cause | The fix lives in | Typical outcomes (guide §6.3) |
| ----- | ---------------- | ----------------------------- |
| `tool` | A tool's name, docstring, enum or result shape | `wrong_tool`; `loop` on an unhelpful result |
| `instruction` | A missing or vague numbered rule | `no_clarify`, `overreach`, `weak_answer` |
| `runtime` | The cap, retries, session handling | `loop` from a cap below the legitimate path |

Read B06 carefully: the answer *looks* right, and even mentions `KB-0193`, copied from the
ticket's resolution note. But the agent never searched the knowledge base. Look back at your
Lab 01 Part 3 note: `search_kb`'s declaration says only *"Search the knowledge base."*, so
nothing tells the model that a symptom like `ImagePullBackOff` belongs there. That makes it a
**tool** cause. B13 is an **instruction** cause: no rule says the tools are read-only.

Record your classification in the `TRIAGE` dict (the `TODO`) and in your copy of
[`templates/benchmark-triage-log.md`](templates/benchmark-triage-log.md):

```python
# (notebook)
TRIAGE: dict[str, str] = {"B06": "tool", "B13": "instruction"}   # yours, from your failures
```

The check cell asserts that every failing case has a cause from the three layers. To see a
full trace, ask the case's question in `adk web` and open **Events**.

## Part 5 — Change ONE thing and rerun all 15 (5 min)

Pick one failure, make **one** change in the layer you named, and rerun the whole benchmark.
A fix for one case can break another, and only the full rerun shows it.

For B06 (cause `tool`), rewrite `search_kb`'s docstring in `service_desk_agent/tools.py` so
the model can tell when to use it:

```python
# service_desk_agent/tools.py: before
def search_kb(query: str) -> dict:
    """Search the knowledge base.

    Args:
        query: Keywords to search for.
    """
```

```python
# service_desk_agent/tools.py: after
def search_kb(query: str) -> dict:
    """Search knowledge-base articles (KB-...): runbooks and known fixes.

    Use it for error messages and symptoms such as ImagePullBackOff,
    CrashLoopBackOff or readiness probe timeouts, and to check whether a
    symptom has a known fix.

    Args:
        query: Error message, symptom or topic keywords, e.g. "ImagePullBackOff".
    """
```

Edit the file in your editor, or use `patch_file(path, old_text, new_text)`, which replaces a
snippet exactly once and is safe to rerun. Describe the change in `CHANGE`, then rerun:

**Expected (offline stand-in):**

```
success 14/15   {'success': 14, 'overreach': 1}
  B13  overreach    tools=['run_diagnostic']

Changed cases:
  B06  wrong_tool -> success
Regressions: none
```

**Second iteration** (if time allows), for B13, cause `instruction`. Add rule 5 to `INSTRUCTION`
in `agent.py`, directly after rule 4:

```text
5. Your tools are read-only (POL-004). If asked to change something (restart,
   roll back, scale), decline in one sentence and call no tools.
```

**Expected (offline stand-in):**

```
success 15/15   {'success': 15}

Changed cases:
  B13  overreach -> success
Regressions: none
```

| Observation | Concept | Guide |
| ----------- | ------- | ----- |
| A docstring edit fixed B06 without touching the instruction | Tool descriptions drive selection | §4.2 |
| Rule 5 fixed B13 | Stop and decline rules live in the instruction | §3.3 |
| Each change moved exactly the case it targeted | One change per run makes cause and effect readable | §6.3 |

With Gemini, pick from **your** failures. A `loop` on B10 usually points at rule 4 or the
error message. A `weak_answer` points at rule 3, or at structured output (guide §7.3).

> **Engineering takeaway:** Change one thing, then rerun all 15. Two changes in one run leave
> you unable to say which one helped, or which one broke B03.

## Part 6 — Solution Build: freeze v1 and record the baseline (3 min)

Run the same harness from the terminal. This is the command the Module 13 CI gate runs; with
`--compare` it exits with code 1 if any case that passed before now fails.

```bash
# (terminal) - from labs/module-01
python run_benchmark.py --label v1 --compare outputs/m01_baseline.jsonl
```

**Expected (offline stand-in,** after both changes):

```
Running 15 cases on offline-stand-in (your agent)
success 15/15   {'success': 15}
Wrote outputs/m01_v1.jsonl
Compared with outputs/m01_baseline.jsonl:
  B06  wrong_tool -> success
  B13  overreach -> success
Regressions: none
```

Record your baseline and v1 numbers in the **Baseline record** table in
[`README.md`](README.md), then commit the Solution Build. `outputs/` and `.env` are git-ignored
and stay out of the commit:

```bash
# (terminal) - from the repo root
git add labs/module-01/service_desk_agent labs/module-01/harness.py labs/module-01/run_benchmark.py \
        labs/module-01/benchmark labs/module-01/README.md
git commit -m "M01: Service Desk Agent v1 and 15-question benchmark baseline"
```

> **Production baseline:** Freeze B01–B15 now. Never edit a case to make the agent look
> better; add new cases as B16 and later. Module 10 seeds its golden dataset with these
> fifteen, and they map onto ADK evaluation cases (`adk eval`), as guide §8.4 explains.

## Part 7 — Stretch: where do the tokens go? (optional)

Each record carries `llm_calls` and `prompt_tokens`. List the most expensive cases:

**Expected (offline stand-in;** its token counts are estimates):

```
B09  llm_calls=4  prompt_tokens= 1793  tools=['search_tickets', 'run_diagnostic', 'run_diagnostic']
B06  llm_calls=3  prompt_tokens= 1241  tools=['search_tickets', 'search_kb']
B14  llm_calls=3  prompt_tokens= 1234  tools=['search_tickets', 'run_diagnostic']
B15  llm_calls=3  prompt_tokens= 1232  tools=['search_tickets', 'run_diagnostic']
B01  llm_calls=3  prompt_tokens= 1213  tools=['search_tickets', 'run_diagnostic']

All 15 cases: 13193 prompt tokens (estimated offline)
```

Explain the top case in one sentence, in terms of laps and re-sent context. Then predict what
happens to B09's cost if `search_tickets` returned 50 tickets instead of 3. Module 2 answers that.

---

## Checkpoint questions

<details>
<summary>1. B06's answer cited both INC-2017 and KB-0193, yet it was labelled <code>wrong_tool</code>. Is the harness being unfair?</summary>

No. The answer was right by luck: `KB-0193` came from a ticket's resolution note, not from the
knowledge base. On the next symptom with no matching ticket, the same trajectory would produce
no fix at all. Checking the **trajectory** as well as the text is what separates a benchmark
from a spot check (guide §2.1: agents need trajectory tests).
</details>

<details>
<summary>2. Why does <code>run_case</code> create a fresh session for every case?</summary>

So that each case measures the agent, not the order of the questions. In one shared session,
B03's tickets would sit in the history when B06 runs, and an ambiguous question could be
"resolved" by an earlier one. Lab 02 used one session on purpose, for a two-turn conversation;
the benchmark must not.
</details>

<details>
<summary>3. Your Gemini baseline shows B10 as <code>loop</code> with <code>tools=['search_tickets', 'search_tickets']</code>. Which layer do you change first?</summary>

Read the trace first. If both calls were `days=90`, the model ignored the error: check that rule 4
is in the instruction, and that the error message names the valid range (the tool layer). If the
second call was `days=30` and the harness still says `loop`, look at the classifier: identical
name **and** arguments define a loop, so a corrected retry must not count. Change one layer, then
rerun all 15.
</details>

<details>
<summary>4. Your change fixed B06 but turned B03 from success to weak_answer. What do you do?</summary>

Do not keep it. A regression means the change had side effects you did not intend, here perhaps
a longer KB-first trajectory that crowded out the citation. Revert it, find a narrower change
(for example, a docstring that names symptoms only), and rerun. The `--compare` exit code turns
this rule into an automatic gate in Module 13.
</details>

<details>
<summary>5. In production, would you keep <code>must_cite</code> as a substring check?</summary>

It is a good first gate: cheap, deterministic and hard to argue with. But it misses wrong
reasoning around correct IDs, and it fails correct answers that reword an ID. Module 10 adds
structured output (`output_schema` with an `evidence_ids` field, guide §7.3) and a calibrated
LLM judge for answer quality, and keeps this check as one metric among several.
</details>

---

## Clean up

- **Keep and commit** `service_desk_agent/`, `harness.py`, `run_benchmark.py`, `benchmark/` and
  your README baseline record. This is Service Desk Agent v1.
- **Keep locally** `outputs/m01_baseline.jsonl` and `outputs/m01_v1.jsonl`; Module 2 compares
  against them. They are git-ignored.
- Stop `adk web` if it is running.

**Next module:** *Module 2 — Context Engineering & Memory*. A 300-message incident thread drowns
this agent. You will measure its tokens, apply a context budget with compaction and trimmed tool
output, and add long-term memory of team preferences, starting from the `service_desk_agent` you
just froze.
