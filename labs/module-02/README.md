# Module 2 Labs — Context Engineering & Memory

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 1 — Agents, Context & Memory (afternoon · Modules 1–2)
> **Companion guide:** [`guides/module-02-context-engineering-memory.md`](../../guides/module-02-context-engineering-memory.md) · **Deck:** [`presentations/module-02-context-engineering-memory.html`](../../presentations/module-02-context-engineering-memory.html)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. These labs deliver "engineered context" and "long-term memory": a measured context policy for Service Desk Agent v1, and memory of user and team preferences.)_

These labs start from the Module 1 Solution Build: Service Desk Agent v1 and its frozen benchmark.
By 03:00 the INC-2041 war-room session holds 300 messages, and v1 re-sends all of them on every
model call. Lab 01 measures that unmanaged agent. Lab 02 applies a context policy: select, trim, budget
and compact. Lab 03 adds long-term memory and writes the Solution Build, a `CONTEXT_POLICY.md` backed by
numbers. Lab 04 is the caching extension. Do the labs in order: each one reads what the previous one wrote.

| # | Lab | Level | Time | Covers | What you will do |
| - | --- | ----- | ---- | ------ | ---------------- |
| 01 | [Measure the naive agent on the 300-message thread](lab-01-measure-naive-agent.md) | Beginner | 30 min | H1 · H2 (measure) | Carry v1 forward, look at the thread, runbook and logs, meter every model call, run arm A, break a request down by component |
| 02 | [Apply a context policy: select, trim, budget and compact](lab-02-apply-context-policy.md) | Beginner → Intermediate | 30 min | H2 (budget, compaction, trimming) | Swap in `search_runbook`, write `trim_tool_output`, watch observation masking, run arms B and C, write the summary prompt, check B01–B15 |
| 03 | [Add long-term memory and compare before and after](lab-03-add-long-term-memory.md) | Intermediate | 25 min | H2 (memory, compare) · H4 | State tiers, write `remember_user_turns`, design a team scope, run arm D and an ablation, write `CONTEXT_POLICY.md` |
| 04 | [Measure context caching on and off](lab-04-context-caching.md) *(extension)* | Intermediate | 20 min | H3 | Size the cacheable prefix, run arms A and C with caching off and on, compute the break-even, record the decision |

Estimated total: **about 1 h 45 min**, the hands-on share (about 70%) of the module's 2.5 hours,
split as the guide suggests: H1 10, H2 70, H3 20, H4 5 minutes. Lab 02 Part 6 is an optional stretch.

> **If pacing slips:** do Lab 04 as homework, and run Lab 03 on the in-memory fallback while the
> trainer shows Memory Bank on their screen. The experiment is also one command:
> `python run_experiment.py` (arms A–D in about ten seconds offline).

| Outline hands-on (verbatim) | Where |
| --------------------------- | ----- |
| H1 Use case: a 300-message agent incident thread with logs - the naive agent drowns in tokens; the engineered agent keeps a running summary, pulls only relevant runbook sections and trims tool output | Lab 01 Parts 2–3 |
| H2 Lab: measure tokens and quality with unmanaged context; apply a budget, compaction and trimming; add long-term memory of team preferences; compare before and after | Lab 01 Parts 4–5 · Lab 02 · Lab 03 Parts 1–4 |
| H3 Extension: measure Vertex AI context caching on and off for cost and latency | Lab 04 |
| H4 Solution Build: context policy; long-term memory for user and team preferences | Lab 03 Part 5 |

---

## Prerequisites

| Requirement | Check with | Notes |
| ----------- | ---------- | ----- |
| Module 1 labs done (or its `solutions/`) | Lab 01 Part 1 compares the files | This folder already holds the frozen v1 |
| Course venv with the Module 2 package | `python labs/setup/check_env.py` | `google-cloud-agentplatform` 2.10.0 is new in `labs/setup/requirements.txt` |
| `.env` at the repo root, ADC or a Gemini API key | `check_env.py --ping` shows ✅ Model ping | As in Module 1; see [`labs/setup/README.md`](../setup/README.md) |
| Memory Bank instance *(optional)* | `check_env.py` shows ✅ `MEMORY_BANK_ID` | Trainer runs `python create_memory_bank.py` once; without it, Lab 03 uses ADK's in-memory store |
| Model prices *(optional)* | `check_env.py` shows ✅ `PRICE_*_PER_MTOK` | From the Vertex AI pricing page; without them, cost uses placeholders of 1 and 4 USD per 1M tokens |
| No cloud access? | Setup cell prints *offline stand-in* | Every lab runs offline; Lab 04 Part 3 needs Gemini and prints representative output otherwise |

