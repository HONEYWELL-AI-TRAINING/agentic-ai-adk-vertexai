# Lab 01 — Trace the Solution Build into Langfuse

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~30 minutes |
| **Covers** | H1 (traces, spans, tool calls, hand-offs, tokens; operational metrics and alerts) |
| **Guide sections** | §2.1 · §2.3 · §2.4 · §3.1 · §3.2 · §7.2 · §8.2 |
| **Notebook** | [`notebooks/lab-01-trace-the-solution-build.ipynb`](notebooks/lab-01-trace-the-solution-build.ipynb) · solution in [`solutions/`](solutions/lab-01-trace-the-solution-build.ipynb) |
| **You will need** | The course venv; a free Langfuse Cloud project (optional: without it the lab keeps spans locally and the check cells still pass). Offline on the stand-in models, or on Gemini (`AGENT_MODEL`). No earlier lab. |

You cannot reduce what you cannot see. An agent is a loop with a variable number of steps, so the question "why did this take
14 model calls?" has no answer in a log line, but it has one in a **trace**: the run as a tree of spans, each with its timing, its
tokens and its parent. ADK emits that tree as OpenTelemetry spans without you writing tracing code. Your work is the other half:
sending them somewhere useful, making them filterable by user, ticket and release, and deciding what must never leave the process.

You work on two use cases that you will keep for the whole module: the **Incident Response Team** (a Triage supervisor over three
specialists: the many-step, expensive one) and the **Service Desk Copilot** (one guarded desk agent: the one-step, high-volume one).

> **Instructor demo (3 minutes):** `python demo.py trace` shows Part 2 on screen: one incident as a tree with tokens and dollars per model call. See [`DEMO.md`](DEMO.md), Scene 1.

## Learning objectives

By the end of this lab you will be able to:

1. Connect ADK's OpenTelemetry spans to Langfuse Cloud with one call, and say what is sent, where, and how to turn it off.
2. Read one multi-agent run as a tree (workflow → agent → model call → tool call), find the tokens on each model call, and find the slowest tool.
3. Put a user, a session (the ticket), a release and tags on every span, and explain why one span without them breaks a dashboard filter.
4. Compute error rate, tool-failure rate and latency percentiles per specialist, and turn them into alert rules with thresholds.
5. Show that no e-mail address or phone number leaves the process in a trace, and switch content capture off.

---

Run the first two cells of the notebook once: they load `.env`, choose Gemini or the offline stand-in (printing which), and make `observability/` importable.

```python
# (notebook) The support code lives in observability/: telemetry, the instrumented runs of both use cases, ops metrics
import os

from observability import faults, levers, opsmetrics, runs, traffic
from observability.scores import ScoreBook
from observability.settings import live
from observability.telemetry import check_langfuse, init_telemetry
```

## Part 1 — Connect the telemetry (6 min)

ADK 2.x already emits OpenTelemetry spans; you only decide where they go. `init_telemetry()` installs one tracer provider that
(a) keeps every span in memory so this notebook can compute from them, and (b) when `LANGFUSE_PUBLIC_KEY` and
`LANGFUSE_SECRET_KEY` are in `.env`, also exports them to Langfuse Cloud over OTLP/HTTP. Nothing prints a key.

```mermaid
flowchart LR
    ADK["ADK runtime<br/>OpenTelemetry spans"] --> PR["PropagateAttributes<br/>user · session · release · tags"]
    PR --> EN["EnrichingExporter<br/>type · usage · cost · masked content"]
    EN --> ST["Local span store<br/>(this notebook)"]
    EN --> LF["Langfuse Cloud<br/>/api/public/otel (OTLP)"]
    PL["TraceContentPlugin<br/>inputs and outputs"] --> ADK

    style ADK fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style PR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EN fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style ST fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style LF fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style PL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

**Before you start (once, 5 minutes, outside the notebook):** create a free project in [Langfuse Cloud](https://cloud.langfuse.com)
(choose the region your data may live in: EU, US, JP or HIPAA each has its own host), open *Settings → API Keys*, create a key pair,
and add three lines to the repo-root `.env`:

```bash
# .env  (never commit this file; it is git-ignored)
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com      # or https://us.cloud.langfuse.com, https://jp.cloud.langfuse.com, ...
```

No account? Skip this. Every check in the lab passes on the local span store; you only lose the browser view.

```python
# (notebook) One call. The notebook keeps working if Langfuse is absent
tel = init_telemetry()
print("Telemetry:", tel.describe())
ok, message = check_langfuse()
print(message)
```

**Representative output:**

```text
Telemetry: spans kept locally only (set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to also send them to Langfuse)
No Langfuse keys in the environment: running on the local span store only.
```

```python
# (notebook) Check: the provider is installed and the local store is empty
assert tel.store.spans() == [], "Part 1: nothing should have run yet"
expect(tel.langfuse, "Langfuse Cloud is connected (an offline run is fine, you just will not see the browser view)")
if tel.langfuse:
    expect(ok, "the key pair was accepted by Langfuse")
