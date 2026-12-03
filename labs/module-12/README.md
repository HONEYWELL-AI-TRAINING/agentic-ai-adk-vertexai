# Module 12 Labs — Observability, AI Economics & Cost Engineering

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 4 — Secure, Operate & Ship (Modules 11–13)
> **Companion guide:** [`guides/module-12-observability-ai-economics-cost-engineering.md`](../../guides/module-12-observability-ai-economics-cost-engineering.md)
> **Module objective:** Operate agentic applications you can see into and afford to run: trace every run, measure operational health, report the cost of each resolved ticket, and cut that cost with levers whose effect on quality you prove against the Module 10 scorecard.

The Service Desk agents now run for real people, and a finance partner asks the first-month question: *what does each resolved
ticket cost?* You answer it from traces, not from the invoice. These labs observe **two realistic use cases** with
[Langfuse Cloud](https://langfuse.com): the **Incident Response Team** (Module 9's supervisor over three specialists, the
expensive, many-step one) and the **Service Desk Copilot** (Module 11's guarded desk agent, the cheap, high-volume one). You trace
one run as a tree, generate a day of traffic that fills a real dashboard, find where the tokens go, and pull two cost levers
that you prove against quality. Do them in order; each lab also runs on its own.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Trace the Solution Build into Langfuse](lab-01-trace-the-solution-build.md) | Beginner → Intermediate | 30 min | H1 | Connect ADK's spans to Langfuse, read a trace as a tree, put user, session and release on every span, alert on tool failures, keep personal data out of traces |
| 02 | [Where the tokens go: the cost-per-ticket report](lab-02-where-the-tokens-go.md) | Intermediate | 30 min | H2 | Generate a day of traffic, cost by agent and model from leaf spans, top 10% of tickets, the input staircase, cost per resolved ticket, break-even, a Langfuse dashboard |
| 03 | [Two levers, proved against quality](lab-03-two-levers-proved.md) | Intermediate → Advanced | 40 min | H3 | Write the margin first, route a specialist to a cheaper model, put an answer cache in front of the desk, gate each lever, compare releases in Langfuse |

Estimated total: **about 1 h 40 min**, matching the guide's 30 / 30 / 40 minutes of hands-on, plus the guide's 20-minute concept
input (§2 to §6) which the trainer gives before Lab 01. Lab 03 Part 5's iteration-cap step is optional.

> **If pacing slips:** Lab 02 Part 4 (the staircase) becomes reading; its check cell takes a minute. Lab 03 Part 5 (the cap) is
> already optional. Do **not** skip Lab 03 Parts 1 and 4: writing the margin before the run, and letting a gate overrule a
> tempting saving, are the module's proof.

| Guide hands-on (§8) | Where |
| ------------------- | ----- |
| H1 Trace the Solution Build into Cloud Trace (30 min): spans, operational metrics, one alert, what the trace holds | Lab 01 Parts 1–5 |
| H2 Where the tokens go; the cost-per-ticket report (30 min) | Lab 02 Parts 1–5 |
| H3 Two levers, proved against quality (40 min) | Lab 03 Parts 1–5 |

> **Why Langfuse and not Cloud Trace?** The guide (§2.2, §7.2) sends the same OpenTelemetry spans to Cloud Trace or to any OTLP
> backend. These labs use Langfuse Cloud because it adds what a cost and quality review needs on top of traces: sessions, users,
> model cost, scores and dashboards. The spans are the same either way; `telemetry.py` is the only file that knows where they go.

---

## Demo it in five minutes

Every lab has a matching scene. Run-book: [`DEMO.md`](DEMO.md). Everything works offline; with Langfuse keys, keep the browser beside the terminal.

