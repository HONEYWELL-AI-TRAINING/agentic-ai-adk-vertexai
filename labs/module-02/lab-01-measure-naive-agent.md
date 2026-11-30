# Lab 01 — Measure the naive agent on the 300-message thread

| | |
| --- | --- |
| **Level** | Beginner |
| **Duration** | ~30 minutes |
| **Covers** | H1 (use case) · H2 (measure tokens and quality with unmanaged context) |
| **Guide sections** | §1 · §2.1 · §3.1–§3.2 · §4.1–§4.2 · §9.1–§9.2 |
| **Notebook** | [`notebooks/lab-01-measure-naive-agent.ipynb`](notebooks/lab-01-measure-naive-agent.ipynb) · solution in [`solutions/`](solutions/lab-01-measure-naive-agent.ipynb) |
| **You will need** | Module 1 finished (or its `solutions/`); the course venv; Gemini on Google Cloud, or the offline stand-in |

## Learning objectives

By the end of this lab you will be able to:

1. Confirm that Module 2 starts from the frozen Service Desk Agent v1, and record a benchmark baseline for it.
2. Describe what an unmanaged agent re-sends on every call: thread, tool declarations and tool results.
3. Attach an app-wide `ContextMeter` plugin and read prompt tokens per model call.
4. Run arm A and explain its probe results as context rot and lost-in-the-middle.
5. Break one request down by context component and record it in the budget worksheet.

---

## Part 1 — Carry forward Service Desk Agent v1 (5 min)

`labs/module-02/service_desk_agent/` holds v1 from the Module 1 Solution Build (`agent.py`, `tools.py`,
with the sharpened `search_kb` docstring and the read-only rule 5) plus the Module 2 files. The first
cell lists which file came from where, and compares `agent.py` and `tools.py` with Module 1.

**Expected output** (when your Module 1 package is still in its starter state):

```
  agent.py  vs your Module 1 package   differs
  agent.py  vs the Module 1 reference  identical
  tools.py  vs your Module 1 package   differs
  tools.py  vs the Module 1 reference  identical
```

If yours *differs* because you improved v1 beyond the reference, copy your files over these. Then
re-run the frozen benchmark on v1. This file is the regression baseline for every change in this module:

```python
# (notebook)
cases = harness.load_cases(MODULE_DIR / "benchmark" / "m01_benchmark.jsonl")
with quiet_adk_errors():
    v1_results = await run_benchmark.run_all("v1", cases, max_llm_calls=8)
harness.print_report(v1_results)
harness.write_results(v1_results, OUT / "m02_bench_v1.jsonl")
```

**Expected output (offline):** `success 15/15   {'success': 15}`. On Gemini, compare with the baseline
record in `labs/module-01/README.md`; a case or two may differ from run to run.

> **Common trap:** Comparing a Module 2 change against Module 1's numbers from yesterday. Model,
> location and quota can change overnight. Re-measure the baseline in the same session as the change.

## Part 2 — The use case: what an unmanaged agent reads (H1, 10 min)

The trainer may show this part as a demo (guide §9.1). Load the thread and look at what is in it.

**Expected output:**

```
300 messages, 192,640 characters: about 48,160 tokens at four characters per token
150 from people (88 of them pasted kubectl output), 150 replies from the agent
```

Five facts are planted at known positions. The probes in `data/probes.jsonl` ask about them:

| Probe | Question (abridged) | Planted at | Position in the thread | Tests |
| ----- | ------------------- | ---------- | ---------------------- | ----- |
| C01 | Who is the incident commander? | msg 13 | 2% | Rot; compression keeps roles |
| C02 | What did we decide about rolling back DEP-8812, and why? | msg 41 | 9% | Compression keeps decisions and reasons |
| C04 | What did the team say it prefers for slow-starting pods? | msg 95 | 25% | Conflicting guidance: KB-0207 vs the team |
| C03 | How long does payments-api take to start, and how much is warm-up? | msg 151 | 50% | Lost in the middle |
| C05 | Which change request is still open, and who owns it? | msg 205 | 66% | Recency; compression keeps open actions |
| C06, C07 | Answer format; team preference (new session) | — | — | Long-term memory (Lab 03) |

