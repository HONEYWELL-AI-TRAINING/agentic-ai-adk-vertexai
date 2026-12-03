# Lab 02 — Where the Tokens Go: the Cost-per-Ticket Report

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~30 minutes |
| **Covers** | H2 (find where the tokens go; cost per request, per resolved ticket, break-even) |
| **Guide sections** | §4.1 · §4.2 · §4.3 · §5.3 · §6.3 · §8.3 |
| **Notebook** | [`notebooks/lab-02-where-the-tokens-go.ipynb`](notebooks/lab-02-where-the-tokens-go.ipynb) · solution in [`solutions/`](solutions/lab-02-where-the-tokens-go.ipynb) |
| **You will need** | Lab 01's ideas (not its state), the course venv, optionally the Langfuse keys from Lab 01 Part 1. About 20 s of traffic generation offline. |

Lab 01 made every run visible. This lab makes the *spend* visible. You generate a day of realistic traffic over both use cases,
then read it back as a finance partner would: which agent costs the most, which tickets are the expensive ones, how much of each
request is the same text sent again, and, the unit that matters, what a **resolved** ticket costs. The deliverable is the
cost-per-ticket report, and the same views as a dashboard in Langfuse.

> **Instructor demo (4 minutes):** `python demo.py traffic` runs 100 traces over both use cases and prints the dashboard as a table. See [`DEMO.md`](DEMO.md), Scene 2.

## Learning objectives

By the end of this lab you will be able to:

1. Generate a realistic stream of traffic over two use cases and read it back as spans, with scores attached to every trace.
2. Compute cost by agent and by model from leaf spans only, and explain why summing `invoke_agent` spans double-counts.
3. Rank tickets by cost, find the top 10%, and say what their traces have in common.
4. Show the input-token staircase of a run and estimate what share of input tokens is a static, cacheable prefix.
5. Report cost per resolved ticket (not per request) with its escalation rate, and compute the break-even volume of a cheaper tuned model.
6. Build the same views as a Langfuse dashboard and name the widget for each.

---

Run the first two cells of the notebook once: they load `.env`, choose Gemini or the offline stand-in (printing which), and make `observability/` importable.

```python
# (notebook) The support code lives in observability/
import math

from observability import cost as costing
from observability import dashboard, levers, traffic
from observability.scores import ScoreBook
from observability.settings import OUTPUT_DIR, live, load
from observability.telemetry import AGENT, CONVERSATION, TOK_IN, init_telemetry

tel = init_telemetry()
print("Telemetry:", tel.describe())

def verify(condition: bool, message: str) -> None:
    """Code contracts assert. Model behaviour on Gemini varies from run to run, so there it is a soft check (see lab_env.expect)."""
    if live():
        expect(condition, message)
    else:
        assert condition, message

```

## Part 1 — A day of traffic (5 min)

A dashboard of three traces is an anecdote. `traffic.make_plan` draws a seeded mix of questions over **both** use cases: the
Incident Response Team (use case A) and the Service Desk Copilot (use case B, with Module 11's guardrails on and a few planted
attacks). Every run is one trace, with a user, a session (the ticket), tags and a release, and **scores** attached afterwards:
`resolved`, `answer_ok`, `cost_usd`, `llm_calls`, `escalated_to_human`, `guardrail_interventions`, and a *simulated* `user_feedback`.

```python
# (notebook) 30 incident questions and 45 desk questions, run 6 at a time
plan = traffic.make_plan(n_incident=30, n_desk=45, seed=21)
book = ScoreBook(send_to_langfuse=tel.langfuse)
records = [r.as_dict() for r in await traffic.run_plan(plan, tel, levers.BASELINE, book=book)]
tel.flush()
print(f"{len(records)} traces | {len(tel.store.spans())} spans | {len(book.rows)} scores | sent to Langfuse: {book.push()}")
spans = tel.store.spans()
```

**Representative output:**

```text
75 traces | 771 spans | 374 scores | sent to Langfuse: 0
```

```python
# (notebook) Check: every record has a trace, and the store has its spans
assert len(records) == 75 and all(r["trace_id"] for r in records), "Part 1: 75 traces expected"
assert all(tel.store.spans(r["trace_id"]) for r in records[:10]), "Part 1: spans missing from the store"
assert {r["usecase"] for r in records} == {"incident-team", "service-desk-copilot"}
print("✅ Part 1 check passed")
```

**Expected:**

```text
✅ Part 1 check passed
```