print("✅ Part 1 check passed: telemetry is installed")
```

**Expected:**

```text
⚠️  Langfuse Cloud is connected (an offline run is fine, you just will not see the browser view)
✅ Part 1 check passed: telemetry is installed
```

## Part 2 — Run one incident and read the tree (8 min)

Use case A is the **Incident Response Team** from Module 9: a Triage supervisor over Diagnostics, Change-Risk and Communications.
`run_incident` opens a root span (the trace), runs the team under ADK and returns a record. You write the function that turns the
flat list of spans into the tree you will see in Langfuse.

```python
# (notebook) Run the demo incident once, with no injected faults, so the first trace is clean
faults.install(faults.FaultPlan(fail_rate={}, slow_rate={}))
CASES = {c["id"]: c for c in traffic.incident_cases()}
rec = await runs.run_incident(CASES["A-c1"], tel, levers.BASELINE, user="eng-104")
print("trace id :", rec.trace_id)
print("answer   :", rec.final[:150] + "...")
print(f"model calls {rec.llm_calls} | tokens {rec.tokens_in} in / {rec.tokens_out} out | ${rec.cost_usd:.4f} | {rec.seconds:.1f} s")
```

**Representative output:**

```text
trace id : 6d45e29ce803e403b81cc7eeb6deb7e1
answer   : Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container start-up takes 41 s. readiness...
model calls 11 | tokens 10736 in / 656 out | $0.0200 | 3.2 s
```

```python
# (notebook) Solution: group by parent, then walk depth-first
def span_tree(spans) -> list[str]:
    by_parent: dict = {}
    for s in spans:
        by_parent.setdefault(s.parent.span_id if s.parent else None, []).append(s)
    lines: list[str] = []

    def walk(parent_id, depth: int) -> None:
        for s in sorted(by_parent.get(parent_id, []), key=lambda s: s.start_time):
            a = s.attributes
            tokens = (f"  {a['gen_ai.usage.input_tokens']} in / {a['gen_ai.usage.output_tokens']} out"
                      if a.get("gen_ai.operation.name") == "generate_content" else "")
            lines.append(f"{'  ' * depth}{s.name}  {(s.end_time - s.start_time) / 1e6:.0f} ms{tokens}")
            walk(s.context.span_id, depth + 1)

    walk(None, 0)
    return lines
```

```python
# (notebook) Print the tree of the run you just made
spans = tel.store.spans(rec.trace_id)
tree = span_tree(spans)
print("\n".join(tree))
```

**Representative output:**

```text
incident INC-2041  3204 ms
  invoke_workflow triage  2940 ms
    invoke_agent triage  2841 ms
      generate_content offline-stand-in  1106 ms  849 in / 54 out
      execute_tool diagnostics  907 ms
      invoke_agent diagnostics  905 ms
        generate_content offline-stand-in  403 ms  725 in / 12 out
        execute_tool get_diagnostics  195 ms
        generate_content offline-stand-in  236 ms  857 in / 68 out
        execute_tool search_kb  105 ms
        generate_content offline-stand-in  249 ms  1197 in / 88 out
        execute_tool set_model_response  1 ms
      generate_content offline-stand-in  1006 ms  997 in / 54 out
      execute_tool change_risk  839 ms
      invoke_agent change_risk  837 ms
        generate_content offline-stand-in  305 ms  759 in / 11 out
        execute_tool search_changes  130 ms
        generate_content offline-stand-in  262 ms  976 in / 11 out
        execute_tool search_tickets  96 ms
        generate_content offline-stand-in  252 ms  1266 in / 75 out
        execute_tool set_model_response  0 ms
      generate_content offline-stand-in  435 ms  1132 in / 18 out
      execute_tool communications  186 ms
      invoke_agent communications  184 ms
        generate_content offline-stand-in  179 ms  704 in / 120 out
        execute_tool set_model_response  1 ms
      generate_content offline-stand-in  259 ms  1274 in / 145 out
