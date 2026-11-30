# Lab 02 — Apply a context policy: select, trim, budget and compact

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~30 minutes (+ optional stretch) |
| **Covers** | H2 (apply a budget, compaction and trimming) |
| **Guide sections** | §4.1 · §5.1–§5.4 · §7.3–§7.4 · §8.2 |
| **Notebook** | [`notebooks/lab-02-apply-context-policy.ipynb`](notebooks/lab-02-apply-context-policy.ipynb) · solution in [`solutions/`](solutions/lab-02-apply-context-policy.ipynb) |
| **You will need** | Lab 01 (`outputs/m02_arm_A.jsonl`, `outputs/m02_bench_v1.jsonl`; both are recreated if missing) |

## Learning objectives

By the end of this lab you will be able to:

1. Replace a return-everything tool with a selective one, and explain why the toolset is part of selection.
2. Write an `after_tool_callback` that compresses a tool result before the session stores it.
3. Explain observation masking in `before_model_callback`, and why plugins see a request before agent callbacks do.
4. Configure `EventsCompactionConfig` with a domain summary prompt, and measure what it keeps.
5. Show that a context policy keeps the frozen benchmark B01–B15 intact.

---

## Part 1 — Select: runbook sections, not the runbook (5 min)

The engineered agent swaps `get_runbook` for `search_runbook`, which returns the sections that match
a symptom (guide §5.2). The rest of the engineered agent is in `agent_m02.py` (guide §7.3): a static
system instruction, a templated suffix, and the tools below.

**Expected output:**

```
get_runbook     7,102 tokens: the whole document
search_runbook    808 tokens: ['Readiness and startup probes', 'Cache warm-up']

naive_agent       ['search_tickets', 'search_kb', 'run_diagnostic', 'get_runbook', 'fetch_pod_logs']
engineered_agent  ['search_tickets', 'search_kb', 'run_diagnostic', 'search_runbook', 'fetch_pod_logs', 'save_incident_note']
```

> **Common trap:** Leaving `get_runbook` in the toolset "just in case". The model reads every tool's
> declaration on every turn, and a tool that returns everything will sometimes be chosen.

## Part 2 — Compress tool output where it enters (8 min)

Three hooks compress at three scopes (guide §5.3):

```mermaid
flowchart LR
    T["fetch_pod_logs<br/>401 lines"] --> AT["after_tool_callback<br/>trim_tool_output"]
    AT --> EV["Session stores<br/>13 lines"]
    EV --> BM["before_model_callback<br/>enforce_budget<br/>(this request only)"]
    EV --> CP["EventsCompactionConfig<br/>summary replaces old events"]
    CP --> BM
    BM --> G["Model"]

    style T fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style AT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style EV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BM fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style CP fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

The `%%writefile` cell holds the whole of `service_desk_agent/context_policy.py`. `enforce_budget`,
`make_compaction` and `caching` are given. Complete the TODO in `trim_tool_output`:

```python
# (notebook) TODO inside %%writefile ../service_desk_agent/context_policy.py
def trim_tool_output(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                     tool_response: dict) -> dict | None:
    """after_tool_callback: keep only the signal lines of fetch_pod_logs results."""
    # TODO (Lab 02 Part 2): trim raw pod logs before the session stores them.
    #   1. Return None unless tool.name is "fetch_pod_logs" and the result's status is "success".
    #   2. Keep the lines that match SIGNAL, de-duplicated, and at most the last LOG_LINES_KEPT of them.
    #   3. Return a new dict with "status", "deployment", "total_lines", "signal_lines", "lines" and "note".
    return None