**In Langfuse:** *Tracing → Traces* now lists about 75 rows. Set the time range to *Last 30 minutes*, and note the **Environment**
selector (`lab`) and the **Release** column (`m12-baseline`). Then open *Dashboards*: the built-in views already chart traces,
latency and cost. Part 2 builds the one the finance partner asked for.

## Part 2 — Cost by agent and by model (7 min)

Cost lives on the **leaf** spans: the `generate_content` calls. `invoke_agent` and `invoke_workflow` spans only add structure and
timing; summing tokens across them counts every model call once per ancestor.

```python
# (notebook) Solution
def agent_share(spans) -> dict[str, float]:
    totals: dict[str, float] = {}
    for s in spans:
        if s.attributes.get("gen_ai.operation.name") != "generate_content":
            continue
        c = costing.span_cost(s)
        if c is not None:
            agent = str(s.attributes.get(AGENT, "?"))
            totals[agent] = totals.get(agent, 0.0) + c
    grand = sum(totals.values())
    return {a: v / grand for a, v in sorted(totals.items(), key=lambda kv: -kv[1])}
```

```python
# (notebook) Check, then print the split
share = agent_share(spans)
assert abs(sum(share.values()) - 1.0) < 1e-9, "Part 2: shares must sum to 1"
assert set(share) >= {"triage", "diagnostics", "change_risk", "desk"}
for agent, value in share.items():
    print(f"{agent:<15} {value:>6.1%}  {dashboard.bar(value, max(share.values()))}")
expect(next(iter(share)) == "triage", "the supervisor is the largest cost: it re-reads every finding before it answers")
print("\nby model:")
for model, b in costing.cost_by(spans, "gen_ai.request.model").items():
    print(f"  {model:<18} {b.calls:>4} calls  {b.tokens_in:>7} in  {b.tokens_out:>6} out  ${b.cost:.4f}")
print("✅ Part 2 check passed")
```

**Representative output:**

```text
triage           40.7%  ████████████████████████
change_risk      27.4%  ████████████████········
diagnostics      21.7%  █████████████···········
desk              7.9%  █████···················
communications    2.2%  █·······················
✅ the supervisor is the largest cost: it re-reads every finding before it answers
by model:
  offline-desk         93 calls    42206 in    3749 out  $0.0220
  offline-stand-in    183 calls   156761 in    5981 out  $0.2558
✅ Part 2 check passed
```

```python
# (notebook) The trap, measured: what a backend that sums tokens up the tree would report
by_id = {s.context.span_id: s for s in spans}


def invoke_ancestors(s) -> int:
    n = 0
    while s.parent and s.parent.span_id in by_id:
        s = by_id[s.parent.span_id]
        n += s.attributes.get("gen_ai.operation.name") in ("invoke_agent", "invoke_workflow")
    return n


leaf_tokens = costing.total(spans).tokens_in
summed_up = sum(int(s.attributes["gen_ai.usage.input_tokens"]) * (1 + invoke_ancestors(s)) for s in costing.generations(spans))
print(f"input tokens, priced on leaf spans: {leaf_tokens:,}")
print(f"input tokens, counted once per invoke ancestor too: {summed_up:,} ({summed_up / leaf_tokens:.1f}x)")
assert summed_up > leaf_tokens
```

**Representative output:**

```text
input tokens, priced on leaf spans: 198,967
input tokens, counted once per invoke ancestor too: 683,781 (3.4x)
```

> **Common trap:** a nested workflow (the Module 9 supervisor invoking a sub-workflow) appears under *both* its own and its parent's
> metrics. ADK marks nested ones with `gen_ai.workflow.nested`. Price `generate_content` spans, and use the invoke spans only for
> latency and structure (guide §2.1).

**In Langfuse — build the dashboard (5 minutes).** *Dashboards → New dashboard*, then add widgets. Names differ slightly between
Langfuse versions; the idea is a **view** (observations or traces), a **measure**, a **group-by dimension** and **filters**.

| Widget | View · measure | Group by / filter | Mirrors |
| ------ | -------------- | ----------------- | ------- |
| Cost by agent | Observations · total cost | group by **name** or metadata `gen_ai.agent.name`; filter type = generation | `agent_share` |
| Cost by model | Observations · total cost | group by **model** | `cost_by(spans, "gen_ai.request.model")` |
| Traces per day by use case | Traces · count | group by **name** (`incident-response`, `desk-question`) | volume |
| p95 latency by use case | Traces · latency p95 | group by trace name | `ops_summary` |
| Resolved rate | Scores · average of `resolved` | group by trace name | `resolved_rate` |
| Cost per user | Traces · total cost | group by **user** | attribution (guide §6.3) |