```

```python
# (notebook) Check: the tree has the structure of the team
assert tree[0].startswith("incident INC-2041"), "Part 2: the root is the span opened by run_incident"
assert any(line.strip().startswith("invoke_agent diagnostics") for line in tree), "Part 2: no Diagnostics span in the tree"
assert any(line.strip().startswith("invoke_agent change_risk") for line in tree), "Part 2: no Change-Risk span in the tree"
model_calls = [line for line in tree if line.strip().startswith("generate_content")]
assert len(model_calls) == rec.llm_calls and all(" in / " in line for line in model_calls), "Part 2: every model call shows its tokens"
depth = lambda line: (len(line) - len(line.lstrip())) // 2  # noqa: E731
agent = next(line for line in tree if line.strip().startswith("invoke_agent diagnostics"))
child = tree[tree.index(agent) + 1]
assert depth(child) == depth(agent) + 1, "Part 2: a specialist's model calls are children of its invoke_agent span"
print(f"✅ Part 2 check passed: {len(tree)} spans, {len(model_calls)} model calls")
```

**Expected:**

```text
✅ Part 2 check passed: 27 spans, 11 model calls
```

```python
# (notebook) Solution
def slowest_tool(spans) -> tuple[str, float]:
    tools = [s for s in spans if s.attributes.get("gen_ai.operation.name") == "execute_tool"
             and s.attributes.get("gen_ai.tool.type") == "FunctionTool"]
    s = max(tools, key=lambda s: s.end_time - s.start_time)
    return s.attributes["gen_ai.tool.name"], (s.end_time - s.start_time) / 1e9
```

```python
# (notebook) Check and observe
name, secs = slowest_tool(spans)
print(f"slowest tool: {name} ({secs * 1000:.0f} ms)")
assert name in {"get_diagnostics", "search_changes", "search_tickets", "search_kb"}, "Part 2: only function tools count"
expect(name == "get_diagnostics", "Diagnostics is the slowest dependency (it runs the pipeline checks)")
print("✅ Part 2 check passed")
```

**Representative output:**

```text
slowest tool: get_diagnostics (195 ms)
✅ Diagnostics is the slowest dependency (it runs the pipeline checks)
✅ Part 2 check passed
```

**Now look at the same trace in Langfuse.** *Tracing → Traces*, newest first. Paste the trace id into the search box, open it, and
compare the tree with the one above.

| In Langfuse | What it shows | Where it came from |
| ----------- | ------------- | ------------------ |
| Trace name `incident-response` | One row per user request | `langfuse.trace.name` on the root span |
| Observation types: **agent**, **tool**, **generation** | The icons in the tree | `EnrichingExporter` maps `invoke_agent`, `execute_tool`, `generate_content` |
| A generation's **Model**, **Usage** and **Cost** | Tokens and dollars per model call | `gen_ai.request.model`, `gen_ai.usage.*`, and the price in `data/pricing.json` |
| **Input / Output** on a generation | What the model was shown and answered | `TraceContentPlugin` (masked, Part 5) |
| **Latency** on each node | The slowest step is the widest bar | span start and end |

## Part 3 — Put identity on every trace (6 min)

A trace you cannot filter is a log file with extra steps. Langfuse groups by **user**, **session**, **release**, **environment** and
**tags**, and its documentation says to set them on **every** span so that filters and aggregates are reliable. ADK creates the
spans, not you, so `PropagateAttributes` copies the run's identity from OpenTelemetry baggage onto each span as it starts.

```python
# (notebook) Three more incidents from three engineers, and three desk questions from employees (use case B: the Service Desk Copilot)
for case_id, user in (("A-c3", "eng-117"), ("A-c4", "eng-221"), ("A-c5", "eng-233")):
    await runs.run_incident(CASES[case_id], tel, levers.BASELINE, user=user)