```bash
# (instructor) - from labs/module-12, course venv active; AGENT_MODEL=offline-stand-in forces the offline run
python demo.py trace         # one incident as a tree: tokens, dollars, the slowest tool
python demo.py traffic       # 100 runs over both use cases, then the dashboard as a table
python demo.py levers        # baseline vs two levers on the golden set, and the gate's verdicts
python run_traffic.py --variants all    # pre-warm Langfuse for a class: every variant, about 3 minutes
```

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Python 3.12 or 3.13 and the course venv | `python --version` | See [`labs/setup/README.md`](../setup/README.md) |
| Course packages | `python labs/setup/check_env.py` | **Module 12 adds one pin**: `opentelemetry-exporter-otlp-proto-http==1.45.2`; run `pip install -r labs/setup/requirements.txt` |
| A Langfuse Cloud project *(optional)* | `check_env.py` shows ✅ `LANGFUSE_*` | Free tier is enough. Without keys the labs keep spans locally, every check cell passes, and you lose only the browser view |
| `.env` at the repo root, with a Gemini API key or ADC *(optional)* | `check_env.py --ping` | Without it the labs use the offline stand-ins and print a note |
| Modules 9 and 11 code in place | `ls labs/module-09/incident_team labs/module-11/desk` | Imported, not copied: this module observes them without changing them |

---

## Lab environment

Everything runs on your machine. The agents are the real Module 9 team and Module 11 desk agent under ADK; their model is Gemini, or
the offline stand-ins. The only network traffic is to your Langfuse host, and only when keys are set.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>demo.py · run_traffic.py"] --> RN["observability/runs.py<br/>one trace per run"]
    RN --> TM["Module 9 team<br/>(ADK, 4 agents)"]
    RN --> DK["Module 11 desk agent<br/>(ADK, guardrail plugin)"]
    TM --> M["Gemini (AGENT_MODEL)"]
    DK --> M
    TM -.->|"offline"| SIM["Scripted stand-ins<br/>sims.py"]
    DK -.->|"offline"| SIM
    TM --> SP["OpenTelemetry spans"]
    DK --> SP
    SP --> TL["telemetry.py<br/>identity · type · cost · masking"]
    TL --> ST["Local span store<br/>cost · ops metrics · dashboard.py"]
    TL --> LF["Langfuse Cloud<br/>traces · sessions · users · dashboards"]
    RN --> SC["scores.py<br/>resolved · answer_ok · cost"]
    SC --> LF

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RN fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style TM fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style DK fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style M fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style SIM fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style SP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TL fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style ST fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style LF fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SC fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `notebooks/` · `solutions/` | One starter and one solution notebook per lab; every check cell is identical in both | You complete the `TODO`s; reference given |
| `observability/telemetry.py` | `init_telemetry()`: tracer provider, local store, Langfuse OTLP exporter, identity propagation, enrichment, masking | Given (guide §2.2, §2.4) |
| `observability/plugin.py` | `TraceContentPlugin`: inputs and outputs on spans, masked, switchable | Given |
| `observability/runs.py` | `run_incident`, `run_desk`: one root span per run, identity, scores, a `RunRecord` | Given |
| `observability/cost.py` · `opsmetrics.py` | Cost from leaf spans, break-even, percentiles, failure rates | Given (guide §3.1, §4.2) |
| `observability/levers.py` | `Config` (a reproducible configuration), the routing switches, `AnswerCache`, the cap | Given (guide §5, §7.1) |
| `observability/traffic.py` · `faults.py` | A seeded stream of traffic, and slow or failing tools | Given |
| `observability/sims.py` | The stand-in models, with latency, tokens and a deliberately weaker cheap tier | Given (lab infrastructure) |
| `observability/scores.py` · `dashboard.py` | Scores to Langfuse by REST; the local dashboard that mirrors it | Given |
| `data/` | `pricing.json` (illustrative, with source and date), the two case files, `make_cases.py` | Given |
| `templates/` | Cost report, alert runbook, Langfuse dashboard spec, label scheme and budget, lever decision record | You fill them |
| `demo.py` · `run_traffic.py` · `test_observability.py` | Demo console, traffic generator and pre-warm, unit tests | Given |
| `outputs/` (git-ignored) | `cost_report.md`, `margin.json`, `decisions.md`, `runs.jsonl`, `dashboard.md` | The labs |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `LANGFUSE_PUBLIC_KEY` · `LANGFUSE_SECRET_KEY` · `LANGFUSE_BASE_URL` | repo-root `.env` *(optional)* | Traces (OTLP) and scores (REST). Same project and region for both keys |
| `LANGFUSE_TRACING_ENVIRONMENT` | `.env` *(optional)* | The Langfuse environment of every trace (default `lab`) |
| `CAPTURE_CONTENT` | `.env` or environment | `0` keeps prompts and tool results out of spans (Lab 01 Part 5) |
| `AGENT_MODEL` · `DESK_MODEL` | `.env` | The team's and the desk's model. `offline-stand-in` forces the offline run |
| `ROUTE_MODEL` | `.env` *(live runs)* | The cheaper model a routing lever moves a specialist to; add its prices to `data/pricing.json` |
| `PRICE_INPUT_PER_MTOK` · `PRICE_OUTPUT_PER_MTOK` | `.env` | Prices for a model that `data/pricing.json` does not list |
| `SIM_LATENCY` | environment *(offline)* | Seconds of simulated latency per model call (`0` is instant) |