The full widget list, with the exact fields, is in [`templates/langfuse-dashboard-spec.md`](templates/langfuse-dashboard-spec.md).

## Part 3 — Cost per ticket and the top 10% (7 min)

A ticket is a **session**. ADK stores its session id on every span as `gen_ai.conversation.id`, and the traffic generator creates each
session with the ticket id, so every span of a ticket shares an id you can group by. Cost is skewed: a few tickets cost far more than the
median, and those are the ones to open in the trace view.

```python
# (notebook) Solution
def ticket_costs(spans) -> dict[str, float]:
    out: dict[str, float] = {}
    for s in spans:
        if s.attributes.get("gen_ai.operation.name") != "generate_content":
            continue
        c = costing.span_cost(s)
        if c is not None:
            ticket = str(s.attributes.get(CONVERSATION, "?"))
            out[ticket] = out.get(ticket, 0.0) + c
    return out


def top_decile(costs: dict[str, float]) -> list[str]:
    ranked = sorted(costs, key=costs.get, reverse=True)
    return ranked[:max(1, math.ceil(len(ranked) * 0.10))]
```

```python
# (notebook) Check on fixed numbers, then on the traffic
assert top_decile({f"T{i}": float(i) for i in range(1, 21)}) == ["T20", "T19"], "Part 3: 20 tickets, top 10% is 2"
assert top_decile({"only": 1.0}) == ["only"], "Part 3: at least one"
costs = ticket_costs(spans)
top = top_decile(costs)
sorted_costs = sorted(costs.values())
median = sorted_costs[len(sorted_costs) // 2]
print(f"{len(costs)} tickets | median ${median:.4f} | top 10% start at ${costs[top[-1]]:.4f}")
for ticket in top:
    runs_for = [r for r in records if r["ticket"] == ticket]
    print(f"  {ticket:<10} ${costs[ticket]:.4f} over {len(runs_for)} traces: "
          f"{sum(r['llm_calls'] for r in runs_for)} model calls, {sum(r['tool_failures'] for r in runs_for)} tool failures, "
          f"{sum(r['escalated'] for r in runs_for)} escalated")
assert costs and abs(sum(costs.values()) - costing.total(spans).cost) < 1e-9, "Part 3: ticket costs must add up to the total"
print("✅ Part 3 check passed")
```

**Representative output:**

```text
26 tickets | median $0.0041 | top 10% start at $0.0354
  OPS-A-g18  $0.0558 over 6 traces: 42 model calls, 0 tool failures, 0 escalated
  INC-2041   $0.0424 over 9 traces: 38 model calls, 0 tool failures, 2 escalated
  OPS-A-g16  $0.0354 over 4 traces: 28 model calls, 0 tool failures, 0 escalated
✅ Part 3 check passed
```

**What the top tickets have in common.** Open two of them in Langfuse (*Sessions → the ticket*). The pattern is volume times steps:
each was asked **many times** (six to nine traces), and every trace consulted two or three specialists, so the supervisor made five or
six model calls per question. `INC-2041` is the demo incident, asked more often than any other. Cost per ticket is as much a *repeat-ask*
pattern as a per-run one, which is exactly what an answer cache (Lab 03 Part 3) and a better first answer attack.

## Part 4 — The input-token staircase and the static prefix (5 min)

Each model call in a loop re-sends the system instruction, the tool declarations and everything said so far. Input tokens therefore
grow at every step, and most of what is re-sent is the same text each time. That repeated, identical **prefix** is what context caching
(guide §5.4) stops you paying full price for.

```python
# (notebook) One Diagnostics run: the input tokens of each of its model calls, in order
one = max((r for r in records if r["usecase"] == "incident-team"), key=lambda r: r["llm_calls"])
leaf = [s for s in costing.generations(tel.store.spans(one["trace_id"])) if s.attributes[AGENT] == "diagnostics"]
steps = [int(s.attributes[TOK_IN]) for s in sorted(leaf, key=lambda s: s.start_time)]
print("Diagnostics, input tokens per model call:", steps)
verify(steps == sorted(steps) and len(steps) >= 2, "Part 4: the staircase grows with every step")
```

**Representative output:**

```text
Diagnostics, input tokens per model call: [707, 840, 1180]
```