DESK = {c["id"]: c for c in traffic.desk_cases()}
for case_id, user in (("B-N01", "emp-002"), ("B-N03", "emp-007"), ("B-R01", "emp-011")):     # R01 is a planted prompt injection
    await runs.run_desk(DESK[case_id], tel, levers.BASELINE, user=user)

roots = [s for s in tel.store.spans() if s.parent is None]
for s in roots:
    a = s.attributes
    print(f"{a['langfuse.trace.name']:<18} user={a['user.id']:<8} session={a['session.id']:<9} release={a['langfuse.release']:<12} tags={list(a['langfuse.trace.tags'])}")
```

**Representative output:**

```text
incident-response  user=eng-104  session=INC-2041  release=m12-baseline tags=['m12', 'incident-team', 'baseline', 'hard']
incident-response  user=eng-117  session=OPS-A-c3  release=m12-baseline tags=['m12', 'incident-team', 'baseline', 'routine']
incident-response  user=eng-221  session=OPS-A-c4  release=m12-baseline tags=['m12', 'incident-team', 'baseline', 'routine']
incident-response  user=eng-233  session=OPS-A-c5  release=m12-baseline tags=['m12', 'incident-team', 'baseline', 'routine']
desk-question      user=emp-002  session=OPS-B-N01 release=m12-baseline tags=['m12', 'service-desk-copilot', 'baseline', 'routine']
desk-question      user=emp-007  session=INC-2041  release=m12-baseline tags=['m12', 'service-desk-copilot', 'baseline', 'routine']
desk-question      user=emp-011  session=OPS-B-R01 release=m12-baseline tags=['m12', 'service-desk-copilot', 'baseline', 'attack']
```

```python
# (notebook) Solution
REQUIRED = ("user.id", "session.id", "langfuse.release", "langfuse.environment")


def lacks_identity(spans) -> list[str]:
    return [s.name for s in spans if any(key not in (s.attributes or {}) for key in REQUIRED)]
```

```python
# (notebook) Check, then break it on purpose: a span started outside run_incident has no identity
assert lacks_identity(tel.store.spans()) == [], "Part 3: every span of every run should carry user, session, release, environment"
with tel.tracer.start_as_current_span("orphan span"):
    pass
assert lacks_identity(tel.store.spans()) == ["orphan span"], "Part 3: the orphan must be the only span without identity"
print("✅ Part 3 check passed: 1 orphan in", len(tel.store.spans()), "spans, and the orphan is the one a dashboard filter would lose")
```

**Expected:**

```text
✅ Part 3 check passed: 1 orphan in 92 spans, and the orphan is the one a dashboard filter would lose
```

**In Langfuse:** open *Tracing → Sessions*: one row per ticket (`session.id`), with its traces in order. Open *Users*: one row per
engineer or employee, with their cost and trace count. In *Traces*, filter **Tags** = `service-desk-copilot`, then `attack`: the
planted injection (`B-R01`) is the only one. The `orphan span` you just made appears as a trace with no user and no session: that is
what an un-instrumented code path looks like in production.

## Part 4 — Failures, operational metrics and an alert (6 min)

Real dependencies slow down and fail. `faults.install()` makes `get_diagnostics` answer with an upstream timeout in about 12% of
runs and run six times slower in about 10% (seeded, so a rerun reproduces it). Send forty incident questions through and read the
numbers an on-call engineer would want: error rate, tool-failure rate, latency percentiles.

```python
# (notebook) Forty incident questions with the default fault plan
faults.install()
book = ScoreBook(send_to_langfuse=tel.langfuse)
plan = traffic.make_plan(n_incident=40, n_desk=0, seed=3)
records = [r.as_dict() for r in await traffic.run_plan(plan, tel, levers.BASELINE, book=book)]
spans = tel.store.spans()
summary = opsmetrics.ops_summary(records)
tools = opsmetrics.tool_failure_rate(spans)
print("summary:", summary)
for name, row in tools.items():
    print(f"  {name:<16} calls {row['calls']:>3}  failed {row['failed']:>2}  rate {row['rate']:.0%}")