### Everyday commands

```bash
# (terminal) - from the repo root
source .venv/bin/activate
python labs/setup/check_env.py
jupyter lab labs/module-12/notebooks/        # or open the folder in VS Code

# (terminal) - from labs/module-12
python demo.py show                          # the whole story, no prompts (about 3 minutes offline)
python run_traffic.py --quick                # 30 runs, a smoke test of telemetry and Langfuse
python test_observability.py                 # unit tests for telemetry, cost, cache and metrics
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the instructor only (the demo console, the pre-warm).

> **About the offline stand-ins.** They are scripted rule-followers, not models. Offline, token counts are estimates, latencies are
> simulated, the "cheaper" model is *scripted to be worse* in one specific way, and user feedback is simulated. What the offline
> run proves is the **method and the plumbing**: spans, identity, cost arithmetic, paired comparison, the gate. Every number is
> illustrative. Set `AGENT_MODEL` to a Gemini model, add its prices to `data/pricing.json`, and the same labs measure your own.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `No Langfuse keys in the environment: running on the local span store only.` | `LANGFUSE_PUBLIC_KEY` or `LANGFUSE_SECRET_KEY` missing from `.env` | Add both (Lab 01 Part 1). The labs still pass without them |
| `rejected the keys (HTTP 401)` | Keys from a different project, or a region mismatch (EU key, US host) | Create both keys in one project; set `LANGFUSE_BASE_URL` to that region's host |
| Keys are fine, but the Traces page is empty | The notebook or script ended before the batch exporter sent; the time range or **Environment** filter hides `lab` | `tel.flush()` before you stop; widen the range; clear the environment filter |
| A trace shows cost `$0.00` or "no price" | The model id is not in `data/pricing.json` and `PRICE_*_PER_MTOK` is empty | Add a row to `pricing.json` (with source and date), or set the two `PRICE_*` variables. The local dashboard prints a note |
| One span has no user or session in Langfuse | It was started outside `run_incident` / `run_desk`, so no identity was in the context | Lab 01 Part 3: `lacks_identity` names it; start work inside a run, or attach identity first |
| `Overriding of current TracerProvider is not allowed` | Another library installed a tracer provider before `init_telemetry()` | Call `init_telemetry()` first in the process, and restart the kernel |
| `LlmCallsLimitExceededError: Max number of llm calls limit of `8` exceeded` | The iteration cap is lower than a three-specialist run needs | Expected in Lab 03 Part 5; set the cap from the p95 of *resolved* runs |
| `google.auth.exceptions.RefreshError` | Application Default Credentials expired | `gcloud auth application-default login`, set `GOOGLE_API_KEY`, or run offline with `AGENT_MODEL=offline-stand-in` |

---

## Cleaning up after the module

- **Keep** `observability/`, `data/pricing.json` (with the real prices and the date you checked them) and your filled templates:
  they are the committed Solution Build. Module 13 reads the same spans for its CI cost and quality gate.
- **Delete** `outputs/` (git-ignored) to reset the labs. Nothing is created in Google Cloud.
- **In Langfuse**, traces carry synthetic data only. Delete the project, or filter `environment = lab`, when the course ends; keep
  your dashboard as the template for the real one.

**Next module:** *Module 13 — Deployment behind a CI evaluation gate*: the margin and the paired comparison you wrote here become a
release blocker, and online evaluation reads the spans you now collect.