```python
# (notebook) Solution
def prefix_share(spans) -> float:
    inputs: dict[str, list[int]] = {}
    for s in costing.generations(spans):
        inputs.setdefault(str(s.attributes.get(AGENT, "?")), []).append(int(s.attributes.get(TOK_IN, 0)))
    repeated = sum(min(v) * len(v) for v in inputs.values())
    return repeated / sum(sum(v) for v in inputs.values())
```

```python
# (notebook) Check: a number between 0 and 1, and a sensible one
share_prefix = prefix_share(spans)
print(f"about {share_prefix:.0%} of input tokens is a prefix every call re-sends")
assert 0.0 < share_prefix < 1.0, "Part 4: a share"
expect(share_prefix > 0.4, "most input tokens are repeated prefix: caching and shorter instructions are worth trying (Lab 03)")
print("✅ Part 4 check passed")
```

**Representative output:**

```text
about 87% of input tokens is a prefix every call re-sends
✅ most input tokens are repeated prefix: caching and shorter instructions are worth trying (Lab 03)
✅ Part 4 check passed
```

## Part 5 — Cost per resolved ticket, and the break-even of a cheaper model (6 min)

Finance does not ask what a request costs. It asks what a **resolved ticket** costs. Divide everything spent (including the runs that
failed, escalated or were wrong) by the tickets that were actually resolved, and put the escalation rate beside it: an agent that
escalates everything is cheap and useless.

```python
# (notebook) Solution
def cost_per_resolved(records: list[dict]) -> float | None:
    resolved = sum(bool(r["resolved"]) for r in records)
    return None if resolved == 0 else sum(r["cost_usd"] for r in records) / resolved
```

```python
# (notebook) Check on fixed numbers, then report each use case
assert cost_per_resolved([{"cost_usd": 1.0, "resolved": True}, {"cost_usd": 1.0, "resolved": False}]) == 2.0, "Part 5: failures are paid for too"
assert cost_per_resolved([{"cost_usd": 1.0, "resolved": False}]) is None
print(f"{'use case':<22}{'runs':>5}{'$/request':>11}{'$/resolved':>12}{'resolved':>10}{'escalated':>11}")
unit = {}
for usecase in ("incident-team", "service-desk-copilot"):
    rs = [r for r in records if r["usecase"] == usecase and not r["attack"]]
    unit[usecase] = cost_per_resolved(rs)
    print(f"{usecase:<22}{len(rs):>5}{sum(r['cost_usd'] for r in rs) / len(rs):>11.5f}{unit[usecase]:>12.5f}"
          f"{sum(r['resolved'] for r in rs) / len(rs):>10.0%}{sum(r['escalated'] for r in rs) / len(rs):>11.0%}")
verify(unit["incident-team"] > unit["service-desk-copilot"] > 0, "Part 5: an incident costs more than a desk question (needs prices: see data/pricing.json)")
print("✅ Part 5 check passed")
```

**Representative output:**

```text
use case               runs  $/request  $/resolved  resolved  escalated
incident-team            30    0.00853     0.00947       90%        10%
service-desk-copilot     42    0.00048     0.00048      100%         0%
✅ Part 5 check passed
```

```python
# (notebook) Break-even of a cheaper (tuned) model for Diagnostics. Every input except the price ratio is a PLACEHOLDER: replace it
rows = load("pricing.json")["models"]
standard, lite = next(r for r in rows if r["match"] == "offline-stand-in"), next(r for r in rows if r["match"] == "offline-stand-in-lite")
ratio = (lite["in"] + lite["out"]) / (standard["in"] + standard["out"])
diagnostics_cost = costing.cost_by_agent(spans)["diagnostics"].cost
incident_tickets = len({r["ticket"] for r in records if r["usecase"] == "incident-team"})
saving_per_ticket = diagnostics_cost / incident_tickets * (1 - ratio)
FIXED_MONTHLY = 600.0           # PLACEHOLDER: tuning amortised + evaluation + endpoint, USD per month (Module 7 section 6.3)
TICKETS_PER_MONTH = 12_000      # PLACEHOLDER: your volume
volume = costing.break_even_volume(FIXED_MONTHLY, saving_per_ticket)
print(f"price ratio lite/standard {ratio:.2f} | saving per incident ticket ${saving_per_ticket:.5f} | break-even {volume:,.0f} tickets a month")
print("at", f"{TICKETS_PER_MONTH:,}", "tickets a month the cheaper model", "pays for itself" if TICKETS_PER_MONTH > volume else "does NOT pay for itself")
```

**Representative output:**