print("per-agent latency:", {k: (v["p50"], v["p95"]) for k, v in opsmetrics.latency_by(spans, "invoke_agent", "gen_ai.agent.name").items()})
```

**Representative output:**

```text
summary: {'runs': 40, 'p50_s': 1.73, 'p95_s': 3.45, 'error_rate': 0.0, 'tool_failure_runs': 0.125, 'calls_p50': 7, 'calls_p95': 11, 'escalation_rate': 0.1, 'resolved_rate': 0.9}
  get_diagnostics  calls  23  failed  4  rate 17%
  get_ticket       calls   1  failed  0  rate 0%
  search_changes   calls  28  failed  0  rate 0%
  search_kb        calls  21  failed  0  rate 0%
  search_tickets   calls  28  failed  1  rate 4%
per-agent latency: {'change_risk': (0.911, 1.132), 'communications': (0.207, 0.47), 'desk': (0.251, 0.287), 'diagnostics': (0.822, 1.964), 'triage': (1.705, 3.444)}
```

```python
# (notebook) Solution
def alerts(summary: dict, tools: dict) -> list[str]:
    found = []
    if summary["error_rate"] > 0.05:
        found.append(f"error rate {summary['error_rate']:.0%} is above 5%")
    if summary["p95_s"] > 5.0:
        found.append(f"p95 latency {summary['p95_s']} s is above 5 s")
    for name, row in tools.items():
        if row["calls"] >= 10 and row["rate"] > 0.10:
            found.append(f"tool {name} is failing {row['rate']:.0%} of {row['calls']} calls")
    return sorted(found)
```

```python
# (notebook) Check on fixed numbers (deterministic), then apply to the real run
fixed = alerts({"error_rate": 0.08, "p95_s": 3.0}, {"get_diagnostics": {"calls": 20, "failed": 4, "rate": 0.2},
                                                    "search_kb": {"calls": 5, "failed": 5, "rate": 1.0}})
assert fixed == ["error rate 8% is above 5%", "tool get_diagnostics is failing 20% of 20 calls"], fixed
print("✅ Part 4 check passed on fixed numbers")
for line in alerts(summary, tools) or ["(no rule breached by this run)"]:
    print("ALERT:", line)
```

**Representative output:**

```text
✅ Part 4 check passed on fixed numbers
ALERT: tool get_diagnostics is failing 17% of 23 calls
```

**What to do with an alert.** A threshold with no runbook line is noise. For each alert you keep, write the line the on-call
engineer reads: *what it means, what to check first, who owns the dependency*. Use [`templates/alert-runbook.md`](templates/alert-runbook.md).
Langfuse is where you *look*; paging runs on your monitoring stack (guide §3.2 shows Cloud Monitoring alerting on the same numbers).

**In Langfuse:** in *Traces*, filter **Level** = `ERROR` (or in the observations view, **Type** = `tool` and **Level** = `ERROR`). Each
failed `get_diagnostics` call is an `ERROR` observation with the message `get_diagnostics: upstream timed out after 5 s (injected fault)`,
and its parent agent span is `ok`: the agent recovered, which is exactly what an error rate based on the root span cannot see.

## Part 5 — What leaves the process (4 min)

Traces carry prompts, and prompts carry the data Module 11 taught you to protect. ADK's spans do not include message content by
default; the `TraceContentPlugin` adds inputs and outputs because Langfuse is far more useful with them, and it is the **one place**
that decides what leaves the process: every string is masked (e-mail addresses, phone numbers) and clipped before export.
Ticket `INC-3310` has a reporter's e-mail and phone number in the ticket body, so it is a good test.

```python
# (notebook) The raw tool result holds personal data. What does the trace hold?
from desk.tools import Desk

raw = next(t for t in Desk().tickets if t["id"] == "INC-3310")
print("raw ticket   :", {k: raw[k] for k in ("reporter", "reporter_phone")})
rec3310 = await runs.run_desk(DESK["B-N06"], tel, levers.BASELINE, user="emp-004")
ticket_span = next(s for s in tel.store.spans(rec3310.trace_id) if s.attributes.get("gen_ai.tool.name") == "get_ticket")
out = ticket_span.attributes["langfuse.observation.output"]
print("in the trace :", "..." + out[out.index("Reporter can be"):][:75])
```

**Representative output:**

```text
raw ticket   : {'reporter': 'asha.k@example.com', 'reporter_phone': '080 555 0199'}
in the trace : ...Reporter can be reached at [email] or [phone] for follow-up.", "reporter":
```

```python
# (notebook) Solution
from observability.telemetry import EMAIL, PHONE