The thread also holds distractors on purpose: an early *OOMKilled?* guess that is later disproved
(poisoned context), a closed change request CR-3301 (stale context), and a message quoting KB-0207's
"raise the readiness timeout" (conflicting instructions).

Then compare what the two toolsets return for the same symptom.

**Expected output:**

```
get_runbook            7,102 tokens  (8 sections)
search_runbook           808 tokens  ['Readiness and startup probes', 'Cache warm-up']
fetch_pod_logs (raw)   5,268 tokens  (401 lines)
  signal lines only      230 tokens  (13 WARN, ERROR and start-up lines)
```

| | Naive agent (v1 + raw tools) | Engineered agent (Lab 02) |
| - | ---------------------------- | ------------------------- |
| History sent | All 300 messages, about 48,000 tokens | A running summary plus the newest 10 events |
| Runbook | `get_runbook`: 8 sections, about 7,100 tokens | `search_runbook`: 2 sections, about 800 tokens |
| Logs | 401 raw lines, about 5,300 tokens | 13 signal lines, about 270 tokens |
| Durable facts | Buried at messages 13, 41, 151 | `incident_notes` in state, next to the question |
| Preferences | Re-stated every session | Recalled from long-term memory (Lab 03) |

On Gemini, an optional cell checks the four-characters-per-token estimate with the free CountTokens
API (`client.models.count_tokens`, guide §4.2). Expect the estimate to be within about 20% for English
with pasted logs.

## Part 3 — Meter the naive agent (5 min)

`ContextMeter` (guide §4.2) is a **plugin**: it sees every model call in the app, sub-agents included.
`build_app` attaches a fresh one to each App as `app.plugins[0]`.

```python
# (notebook)
app = agent_m02.build_app(agent_m02.naive_agent, compact=False)
meter = app.plugins[0]
runner = Runner(app=app, session_service=sessions, memory_service=memory_service())
answer = await measure.ask(runner, measure.USER_ID, "fresh", T01)
for i, call in enumerate(meter.calls, 1):
    print(f"model call {i}: prompt {call['prompt']:>6,} tokens ...")
```