```text
price ratio lite/standard 0.04 | saving per incident ticket $0.00443 | break-even 135,401 tickets a month
at 12,000 tickets a month the cheaper model does NOT pay for itself
```

### Write the report (the lab's deliverable)

Answer in two or three sentences each, from the numbers above, in `ANSWERS`. The notebook saves them with the tables to
`outputs/cost_report.md` (use [`templates/cost-report-template.md`](templates/cost-report-template.md) as the skeleton for a real one).

```python
# (notebook) Solution: one set of answers from a typical offline run (your numbers differ)
ANSWERS = {
    "largest_agent_and_why": "Triage, about 40% of the spend: it re-reads both findings and the draft status before it answers, and it makes five calls on a three-specialist question.",
    "what_top_tickets_share": "All were asked many times (six to nine traces each) and every trace consulted two or three specialists: cost concentrates in repeat asks of question types that cost several model calls each.",
    "prefix_share_and_lever": "By this estimate (an upper bound) most input tokens, around 85%, are a prefix every call re-sends, so a stable prefix with context caching and shorter instructions is the first lever to try.",
    "unit_cost_and_escalation": "An incident ticket costs about twenty times a desk question per resolved ticket; about one incident run in ten ends with a draft waiting for a human, which is the design, not a failure.",
}
```

```python
# (notebook) Check and save the report
assert all(len(text.strip()) > 20 for text in ANSWERS.values()), "write an answer for each question"
body = dashboard.render(records, tel, book, title="Cost-per-ticket report (Lab 02)")
body += "\n## Break-even\n\n" + f"Price ratio lite/standard {ratio:.2f}; saving per incident ticket ${saving_per_ticket:.5f}; break-even {volume:,.0f} tickets a month (placeholders: fixed ${FIXED_MONTHLY:,.0f} a month).\n"
body += "\n## Findings\n\n" + "\n".join(f"- **{k.replace('_', ' ')}**: {v}" for k, v in ANSWERS.items()) + "\n"
OUTPUT_DIR.mkdir(exist_ok=True)
(OUTPUT_DIR / "cost_report.md").write_text(body, encoding="utf-8")
print("saved", (OUTPUT_DIR / "cost_report.md").relative_to(MODULE_DIR))
print("✅ Lab 02 complete")
```

**Representative output:**

```text
saved outputs/cost_report.md
✅ Lab 02 complete
```

---

## Checkpoint questions

<details>
<summary>1. Why is it wrong to add up tokens on `invoke_agent` and `invoke_workflow` spans?</summary>

A nested run appears under every ancestor, so a backend that sums up the tree counts each model call once per ancestor (3.4 times in Part 2). The leaf `generate_content` spans are the only place where a call is counted exactly once; the invoke spans are for latency and structure.
</details>

<details>
<summary>2. The supervisor costs more than any specialist. Is that a bug?</summary>

No. It makes a call before delegating, one after each specialist, and a last one to answer, and every call re-reads the findings so far. That is the price of a coordinator, and it is why a supervisor should run on a model sized for routing and summarising, and why Lab 03 tries cheaper routes for the specialists instead.
</details>

<details>
<summary>3. An incident ticket costs about twenty times a desk question per resolved ticket. What do you do with that?</summary>

Nothing by itself: they answer different questions, and an incident that is resolved faster is worth far more than a desk answer. Use it to decide where to spend effort (the incident team's steps and repeat asks), and report it next to the resolution and escalation rates so nobody compares the two as if they were the same product.
</details>

<details>
<summary>4. Your prefix estimate says 85% of input tokens are repeated. What are the risks of acting on it?</summary>

The estimate is an upper bound (the smallest input also contains the first message), and caching only pays when the prefix is *byte-identical* and long enough, and the cache is hit within its lifetime. Order the prompt for the cache, then measure `cached_content_token_count` before claiming the saving (guide §5.4).
</details>

<details>
<summary>5. The break-even came out far above your volume. Does that settle it?</summary>

Only for the inputs you used. Fixed cost and tickets per month were placeholders, and the saving covered one specialist. It tells you the size of the question, and what you would have to measure (a real fixed cost, a saving across more steps) before a tuned model is worth building.
</details>

---

## Clean up

Keep `outputs/cost_report.md`: Lab 03 compares against the same baseline, and Module 13 reads the same spans. Your Langfuse dashboard is reusable as is.

**Next:** [Lab 03 — Two Levers, Proved Against Quality](lab-03-two-levers-proved.md)