---

## Lab environment

Everything runs on your VM: the notebooks, the agent package, the fixtures and the measurement code.
Remote calls go to Gemini and, when `MEMORY_BANK_ID` is set, to Memory Bank. The summariser that
compaction calls uses `SUMMARY_MODEL`, or `AGENT_MODEL` when that is empty.

```mermaid
flowchart LR
    NB["Lab notebooks<br/>notebooks/*.ipynb"] -->|"%%writefile"| POL["service_desk_agent/<br/>context_policy.py · summary_prompt.py<br/>memory_policy.py"]
    NB --> MEAS["measure.py<br/>run_experiment.py · run_benchmark.py"]
    MEAS --> APP["agent_m02.build_app()<br/>naive · engineered · memory agents<br/>+ ContextMeter plugin"]
    POL --> APP
    APP --> DATA["data/<br/>300-message thread · runbook<br/>pod logs · probes · M01 fixtures"]
    APP -->|"AGENT_MODEL"| G["Gemini on<br/>Google Cloud"]
    APP -->|"MEMORY_BANK_ID"| MB["Memory Bank"]
    APP -.->|"offline"| OFF["Offline stand-in<br/>+ in-memory memory"]
    MEAS --> OUT["outputs/*.jsonl<br/>(git-ignored)"]

    style NB fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style POL fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style MEAS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style APP fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style DATA fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MB fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OFF fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style OUT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Path | What it is | Who writes it |
| ---- | ---------- | ------------- |
| `service_desk_agent/agent.py` · `tools.py` | Service Desk Agent v1 and its toolkit, carried forward from Module 1 | Given (frozen) |
| `service_desk_agent/ops_tools.py` | `get_runbook`, `search_runbook`, `fetch_pod_logs`, `save_incident_note` | Given |
| `service_desk_agent/context_meter.py` | `ContextMeter`, the app-wide token and latency plugin | Given |
| `service_desk_agent/context_policy.py` | `trim_tool_output`, `enforce_budget`, `make_compaction`, `caching` | You complete `trim_tool_output` (Lab 02) |
| `service_desk_agent/summary_prompt.py` | `INCIDENT_SUMMARY_PROMPT` for compaction | You (Lab 02) |
| `service_desk_agent/memory_policy.py` | `memory_service()`, `remember_user_turns` | You complete `remember_user_turns` (Lab 03) |
| `service_desk_agent/team_memory.py` | Team-scoped memory: Memory Bank, or a local store offline | Given |
| `service_desk_agent/agent_m02.py` | `naive_agent`, `engineered_agent`, `memory_agent`, `build_app()`, `app` | Given |
| `service_desk_agent/_offline.py` | The offline stand-in, extended for Module 2 (lab infrastructure) | Given |
| `measure.py` · `run_experiment.py` | Arms, probes, cost, request breakdown · the experiment as one command | Given |
| `harness.py` · `run_benchmark.py` · `benchmark/` | The Module 1 harness and frozen B01–B15, now with `--agent` | Given |
| `create_memory_bank.py` · `cache_check.py` | Memory Bank set-up (trainer) · raw-SDK caching check (Lab 04) | Given |
| `data/` · `templates/` | Thread, runbook, logs, probes C01–C07 and the Module 1 fixtures · worksheets | Given |
| `solutions/` | Reference notebooks, the reference package and a reference `CONTEXT_POLICY.md` | Given |

| Setting | Where | Used by |
| ------- | ----- | ------- |
| `AGENT_MODEL` · `GOOGLE_CLOUD_*` · `GOOGLE_GENAI_USE_*` | repo-root `.env` | As in Module 1 (`GOOGLE_CLOUD_LOCATION=global`) |
| `SUMMARY_MODEL` | repo-root `.env` (optional) | `make_compaction`: the summariser's model |
| `MEMORY_BANK_ID` | repo-root `.env` (optional) | `memory_service()`, `team_memory.py` |
| `PRICE_INPUT_PER_MTOK` · `PRICE_OUTPUT_PER_MTOK` | repo-root `.env` (optional) | `measure.cost_usd` |

### Everyday commands

```bash
# (terminal) - from labs/module-02, with the course venv active
python run_experiment.py                                   # arms A-D; add --cache for Lab 04, --solution for the reference
python run_benchmark.py --agent v1 --label v1              # the regression baseline (Lab 01 Part 1)
python run_benchmark.py --agent memory --compare outputs/m02_bench_v1.jsonl
adk web --port 8000                                        # the Module 2 app: memory agent + context policy
adk web --port 8000 --memory_service_uri=agentengine://$MEMORY_BANK_ID   # the same, on Memory Bank
python create_memory_bank.py                               # (instructor) once per lab project
```

> **Convention used in the labs**
>
> - `# (terminal)`: run in a shell with the course venv active, from the folder the block names.
> - `# (notebook)`: a cell in the lab's starter notebook.
> - `# (instructor)`: run by the trainer only (creating Memory Bank).