```

Returning a dict from an `after_tool_callback` **replaces** the stored result; returning `None` keeps
it. The test cell calls your function directly with the real logs.

**Expected output (solution):**

```
raw:     5,268 tokens, 401 lines
trimmed:   270 tokens, 13 lines
03:53:28 q4n7z WARN readiness probe failed: GET /ready timed out after 30s
03:53:59 q4n7z WARN readiness probe failed: GET /ready timed out after 30s
03:54:21 q4n7z INFO startup complete in 41.1s
03:54:29 q4n7z ERROR rollout DEP-8812 paused: 0/3 pods ready after 15m
✅ trim_tool_output passes
```

The check also asserts that other tools and error results come back unchanged (`None`).

<details>
<summary>Hint</summary>

`signal = [line for line in lines if SIGNAL.search(line)]`, then
`list(dict.fromkeys(signal[-LOG_LINES_KEPT:]))` de-duplicates while keeping order.
</details>

## Part 3 — Arm B: a budget, selection and trimming (6 min)

`enforce_budget` is **observation masking** (guide §5.3): over `REQUEST_BUDGET_TOKENS` it replaces all
but the newest three tool results with a stub, in this request only, building new `Content` objects
instead of editing the ones it was given. The demo sets the budget to 300 tokens for two questions.

**Expected output (offline):**

```
tool results in the last request: ['elided', 'elided', 'success', 'success', 'success']
tool results in the session:      ['success', 'success', 'success', 'success', 'success']
```

> **Common trap:** Recording requests with a plugin and concluding that masking did nothing. ADK runs
> **plugins before agent callbacks**, so `measure.record_requests` sees the request before
> `enforce_budget` edits it. The demo wraps the callback and records after it.

Then run arm B, the engineered agent without compaction, on the same thread and probes as arm A.

**Expected output (offline):**

```
A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755  ...  failed C03,C04,C05
B_budgeted        correct 3/5  prompt tokens  403,545  largest request 50,800  cost $0.4047  ...  failed C03,C04
```

| What changed | Effect | Why |
| ------------ | ------ | --- |
| `search_runbook` + trimmed logs | T01 cost 150,086 vs 166,429 tokens; each probe about 50,600 vs 61,500 | 12,000 fewer tool-result tokens re-sent on every call |
| C05 now passes | Message 205 is late in the request again | The tool output no longer pushes it into the middle |
| C03 and C04 still fail | The thread is still 48,000 tokens | Masking only touches tool results; it cannot shrink chat history |

**This is the deliberate failure of the lab.** Arm B saved 15% and fixed one probe, but the history is
still the prompt. Budget per component, not per request (guide §4.1): the next change must target the
history.

## Part 4 — Arm C: a running summary and incident notes (8 min)

`make_compaction()` returns an `EventsCompactionConfig` (guide §5.3): once a request reaches 20,000
prompt tokens, an LLM summariser replaces older events with a summary, keeping the newest 10 events
verbatim. ADK estimates the size of a seeded thread, so compaction runs **before** the first model call.

First run arm C with ADK's built-in summary prompt (`summary_prompt=None`).

**Expected output (offline):**

```
C_adk_prompt  C01 ❌ early       calls 1  prompt   4,559  "I can't find that in this conversation."
...
--- the summary that replaced the old messages ---
Conversation Language: English
Running summary of the earlier messages:
- 02:10 priya.n: Decision: we decided not to roll back DEP-8812, because month-end settlement ...
- 02:28 sam.k: Change request CR-3301 (pool size for INC-1964) was approved last week and is closed.
- 04:54 sam.k: Change request CR-3318 is still open, waiting for CAB approval; owner: eng-104.
Tools called: none.
```

The built-in prompt asks for decisions, open questions and tool names, so roles, measurements and team
preferences were dropped: C01, C03 and C04 fail. Now write `service_desk_agent/summary_prompt.py`:

```python
# (notebook) TODO inside %%writefile ../service_desk_agent/summary_prompt.py
# Replace None with a string that contains {conversation_history} exactly once and no other braces.
# Say what to keep (IDs exactly as written, roles, decisions with times and reasons, measurements,
# open actions, team preferences, tool names), what to drop, and a word limit.
INCIDENT_SUMMARY_PROMPT = None
```

The check cell asserts the placeholder rule and that your prompt names roles, decisions, measurements,
open actions and preferences. Then arm C runs with your prompt.

**Expected output (offline):**

```
C_compacted   C01 ✅ early       calls 1  prompt   4,677  'From this conversation: 01:42 eng-104: Handing over: Priya is ...'
C_compacted   C03 ✅ middle      calls 1  prompt   4,789  'From this conversation: 04:00 eng-104: Measured on the canary pod: ...'
C_compacted   C04 ✅ middle      calls 1  prompt   4,832  'From this conversation: 03:04 eng-117: Team convention for payments-platform: ...'