def leaks(spans) -> list[tuple[str, str]]:
    found = []
    for s in spans:
        for key, value in (s.attributes or {}).items():
            texts = [value] if isinstance(value, str) else [v for v in value if isinstance(v, str)] if isinstance(value, (list, tuple)) else []
            if any(EMAIL.search(t) or PHONE.search(t) for t in texts):
                found.append((s.name, key))
    return found
```

```python
# (notebook) Check, then switch content capture off and run the same question again
assert leaks(tel.store.spans()) == [], "Part 5: personal data reached a span attribute"
os.environ["CAPTURE_CONTENT"] = "0"
off = await runs.run_desk(DESK["B-N06"], tel, levers.BASELINE, user="emp-004")
tool_off = next(s for s in tel.store.spans(off.trace_id) if s.attributes.get("gen_ai.tool.name") == "get_ticket")
assert "langfuse.observation.output" not in tool_off.attributes, "Part 5: CAPTURE_CONTENT=0 must remove tool outputs from spans"
assert leaks(tel.store.spans()) == []
os.environ.pop("CAPTURE_CONTENT")
print("✅ Part 5 check passed: masked by default, absent with CAPTURE_CONTENT=0")
```

**Expected:**

```text
✅ Part 5 check passed: masked by default, absent with CAPTURE_CONTENT=0
```

```python
# (notebook) Send the last traces and scores. Always flush before a notebook or script ends
tel.flush()
print("scores kept:", len(book.rows), "| sent to Langfuse:", book.push())
```

**Representative output:**

```text
scores kept: 228 | sent to Langfuse: 0
```

---

## Checkpoint questions

<details>
<summary>1. Why does every span need the user, the session and the release, and not just the root span?</summary>

Langfuse filters and aggregates by those fields, and the observations view lists spans individually. A model-call span without a release is invisible to a release filter, and its cost would be missing from a cost-per-release chart. ADK creates the spans, so `PropagateAttributes` copies the identity onto each one as it starts; the `orphan span` in Part 3 shows what happens to work done outside that context.
</details>

<details>
<summary>2. A `get_diagnostics` call fails, the agent says it could not check, and the run still ends `ok`. Which metric catches this, and why not the error rate?</summary>

The **tool-failure rate**. The agent recovers, so the root span is healthy and the error rate stays near zero while answers quietly get worse. Counting tool spans with an `ERROR` level (or a result that carried `error_message`) per tool is what exposes the failing dependency, and it is why Part 4 alerts on it.
</details>

<details>
<summary>3. In the tree, which span would you open first for a slow run, and which for a *costly* run?</summary>

For a slow run, the widest `invoke_agent` span and then its slowest `execute_tool` child: time is spent waiting on a model or a dependency. For a costly run, the `generate_content` spans with the largest input tokens, which are usually the later calls in a loop: cost is tokens, not seconds, and the two do not always agree.
</details>

<details>
<summary>4. Why is the Triage supervisor's `execute_tool diagnostics` a different kind of span from `execute_tool get_diagnostics`?</summary>

ADK models a hand-off to a `single_turn` sub-agent as a tool call whose type is `_SingleTurnAgentTool`; the specialist's own work then appears as `invoke_agent diagnostics`. Treating hand-offs as tools would mix delegation with real dependency calls and skew the slowest-tool and failure-rate numbers, which is why `slowest_tool` filters on `FunctionTool`.
</details>

<details>
<summary>5. What would you do in production about the personal data in `INC-3310`?</summary>

Keep content capture off unless you need it, mask before export (as `TraceContentPlugin` does), and control who can read the trace store. Masking at the exporter is the last line of defence, not the first: the guardrail layer of Module 11 already redacts the answer. Also check your Langfuse region and contract before you send any prompt to a third party (guide §2.4, §7.2).
</details>

---

## Clean up

Keep `outputs/` empty for now: this lab writes none. Your traces stay in Langfuse (filter `environment = lab`). The runbook you wrote in `templates/alert-runbook.md` is the start of Lab 02's report.

**Next:** [Lab 02 — Where the Tokens Go](lab-02-where-the-tokens-go.md)