> **About the offline stand-in.** Offline numbers are deterministic, which makes them good for
> checking your code, but they are not Gemini's behaviour. The stand-in imitates lost-in-the-middle
> with a fixed rule: above 8,000 tokens it reads only the first 15% and the last 40% of the
> conversation. Its summariser keeps only the kinds of fact a prompt names, and it simulates
> explicit caching with ADK's own cache manager. Re-measure on Gemini before you trust a decision.

---

## How these labs build the Solution Build

| Module | Adds to the Service Desk Agent | Reuses from Module 2 |
| ------ | ------------------------------ | -------------------- |
| 3 | Agentic retrieval over the KB, tickets and runbooks | `search_runbook` (the select technique becomes a retrieval tool), `measure.py` |
| 5 | A durable, checkpointed investigation | `incident_notes` (notes become graph state) |
| 8–9 | Specialists with their own windows | Isolation (Lab 02 Part 6), `build_app` plugins |
| 10 | The golden dataset | Probes C01–C07 next to B01–B15 |
| 11 | Red-teaming memory and knowledge | The team-memory admin path |
| 12 | Cost per answer | `ContextMeter` rows, `outputs/m02_context.jsonl` |

### Before-and-after record

Fill this in at the end of Lab 03 (your `CONTEXT_POLICY.md` has the same numbers).

| Arm | Model | Probes correct | Prompt tokens | Cost | Notes |
| --- | ----- | -------------- | ------------- | ---- | ----- |
| A naive | | /5 | | | |
| B budgeted | | /5 | | | |
| C compacted | | /5 | | | |
| D memory | | /2 | | | |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `AssertionError: trim_tool_output returned None for logs` | Lab 02 Part 2 TODO not done | Complete the function and rerun the `%%writefile` cell |
| `AssertionError: INCIDENT_SUMMARY_PROMPT is still None` | Lab 02 Part 4 TODO not done | Write the prompt with `{conversation_history}` once and no other braces |
| `KeyError` mentioning a word in braces, from the summariser | Braces in your summary prompt besides `{conversation_history}` | ADK formats the template: remove the other braces |
| `ValueError: Cannot add events to memory: memory service is not available.` | A `Runner` built without `memory_service=` | Pass `memory_service()`; offline it is `InMemoryMemoryService()` |
| C06 fails in arm D | `remember_user_turns` writes nothing, or Memory Bank extraction is still running | Complete the TODO; on Memory Bank keep `wait_for_completion` for the lab |
| Prompt tokens stop dropping after 20,000 | The summariser failed, which ADK only logs as a warning | Check `SUMMARY_MODEL`; read `measure.compaction_summaries(...)` |
| `ModuleNotFoundError: No module named 'agentplatform'` | `MEMORY_BANK_ID` set, but the Module 2 package not installed | `pip install -r labs/setup/requirements.txt` |
| An old result after you edit a file | The notebook still holds the old module | Rerun the cell that calls `fresh_import(...)` |

---

## Cleaning up after the module

- **Keep** `service_desk_agent/` and `CONTEXT_POLICY.md`: they are the committed Solution Build.
  Module 3 starts from them (or from `solutions/service_desk_agent/`).
- **Keep** `outputs/m02_context.jsonl` and the `m02_bench_*.jsonl` files locally for Modules 10 and 12;
  they are git-ignored.
- **Delete** `service_desk_agent/.adk/` (the dev UI's session store) if you used `adk web`.
- **Memory Bank:** memories persist across runs. The trainer deletes the instance after the course
  (Cloud console, or `client.memory_banks.delete(name=...)`), because instances and stored memories are billable.
- Stop any `adk web` server (`Ctrl+C`).