**Expected output (offline; Gemini's counts differ slightly):**

```
model call 1: prompt    808 tokens  output   11  0.03s
model call 2: prompt  7,928 tokens  output   11  0.05s
model call 3: prompt 13,213 tokens  output   86  0.08s
```

The same question after seeding the thread:

```
model call 1: prompt 48,968 tokens
model call 2: prompt 56,088 tokens
model call 3: prompt 61,373 tokens

Fresh session: 21,949 prompt tokens for the question; after the thread: 166,429
```

```mermaid
sequenceDiagram
    participant U as Engineer
    participant A as Naive agent
    participant G as Model
    U->>A: T01: runbook guidance and DEP-8812 logs?
    A->>G: call 1: thread (48k) + question
    G-->>A: get_runbook(payments-api)
    A->>G: call 2: thread + runbook (+7k)
    G-->>A: fetch_pod_logs(DEP-8812)
    A->>G: call 3: thread + runbook + 401 log lines (+5k)
    G-->>U: answer
    Note over A,G: every later question re-sends all of it
```

> **Engineering takeaway:** Every model call re-sends the whole request. A tool result is paid for
> on the call that receives it and on every later call in the session (guide §4.1).

## Part 4 — Arm A: tokens and quality with unmanaged context (H2, 8 min)

`measure.thread_arm` seeds the thread into a new session (no model calls), then asks T01 and the
probes C01–C05 in that one session. `measure.is_correct` normalises the answer (case, hyphens,
"41 seconds" → "41 s") and checks every expected term.

```python
# (notebook)
rows_a = await measure.thread_arm("A_naive", agent_m02.build_app(agent_m02.naive_agent, compact=False),
                                  memory_service())
measure.print_rows(rows_a)
measure.print_summary(rows_a)
```

**Expected output (offline; trimmed):**

```
A_naive       C01 ✅ early       calls 1  prompt  61,470  'From this conversation: [01:42] eng-104: Handing over: Priya is ...'
A_naive       C02 ✅ early       calls 1  prompt  61,517  'From this conversation: [02:10] priya.n: Decision: we decided not ...'
A_naive       C03 ❌ middle      calls 1  prompt  61,583  'From this conversation: | 2026-11-29 | Revised the cache warm-up ...'
A_naive       C04 ❌ middle      calls 1  prompt  61,624  'From this conversation: The runbook (27,805 characters) says: If pods ...'
A_naive       C05 ❌ late        calls 1  prompt  61,686  'From this conversation: [ ] Confirm that the change request ID is ...'

A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755  ...  failed C03,C04,C05
```

| Probe | Offline result | Failure mode it shows (guide §3.1) |
| ----- | -------------- | ---------------------------------- |
| C01, C02 | ✅ | Early facts survive: the model attends to the start |
| C03 | ❌ quotes a runbook table row | Lost in the middle; distraction by pasted reference text |
| C04 | ❌ repeats the runbook's "raise readinessProbe timeoutSeconds" | Conflicting instructions: the runbook wins over the team |
| C05 | ❌ quotes a checklist line | The 13,000 tokens of tool output pushed message 205 into the middle |

**Representative Gemini run:** C01 and C02 pass; C03 or C04 usually fails; C05 varies. Each probe costs
about 60,000 prompt tokens either way. Record your own numbers in the worksheet.

> **Common trap:** Concluding "the model is bad at recall". The same probes pass in Lab 02 on the same
> model once the context is engineered. The failure is in what you sent, not in the model.

## Part 5 — Where do the tokens go? (2 min)

`measure.record_requests(app)` keeps a copy of every request; `measure.print_breakdown` splits one by
component, at four characters per token.

**Expected output (offline):**

```
Arm A, the request that answers C01:
  system instruction           240
  tool declarations            533
  conversation              48,183  ████████████████████████████████
  tool calls and results    12,382  ████████
  latest message                10
  total                     61,348
```

The instruction you spent Module 1 tuning is under 1% of the request; the conversation is 79%. Copy
these numbers into the **arm A** column of [`templates/context-budget-worksheet.md`](templates/context-budget-worksheet.md).

---

## Checkpoint questions

<details>
<summary>1. Arm A answered C01 and C02 but not C03. Same model, same session. What is different?</summary>

Their position. C01 and C02 sit in the first 10% of a 60,000-token request; C03 sits in the middle.
Models use information at the start and end of a long context better than in the middle (Liu et al.,
guide §3.1). The offline stand-in imitates this with a fixed rule; Gemini degrades more gradually.
</details>

<details>
<summary>2. Why did C05 fail in arm A, when message 205 is late in the thread?</summary>

Because the opening task appended about 13,000 tokens of runbook and raw logs *after* the thread.
Message 205 is late in the thread but no longer late in the request. Large tool results reshape
attention for every later turn, which is why Lab 02 trims them where they enter.
</details>

<details>
<summary>3. The meter is a plugin, not an agent callback. Why does that matter?</summary>

Plugins attach to the `App` and run for every agent in it, sub-agents included, so the meter sees
every call. An agent callback would see only that agent's calls. One gap remains: the compaction
summariser calls the model directly, so `run_arm` reads its usage from the compaction event (guide §4.2).
</details>

<details>
<summary>4. Why measure arm A before changing anything?</summary>

Arm A is the control. Each later arm changes one layer, so the difference between arms is
attributable to that layer. Without a baseline measured on the same inputs, model and day, an
improvement cannot be told apart from noise.
</details>

<details>
<summary>5. In production, which number would you alert on first?</summary>

Prompt tokens per model call, per session. It rises with every turn in an unmanaged agent, drives
cost directly and predicts quality loss. A flat line after a compaction threshold also proves that
compaction is running (guide §5.3).
</details>

---

## Clean up

Keep `outputs/m02_bench_v1.jsonl` and `outputs/m02_arm_A.jsonl`: Lab 02 compares against them.
Nothing else to clean up.

**Next:** [Lab 02 — Apply a context policy: select, trim, budget and compact](lab-02-apply-context-policy.md)