A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755
B_budgeted        correct 3/5  prompt tokens  403,545  largest request 50,800  cost $0.4047
C_adk_prompt      correct 2/5  prompt tokens   82,564  largest request 47,317  cost $0.0841
C_compacted       correct 5/5  prompt tokens   83,551  largest request 47,270  cost $0.0857
✅ Arm C used 82% fewer prompt tokens than arm A
```

Your summary keeps seven facts and drops the *OOMKilled?* guess, because a question is not a fact.
Its largest request, about 47,000 tokens, is the summariser reading the thread once. Every probe after
it costs under 5,000 tokens.

> **Production baseline:** A summariser failure is only a log warning, and the agent quietly falls
> back to the full history. Alert on the meter: if prompt tokens per call stop dropping after the
> threshold, compaction is not running.

**Write: incident notes.** `save_incident_note` writes durable facts to session state, and the
templated instruction `Incident notes so far: {incident_notes?}` puts them next to the question on
every turn (guide §5.1). The demo states a decision, then asks about it.

**Expected output (offline):**

```
Noted for this incident: Priya is incident commander for INC-2041.
From this conversation: Incident notes so far: - Priya is incident commander for INC-2041

incident_notes in state: '- Priya is incident commander for INC-2041'
templated instruction ends with: '...Caller: eng-104 (team payments-platform).\nIncident notes so far: - Priya is incident commander for INC-2041\n<<<END_SYSTEM_INSTRUCTION>>>'
```

> **Common trap:** Storing a Python list in state and templating it. `{incident_notes?}` renders the
> list's `repr`; store the text you want the model to read.

## Part 5 — Check the benchmark still passes (3 min)

A context policy must not make the agent worse at its day job. Run B01–B15 on the engineered agent
against the v1 baseline from Lab 01.

**Expected output (offline):**

```
success 15/15   {'success': 15}
Regressions: none
```

From a terminal, the same gate (exit code 1 on a regression, which Module 13 turns into CI):

```bash
# (terminal) - from labs/module-02
python run_benchmark.py --agent engineered --compare outputs/m02_bench_v1.jsonl
```

On Gemini, watch the ambiguous cases B02, B07 and B12: an aggressive policy can drop the turn that asks back.

## Part 6 — Stretch: isolate the logs in a sub-agent (optional)

Isolation gives noisy work its own window (guide §5.4). The stretch cell builds `log_analyst` with
`include_contents="none"`, wraps it in `AgentTool`, and replaces `fetch_pod_logs` in the engineered
agent with it.

**Expected output (offline):**

```
lead agent requests: 4, log_analyst requests: 2; the analyst's first request holds 1 content(s)
raw log lines reached the lead agent: False
```

| Isolation choice | Cost | Use when |
| ---------------- | ---- | -------- |
| Trim in a callback (Part 2) | None | You know which lines matter |
| Sub-agent via `AgentTool` | One or two more model calls per use | Interpreting the data needs judgement |

---

## Checkpoint questions

<details>
<summary>1. Arm B trimmed the tools but the middle probes still failed. What does that tell you about budgeting?</summary>

That a request-level budget does not say which tokens to cut. The history was 79% of the request, and
masking only touches tool results. A component budget points at the history, so the remedy is
compression of the history: compaction.
</details>

<details>
<summary>2. Why does trimming belong in after_tool_callback, and masking in before_model_callback?</summary>

Trimming is permanent: the session should never store the noise, so it is never re-sent. Masking is
temporary: older results are still true and may be needed again, so it edits only this request and
leaves the session intact.
</details>

<details>
<summary>3. Compaction with ADK's built-in prompt cost the same as with yours. Why write your own?</summary>

Because cost is set by the threshold and the retention, but quality is set by what the summary keeps.
The built-in prompt dropped roles, measurements and preferences, so three probes failed at the same
price. Write the prompt for your domain, and probe C01–C05 after every change to it.
</details>

<details>
<summary>4. Why keep incident notes when the summary already holds the decisions?</summary>

Rolling summaries are rewritten every time and can drift or drop a fact. Notes in state are written
once, verbatim, and templated next to the question on every turn, so the facts that must never be lost
do not depend on a summary of a summary (guide §8.2).
</details>

<details>
<summary>5. In production, where would you enforce the 12,000-token budget, and what would you log?</summary>

In `before_model_callback` (or an app-wide plugin), as here, masking only when over budget so the
prefix stays cacheable. Log the request size, how many results were masked and whether compaction ran,
so a regression shows up on a dashboard before it shows up in answers.
</details>

---

## Clean up

Keep `outputs/m02_arm_B.jsonl`, `m02_arm_C.jsonl`, `m02_arm_C_adk_prompt.jsonl` and
`m02_bench_engineered.jsonl`: Lab 03 builds the before-and-after table from them. Keep your
`context_policy.py` and `summary_prompt.py`: they are part of the Solution Build.

**Next:** [Lab 03 — Add long-term memory and compare before and after](lab-03-add-long-term-memory.md)
