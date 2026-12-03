# Module 12 — Observability, AI Economics & Cost Engineering

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 4 — Secure, Operate & Ship (Modules 11–13 · 8 hours)
> **Duration:** 2 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Operate agentic applications you can see into and afford to run: trace every run, measure operational health, report the cost of each resolved ticket, and cut that cost with levers whose effect on quality you prove against the Module 10 scorecard. _(The outline gives the module no objective line of its own; its use case is "what does each resolved ticket cost? Trace where the tokens go, apply routing, caching and iteration caps, and cut cost while holding the M10 score". Module 10 measured quality and Module 11 added guardrails; this module makes the running system observable and prices it.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Observability for agents: traces, spans, tool calls, hand-offs and tokens](#2-observability-for-agents-traces-spans-tool-calls-hand-offs-and-tokens)
3. [Operational metrics: latency, errors, tool failures, dashboards and alerts](#3-operational-metrics-latency-errors-tool-failures-dashboards-and-alerts)
4. [AI economics: unit cost and total cost of ownership](#4-ai-economics-unit-cost-and-total-cost-of-ownership)
5. [Cost levers: routing, context budgets, caching, batch prediction and iteration caps](#5-cost-levers-routing-context-budgets-caching-batch-prediction-and-iteration-caps)
6. [FinOps for AI: pricing models, budgets, alerts and attribution](#6-finops-for-ai-pricing-models-budgets-alerts-and-attribution)
7. [Stretch: semantic caching and LangSmith / Langfuse](#7-stretch-semantic-caching-and-langsmith--langfuse)
8. [Hands-on lab: trace the Copilot, find the tokens, cut the cost](#8-hands-on-lab-trace-the-copilot-find-the-tokens-cut-the-cost)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 11 — Security, Guardrails & Governance](./module-11-security-guardrails-governance.md).
> This module assumes the golden set, scorecard and regression gate of [Module 10 — Evaluating Agents & Tuned Models](./module-10-evaluating-agents-tuned-models.md) (§4.5, §6.4), the context budget and the `ContextMeter` plugin of [Module 2 — Context Engineering & Memory](./module-02-context-engineering-memory.md) (§4), the cost-per-1,000-tickets arithmetic of [Module 7 — Fine-Tuning LLMs on Vertex AI](./module-07-fine-tuning-llms-on-vertex-ai.md) (§6.3), the incident team of [Module 9 — Multi-Agent Systems & Human-in-the-Loop](./module-09-multi-agent-systems-human-in-the-loop.md), and the guardrail layer of Module 11 (§3.8), whose latency and cost you now price. It focuses on seeing inside a run and on the arithmetic of what a resolved ticket costs.

> **Outline note:** The outline numbers the modules in teaching order, so this module is Module 12, as the Module 9, 10 and 11 guides already say. The outline lists "OpenTelemetry" and "Cloud Trace" under Tools & Platforms. Both are real; §2 shows exactly what ADK emits, from a run you can reproduce.

---

## 1. Why this module matters

Module 10 gave you a number for quality, and Module 11 added a layer that slows every request. Neither told you what a ticket costs, where the time goes, or why one run took 14 model calls while its neighbour took five. An agent is a loop with a variable number of steps, and each step re-sends its context. That is why agent bills surprise people: cost is not "price × requests", it is price × requests × steps × the context carried at each step.

The use case is the question a finance partner asks in the first month: **what does each resolved ticket cost?** You answer it from traces, not from the invoice. A trace shows the agent run as a tree of spans (the agent, each model call, each tool call), and every model-call span carries its token counts. Sum the tokens per ticket, multiply by configured prices, divide by tickets that were actually resolved, and you have the unit cost. Then you pull levers, and the Module 10 scorecard stops you from saving money by quietly making the agent worse.

The discipline is the same as Modules 10 and 11, applied to operations: measure first, change one thing, re-measure against the same cases, and keep the change only if quality held. Nothing here is a trick. Most of the saving comes from three boring facts: cheap models can do cheap steps, a repeated prefix should not be paid for in full every time, and a loop needs a ceiling.

```mermaid
flowchart LR
    A["Module 11:<br/>guarded and<br/>governed"] --> B["Module 12:<br/>trace it, price it,<br/>cut the cost"]
    B --> C["Module 13:<br/>deploy it behind<br/>a CI eval gate"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

| Topic group | Outline topics | Hands-on (minutes) | Tools |
| ----------- | -------------- | ------------------ | ----- |
| Observability for agents (§2) | T1 | H1 Trace the Solution Build into Cloud Trace (30) | OpenTelemetry, Cloud Trace, ADK |
| Operational metrics (§3) | T2 | H1 (continued) | Cloud Monitoring, OTel metrics |
| AI economics (§4) | T3 | H2 Find where the tokens go; cost-per-ticket report (30) | Python, span data |
| Cost levers (§5) | T4 | H3 Apply two cost levers and prove the saving against quality (40) | ADK, Module 10 harness |
| FinOps for AI (§6) | T5 | Concept input (20) | Cloud Billing, labels |
| Stretch (§7) | T6 | Optional | Semantic cache, LangSmith / Langfuse |

> **Outline note on minutes:** The outline gives the module 2 hours and the lab as one bullet ("trace the Solution Build into Cloud Trace, find where the tokens go, apply two cost levers and prove the saving against quality") with no minutes. The 20/30/30/40 split above is a suggestion that adds up to 2 hours.

By the end of this module you will be able to:

- Read an ADK trace as a tree (`invoke_agent` → `generate_content` and `execute_tool`), say which attributes carry tokens, and send the trace to Cloud Trace or any OTLP backend.
- Decide what to record and what to keep out of traces, given that prompts contain the data Module 11 taught you to protect.
- Compute latency percentiles, error rate and tool-failure rate per specialist, and turn two or three of them into alerts that page for the right reasons.
- Report unit cost per request and per **resolved** ticket from span data, and add the costs a token bill hides (tuning, serving, evaluation, guardrails).
- Apply and compare five cost levers (routing, context budgets, caching, batch prediction, iteration caps) and show, on the Module 10 golden set, that quality held.
- Choose between pay-as-you-go and provisioned throughput, and set budgets, alerts and labels so every dollar has an owner.

---

## 2. Observability for agents: traces, spans, tool calls, hand-offs and tokens

```mermaid
flowchart TB
    W["invoke_workflow<br/>one user request"] --> A["invoke_agent<br/>service_desk"]
    A --> G1["generate_content<br/>model call 1<br/>(input and output tokens)"]
    A --> T1["execute_tool<br/>lookup_kb"]
    A --> G2["generate_content<br/>model call 2<br/>(input and output tokens)"]

    style W fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style A fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style G1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

A log line tells you that something happened. A trace tells you **what happened inside one request, in order, with timings and parentage**. For an agent that distinction decides whether you can debug at all: the failure is rarely "the function threw", it is "the third model call chose the wrong tool because the second tool's output was 6,000 tokens of noise". You can only see that if each step is a span with its inputs, outputs, duration and token counts.

### 2.1 What ADK emits

ADK 2.x instruments itself with OpenTelemetry. You write no tracing code to get spans, you only decide where they go. To see exactly what it emits, I ran one agent with a scripted stand-in model (so no credentials or cost) and an in-memory exporter. The agent makes one tool call and one final answer. This is the real output of that run, trimmed to the attributes that matter:

```text
execute_tool lookup_kb      | gen_ai.operation.name=execute_tool  gen_ai.tool.name=lookup_kb  gen_ai.agent.name=service_desk
generate_content fake-gemini| gen_ai.operation.name=generate_content  gen_ai.request.model=fake-gemini
                              gen_ai.usage.input_tokens=1200  gen_ai.usage.output_tokens=30   gen_ai.agent.name=service_desk
generate_content fake-gemini| ... gen_ai.usage.input_tokens=1500  gen_ai.usage.output_tokens=120
invoke_agent service_desk   | gen_ai.operation.name=invoke_agent  gen_ai.agent.name=service_desk  gen_ai.conversation.id=<session id>
invoke_workflow service_desk| gen_ai.operation.name=invoke_workflow  gen_ai.workflow.name=service_desk  (the root, no parent)
```

| Span | Name pattern | Carries | Use it for |
| ---- | ------------ | ------- | ---------- |
| `invoke_workflow` | `invoke_workflow {name}` | The whole request; the root | End-to-end latency; one row per user request |
| `invoke_agent` | `invoke_agent {agent.name}` | One agent's turn | Per-specialist latency; the hand-off tree (§2.3) |
| `generate_content` | `generate_content {model}` | `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.request.model`, `gen_ai.agent.name` | **Cost**; time per model call |
| `execute_tool` | `execute_tool {tool}` | `gen_ai.tool.name`, tool description, `gen_ai.tool.call.id` | Tool latency and failure rate |

`gen_ai.conversation.id` is the ADK **session id**. That is the join key for cost per ticket: if you create the session with the ticket id as its `session_id` (as §4.2 does), every span of one ticket shares the ticket's id.

> **Outline vs current API:** The outline says "traces, spans, tool calls, hand-offs and tokens with OpenTelemetry and Cloud Trace". The attribute names above are the OpenTelemetry **GenAI semantic conventions**, which are still marked "Development" stability: names can change between releases. Pin the ADK version (Module 1's `requirements.txt` does), and read attribute names from one constants module in your own code so a rename is a one-line fix. The conventions moved to their own repository, `open-telemetry/semantic-conventions-genai`; the old `opentelemetry.io/docs/specs/semconv/gen-ai/` pages now point there. ADK's own span page also lists a `call_llm` span; treat `generate_content` as the one that holds token counts, as the run above shows.

> **Common trap:** Summing `invoke_agent` or `invoke_workflow` metrics to get totals. When one workflow nests another (the Module 9 supervisor invoking a sub-workflow), the same tokens appear under both, and ADK marks nested ones with `gen_ai.workflow.nested`. Sum **leaf** spans (`generate_content`) for cost, and use the invoke spans only for latency and structure.

### 2.2 Sending traces somewhere

```mermaid
flowchart LR
    ADK["ADK runtime<br/>OTel spans"] --> SDK["OpenTelemetry SDK<br/>TracerProvider"]
    SDK --> CT["Cloud Trace<br/>(Telemetry API)"]
    SDK --> OTLP["Any OTLP backend<br/>(collector, Langfuse)"]
    SDK --> MEM["In-memory exporter<br/>(tests, the lab)"]

    style ADK fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SDK fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style OTLP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style MEM fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

There are three ways to point ADK's spans at a backend. Pick by where the code runs.

| Where it runs | How | Notes |
| ------------- | --- | ----- |
| `adk web`, `adk api_server` or `adk deploy agent_engine` | The `--otel_to_cloud` flag | Writes traces (and logs) to Google Cloud. Earlier ADK releases used `--trace_to_cloud`; the 2.15.1 CLI marks it deprecated in favour of `--otel_to_cloud` |
| Your own Python process | `maybe_set_otel_providers` with `get_gcp_exporters(enable_cloud_tracing=True)` | The programmatic equivalent; add `enable_cloud_metrics=True` for metrics |
| Any OTLP backend (a collector, Langfuse) | Set `OTEL_EXPORTER_OTLP_ENDPOINT` (or the `…_TRACES_ENDPOINT` / `…_METRICS_ENDPOINT` variants) | ADK adds an OTLP exporter when the variable is set; needs the `opentelemetry-exporter-otlp-proto-http` package (the `google-adk[otel]` extra) |

```python
# service_desk_agent/telemetry.py: send ADK's spans to Cloud Trace from your own process
from google.adk.telemetry.google_cloud import get_gcp_exporters
from google.adk.telemetry.setup import maybe_set_otel_providers


def init_telemetry() -> None:
    """Call once at start-up, before the first agent run."""
    exporters = get_gcp_exporters(enable_cloud_tracing=True, enable_cloud_metrics=True)
    maybe_set_otel_providers([exporters])
```

```bash
# (terminal) the CLI route, from the repo root; project and region come from the environment
adk web --otel_to_cloud labs/module-09/adk_apps
```

Cloud Trace stores spans for 30 days and offers the Trace Explorer for browsing and Observability Analytics for SQL over spans. Google recommends OpenTelemetry over the older Cloud Trace client libraries, and the **Telemetry API** (`telemetry.googleapis.com`, OTLP) over the older Cloud Trace API. The service account that writes needs permission to write traces: `roles/telemetry.writer` is the OTLP-oriented role, and `roles/cloudtrace.agent` still grants trace writes. Grant the narrow one to the runtime identity and nothing wider, which is Module 11's least-privilege rule applied to the telemetry pipe.

> **Production baseline:** Initialise telemetry in one place, behind one function, and test it with the in-memory exporter. The lab does exactly this, which is also why you can run the cost report offline (§8).

### 2.3 Reading a multi-agent trace

In the Module 9 team, a hand-off is a span boundary. The supervisor's `invoke_agent` has child `invoke_agent` spans for each specialist (or `execute_tool` spans when you wrap a specialist as a tool, as Module 8 §5.1 does). The shape of the tree is the diagnosis.

| What the trace shows | What it usually means | What to do |
| -------------------- | --------------------- | ---------- |
| One `invoke_agent` span with 12+ `generate_content` children | A loop: the agent keeps calling tools without converging | Iteration cap (§5.5); fix the tool output that does not answer the question |
| Wide `execute_tool` span, short model spans | The tool or API is slow, not the model | Cache or parallelise the tool; do not buy a faster model |
| Three specialists called when the golden case expects one | Routing error (Module 10 §4.3), paid for three times | Tighten the router instructions; route before delegating |
| `generate_content` input tokens climbing at each step | Context is accumulating (tool output kept verbatim) | Trim tool output, compact history (Module 2 §5.3, §8.2) |
| A long gap between spans, no activity | Waiting on a human approval (Module 9 §6) | Exclude wait time from latency SLOs (§3.1) |

### 2.4 What to record, and what to keep out

Prompts and tool outputs are the most useful thing in a trace and the most dangerous. They contain the ticket text, so they contain whatever Module 11 taught you to find: emails, phone numbers, credentials in log lines.

| Setting | What it controls | Guidance |
| ------- | ---------------- | -------- |
| `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` | Whether the five payload attributes (`gcp.vertex.agent.llm_request`, `…llm_response`, `…tool_call_args`, `…tool_response`, `…data`) hold real content or `{}` / `N/A` | With `--otel_to_cloud`, ADK sets it to `false` unless you define it; keep that default in production |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | Whether prompt and response content is logged in OpenTelemetry events | Off by default; turn it on only in an environment with the access controls of a production database |
| Token counts, model name, durations, tool names | Metadata, not content | Always on: cost and health analysis needs only these |

> **Enterprise reality:** The Module 11 governance checklist now has a new line. Traces are a data store, with retention (Cloud Trace keeps spans 30 days), access control (who can open the Trace Explorer) and a PII exposure if content capture is on. If you must capture content to debug, redact it with the `redact` function from Module 11 §3.5 before it reaches the span, or capture it only for sampled failing requests.

> **Common trap:** Tracing the agent but not the guardrail layer. Module 11's `GuardrailPlugin` and Model Armor calls add latency and money, and a plugin's work is invisible unless it opens its own span (or you compare runs with it on and off, as Module 11 §4.4 does). Wrap each guardrail call in a span named `guardrail {check}` so you can see its share of the request.

---

## 3. Operational metrics: latency, errors, tool failures, dashboards and alerts

```mermaid
flowchart LR
    S["Spans and<br/>run records"] --> M["Metrics<br/>p50, p95, error rate,<br/>tool-failure rate"]
    M --> D["Dashboard<br/>per specialist"]
    M --> AL["Alert policy<br/>symptom, not cause"]
    AL --> ON["On-call<br/>runbook link"]

    style S fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style D fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style AL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style ON fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### 3.1 The metrics worth having

Module 10 §4.5 defined latency and cost as evaluation metrics, collected on a fixed golden set. In operation the same quantities are collected on **live traffic**, continuously, and you add rates.

| Metric | Definition | Source | Why it matters |
| ------ | ---------- | ------ | -------------- |
| **Latency p50 / p95 / p99** | Percentiles of `invoke_workflow` duration, **excluding** time waiting for a human | Root span | Users feel the tail, not the mean (Module 10 §4.5) |
| **Per-specialist latency** | Percentiles of `invoke_agent` duration by `gen_ai.agent.name` | `invoke_agent` spans | Finds the slow specialist |
| **Error rate** | Runs ending in an error or an empty answer ÷ runs | Span status, run record | The basic health signal |
| **Tool-failure rate** | `execute_tool` spans with an error ÷ tool spans, by tool | `execute_tool` spans (`error.type`) | A failing dependency shows here before users complain |
| **Model calls per run** | Count of `generate_content` per root span | Leaf spans | The loop detector; a cost driver |
| **Tokens per run** | Sum of input and output tokens per root span | Leaf spans | The cost driver (§4) |
| **429 / quota rate** | Throttled model calls ÷ model calls | Model errors | Capacity pressure (§6.1) |
| **Guardrail block rate** | Blocked ÷ screened (Module 11 §3.8) | Plugin metrics | A spike is an attack or a false-positive regression |

ADK also emits **metrics** directly, so you need not derive all of these from spans: `gen_ai.invoke_agent.duration`, `gen_ai.execute_tool.duration`, `gen_ai.invoke_workflow.duration`, `gen_ai.invoke_agent.inference_calls`, `gen_ai.invoke_agent.tool_calls`, `gen_ai.client.operation.duration` and `gen_ai.client.token.usage` (split by `gen_ai.token.type`). Experimental per-agent token metrics are available with `ADK_EXPERIMENTAL_TELEMETRY=true`, and invoke-workflow metrics outside Agent Engine need `ADK_TELEMETRY_SCHEMA_VERSION_OPT_IN=2`. Because these are experimental, build the cost report from spans (§4.2) and use the metrics for dashboards.

```python
# service_desk_agent/opsmetrics.py: percentiles and rates from a list of run records
import statistics


def percentile(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def ops_summary(runs: list[dict]) -> dict:
    lat = [r["latency_s"] for r in runs]
    return {
        "n": len(runs),
        "p50_s": statistics.median(lat),
        "p95_s": percentile(lat, 0.95),
        "error_rate": sum(r["error"] for r in runs) / len(runs),
        "tool_failure_rate": sum(r["tool_errors"] for r in runs) / max(1, sum(r["tool_calls"] for r in runs)),
        "calls_per_run": statistics.mean(r["llm_calls"] for r in runs),
    }
```

### 3.2 Dashboards and alerts on Google Cloud

You have three places to turn telemetry into something a person looks at.

| Mechanism | What it is | Use it for |
| --------- | ---------- | ---------- |
| **Cloud Monitoring custom / OTel metrics** | Metrics you export (prefixes such as `workload.googleapis.com/` for OpenTelemetry, `custom.googleapis.com/` for the older route); billable | Per-specialist latency, tool-failure counters, tokens per run |
| **Log-based metrics** | Counter or distribution metrics defined over log entries (`logging.googleapis.com/user/NAME`); billable | Counting guardrail blocks or errors you already log |
| **Vertex AI model observability dashboard** | A prebuilt dashboard for managed model endpoints: queries per second, token throughput, first-token latency, error rate | The *model's* health, which is separate from your agent's |

> **Common trap:** Reading the Vertex model dashboard as agent health. It covers direct API calls to the model, not your agent's logic. A slow tool, a loop, or a guardrail timeout never shows there. Per-metric names under `aiplatform.googleapis.com/publisher/…` vary by release and were not confirmed in Google's documentation when this guide was written: open Metrics Explorer and type `aiplatform.googleapis.com/publisher` to see what your project exposes, rather than copying a name from a blog.

Cloud Monitoring alert policies can be metric-threshold, metric-absence, PromQL, forecast, log-based or SQL-based, and can notify by email, Slack and other channels. Design alerts on **symptoms users or finance feel**, each linked to a runbook.

| Alert | Condition (example thresholds, tune to your baseline) | Why this one |
| ----- | ----------------------------------------------------- | ------------ |
| Latency | p95 of `invoke_workflow` above your SLO for 15 minutes | Users are waiting |
| Errors | Error rate above 2% for 10 minutes | The system is failing |
| A tool is down | Tool-failure rate for one tool above 20% for 10 minutes | Names the dependency |
| Runaway loops | Mean model calls per run above 1.5× the baseline for 30 minutes | Cost and latency, caught before the bill |
| Cost per ticket | Rolling cost per resolved ticket above a ceiling | The business metric (§4) |
| Silence | No `invoke_workflow` spans for 15 minutes in business hours (metric-absence) | The agent is not running, and nobody is erroring about it |

> **Engineering takeaway:** Alert on the symptom, and put the diagnosis in the trace. "p95 latency high" pages a person; the trace (§2.3) tells them whether it is the model, a tool or a loop. An alert on every possible cause produces a pager nobody trusts.

---

## 4. AI economics: unit cost and total cost of ownership

```mermaid
flowchart TB
    SP["generate_content spans<br/>tokens per call"] --> AGG["Sum per ticket<br/>(conversation id)"]
    AGG --> PR["× configured prices<br/>(per million tokens)"]
    PR --> REQ["Cost per request"]
    REQ --> RES["÷ resolved tickets<br/>= cost per resolved ticket"]
    FIX["+ fixed costs:<br/>tuning, serving, eval,<br/>guardrails, people"] --> TCO["Total cost of ownership"]
    RES --> TCO

    style SP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AGG fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style REQ fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style RES fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style FIX fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style TCO fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

### 4.1 Unit costs: per request, per resolved ticket

| Unit | Formula | Answers | Misleads when |
| ---- | ------- | ------- | ------------- |
| **Cost per request** | `Σ (input × price_in + output × price_out) / 1e6` over the request's model calls | What does one agent run cost? | You count only the final answer's tokens, and forget the loop's earlier calls |
| **Cost per resolved ticket** | Total cost of all runs ÷ tickets resolved correctly | What does a *successful outcome* cost? | Failures and retries are dropped from the numerator |
| **Cost per 1,000 tickets** | 1,000 × cost per request | Budgeting at scale (the Module 7 and 10 unit) | Mixing models with different prices without saying so |

The second row is the one the use case asks for, and the difference from the first is the point. FinOps guidance for AI makes the same argument: measure cost **per successful outcome**, not per token or per call. A cheap model that fails 30% of the time and sends the case to a human has a lower cost per request and a higher cost per resolved ticket. Module 10's task-success is the denominator.

```text
cost per resolved ticket = (cost of ALL runs, including failures and retries) / (tickets resolved correctly)
```

> **Common trap:** Dropping the cost of runs that failed or were escalated. They consumed tokens and a human's time. Put every run in the numerator and count only successes in the denominator, then report the human-escalation rate beside it.

### 4.2 Computing it from spans

Because the session id is the ticket id (`gen_ai.conversation.id`), one pass over the leaf spans gives per-ticket and per-agent cost. Prices come from configuration (Module 10 §4.5), never from code.

```python
# service_desk_agent/cost.py: cost per agent from generate_content spans (guide §4.2)
import os
from collections import defaultdict

from opentelemetry.sdk.trace import ReadableSpan

PRICE = {  # USD per million tokens; load real prices from configuration
    "in": float(os.environ["PRICE_INPUT_PER_MTOK"]),
    "out": float(os.environ["PRICE_OUTPUT_PER_MTOK"]),
}


def span_cost(span: ReadableSpan) -> float:
    a = span.attributes or {}
    if a.get("gen_ai.operation.name") != "generate_content":
        return 0.0
    tin = a.get("gen_ai.usage.input_tokens", 0)
    tout = a.get("gen_ai.usage.output_tokens", 0)
    return (tin * PRICE["in"] + tout * PRICE["out"]) / 1_000_000


def cost_by_agent(spans: list[ReadableSpan]) -> dict[str, dict]:
    out: dict[str, dict] = defaultdict(lambda: {"calls": 0, "tin": 0, "tout": 0, "usd": 0.0})
    for s in spans:
        a = s.attributes or {}
        if a.get("gen_ai.operation.name") != "generate_content":
            continue
        row = out[a.get("gen_ai.agent.name", "?")]
        row["calls"] += 1
        row["tin"] += a.get("gen_ai.usage.input_tokens", 0)
        row["tout"] += a.get("gen_ai.usage.output_tokens", 0)
        row["usd"] += span_cost(s)
    return dict(out)
```

Run against the two-call trace of §2.1, with the environment prices set to 1.25 and 10.0 (illustrative), this returned (real output):

```text
{'service_desk': {'calls': 2, 'tin': 2700, 'tout': 150, 'usd': 0.004875}}
```

Check it by hand: 2,700 × 1.25 + 150 × 10 = 3,375 + 1,500 = 4,875 millionths of a dollar. Always hand-check the first report; a wrong attribute name returns zeros without an error.

Spans are one source. The other is a **plugin that meters at the call site**, which also sees two things the standard attribute pair does not break out: cached tokens and reasoning ("thinking") tokens. Module 2 §4.2 built `ContextMeter` for context sizing; this is the cost-side sibling.

```python
# service_desk_agent/ticket_meter.py: tokens per ticket and agent, including cached and reasoning tokens
from collections import defaultdict

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin


class TicketMeter(BasePlugin):
    def __init__(self) -> None:
        super().__init__(name="ticket_meter")
        self.rows = defaultdict(lambda: defaultdict(int))  # (ticket, agent) -> counters

    async def after_model_callback(self, *, callback_context: CallbackContext,
                                   llm_response: LlmResponse) -> LlmResponse | None:
        u = llm_response.usage_metadata
        if u:
            r = self.rows[(callback_context.session.id, callback_context.agent_name)]
            r["calls"] += 1
            r["in"] += u.prompt_token_count or 0
            r["cached"] += u.cached_content_token_count or 0
            r["out"] += u.candidates_token_count or 0
            r["thoughts"] += u.thoughts_token_count or 0
        return None
```

You attach it as `App(name=..., root_agent=..., plugins=[TicketMeter()])`, as Module 11 attached its guardrail. I ran it against the same scripted agent with the session created as `session_id="INC-2071"`, and the second scripted response reporting 1,000 cached tokens:

```text
{('INC-2071', 'service_desk'): {'calls': 2, 'in': 2700, 'cached': 1000, 'out': 150, 'thoughts': 0}}
```

`prompt_token_count` includes the cached tokens, which are billed at a lower rate (§5.3), so a faithful cost is `(in − cached) × price_in + cached × price_in × (1 − discount) + out × price_out`, with reasoning tokens counted as output. Thinking tokens are billed as output, which is why Module 7 §6.3 notes that output "includes reasoning tokens".

> **Outline vs current API:** The outline says "unit cost per request and per resolved ticket". ADK does not compute money, only tokens, and the model's `usage_metadata` carries `prompt_token_count`, `cached_content_token_count`, `candidates_token_count` and `thoughts_token_count`. You multiply by prices. Keep the price table in a file with its source and date (Module 7 §6.3 does), because prices differ by model and region and change.

### 4.3 Total cost of ownership

The token bill is the visible part. The numbers a platform team owns are larger.

| Cost | When it is paid | How to estimate | Where this course covers it |
| ---- | --------------- | --------------- | --------------------------- |
| **Inference** | Per request | Tokens × prices (§4.2) | This module |
| **Tuning** | Once per adapter or tuned model, again on every retrain | Training tokens × epochs × training price (Module 7 §6.3) | Module 7 |
| **Serving the tuned model** | Per request, with a tuned-endpoint surcharge in some regions | Module 7 §6.3 states the multiplier; check it before each estimate | Module 7 §6.5 |
| **Evaluation** | Every regression run, every judge call | Golden set size × cost per case (judge calls are model calls) | Module 10 |
| **Guardrails** | Per screened request | Model Armor or judge-call price × screened share (Module 11 §3.8) | Module 11 |
| **Observability** | Spans, logs and metrics volume | Stored and ingested volume; custom metrics are billable | §2, §3 |
| **People** | Review of escalations, on-call, retraining | Escalation rate × minutes × loaded cost | Module 9 §6 |

A tuned small model is worth its fixed costs only above a volume: if tuning plus evaluation costs `F` once, and the tuned model saves `s` per ticket against the prompted baseline, break-even is `F / s` tickets. Module 7 §6.3 gave the per-1,000-ticket figures; the break-even is one division. Do it before you commission the tuning job, and again when volume changes.

```python
# break-even volume for a tuned model (guide §4.3): all inputs are configuration, shown here with placeholders
def break_even_tickets(fixed_usd: float, base_per_ticket: float, tuned_per_ticket: float) -> float:
    saving = base_per_ticket - tuned_per_ticket
    if saving <= 0:
        return float("inf")   # the tuned model is not cheaper: no volume pays it back
    return fixed_usd / saving
```

> **Enterprise reality:** The finance partner's first question is the per-ticket number and their second is "compared to what?". Keep the pre-agent baseline (human handling cost per ticket, from the service desk's own data) in the report, so the agent's cost is compared with the alternative and not with zero.

---

## 5. Cost levers: routing, context budgets, caching, batch prediction and iteration caps

```mermaid
flowchart LR
    B["Baseline<br/>cost per ticket,<br/>M10 score"] --> L["Pull ONE lever"]
    L --> R["Re-run the golden set<br/>(Module 10 harness)"]
    R --> G{"Score within<br/>the margin?"}
    G -->|yes| K["Keep it,<br/>record the saving"]
    G -->|no| X["Revert,<br/>try a smaller change"]

    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style R fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style K fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style X fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### 5.1 The five levers, side by side

| Lever | What it changes | Typical effect | Quality risk | Latency effect | Section |
| ----- | --------------- | -------------- | ------------ | -------------- | ------- |
| **Model routing** | Cheap model for cheap steps, a stronger one for hard ones | Large (price ratios between tiers are large) | Medium: a mis-routed step fails | Usually faster | §5.2 |
| **Context budget** | Fewer input tokens per call | Medium to large on long loops | Medium: dropping needed facts | Faster | §5.3 |
| **Caching** | Pay less for a repeated prefix | Large when the prefix is big and stable | Low (same content) | Often faster | §5.4 |
| **Batch prediction** | Pay less for work that can wait | Up to 50% on eligible work | None (same model) | Much slower | §5.5 |
| **Iteration cap** | A ceiling on model calls per run | Small on average, large on the tail | Low to medium: can cut a run short | Caps the tail | §5.6 |

Use **one lever at a time** and re-run the golden set. If you pull three and quality drops, you do not know which did it. The lab asks for two levers (§8.4) so you practise the discipline twice.

To have numbers to reason with, here is the arithmetic for a *representative* ticket: six model calls, 6,000 input and 180 output tokens each, of which 4,500 input tokens are a static prefix (instructions, tool definitions, runbook excerpt). Prices are the **global** standard prices recorded in Module 7 §6.3 for `gemini-3.5-flash` (1.50 in / 9.00 out per million tokens) and `gemini-3.5-flash-lite` (0.30 / 2.50), and a 90% cached-token discount. Check the current Vertex AI pricing page before you reuse them; the page could not be re-fetched when this guide was written. I ran this arithmetic (real output; the *inputs* are illustrative, not a measurement of your system):

```text
baseline    $0.0637/ticket  ($63.72 per 1,000)
routing     $0.0302  (53% less)   # 4 of 6 calls to the lite model
caching     $0.0333  (48% less)   # first call writes, calls 2-6 read the 4,500-token prefix at 10%
iteration cap  $0.0659 vs $0.0728 uncapped  (9% less); mean calls 6.86 -> 6.21   # 1 ticket in 10 loops to 14 calls, cap at 8
routing + caching  $0.0132  (79% less)
```

The shape is what to take from it. Routing and caching each roughly halve this ticket; together they remove four-fifths; the iteration cap saves little on average because it only touches the tail, but that tail is what produces the surprising invoice and the slow p99. Whether quality survives is a separate measurement (§5.7).

### 5.2 Model routing, including tuned small models

Route by **step difficulty**, not by user. The Copilot's calls are not equal: classifying a ticket, extracting an ID or reformatting an answer are small-model work; diagnosing a cross-service incident or judging change risk may not be. Module 8 gave each specialist its own agent, and Module 7's `model_for(role)` already lets each role read its own model from the environment.

```python
# incident_team/settings.py (Module 9) already supports this: one model variable per role
#   AGENT_MODEL=<default model id>
#   KNOWLEDGE_MODEL=<cheaper model id>      # the Knowledge specialist moves down a tier
#   DIAGNOSTICS_MODEL=<tuned model id>      # a Module 7 tuned model plugs in here
from incident_team.settings import model_for

knowledge = LlmAgent(name="knowledge", model=model_for("KNOWLEDGE"), instruction="...")
```

Three routing designs, in rising complexity:

| Design | How | Choose when |
| ------ | --- | ----------- |
| **Static per specialist** | Each role has its own model (above) | You know which specialist is simple; start here |
| **Classifier first** | A small model labels the request (simple / hard) and picks the downstream model | Difficulty varies *within* a specialist |
| **Cascade with escalation** | Try the cheap model; escalate to the strong one on low confidence or a failed check | You have a reliable cheap check (schema, citation present, Module 10 faithfulness) |

A **tuned small model** (Module 7) is the extreme case of routing: a narrow task the small model has been taught well, at a price Module 7 §6.3 puts at a fraction of the prompted baseline. Its fixed cost goes in §4.3's break-even.

> **Common trap:** Routing on the cheap model's confidence when it has none. Models rate their own certainty poorly. Escalate on an **objective** check (a failed schema, a missing citation, a tool error, a Module 10 faithfulness score) and measure the escalation rate; if 60% of traffic escalates, the cascade costs more than the strong model alone.

### 5.3 Context budgets

Module 2 §4 built the budget: count tokens, trim tool output, compact history. In a loop the saving compounds, because every later call re-sends everything earlier calls left in the context. A tool that returns 6,000 tokens at step two is paid for again at steps three to six.

| Tactic | Mechanism | Where |
| ------ | --------- | ----- |
| Trim tool output to what the next step needs | `after_tool_callback` that keeps the answer fields | Module 2 §5.3 |
| Compact long histories | `events_compaction_config` on the `App` | Module 2 §8.2 |
| Move static material to the cached prefix | Keep instructions and tool definitions first and unchanging (§5.4) | This module |
| Retrieve less, rank better | Smaller top-k after re-ranking | Module 3 |

### 5.4 Caching

```mermaid
flowchart LR
    R1["Call 1<br/>static prefix +<br/>new turn"] -->|"prefix written"| C[("Cached prefix")]
    R2["Call 2<br/>same prefix +<br/>new turn"] -->|"prefix read<br/>at a discount"| C
    R3["Call 3<br/>same prefix +<br/>new turn"] -->|"prefix read"| C

    style R1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

Caching lets you stop paying full price for a prefix you send repeatedly. Gemini on Vertex AI offers two kinds, and one of them you already have.

| | **Implicit caching** | **Explicit caching** |
| - | -------------------- | -------------------- |
| Setup | None; on by default for all projects | You create a cache (or let ADK do it, below) |
| Discount on cached tokens | Higher on newer models: the docs state 95% (Gemini 4 and later), 90% (Gemini 3 and 2.5), 75% (Gemini 2 and earlier) | 90% (Gemini 3 and 2.5), 75% (Gemini 2 and earlier) |
| Minimum prefix | Model-dependent: 2,048 tokens for Gemini 2, 4,096 for most Gemini 3 and 4 models, with a higher minimum on some previews | 2,048 (Gemini 2), 4,096 (Gemini 3) |
| Lifetime | The prefix expires within 24 hours | 60 minutes by default, extendable |
| Extra charges | None | Storage charges while the cache exists; creation is billed at the input price |
| Gemini 4 family | Supported | Not listed as supported on the overview page |

The numbers come from the Vertex AI context caching overview, which also states that cache writes on Gemini 4 and later move to a surcharge from 12 January 2027. Read the current page for your model before you plan a saving; this is the part of the pricing most likely to change.

What this means in practice: **order your prompt for caching**. The cache matches a *prefix*, so the stable content (system instruction, tool definitions, the runbook excerpt) must come first and the changing content (this ticket, tool results) last. A timestamp or request id near the top of the instruction silently defeats caching.

For explicit caching in ADK, set a `ContextCacheConfig` on the **app**, not on an agent:

```python
# incident_team/app.py: enable ADK context caching for every LLM agent in the app
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App

app = App(
    name="enterprise_copilot",
    root_agent=root_agent,
    plugins=[guardrails, meter],
    context_cache_config=ContextCacheConfig(
        min_tokens=4096,        # skip caching below the model's minimum (default 0)
        ttl_seconds=1800,       # cache lifetime (default 1800)
        cache_intervals=10,     # reuse the cache for at most 10 invocations before refreshing
    ),
)
```

ADK documents this as experimental and for Gemini 2.0 and later. Caching begins on the **second** turn of a session at the earliest, because the first request has nothing to reuse, and it needs the cacheable prefix to reach the model's minimum, so a short single-turn ticket is not cached unless you seed a cache yourself. In the installed 2.15.1 the config class itself says it has no effect on a model without explicit caching support, such as Gemini 4, whose requests go out without an explicit cache. Prove it worked by reading `cached_content_token_count` in `usage_metadata` (the `TicketMeter` above records it). If it stays at zero, either the prefix is under the minimum, it changes between calls, or the model does not support it.

> **Common trap:** Assuming caching helped because you turned it on. Cached tokens are reported, so check them. A common cause of a zero is a per-request value (a timestamp, a session id, a retrieved passage) sitting inside the "static" instruction.

> **Production baseline:** Put the cache-hit ratio on the §3 dashboard: `cached / input` tokens per run. A drop after a prompt change is a regression that no quality metric will catch, and it shows up as cost.

### 5.5 Batch prediction

Some work does not need an answer now: nightly re-scoring of the golden set, judging yesterday's traffic (Module 10 §5), evaluating a candidate prompt, bulk classification of a backlog. Gemini **batch prediction** takes a file of requests from Cloud Storage or BigQuery and returns results asynchronously.

| Property | Batch prediction (as documented) |
| -------- | -------------------------------- |
| Price | 50% off the real-time price; with cached-token discounts it can stack on Gemini 3 and later, but not on 2.5 |
| Inputs | Cloud Storage (1 GB file limit) or BigQuery |
| Size | Up to 200,000 requests per job |
| Timing | Queued up to 72 hours; most jobs finish within 24 hours of starting; jobs still running after 24 hours are cancelled and you pay only for completed requests |
| Not available | Provisioned Throughput and explicit caching |

It is for **offline** work only. A user waiting on a ticket cannot wait up to a day. In this course the natural customers are Module 10's judge calls and large regression runs: the judge is a model call per case (Module 10 §5), and a nightly judge run on a thousand logged tickets is exactly the kind of work that can sit in a queue at half price.

### 5.6 Iteration caps

An agent loop terminates when the model says it is done. A model that does not say so keeps calling tools, and each call re-sends a growing context, so a looping run's cost grows faster than its length. A cap is a circuit breaker with two parts: a ceiling, and a defined behaviour when it is hit.

```python
# run the agent with a ceiling on model calls per run (ADK RunConfig)
from google.adk.agents.run_config import RunConfig

run_config = RunConfig(
    max_llm_calls=int(os.environ.get("MAX_LLM_CALLS", "8")),
    labels={"app": "copilot", "team": "service_desk"},   # for cost attribution (§6.3)
)
async def resolve(runner, user: str, ticket_id: str, message) -> None:
    async for event in runner.run_async(user_id=user, session_id=ticket_id,
                                        new_message=message, run_config=run_config):
        ...
```

ADK documents `max_llm_calls` as "a limit on the total number of llm calls for a given run", which can also be set with the `ADK_MAX_LLM_CALLS` environment variable. I ran an agent with this `RunConfig` (and the labels) to confirm the call accepts both; I did not run a looping agent into the ceiling, so check in your own run what error the cap raises and handle it.

Choose the number from the **distribution**, not a guess. From the §3 `calls_per_run` metric (or the golden-set run), take the p95 of calls for tickets that were resolved correctly, and set the cap a little above it. A cap below that p95 truncates good runs, and a quality drop on the golden set will show it.

| When the cap is hit | Behaviour | Why |
| ------------------- | --------- | --- |
| Return a partial result with the evidence found so far | Marked incomplete, never presented as final | The user gets something, and a person finishes it |
| Escalate to a human with the trace id | Module 9 §6 handoff | The case was harder than the agent's budget |
| Retry on a stronger model once | Only if the loop was a model failure, not a tool failure | Bounded: one retry, then escalate |

> **Common trap:** A cap with no behaviour. A run killed at the ceiling with an exception, shown to the user as "something went wrong", is a worse outcome than the loop it prevented. Decide what the user sees before you ship the number.

### 5.7 Proving the saving against quality

Every lever is judged on two numbers, with the Module 10 gate: cost per resolved ticket down by a stated amount, and the Module 10 scorecard within a margin you chose **before** the run. Run the golden set twice (before and after), paired by case, and take the paired difference with an interval, as Module 10 §6 does. Module 10's swap gate generalises directly: the "candidate" is now the same system with a lever pulled.

| Check | Rule (set your own margin, in writing, in advance) | Evidence |
| ----- | -------------------------------------------------- | -------- |
| Quality held | Success, trajectory and routing within the margin, **per specialist** | Module 10 scorecard, paired intervals |
| Safety held | The Module 11 red-team results do not get worse; guardrail block rate unchanged | Module 11 §4.4 |
| Saving real | Cost per resolved ticket lower by more than its interval | Span-derived report (§4.2) |
| Latency not worse | p95 not worse (a cascade can raise it) | §3 percentiles |

> **Engineering takeaway:** A cost lever that has not been through the gate is a guess. Routing to a cheaper model is the lever most likely to pass a cost check and fail a quality check, which is exactly why Module 10's per-specialist table matters: the saving appears in the "ALL" row and the damage hides in one specialist.

---

## 6. FinOps for AI: pricing models, budgets, alerts and attribution

```mermaid
flowchart LR
    T["Tag every request<br/>(labels)"] --> B["Billing export<br/>by label"]
    B --> S["Showback:<br/>who spent what"]
    S --> BG["Budgets and alerts"]
    BG --> A["Act: levers (§5),<br/>capacity (§6.1)"]
    A --> T

    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style BG fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style A fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

FinOps is the practice of making cloud spend a shared, measured, owned quantity. For AI the FinOps Foundation's guidance stresses three habits that match this module: allocate spend before you optimise it, pick the least expensive model that meets the quality bar (which is §5.7 again), and measure cost per successful outcome (§4.1). Start with showback (show each team its spend) before chargeback (bill it).

### 6.1 Pay-as-you-go vs provisioned throughput

| | **Pay-as-you-go (standard)** | **Provisioned Throughput** |
| - | ---------------------------- | -------------------------- |
| Billing | Per token, as used | A fixed-cost, fixed-term subscription for reserved throughput per model and location |
| Capacity | Shared; subject to dynamic shared quota | Reserved for you |
| When a spike hits | You may get `429` (temporary contention) | Within your reserved throughput, steady |
| Cost shape | Scales to zero with traffic | You pay whether or not you use it |
| Labels reach billing | Yes (§6.3) | No: request labels are silently ignored |
| Fits | Spiky, early, unpredictable load | Steady, high-volume, latency-sensitive production load |

With pay-as-you-go, Vertex AI uses **dynamic shared quota**: each organisation has a prioritised tokens-per-minute threshold that scales with its rolling 30-day spend, applied per model, and a `429` means temporary contention, not a hard limit you have exhausted. Google's guidance is to retry with exponential backoff, smooth your traffic, and prefer the `global` endpoint (lowest chance of a `429`), then multi-region, then a single region (highest). If that is not steady enough, the documented options are Priority pay-as-you-go and Provisioned Throughput.

ADK exposes a `service_tier` setting on `RunConfig` (the installed 2.15.1 accepts `standard`, `flex` and `priority`) and the response's `traffic_type` records what the request was billed as. What each tier costs is a pricing-page fact that this guide could not re-fetch, so read the page before you use one, and log `traffic_type` so the bill is explainable.

The decision is arithmetic, and §4 provides the inputs: compute the pay-as-you-go cost of your steady **baseline** load, compare it with the Provisioned Throughput subscription for that throughput, and provision only the baseline. Leave the peaks on pay-as-you-go with retries. Buying capacity for the peak means paying for it all month.

> **Enterprise reality:** A `429` is a capacity signal and a design input, not just an error. Count it (§3.1), retry with backoff, and decide per workload whether it can wait (batch, §5.5), must be steady (provisioned) or can degrade (a cheaper model).

### 6.2 Budgets and alerts

Cloud Billing budgets send alerts at thresholds of your budget (the defaults are 50%, 90% and 100%, on actual or forecast spend), by email and to Pub/Sub for programmatic actions. Two facts matter most:

- **A budget does not cap spend.** It only notifies. If you need a hard stop, a Pub/Sub-triggered function must act on the message (for example, to switch the agent to a cheaper route or disable a feature), and you must test that path.
- **Alerts lag.** Billing data arrives hours late, so a budget alert is a guard against a bad month, not against a bad hour. The hour-scale protection is §3's cost-per-ticket and calls-per-run alerts, and the iteration cap.

Label scoping for budgets works only on billing-account-level budgets, with one label key and value per budget, so plan the label scheme before you plan the budgets.

### 6.3 Cost attribution with labels

Labels turn one invoice into one line per team, feature and environment. On Vertex AI, a request's `labels` field flows to Cloud Billing (and to the inference request metadata log). In the Python SDK it is part of the generation config, and ADK's `RunConfig` accepts `labels` too, as in §5.6.

```python
# labels on a model request (google-genai): reach Cloud Billing on pay-as-you-go
from google.genai import types

config = types.GenerateContentConfig(
    labels={"app": "enterprise_copilot", "team": "service_desk", "env": "prod", "feature": "triage"},
)
```

| Rule | Detail |
| ---- | ------ |
| Allowed content | Keys 1–63 characters; values up to 63; lowercase letters, digits, underscores and dashes |
| Limits | Up to 64 labels per call for Google models; up to 1,000 unique values per key |
| Where they appear | Billing (pay-as-you-go only) and the request metadata log; header-based labels reach the log only |
| What to avoid | High-cardinality values (a ticket id as a label) and anything sensitive: labels are visible in billing and logs |
| Provisioned Throughput | Request labels are silently ignored: attribute that spend another way (by endpoint, or from your own spans) |

Labels attribute **spend to a team or feature**. They are the wrong tool for per-ticket cost, because a ticket id is high-cardinality: that comes from your spans (§4.2). The two answer different questions: finance asks "which team spent this", the service desk asks "what does a ticket cost".

> **Common trap:** Introducing labels after the spend. Labels apply to requests made from the moment you add them, and billing data takes a day or more to show them. Add the label scheme on day one of the Solution Build, and agree it with whoever owns the cloud budget.

---

## 7. Stretch: semantic caching and LangSmith / Langfuse

### 7.1 Semantic caching

Prefix caching (§5.4) reuses the *same text*. A **semantic cache** reuses an *answer* when a new request means the same as an old one: embed the question, search a vector store for a near neighbour, and return the stored answer if the similarity clears a threshold. Many service-desk questions repeat ("how do I reset my VPN profile?"), so the hit rate can be high.

```mermaid
flowchart TB
    Q["New request"] --> E["Embed"]
    E --> S{"Near neighbour<br/>above threshold?"}
    S -->|hit| H["Return stored answer<br/>(no model call)"]
    S -->|miss| M["Run the agent"]
    M --> W["Store question,<br/>answer, scope"]
    W --> R["Return answer"]

    style Q fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style E fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style W fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style R fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

It is not a Gemini feature: you build it from a vector store you already know (Module 3's PostgreSQL with pgvector fits, and Google's Memorystore documents "LLM cache" among the uses of its vector search). The risks are the reason it is a stretch topic.

| Risk | Why | Mitigation |
| ---- | --- | ---------- |
| **Wrong answer served confidently** | "Restart payments-api" and "do not restart payments-api" embed close together | Raise the threshold; cache only low-risk read-only intents; measure the false-hit rate on the golden set |
| **Leaking across users or tenants** | One user's answer, containing their ticket data, served to another | Key the cache by the access scope (tenant, role); never cache answers built from private tickets |
| **Stale answers** | The runbook changed after the answer was stored | Expire entries; invalidate when the source article changes |
| **Cache poisoning** | An attacker plants an answer that is then served to others (Module 11 §2) | Write to the cache only from screened, validated answers |
| **Quality blind spot** | Hits skip the agent, so the scorecard never sees them | Evaluate the cache hits too; sample and judge them |

Treat it as a lever (§5.7): enable it for one intent class, run the golden set with the repeated questions added, and check the false-hit rate before you claim the saving.

### 7.2 LangSmith and Langfuse as tracing alternatives

If your organisation already runs an LLM-observability product, ADK can feed it instead of (or as well as) Cloud Trace. Both of these are third-party services: check data-residency and the contract before sending prompts to them (§2.4).

| | **Langfuse** | **LangSmith** |
| - | ------------ | ------------- |
| Hook-up for ADK | Install `langfuse`, `google-adk` 2.x and `openinference-instrumentation-google-adk`; call `GoogleADKInstrumentor().instrument()` | `pip install "langsmith[google-adk]"`; call `configure_google_adk()` once, before you create agents |
| Configuration | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT` (and optional agent id and environment) |
| What you gain | Trace UI, prompt management, evaluation datasets | Trace UI, datasets and evaluation, and the tie to LangGraph (Module 4) |
| What you give up | Another system to secure and pay for | The same |

The lab keeps to OpenTelemetry and Cloud Trace because the spans are the same either way, and the cost report of §4.2 reads them from any exporter.

---

## 8. Hands-on lab: trace the Copilot, find the tokens, cut the cost

> **Status:** `labs/module-12/` does not exist yet. This section is a **preview** built from the outline's lab bullet and the previous modules' labs. When the labs are written they become the runtime companion, and the file names, minutes and expected outputs here should be reconciled with them.

The outline's lab is one bullet: *trace the Solution Build into Cloud Trace, find where the tokens go, apply two cost levers and prove the saving against quality.* The suggested structure follows it.

| Lab | Title | Covers | Time |
| --- | ----- | ------ | ---- |
| 01 | Trace the Solution Build | H1: spans, Cloud Trace (or the in-memory exporter), ops metrics | 30 min |
| 02 | Where the tokens go: the cost-per-ticket report | H2: cost by agent and by ticket from spans | 30 min |
| 03 | Two levers, proved against quality | H3: apply two of §5, re-run the Module 10 harness, compare | 40 min |
| — | Concept input | §2 to §6 walk-through | 20 min |

### 8.1 Planned layout

```text
labs/module-12/
├── README.md
├── lab-01-trace-the-solution-build.md
├── lab-02-where-the-tokens-go.md
├── lab-03-two-levers-proved.md
├── telemetry.py              # init_telemetry(): Cloud Trace, or an in-memory exporter offline
├── cost.py                   # span_cost, cost_by_agent (§4.2)
├── ticket_meter.py           # TicketMeter plugin (§4.2)
├── opsmetrics.py             # percentiles and rates (§3.1)
├── levers.py                 # routing, caching, cap: switches read from the environment
├── data/pricing.json         # prices with source and date (Module 7 and 10 pattern)
├── outputs/                  # trace dump, cost report, before/after scorecards
└── notebooks/, solutions/    # starter and solution notebooks, as in earlier modules
```

The offline path matters, as it did in Modules 9 to 11: the lab must run without a Google Cloud project, using the in-memory exporter and the Module 10 simulator for the run data, and switch to real traces and the live team when credentials exist. Keep that switch in `telemetry.py`.

### 8.2 H1 — Trace the Solution Build (30 min)

1. Call `init_telemetry()` (§2.2) before the Module 9 team runs. Online, it exports to Cloud Trace; offline, it keeps spans in memory.
2. Run three tickets from the Module 10 golden set. Create each session with the ticket id as the `session_id`.
3. In the Trace Explorer (or by printing the in-memory spans), find, for one ticket: the root span, each specialist's `invoke_agent`, every `generate_content` with its token counts, and the slowest `execute_tool`. Confirm the tree matches the team's structure (§2.3).
4. Compute `ops_summary` (§3.1) over the run records, and write down one alert from §3.2 that the numbers justify.
5. Check what the trace holds: is prompt content in the spans? Find the setting (§2.4) that controls it.

### 8.3 H2 — Where the tokens go (30 min)

1. Attach `TicketMeter` (§4.2) to the `App`. Run the full golden set, or the Module 10 simulator's records offline.
2. Produce `cost_by_agent` and a per-ticket table: calls, input and output tokens, cached tokens, cost.
3. Answer in the report: which specialist is the largest cost? Which tickets are the top 10% by cost, and what do their traces have in common (§2.3)? What share of input tokens is the static prefix?
4. Compute cost per resolved ticket (§4.1), with the escalation rate beside it, and the break-even volume for a tuned small model (§4.3).

### 8.4 H3 — Two levers, proved against quality (40 min)

1. Pick two levers from §5 that the H2 data justifies. A common pair is routing one specialist to a cheaper model, and an iteration cap set from the p95 of calls for resolved tickets. Keep the **switches in the environment** so a run is reproducible from its `.env`.
2. Run the golden set once per configuration: baseline, lever A, lever B (and, if you want, A + B). Keep the Module 11 guardrails on in all of them.
3. Compare each with the baseline using the Module 10 paired scorecard and the cost report. Apply the gate (§5.7) with a margin you wrote down before the run.
4. Decide, per lever: keep, revert, or shrink the change. Record the decision with the numbers.

### 8.5 What you should observe

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| The trace is a tree: workflow → agent → model call and tool call | Spans and parentage | §2.1 |
| Input tokens grow at each step of a run | Context accumulation re-sent every call | §5.3, Module 2 §4 |
| Cost concentrates in a few specialists and a few tickets | Skewed cost distribution | §4.2, §5.6 |
| `cached_content_token_count` is zero until you fix the prompt order | Prefix caching needs a stable prefix | §5.4 |
| Routing saves money but one specialist's score slips | Per-specialist quality gate | §5.2, §5.7, Module 10 §6.4 |
| The iteration cap trims the tail, not the mean | Caps are circuit breakers | §5.6 |
| A saving that looked good fails the quality margin | Cost is only half of the decision | §5.7 |
| Guardrails show up as a share of latency and cost | Cost of safety | §2.4, Module 11 §3.8 |

### 8.6 Solution Build: traced runs and the cost-per-ticket report (template)

| Item | What to produce | Status |
| ---- | --------------- | ------ |
| Telemetry initialisation, tested with the in-memory exporter | `telemetry.py` and a passing test | |
| One annotated trace of a multi-agent ticket | Screenshot or span dump with the tree explained | |
| Ops metrics: p50, p95, error rate, tool-failure rate, calls per run | Table per specialist | |
| Two alerts, with thresholds and a runbook line each | Alert definitions | |
| Cost-per-ticket report: by agent, by ticket, per resolved ticket, with prices and their source | `outputs/cost_report.md` | |
| Two levers: before and after cost, before and after Module 10 scorecard, decision | Comparison table | |
| Label scheme and a budget proposal | One page | |

### 8.7 Validation scope for this preview

Everything in this guide that I could run locally I ran, in the course environment (`google-adk` 2.15.1, Python 3.13). What was **not** executed, so you should treat it as unverified until the labs run it:

| Item | Status |
| ---- | ------ |
| Span names, attributes and the `cost_by_agent` output (§2.1, §4.2) | **Run**, against an agent with a scripted stand-in model and an in-memory exporter |
| `TicketMeter` and `RunConfig(max_llm_calls=…, labels=…)` (§4.2, §5.6) | **Run**, against the same agent; the call limit was not driven into its ceiling |
| The lever arithmetic (§5.1) | **Run**; the inputs are illustrative, and the prices are those recorded in Module 7 §6.3, not re-verified |
| Export to Cloud Trace (`--otel_to_cloud`, `get_gcp_exporters`) | Not run: needs a project and credentials; flags and function names were checked against the installed package and the ADK documentation |
| `ContextCacheConfig` in an `App` | Not run live: the fields were checked against the installed class; the cache-hit behaviour is from ADK and Vertex AI documentation |
| Labels reaching billing, budgets, alerts, Provisioned Throughput | Documentation only |
| Real token counts and real prices | Not measured: every dollar figure in this guide is illustrative |

---

## 9. Bridging to the rest of the course

| Question this module raises | Answered in |
| --------------------------- | ----------- |
| How do I make sure a prompt change does not undo the cost saving, or the quality? | Module 13 — a CI evaluation gate that fails the build on a score or cost regression |
| Where does the traced agent run, and with which identity? | Module 13 — Agent Engine and Cloud Run, service accounts, Secret Manager |
| How do I watch quality in production, not only on the golden set? | Module 13 — drift monitoring and online evaluation on sampled traffic (this module's spans are the data) |
| How do I roll out a cheaper route safely? | Module 13 — canary and shadow rollout, rollback |
| What did we learn about what costs the most? | Wrap-up — lessons learned and adoption roadmap |

```mermaid
flowchart LR
    M["Module 12:<br/>trace and price<br/>the agent"] --> NEXT["Module 13:<br/>deploy behind<br/>an eval gate"]
    NEXT --> LATER["Wrap-up:<br/>lessons and<br/>roadmap"]
    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LATER fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **Trace the run, not just the call:** an agent is a tree of model and tool calls; ADK emits it as OpenTelemetry spans (`invoke_agent`, `generate_content`, `execute_tool`), and the tree is where you diagnose loops, slow tools and mis-routing.
2. **Tokens live on the leaf spans:** `generate_content` carries input and output token counts; sum those for cost, and do not sum the parent spans, which double-count nested workflows.
3. **The session id is the join key:** create sessions with the ticket id and every span of a ticket is findable; per-ticket cost comes from spans, per-team cost from labels.
4. **Traces are a data store:** prompts contain PII and secrets, so keep content capture off in production, redact before recording, and control who can read traces.
5. **Alert on symptoms:** latency, error rate, a failing tool, runaway loops and cost per ticket; use the trace to find the cause.
6. **Cost per resolved ticket is the unit that matters:** count every run, failures and escalations included, and divide by tickets resolved correctly; the cheaper model that fails more costs more per outcome.
7. **Count the whole bill:** tuning, serving, evaluation, guardrails, observability and people sit beside inference, and a tuned model pays back only above a break-even volume.
8. **Pull one lever at a time and gate it:** routing, context budgets, caching, batch and iteration caps each have a quality risk; the Module 10 scorecard, per specialist, with a margin set in advance, decides what stays.
9. **Order the prompt for the cache and check the hit:** stable content first, changing content last, and read `cached_content_token_count` to prove the saving.
10. **Budgets notify, they do not cap:** use labels for attribution, provision only the steady baseline, leave peaks on pay-as-you-go with backoff, and put the hour-scale protection in your own alerts and iteration caps.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **Observability** | Being able to explain a system's behaviour from its outputs: traces, metrics and logs |
| **Trace** | The record of one request as a tree of timed spans |
| **Span** | One timed operation in a trace, with attributes and a parent |
| **OpenTelemetry (OTel)** | The vendor-neutral standard and SDKs for emitting traces, metrics and logs |
| **OTLP** | The OpenTelemetry protocol for sending telemetry to a backend |
| **GenAI semantic conventions** | OpenTelemetry's naming for model, agent and tool spans and attributes (`gen_ai.*`); currently "Development" stability |
| **`invoke_agent` / `invoke_workflow`** | ADK spans for one agent's turn and for the whole request |
| **`generate_content`** | The span for one model call; carries `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens` |
| **`execute_tool`** | The span for one tool call |
| **Cloud Trace** | Google Cloud's trace store and explorer; keeps spans for 30 days; fed through the Telemetry API |
| **Telemetry API** | Google Cloud's OTLP ingestion endpoint (`telemetry.googleapis.com`) |
| **Percentile latency (p50, p95)** | The time that 50% or 95% of requests beat; the tail users feel |
| **Tool-failure rate** | Failed tool calls divided by tool calls, per tool |
| **Alert policy** | A Cloud Monitoring rule that notifies when a metric, log or query condition holds |
| **Log-based metric** | A metric defined over log entries |
| **Cost per request** | Dollars for all model calls of one run |
| **Cost per resolved ticket** | Cost of all runs divided by tickets resolved correctly |
| **Total cost of ownership (TCO)** | Inference plus tuning, serving, evaluation, guardrails, observability and people |
| **Break-even volume** | Fixed cost divided by the per-ticket saving; the volume at which a tuned model pays back |
| **Model routing** | Sending each step to the cheapest model that handles it well |
| **Cascade** | Try a cheap model first and escalate on an objective check |
| **Context budget** | A cap on the input tokens a step may carry (Module 2) |
| **Implicit / explicit caching** | Automatic prefix reuse, and a cache you create, each billing cached tokens at a discount |
| **Cached prefix** | The stable leading part of a prompt that a cache can match |
| **Batch prediction** | Asynchronous bulk inference from Cloud Storage or BigQuery at a discount |
| **Iteration cap** | A ceiling on model calls per run (`max_llm_calls` in ADK) |
| **Provisioned Throughput** | A fixed-cost, fixed-term reservation of model throughput |
| **Dynamic shared quota** | Shared pay-as-you-go capacity; `429` means temporary contention |
| **Label** | A key and value on a request that flows to billing for cost attribution |
| **Showback / chargeback** | Showing teams their spend, then billing it to them |
| **Semantic cache** | Reusing a stored answer when a new request is close in embedding space |

---

## 12. References

**Agent Development Kit**

- Observability overview — <https://adk.dev/observability/>
- Traces — <https://adk.dev/observability/traces/>
- Metrics — <https://adk.dev/observability/metrics/>
- Cloud Trace integration — <https://adk.dev/integrations/cloud-trace/>
- Context caching — <https://adk.dev/context/caching/>

**OpenTelemetry**

- GenAI semantic conventions (repository) — <https://github.com/open-telemetry/semantic-conventions-genai>
- GenAI agent spans — <https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-agent-spans.md>
- GenAI metrics — <https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-metrics.md>

**Google Cloud: observability**

- Cloud Trace overview — <https://docs.cloud.google.com/trace/docs/overview>
- Cloud Trace IAM — <https://docs.cloud.google.com/trace/docs/iam>
- Telemetry API overview — <https://docs.cloud.google.com/stackdriver/docs/reference/telemetry/overview>
- OTLP ingestion overview — <https://docs.cloud.google.com/stackdriver/docs/otlp/overview>
- Alerting overview — <https://docs.cloud.google.com/monitoring/alerts>
- Custom metrics — <https://docs.cloud.google.com/monitoring/custom-metrics>
- Log-based metrics — <https://docs.cloud.google.com/logging/docs/logs-based-metrics>
- Vertex AI model observability — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-observability>

**Google Cloud: cost and capacity**

- Context caching overview — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/context-cache/context-cache-overview>
- Batch prediction with Gemini — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/batch-prediction-gemini>
- Provisioned Throughput overview — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/provisioned-throughput/overview>
- Dynamic shared quota — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/dynamic-shared-quota>
- Add labels to API calls — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/add-labels-to-api-calls>
- Cloud Billing budgets — <https://docs.cloud.google.com/billing/docs/how-to/budgets>
- Memorystore vector search (LLM cache use case) — <https://docs.cloud.google.com/memorystore/docs/valkey/about-vector-search>

**FinOps**

- FinOps for AI overview — <https://www.finops.org/wg/finops-for-ai-overview/>

**Third-party tracing**

- Langfuse: Google ADK integration — <https://langfuse.com/integrations/frameworks/google-adk>
- LangSmith: trace Google ADK — <https://docs.langchain.com/langsmith/trace-with-google-adk>

---

> **Next module:** _Module 13 — Production Deployment & AgentOps_, which deploys the incident team to Vertex AI Agent Engine and the MCP server to Cloud Run, wires a CI pipeline with an evaluation gate that blocks a regressed prompt, and covers safe releases, service accounts, Secret Manager, quotas, drift monitoring and feedback loops.
