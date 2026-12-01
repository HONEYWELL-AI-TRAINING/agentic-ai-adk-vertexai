# Module 2 — Context Engineering & Memory

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 1 — Agents, Context & Memory (afternoon · Modules 1–2 · 4 hours)
> **Duration:** 2.5 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. This module covers "engineered context" and "long-term memory": a measured context policy for Service Desk Agent v1 and memory of user and team preferences. Modules 3 and 5 cover the rest.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [From prompt engineering to context engineering](#2-from-prompt-engineering-to-context-engineering)
3. [How context fails](#3-how-context-fails)
4. [Context budgeting by token cost and quality contribution](#4-context-budgeting-by-token-cost-and-quality-contribution)
5. [Four techniques: write, select, compress, isolate](#5-four-techniques-write-select-compress-isolate)
6. [Short-term session state vs long-term memory: Memory Bank](#6-short-term-session-state-vs-long-term-memory-memory-bank)
7. [Context in ADK: state, instruction templates, callbacks and caching](#7-context-in-adk-state-instruction-templates-callbacks-and-caching)
8. [Stretch: long context vs retrieval, and compaction for long-running tasks](#8-stretch-long-context-vs-retrieval-and-compaction-for-long-running-tasks)
9. [Hands-on lab: the 300-message incident thread](#9-hands-on-lab-the-300-message-incident-thread)
10. [Bridging to the rest of the course](#10-bridging-to-the-rest-of-the-course)
11. [Key takeaways](#11-key-takeaways)
12. [Glossary](#12-glossary)
13. [References](#13-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 1 — Code-Based Agent Development](./module-01-code-based-agent-development.md).
> This module assumes Service Desk Agent v1 and its toolkit (Module 1 §3), the `Runner`, session and event model (Module 1 §3.5),
> callbacks (Module 1 §7.1) and the benchmark habit (Module 1 §8). It adds what v1 lacks: control over what enters the context window,
> what it costs, and what the agent remembers between sessions.

---

## 1. Why this module matters

Service Desk Agent v1 works on a fresh session. Real incidents do not arrive fresh. By 03:00 the INC-2041 war-room thread holds 300 messages: status pings, pasted readiness events, a rollback decision at 02:10, a measurement at message 151 and a change request near the end. v1 sends all of it to Gemini on every model turn, along with a 7,100-token runbook and 401 raw log lines. Every turn costs about 50,000 input tokens, and the agent starts missing facts buried in the middle of the thread.

This module treats the context window as the agent's working memory: a small, expensive, attention-limited resource that you allocate on purpose. You will measure what each component costs and contributes, then apply the four techniques: **write** facts outside the window, **select** only what the turn needs, **compress** what stays, and **isolate** noisy work in a sub-agent. You will also give the agent long-term memory, so that it remembers user and team preferences across sessions without carrying old threads. Finally, you will measure Vertex AI context caching, which lowers the price of whatever you decide to keep.

The deliverable is a **context policy**: a budget, the code that enforces it, a memory scope design and before-and-after numbers. Together with Module 1 it completes the outline's Day 1 milestone, a _Service Desk Agent with memory_. Module 3 opens Day 2 by adding retrieval on top of it, and Module 12 turns the meter you build here into cost engineering.

```mermaid
flowchart LR
    A["Module 1:<br/>agent v1<br/>+ benchmark"] --> B["Module 2:<br/>context policy<br/>+ long-term memory"]
    B --> C["Module 3:<br/>agentic RAG"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

Outline topics, verbatim: **T1** From prompt engineering to context engineering: the context window as the agent's working memory · **T2** How context fails: context rot, distraction, conflicting instructions, poisoned or stale context, lost-in-the-middle · **T3** Context budgeting by token cost and quality contribution; four techniques: write, select, compress, isolate · **T4** Short-term session state vs long-term memory; Vertex AI Agent Engine Memory Bank · **T5** Context in ADK: session state, instruction templates, callbacks; context caching on Vertex AI · **T6** Stretch: long context vs retrieval; context compaction for long-running tasks.

| Topic group | Outline topics | Guide section | Hands-on (suggested minutes) | Tools |
| ----------- | -------------- | ------------- | ---------------------------- | ----- |
| Prompt to context engineering | T1 | §2 | H1 use case (10) | — |
| How context fails | T2 | §3 | inside H2 | — |
| Budgeting by cost and quality | T3 | §4 | H2 lab (70) | Google ADK, Vertex AI (Gemini) |
| Write, select, compress, isolate | T3 | §5 | inside H2 | Google ADK |
| Session state vs long-term memory | T4 | §6 | inside H2 | Agent Engine Memory Bank |
| Context in ADK; context caching | T5 | §7 | H3 extension (20) | Google ADK, Vertex AI context caching |
| Stretch | T6 | §8 | stretch | Google ADK, LangChain |
| Solution Build | — | §9.4 | H4 (5) | Git |

> **Pacing note:** The outline gives this module 2.5 hours and the programme runs about 70% hands-on, which leaves roughly 105 minutes for H1–H4 and 45 for concepts. The outline gives no per-activity minutes, so the split above is a suggestion. Teach §2–§5 as core (about 25 minutes), §6–§7 as core with a demo (about 20 minutes), and leave §8 as stretch or self-study.

### Platform currency (checked 30 November 2026)

| Outline term | What is current | Covered in |
| ------------ | --------------- | ---------- |
| "Vertex AI Agent Engine Memory Bank" | Google's docs now say **Agent Platform Memory Bank**. The SDK is `google-cloud-agentplatform` (`import agentplatform`, `client.memory_banks.*`). ADK's `VertexAiMemoryBankService` still takes the instance ID as `agent_engine_id`. | §6.3–§6.5 |
| "Context caching on Vertex AI" | Implicit caching is on by default for every project. Explicit caching is supported on Gemini 2.5 and 3.x models but **not on Gemini 4** models, which cache implicitly only. ADK wraps explicit caching as `ContextCacheConfig`, which its docs mark experimental. | §7.5 |
| "Context compaction" | ADK `EventsCompactionConfig` on the `App`, with a token-threshold trigger and a sliding-window trigger | §5.3, §8.2 |
| "Callbacks" (ADK 2.x) | `CallbackContext` is now an alias of `Context`; plugin hooks use different parameter names from agent callbacks | §7.4 |
| LangGraph memory | `create_agent` with a checkpointer for short-term memory, a store for long-term memory, and `SummarizationMiddleware` (its old `max_tokens_before_summary` parameter is deprecated in favour of `trigger`) | §6.6, §8.2 |

Every code sample here was validated offline against `google-adk` 2.15.1, `google-genai` 2.34.0, `google-cloud-agentplatform` 2.10.0, `langchain` 1.5.2, `langgraph` 1.2.24 and `langchain-google-genai` 4.4.3 on Python 3.12. The checks used the offline stand-in in `labs/module-02/service_desk_agent/_offline.py`, a scripted stand-in for Gemini that reports token counts, imitates lost-in-the-middle and simulates explicit caching through ADK's own cache manager. Memory Bank calls were checked against the SDK's types and signatures, not run against a live instance. Model output in this guide is **representative**, not captured from a live model.

By the end of this module you will be able to:

- Explain the context window as the agent's working memory, and name what ADK puts into each model request.
- Diagnose context rot, distraction, conflicting instructions, poisoned or stale context and lost-in-the-middle from probes and traces.
- Set a token budget per context component, and justify each component by its cost and its contribution to answer quality.
- Apply write, select, compress and isolate in ADK: notes in state, just-in-time runbook sections, trimmed tool output, a running summary and a sub-agent.
- Give the agent long-term memory of user and team preferences with Memory Bank, with a deliberate scope design.
- Measure context caching on and off, and know when it cannot help.

---

## 2. From prompt engineering to context engineering

### 2.1 The context window as working memory

```mermaid
flowchart LR
    subgraph STORE["Durable storage (outside the window)"]
        direction TB
        S1["Session events<br/>the full 300 messages"]
        S2["Session state<br/>notes, caller, team"]
        S3["Long-term memory<br/>Memory Bank"]
        S4["Systems of record<br/>tickets, runbooks, logs"]
    end
    P["Context policy<br/>select · compress<br/>trim · summarise"]
    W["Working context<br/>one model request:<br/>a few thousand tokens"]
    G["Gemini"]
    S1 --> P
    S2 --> P
    S3 --> P
    S4 -->|tools| P
    P --> W --> G

    style STORE fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style S1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style P fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style W fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

The model is stateless. Everything it knows about this incident must be in the request: the instruction, the tool declarations, the conversation so far and every tool result. The often-quoted analogy treats the model as a CPU and the context window as its RAM, the working memory, and the analogy holds in a useful way. RAM is fast, small and expensive, so you keep the durable data on disk and load only what the current step needs.

Google's ADK team describes the same idea as "context is a compiled view over a richer stateful system". The session's event log stays the ground truth, and each model call sees a view of it compiled for that call. The rest of this module is about writing that compiler deliberately instead of accepting the default, which is "send everything".

### 2.2 Prompt engineering vs context engineering

Anthropic's engineering team defines context engineering as "the set of strategies for curating and maintaining the optimal set of tokens (information) during LLM inference", and calls it the natural progression of prompt engineering.

| Dimension | Prompt engineering | Context engineering |
| --------- | ------------------ | ------------------- |
| Unit of work | One instruction | Every token in every model call of a run |
| Changes when | You edit the prompt | Every turn, as history, tool results and memory grow |
| Main failure | Ambiguous or missing instruction | Too much, stale, conflicting or badly placed information |
| Main lever | Wording, examples, format | Selection, compression, placement, memory, isolation |
| Cost driver | Output length | Input tokens re-sent on every turn |
| How you test it | A few prompts by eye | Probes and benchmark runs with token metering (§4) |

> **Engineering takeaway:** In an agent, the instruction is a few hundred tokens and the history is tens of thousands. Once a session runs past a few turns, the history is the prompt. Treat context assembly as code that you test and measure, not as a side effect of the framework.

### 2.3 The four stores behind one request

| Store | Lifetime | Who writes it | Enters the window by | This module |
| ----- | -------- | ------------- | -------------------- | ----------- |
| Working context | One model call | ADK's request builder and your callbacks | It *is* the window | §7.1 |
| Session (events + state) | One conversation | Runner, tools, callbacks | History replay, `{state}` templates | §5, §6.1 |
| Long-term memory | Across sessions | Memory Bank extraction, or explicit writes | Preload or a memory tool | §6.2–§6.5 |
| Artefacts and systems of record | Independent of the agent | Other systems | Tool calls, just in time | §5.2, Module 3 |

---

## 3. How context fails

### 3.1 Failure modes

```mermaid
flowchart TB
    T["300-message thread<br/>+ full runbook<br/>+ raw logs"] --> R["Context rot<br/>recall drops<br/>as input grows"]
    T --> D["Distraction<br/>echoes old logs,<br/>repeats past actions"]
    T --> C["Conflicting instructions<br/>policy vs thread vs KB"]
    T --> P["Poisoned context<br/>an early wrong guess<br/>is re-cited"]
    T --> S["Stale context<br/>'INC-2041 open'<br/>after it closed"]
    T --> L["Lost in the middle<br/>message 151<br/>is ignored"]

    style T fill:#fce8e6,stroke:#ea4335,stroke-width:2px,color:#1a1a1a
    style R fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style D fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style P fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style S fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style L fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
```

| Failure | What the evidence says | In the INC-2041 thread | How you detect it | Main remedy |
| ------- | ---------------------- | ---------------------- | ----------------- | ----------- |
| **Context rot** | Chroma's study of 18 models found that "model performance degrades as input length increases", even on simple tasks | At 50k tokens the agent misses the incident commander named in message 13 | Probe accuracy falls as the thread grows; same probe passes on a short session | Compress (§5.3), select (§5.2) |
| **Distraction** | A long context can make the model over-focus on it and neglect what it learned in training (Breunig) | The agent pastes back readiness events instead of reasoning about the probe budget | Answers quote history verbatim; tool calls repeat earlier ones | Trim tool output, mask stale observations (§5.3) |
| **Conflicting instructions** | New information or tools that conflict with existing context ("context clash") | KB-0207 says "raise the readiness timeout"; the team said "prefer a startupProbe"; POL-004 says read-only | Answers flip between turns; the model hedges or picks the latest text | A precedence rule in the instruction, timestamped notes (§5.1) |
| **Poisoned context** | A hallucination or error enters the context and is repeatedly referenced | The agent guessed "OOMKilled" at message 41; every later answer cites it | A claim with no tool evidence behind it keeps reappearing | Summaries keep only evidenced facts and IDs; never write model guesses to memory (§6.4) |
| **Stale context** | A fact that was true when written is still in the window | "INC-2041 is open" after it was resolved; a superseded team preference | Answer contradicts a fresh tool call | Re-fetch live facts, TTLs and consolidation in memory (§6.5) |
| **Lost in the middle** | Performance "is often highest when relevant information occurs at the beginning or end of the input context" (Liu et al.) | The 41 s start-up measurement at message 151 is ignored | Early and late probes pass, middle probes fail | Move durable facts to notes placed next to the question (§7.1) |

> **Common trap:** Assuming a 1M-token window means you do not need any of this. Window size is a hard limit, not a quality guarantee. The failures above appear far below the limit, and the bill for re-sending 50k tokens arrives on every model turn whether or not the model used them.

### 3.2 Turning failure modes into probes

You detect context failures the way Module 1 detected tool-selection failures: with fixed questions whose answers you can check. A **context probe** asks about one fact placed at a known position in a long session. Five probes spread across the thread (early, middle, late) plus two cross-session memory probes give you a small, cheap quality signal for every change you make. The lab uses exactly these (§9.2).

| Probe | Planted at | Tests |
| ----- | ---------- | ----- |
| C01 incident commander | Message 13 (early) | Rot, compression keeps roles |
| C02 rollback decision and reason | Message 41 (early) | Compression keeps decisions and reasons |
| C03 start-up and warm-up times | Message 151 (middle) | Lost in the middle |
| C04 team's preference for slow starts | Message 95 (middle) | Conflicting guidance (KB vs team) |
| C05 open change request | Message 205 (late) | Recency, compression keeps open actions |
| C06, C07 preferences in a new session | Earlier session; team memory | Long-term memory (§6) |

---

## 4. Context budgeting by token cost and quality contribution

### 4.1 Where the tokens go

```mermaid
flowchart LR
    I["Static rules<br/>~300"] --> REQ["One model request"]
    TD["Tool declarations<br/>~1,000"] --> REQ
    DY["Caller + notes<br/>≤ 400"] --> REQ
    M["Memory preload<br/>≤ 300"] --> REQ
    SU["Running summary<br/>≤ 400"] --> REQ
    H["Recent raw events<br/>≤ 6,000"] --> REQ
    TR["Tool results<br/>≤ 1,500 each"] --> REQ
    REQ --> O["Output<br/>≤ 500"]

    style I fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style TD fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style DY fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style M fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SU fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style TR fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style REQ fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style O fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

A **context budget** assigns each component of the request a token ceiling and a technique that enforces it. The figures below are the Service Desk Agent's design targets, not measurements. Measure your own with the meter in §4.2.

| Component | Budget (tokens) | Grows with | Enforced by | Technique |
| --------- | --------------- | ---------- | ----------- | --------- |
| Static rules (`static_instruction`) | ~300 | Nothing | Code review | — (and cacheable, §7.5) |
| Tool declarations | ~1,000 | Number of tools | Toolset size (Module 8 splits it) | Select |
| Caller and incident notes | ≤ 400 | Notes saved | `MAX_NOTES = 12` | Write |
| Memory preload | ≤ 300 | Memories retrieved | Retrieval `top_k` | Select |
| Running summary | ≤ 400 | Thread length, until compacted | Summary prompt: "at most 250 words" | Compress |
| Recent raw events | ≤ 6,000 | Turns since the last compaction | `event_retention_size=10` | Compress |
| One tool result | ≤ 1,500 | Data volume | `search_runbook`, `trim_tool_output` | Select, compress |
| Whole request (soft ceiling) | 12,000 | All of the above | `enforce_budget` (§5.3) | Compress |
| Output | ≤ 500 | Answer length | "At most five sentences" | — |

**Cost** follows directly from the request size, because every model turn re-sends the whole request. Input tokens that hit a cache cost less: implicit and explicit caching both give a 90% discount on cached tokens on Gemini 2.5 and later (§7.5). Per model call:

> cost = (prompt − cached) × input price + cached × input price × 0.1 + (output + thinking) × output price

Explicit caches also carry a storage charge for the time they are kept. Read the prices for your model from the Vertex AI pricing page rather than hard-coding them. The lab reads them from the environment (§9.2).

**Quality contribution** is what a component adds to probe and benchmark accuracy. You find it by **ablation**: remove one component, rerun the probes and the Module 1 benchmark, and record the change. A component that costs 6,000 tokens per turn and moves no probe is a candidate for compression. A 300-token component that carries the team's preferences may be the best value in the request.

| Ablation (representative) | Tokens saved per call | Probe change | Benchmark change | Decision |
| ------------------------- | --------------------- | ------------ | ---------------- | -------- |
| Full runbook → `search_runbook` | ~7,000 | none | none | Keep the change |
| Raw logs → trimmed signal lines | ~5,000 | none | none | Keep the change |
| Remove the memory preload | ~150 | C06 fails | none | Keep memory |
| Remove incident notes | ~200 | C02 and C05 fail after compaction | none | Keep notes |
| Shrink retained events from 10 to 2 | ~2,500 | C05 fails | B07 regresses (loses the clarifying turn) | Keep 10 |

> **Engineering takeaway:** Budget per component, not per request. "Keep the request under 12k tokens" tells you nothing about *which* tokens to drop. A component budget tells you which knob to turn and what it will cost in quality.

### 4.2 Measuring before you budget

ADK reports token usage on every model response (`usage_metadata`). A plugin sees every model call in the app, so it is the right place for a meter. Module 1 §7.1 introduced agent callbacks; plugins are the app-wide equivalent and are attached to the `App`.

```python
# service_desk_agent/context_meter.py: measure every model call's tokens and latency
import time

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin


class ContextMeter(BasePlugin):
    def __init__(self) -> None:
        super().__init__(name="context_meter")
        self.calls: list[dict] = []
        self._started: dict[str, float] = {}

    async def before_model_callback(self, *, callback_context: CallbackContext,
                                    llm_request: LlmRequest) -> LlmResponse | None:
        self._started[callback_context.invocation_id] = time.perf_counter()
        return None

    async def after_model_callback(self, *, callback_context: CallbackContext,
                                   llm_response: LlmResponse) -> LlmResponse | None:
        usage = llm_response.usage_metadata
        if usage and not llm_response.partial:
            started = self._started.pop(callback_context.invocation_id, time.perf_counter())
            self.calls.append({
                "agent": callback_context.agent_name,
                "prompt": usage.prompt_token_count or 0,
                "cached": usage.cached_content_token_count or 0,
                "output": (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
                "latency_s": round(time.perf_counter() - started, 3),
            })
        return None
```

| `usage_metadata` field | Meaning (from the `google-genai` types) |
| ---------------------- | --------------------------------------- |
| `prompt_token_count` | All prompt tokens; when a cache is used, this **includes** the cached tokens |
| `cached_content_token_count` | The part of the prompt served from a cache |
| `candidates_token_count` | Output tokens |
| `thoughts_token_count` | Thinking tokens, which are billed as output |
| `tool_use_prompt_token_count` | Tokens from tool executions fed back as input, where reported |

To size a component before you send it, count it. `client.models.count_tokens(model=..., contents=...)` returns `total_tokens`, and Google's docs state there is no charge for the CountTokens API (it has a per-minute quota). For a budget check on every call, a local estimate of about four characters per token is good enough (§5.3).

> **Common trap:** Metering only the agent's model calls. ADK's compaction summariser calls the model directly, so plugin hooks never see it. On 2.15.1 its usage is recorded on the compaction event (`event.actions.compaction` with `event.usage_metadata`). The lab's `run_arm` reads it from there (§9.2). Without that, the most expensive call in the compacted arm is invisible.

---

## 5. Four techniques: write, select, compress, isolate

```mermaid
flowchart LR
    W["WRITE<br/>keep it outside the window:<br/>notes, state, memory"] --> SEL["SELECT<br/>pull in only what<br/>this turn needs"]
    SEL --> CMP["COMPRESS<br/>keep fewer tokens<br/>for the same facts"]
    CMP --> ISO["ISOLATE<br/>give noisy work<br/>its own window"]

    style W fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SEL fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style CMP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style ISO fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

The four strategies come from LangChain's context-engineering survey: **write** context outside the window, **select** context into it, **compress** it to the tokens the task needs, and **isolate** it across sub-agents or state. Each maps onto concrete ADK features:

| Technique | ADK mechanism | LangGraph / LangChain equivalent | Service Desk use |
| --------- | ------------- | -------------------------------- | ---------------- |
| Write | Session state via `tool_context.state`, `output_key`; Memory Bank; artefacts | Graph state fields; long-term store (`store.put`) | `save_incident_note` (§5.1); preferences to memory (§6) |
| Select | `{state?}` templates; narrow tools; `PreloadMemoryTool` or `load_memory`; tool choice | Retrieval tools; `runtime.store` reads; tool selection middleware | `search_runbook` instead of `get_runbook` (§5.2) |
| Compress | `EventsCompactionConfig`; `after_tool_callback`; `before_model_callback`; `ContextFilterPlugin` | `SummarizationMiddleware`; `ContextEditingMiddleware`; trimming messages | Running summary, trimmed logs, masked stale results (§5.3) |
| Isolate | `AgentTool` sub-agent; `include_contents="none"`; `temp:` state; workflow nodes | Sub-graphs; sub-agents; separate state keys | Log analyst sub-agent (§5.4) |

### 5.1 Write: incident notes in session state

Some facts must survive however much history is compressed: who the incident commander is, what was decided and why, and which actions are open. Write them to session state, where they live outside the event history, and template them back into every request.

```python
# service_desk_agent/ops_tools.py (excerpt)
from google.adk.tools import ToolContext

MAX_NOTES = 12


def save_incident_note(note: str, tool_context: ToolContext) -> dict:
    """Record one durable fact about the current incident: a decision, owner, measurement or open action.

    Args:
        note: One short sentence with any IDs, e.g. "02:10 decided not to roll back DEP-8812 (month-end)".
    """
    notes = tool_context.state.get("incident_notes", "").splitlines()[-(MAX_NOTES - 1):] + [f"- {note}"]
    tool_context.state["incident_notes"] = "\n".join(notes)   # session state: survives compaction
    return {"status": "success", "notes_kept": len(notes)}
```

The engineered agent's instruction ends with `Incident notes so far: {incident_notes?}` (§7.3), so the notes are re-read on every turn. Writing through `tool_context.state` records the change as a `state_delta` on the tool's event, which is how ADK persists it.

> **Common trap:** Storing a Python list in state and templating it. `{incident_notes?}` renders the list's `repr`, brackets and quotes included. Store the text you want the model to read.

### 5.2 Select: just-in-time runbook sections

```mermaid
flowchart LR
    Q["Symptom:<br/>readiness probe timeout"] --> NAIVE["get_runbook<br/>8 sections<br/>~7,100 tokens"]
    Q --> SEL["search_runbook<br/>2 matching sections<br/>~800 tokens"]

    style Q fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style NAIVE fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style SEL fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
```

Anthropic's guide calls this "just in time" context: keep lightweight identifiers and load data with tools when needed. The naive toolkit offers `get_runbook(service)`, which returns the whole document. The engineered toolkit replaces it with a tool that returns only the sections matching the symptom:

```python
# service_desk_agent/ops_tools.py (excerpt; the lab fixtures live in data/runbooks/)
import re

from .tools import _find_data_dir      # Module 1: $OPS_DATA_DIR, else the nearest data/ folder

DATA = _find_data_dir()
MAX_SECTION_CHARS = 1500


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def search_runbook(service: str, query: str, max_sections: int = 2) -> dict:
    """Return only the runbook sections that match a symptom or task.

    Args:
        service: Service name exactly as in the service catalogue.
        query: The symptom or task, e.g. "readiness probe timeout" or "rollback".
        max_sections: How many sections to return, between 1 and 3.
    """
    path = DATA / "runbooks" / f"{service}.md"
    if not path.is_file():
        return {"status": "error", "error_message": f"No runbook for '{service}'."}
    terms = _words(query)
    scored = []
    for section in re.split(r"(?m)^## ", path.read_text(encoding="utf-8"))[1:]:   # one per heading
        heading, _, body = section.partition("\n")
        score = 2 * len(terms & _words(heading)) + len(terms & _words(body))
        if score:
            scored.append((score, heading.strip(), body.strip()[:MAX_SECTION_CHARS]))
    scored.sort(key=lambda s: -s[0])
    hits = [{"heading": h, "text": t} for _, h, t in scored[: max(1, min(max_sections, 3))]]
    return {"status": "success", "service": service, "sections": hits,
            **({} if hits else {"note": "No section matched; try a symptom such as 'probe' or 'rollback'."})}
```

On the lab runbook, the query "readiness probe timeout start-up" returns "Readiness and startup probes" and "Cache warm-up", 808 tokens against 7,102 for the whole document (four characters per token). Keyword matching is deliberately simple here. Module 3 replaces it with hybrid search, re-ranking and a grading step.

> **Common trap:** Leaving `get_runbook` in the toolset "just in case". The model sees every tool's declaration on every turn, and a tool that returns everything will sometimes be chosen. Selection includes the toolset itself.

### 5.3 Compress: trimmed tool output, a budget guard and a running summary

```mermaid
flowchart LR
    T["Tool returns<br/>401 log lines"] --> AT["after_tool_callback<br/>trim_tool_output<br/>13 signal lines"]
    AT --> EV["Stored in the session<br/>already small"]
    EV --> BM["before_model_callback<br/>enforce_budget<br/>mask old results if over 12k"]
    BM --> REQ["Request to Gemini"]
    EV --> CP["EventsCompactionConfig<br/>summary replaces old events<br/>at 20k prompt tokens"]
    CP --> BM

    style T fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style AT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style EV fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BM fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style CP fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style REQ fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

Compression happens at three points, each with a different scope:

| Point | Hook | Changes | Persists in the session? |
| ----- | ---- | ------- | ------------------------ |
| A tool result, once | `after_tool_callback` | The result before it is stored | Yes: the trimmed version is what the session keeps |
| One request | `before_model_callback` | `llm_request.contents` for this call only | No: the session keeps the full events |
| The history | `EventsCompactionConfig` on the `App` | Adds a summary event that replaces a range of events in future requests | The summary is added; raw events stay in storage |

**Trim tool output at the source.** Raw logs are the worst offenders: 401 lines, of which 13 carry signal. Trimming in `after_tool_callback` means the session never stores the noise, so it is never re-sent.

```python
# service_desk_agent/context_policy.py (excerpt)
import re
from typing import Any

from google.adk.agents.callback_context import CallbackContext
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools import BaseTool, ToolContext
from google.genai import types

LOG_LINES_KEPT = 30
KEEP_RECENT_OBSERVATIONS = 3
REQUEST_BUDGET_TOKENS = 12_000   # soft budget for one model call (§4.1)
SIGNAL = re.compile(r"\b(ERROR|FATAL|WARN)\b|startup complete")


def trim_tool_output(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                     tool_response: dict) -> dict | None:
    if tool.name != "fetch_pod_logs" or tool_response.get("status") != "success":
        return None
    lines = tool_response["lines"]
    signal = [line for line in lines if SIGNAL.search(line)]
    kept = list(dict.fromkeys(signal[-LOG_LINES_KEPT:]))     # de-duplicate, keep order
    return {"status": "success", "deployment": tool_response["deployment"],
            "total_lines": len(lines), "signal_lines": len(signal), "lines": kept,
            "note": f"Trimmed to the last {len(kept)} WARN/ERROR/start-up lines."}


def estimate_tokens(llm_request: LlmRequest) -> int:
    """About four characters per token: local, free and close enough for a budget check."""
    return len(llm_request.model_dump_json(include={"contents"})) // 4


def enforce_budget(callback_context: CallbackContext,
                   llm_request: LlmRequest) -> LlmResponse | None:
    if estimate_tokens(llm_request) <= REQUEST_BUDGET_TOKENS:
        return None                  # under budget: leave the prefix alone so caching keeps working
    seen = 0
    for i in range(len(llm_request.contents) - 1, -1, -1):
        content = llm_request.contents[i]
        if not any(p.function_response for p in content.parts or []):
            continue
        seen += 1
        if seen <= KEEP_RECENT_OBSERVATIONS:
            continue
        llm_request.contents[i] = types.Content(role=content.role, parts=[   # new objects:
            types.Part(function_response=types.FunctionResponse(                # never mutate
                id=p.function_response.id, name=p.function_response.name,      # session events
                response={"status": "elided", "note": "Older result removed; call the tool again if needed."}))
            if p.function_response else p
            for p in content.parts])
    return None
```

`enforce_budget` is **observation masking**: over budget, it replaces all but the three newest tool results with a stub that tells the model how to recover. It keeps every function call paired with its response, which Gemini requires, and it builds new `Content` objects instead of editing the ones it was given. Verified on 2.15.1: with a tiny budget, the request carried two masked results while the stored session kept every original result.

> **Common trap:** Mutating `part.function_response.response` in place inside `before_model_callback`. Depending on how the request was assembled, you may be editing objects shared with session events, so the "request-only" change silently rewrites history. Replace the `Content` object instead, as above.

**Summarise the history.** ADK's event compaction replaces older events with an LLM-written summary. The token-threshold trigger fires once a request's prompt reaches `token_threshold`, and keeps the newest `event_retention_size` events verbatim:

```python
# service_desk_agent/summary_prompt.py
INCIDENT_SUMMARY_PROMPT = """You maintain the running summary of an incident thread for an on-call agent.
Rewrite one summary from the earlier summary (if present) and the new messages below.
Keep: incident, deployment, ticket, article and change IDs exactly as written; who holds
which role; decisions with their times and reasons; measurements; open actions; team
preferences stated by users; the names of tools called. Drop greetings, status pings and
repeated log lines. At most 250 words.

{conversation_history}"""

# service_desk_agent/context_policy.py (excerpt)
import os

from google.adk.apps.app import EventsCompactionConfig
from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
from google.adk.models.registry import LLMRegistry

from .summary_prompt import INCIDENT_SUMMARY_PROMPT


def make_compaction(prompt: str | None = INCIDENT_SUMMARY_PROMPT, *, token_threshold: int = 20_000,
                    event_retention_size: int = 10) -> EventsCompactionConfig:
    """Summarise older events once a request reaches token_threshold; prompt=None keeps ADK's prompt."""
    return EventsCompactionConfig(
        token_threshold=token_threshold,           # compact after a request reaches 20k prompt tokens
        event_retention_size=event_retention_size,  # keep the newest 10 events verbatim
        summarizer=LlmEventSummarizer(
            llm=LLMRegistry.new_llm(os.environ.get("SUMMARY_MODEL") or os.environ["AGENT_MODEL"]),
            prompt_template=prompt,
        ),
    )
```
)
```

| Setting | Rule (validated on 2.15.1) |
| ------- | -------------------------- |
| `token_threshold` + `event_retention_size` | Must be set together. Checked before each model call and again after each invocation. Without a measured count, ADK estimates from the events, so an imported 300-message thread is compacted **before** the first model call. |
| `compaction_interval` + `overlap_size` | The sliding-window trigger (§8.2). Must be set together. |
| Both triggers set | The token-threshold trigger takes priority for that turn. |
| `summarizer` | Optional. Without it, ADK uses the agent's own model and a built-in prompt. `prompt_template` must contain `{conversation_history}` and no other braces. |
| Rolling summaries | A new compaction includes the previous summary as its first input, so each summary supersedes the last. |
| Summariser failure | Logged as "Event compaction failed; continuing with the uncompacted history." The turn still succeeds. |

`LLMRegistry.new_llm` resolves a model name to the right `BaseLlm`, so `SUMMARY_MODEL` can name a cheaper Gemini model, or the lab's offline stand-in. A Flash-Lite-class model is usually enough for summaries.

> **Common trap:** A summariser that fails silently. The compaction failure is a log warning, not an exception, so the agent quietly falls back to the full 50k-token history. Alert on the meter instead: if prompt tokens per call stop dropping after the threshold, compaction is not running.

> **Production baseline:** Write the summary prompt for your domain. ADK's default prompt asks for the user's request, decisions, open questions and tool names, which is a sound start. Incidents also need roles, times, measurements and IDs kept verbatim. Probe C01–C05 after every change to the summary prompt. In the lab, ADK's built-in prompt kept the decisions and change requests but dropped the incident commander, the measurement and the team preference: 2/5 probes against 5/5 (Lab 02 Part 4).

### 5.4 Isolate: a log-analyst sub-agent

```mermaid
sequenceDiagram
    participant L as Service Desk Agent
    participant A as log_analyst (own window)
    participant T as fetch_pod_logs
    L->>A: AgentTool call: request = DEP-8812
    A->>T: fetch_pod_logs(DEP-8812)
    T-->>A: 401 log lines
    A-->>L: probe 30 s vs start-up 41 s
    Note over L: never sees the raw lines
```

Isolation gives noisy work its own context window. The sub-agent reads the logs and returns a few lines, and the lead agent only ever sees those lines. Anthropic's guide describes the same pattern, with sub-agents returning "a condensed, distilled summary".

```python
import os

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool

from service_desk_agent.ops_tools import fetch_pod_logs

log_analyst = LlmAgent(
    name="log_analyst", model=os.environ["AGENT_MODEL"],
    include_contents="none",                      # no conversation history: only what it is handed
    description="Reads a deployment's pod logs and returns a three-line diagnosis.",
    instruction="Fetch the logs for the deployment you are given and reply with at most three lines.",
    tools=[fetch_pod_logs],
)
log_tool = AgentTool(agent=log_analyst)           # add to the lead agent's tools
```

Verified offline: with the 300-message thread in the lead agent's session, the analyst's first request held one content (the hand-off), and no raw log line reached the lead agent's requests.

| Isolation choice | Cost | Benefit | Use when |
| ---------------- | ---- | ------- | -------- |
| Trim in a callback (§5.3) | None | Deterministic and cheap | You know which lines matter |
| Sub-agent via `AgentTool` | One more model call per use | The model decides what matters, in a clean window | Interpretation needs judgement, as with unfamiliar logs |
| Separate workflow node (Module 1 §5.2) | Varies | Fixed, testable step | The step is always needed |

> **Enterprise reality:** Isolation is also a security boundary. Content inside a sub-agent's window cannot steer the lead agent's later turns except through the summary it returns. Module 11 uses that when a knowledge article or log line contains an injected instruction.

---

## 6. Short-term session state vs long-term memory: Memory Bank

### 6.1 Memory tiers

```mermaid
flowchart TB
    TMP["temp: state<br/>one invocation"] --> SES["session state, no prefix<br/>one conversation"]
    SES --> USR["user: state<br/>all sessions of one user<br/>in this app"]
    USR --> APP["app: state<br/>all users of this app"]
    APP --> MB["Memory Bank<br/>extracted, consolidated,<br/>searchable facts<br/>with scope and TTL"]

    style TMP fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style SES fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style USR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style APP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MB fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

| Tier | Key or service | Scope | Persistent? | Holds | Example |
| ---- | -------------- | ----- | ----------- | ----- | ------- |
| Invocation scratch | `temp:` prefix | One invocation; shared with sub-agents in it | Never | Intermediate values | `temp:raw_log_digest` |
| Session state | No prefix | One session | With a database or Agent Platform session service | Facts about this conversation | `incident_notes` |
| User state | `user:` prefix | All sessions of one `user_id` in one `app_name` | With a persistent session service | Known, structured facts | `user:team`, `user:display_name` |
| App state | `app:` prefix | Every user and session of the app | With a persistent session service | Global configuration | `app:escalation_minutes` |
| Long-term memory | `MemoryService` | A scope you choose, such as user or team | Yes | Facts **extracted** from conversations, searched by similarity | "Prefers three bullets and the rollback option" |

`InMemorySessionService` keeps all of these in process memory only, so they vanish on restart. Use `DatabaseSessionService` or the Agent Platform session service when state must persist.

**State vs memory.** State is structured data you read by key, with a value you already know you need. Memory is unstructured knowledge you **search** for, extracted by a model from what people said. `user:team` belongs in state: you set it once, from the identity system. "This engineer wants rollback options mentioned" belongs in memory: nobody declared it as a field, and it emerged from conversation.

> **Common trap:** Updating `session.state` on a session object you fetched from the session service. ADK records state changes only when they arrive with an event: through `tool_context.state`, `callback_context.state`, `output_key` or an event's `state_delta`. Direct edits to a fetched session are lost or, worse, persist inconsistently.

### 6.2 How Memory Bank works

```mermaid
sequenceDiagram
    participant U as Engineer
    participant A as Service Desk Agent
    participant MB as Memory Bank
    U->>A: Keep it to three bullets and always mention rollback
    A-->>U: Noted.
    A->>MB: after_agent_callback: add_events_to_memory(user turns)
    Note over MB: asynchronous: extract facts that match<br/>a memory topic, consolidate with<br/>existing memories in the same scope
    U->>A: Next day, new session: pods are slow to start again
    A->>MB: PreloadMemoryTool: retrieve(scope, similarity search)
    MB-->>A: Prefers three bullets and the rollback option
    A-->>U: Three bullets, including the rollback option
```

Memory Bank generates long-term memories from conversations and serves them back across sessions. Its documentation describes three steps:

| Step | What happens | Why it matters |
| ---- | ------------ | -------------- |
| Extraction | A Gemini model keeps "only the most meaningful information": facts that match one of the instance's **memory topics** | Chatter, status pings and log lines are not memories |
| Consolidation | New facts are merged with existing memories in the **same scope**, so a changed preference updates the old one | Prevents contradictory memories (stale context) |
| Retrieval | Similarity search over memory facts within an exact-match scope (default `top_k` 3), or simple retrieval of a scope's memories | Small, relevant preloads |

| Concept | Detail (Memory Bank docs, checked 30 November 2026) |
| ------- | --------------------------------------------------- |
| Scope | A dict of up to five key–value pairs. Retrieval returns only memories whose scope matches exactly. ADK uses `{"app_name": ..., "user_id": ...}`. |
| Managed topics | `USER_PERSONAL_INFO`, `USER_PREFERENCES`, `KEY_CONVERSATION_DETAILS`, `EXPLICIT_INSTRUCTIONS` (remember/forget requests). All are on by default. |
| Custom topics | A label plus a description; the docs recommend adding few-shot examples |
| Inputs ignored | Function calls and function responses are ignored when generating memories; extraction reads text and file content |
| TTL | Optional expiry per memory (`ttl_config`); revisions kept 365 days by default |
| Revisions | Each change to a memory is recorded, so you can inspect how a memory evolved |
| Defaults | Generation model `gemini-3.5-flash`, embedding model `text-embedding-005` (configurable) |
| Access control | IAM roles for viewing and editing memories; IAM conditions can restrict which principals read or write which scopes |

> **Outline vs current API:** The outline says "Vertex AI Agent Engine Memory Bank". Google's documentation now calls it **Agent Platform Memory Bank**, created and queried through the `google-cloud-agentplatform` SDK (`import agentplatform`; `client.memory_banks.create`, `client.memory_banks.memories.generate` and `.retrieve`). The resource name still contains `reasoningEngines/<id>`, and ADK's `VertexAiMemoryBankService` still calls the ID `agent_engine_id`. Code using the older `vertexai` client and `client.agent_engines.memories.*` describes the same service.

### 6.3 Creating a Memory Bank with topics for the service desk

```python
# create_memory_bank.py: run once per lab project (the trainer may have done this)
import os

import agentplatform

client = agentplatform.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"],
                              location=os.environ["GOOGLE_CLOUD_LOCATION"])
memory_bank = client.memory_banks.create(managed_semantic_memory_config={
    "unstructured_memory_configs": [{
        "memory_topics": [
            {"managed_memory_topic": {"managed_topic_enum": "USER_PREFERENCES"}},
            {"managed_memory_topic": {"managed_topic_enum": "EXPLICIT_INSTRUCTIONS"}},
            {"custom_memory_topic": {
                "label": "team_conventions",
                "description": "How the caller's team runs deployments and incidents: probe settings, "
                               "rollout and rollback practice, escalation, preferred answer format."}},
        ],
    }],
    "ttl_config": {"default_ttl": f"{180 * 24 * 3600}s"},      # memories expire after 180 days
})
print(memory_bank.name)     # projects/.../locations/.../reasoningEngines/<MEMORY_BANK_ID>
```

Listing topics explicitly narrows what Memory Bank keeps. Only information that matches at least one topic is persisted, so `USER_PERSONAL_INFO` is left out here on purpose: the service desk does not need it. The configuration dictionary above was validated against the SDK's `ManagedSemanticMemoryConfig` type.

### 6.4 Wiring Memory Bank into the ADK agent

Three pieces connect ADK to Memory Bank: a memory service on the `Runner`, a retrieval tool on the agent and a callback that sends new events for extraction.

```python
import os

from google.adk.agents.callback_context import CallbackContext
from google.adk.memory import VertexAiMemoryBankService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from service_desk_agent.agent_m02 import build_app

memory_service = VertexAiMemoryBankService(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
    agent_engine_id=os.environ["MEMORY_BANK_ID"],     # the ID only, e.g. "456", not the full name
)
runner = Runner(app=build_app(), session_service=InMemorySessionService(),
                memory_service=memory_service)


async def remember_user_turns(callback_context: CallbackContext) -> None:
    """after_agent_callback: send only the user's own words to long-term memory."""
    recent = [e for e in callback_context.session.events[-6:]
              if e.author == "user" and e.content]    # compaction events are authored "user" too
    if recent:
        # Lab only: wait for extraction so the next session can read it back at once.
        await callback_context.add_events_to_memory(events=recent,
                                                    custom_metadata={"wait_for_completion": True})
```

In the lab this lives in `service_desk_agent/memory_policy.py`, next to `memory_service()`, which
returns `VertexAiMemoryBankService` when `MEMORY_BANK_ID` is set and `InMemoryMemoryService()` otherwise.

| Choice | Options | Service desk decision |
| ------ | ------- | --------------------- |
| When to write | `add_session_to_memory()` (whole session, once at the end) or `add_events_to_memory(events=...)` (incremental) | Incremental, after each turn. Incidents never "end" cleanly. |
| What to write | All events, or a filtered subset | User turns only (below) |
| When to read | `PreloadMemoryTool` (every turn, automatically) or `load_memory` / `LoadMemoryTool` (the model decides) | Preload: preferences matter on every answer |
| Dev UI | `adk web --memory_service_uri=agentengine://<MEMORY_BANK_ID>` | Inspect memories during the lab |

`PreloadMemoryTool` searches memory with the user's current message and inserts any hits, wrapped in a `PAST_CONVERSATIONS` block, just before the current user turn (verified on 2.15.1).

> **Production baseline:** Send user turns, not tool output or model text, to memory. Memory Bank already ignores function calls and responses, but model text that paraphrases a tool result would still be eligible for extraction, and so would a guess the model made. Memory is where poisoned context becomes permanent, so keep its input to what people actually said.

> **Common trap:** Adding `remember_user_turns` without a memory service on the `Runner`. `PreloadMemoryTool` only logs *Failed to preload memory* when the service is missing, but `add_events_to_memory` raises `ValueError: Cannot add events to memory: memory service is not available.`, which fails the turn. Wire `InMemoryMemoryService()` for offline runs.

### 6.5 Team-scoped memories: designing the scope

ADK's memory service scopes every memory to `{"app_name", "user_id"}`. That is right for "this engineer prefers bullets" and wrong for "payments-platform prefers a startupProbe over longer readiness timeouts", which every member of the team should get. Scope is a design decision. For team conventions, call the Memory Bank SDK directly with a scope you define:

```python
# service_desk_agent/team_memory.py: team-scoped long-term memory in Memory Bank
import os

import agentplatform
from google.adk.tools import ToolContext

PROJECT, LOCATION = os.environ["GOOGLE_CLOUD_PROJECT"], os.environ["GOOGLE_CLOUD_LOCATION"]
MEMORY_BANK = f"projects/{PROJECT}/locations/{LOCATION}/reasoningEngines/{os.environ['MEMORY_BANK_ID']}"
client = agentplatform.Client(project=PROJECT, location=LOCATION)


async def recall_team_conventions(topic: str, tool_context: ToolContext) -> dict:
    """Recall how the caller's team prefers to run deployments and incidents.

    Args:
        topic: What to recall, e.g. "slow-starting pods" or "rollback policy".
    """
    team = tool_context.state.get("user:team")
    if not team:
        return {"status": "error", "error_message": "Caller's team is unknown; ask which team they are on."}
    pager = await client.aio.memory_banks.memories.retrieve(
        name=MEMORY_BANK,
        scope={"team": team},                                   # exact-match scope
        similarity_search_params={"search_query": topic, "top_k": 3},
    )
    return {"status": "success", "team": team,
            "conventions": [item.memory.fact async for item in pager]}


def remember_team_convention(team: str, statement: str) -> None:
    """Admin path (not a model tool): extract and consolidate a team convention."""
    client.memory_banks.memories.generate(
        name=MEMORY_BANK,
        scope={"team": team},
        direct_contents_source={"events": [{"content": {"role": "user", "parts": [{"text": statement}]}}]},
    )
```

| Scope design | Shared by | Risk | Control |
| ------------ | --------- | ---- | ------- |
| `{app_name, user_id}` (ADK default) | One engineer | Low | Default IAM |
| `{team}` | Everyone on the team | One bad write misleads the whole team | Writes through an admin path only; IAM conditions on the scope |
| `{app_name}` only | Every user | Highest blast radius | Avoid for anything extracted from chat |

> **Enterprise reality:** Team memory is shared, persistent and fed by people, which makes it a target. Memory Bank's documentation warns about **memory poisoning**, where false information is stored, and suggests Model Armor, adversarial testing and IAM conditions that limit who can write which scopes. Here, the model can *read* team conventions but only an admin path can *write* them. Module 11 red-teams this boundary. Offline, the lab's `team_memory.py` falls back to a small in-process store with the same contract: exact-match scope, keyword-ranked retrieval and replacement of a superseded convention.

### 6.6 The same ideas in LangGraph

| Concept | ADK | LangGraph / LangChain 1.x |
| ------- | --- | ------------------------- |
| Short-term memory | Session events and state via a `SessionService` | Checkpointer (`InMemorySaver`, `PostgresSaver`) plus `thread_id` |
| Long-term memory | `MemoryService` (Memory Bank) | A store (`InMemoryStore` or a database store) with namespaces and keys |
| Tool access to long-term memory | `tool_context.search_memory(query)` | `runtime.store.get` / `.put` / `.search` |
| Memory types | Topics: preferences, instructions, custom | Semantic (facts), episodic (experiences), procedural (instructions) |
| When memory is written | Callback after each turn; extraction is asynchronous | "In the hot path" (a tool) or "in the background" (a separate task) |

Both frameworks offer the same design choice: writing memories in the hot path is immediate but adds latency and distracts the agent; writing in the background is free for the user but arrives later. Memory Bank's asynchronous extraction is the background option. The ADK quickstart passes `custom_metadata={"wait_for_completion": True}` only so that a demo can read the memory back immediately.

---

## 7. Context in ADK: state, instruction templates, callbacks and caching

### 7.1 What ADK sends on each model call

```mermaid
flowchart TB
    SI["System instruction<br/>static_instruction<br/>never templated"] --> R["LlmRequest"]
    TL["Tool declarations"] --> R
    H["History from session events<br/>compaction summary first,<br/>then retained raw events"] --> R
    MP["Memory preload<br/>PAST_CONVERSATIONS block"] --> R
    DI["Templated instruction<br/>sent as a marked user content<br/>just before the latest turn"] --> R
    UM["Latest user message"] --> R
    R --> CB["before_model_callback<br/>and plugins<br/>last chance to edit"]
    CB --> G["Gemini"]

    style SI fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style TL fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DI fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style UM fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style R fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CB fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

When an agent sets `static_instruction`, ADK sends it as the system instruction and moves the templated `instruction` into the conversation, just before the latest user message. Memory preloads land immediately before that. On later calls in the same turn, after tool results, ADK appends both at the end of the request instead (verified on 2.15.1). The following is the second turn of a short session, captured offline from the engineered agent on 2.15.1 and abridged (` / ` marks a line break):

```text
SYSTEM: You are the Service Desk Agent of the Enterprise Operations Copilot. ...
user  | Priya is the incident commander for INC-2041.
model | function_call save_incident_note(note='IC for INC-2041 is Priya')
user  | function_response save_incident_note: {'status': 'success', 'notes_kept': 1}
model | Noted.
user  | The following content is from your previous conversations with the user. ... / <PAST_CONVERSATIONS> /
        Time: 2026-11-30T10:12:32 / user: Priya is the incident commander for INC-2041. / </PAST_CONVERSATIONS>
user  | The text between <<<BEGIN_SYSTEM_INSTRUCTION>>> and <<<END_SYSTEM_INSTRUCTION>>> below is your own
        system instruction for this turn ... / <<<BEGIN_SYSTEM_INSTRUCTION>>> / Caller:  (team payments-platform). /
        Incident notes so far: - IC for INC-2041 is Priya / <<<END_SYSTEM_INSTRUCTION>>>
user  | Why is payments-api failing?
```

Two details are worth noticing. `{user:display_name?}` rendered as an empty string because nothing set it, which leaves "Caller:  (team …)" with a gap, so seed every key your template uses. And the offline keyword memory recalled a fact from this same session. With the topics configured in §6.3, Memory Bank would not keep an incident role, because it is not a preference, an instruction or a team convention.

That layout does two useful things at once. The system instruction stays byte-identical on every call, which is what prefix caching needs (§7.5). The per-session facts sit right next to the question, which is where lost-in-the-middle says the model attends best (§3.1).

### 7.2 Session state in instructions

| Placeholder | Resolves to | If the key is missing |
| ----------- | ----------- | --------------------- |
| `{incident_notes}` | Session state `incident_notes` | `KeyError` at run time (Module 1 §3.3) |
| `{incident_notes?}` | The value, or an empty string | Empty string |
| `{user:team?}` | User-scoped state `user:team` | Empty string |
| `{app:escalation_minutes?}` | App-scoped state | Empty string |
| `{artifact.runbook_v3}` | The text of an artefact | Error |

State reaches the template only if something wrote it: `create_session(state={...})` at the start, a tool through `tool_context.state`, a callback through `callback_context.state`, or `output_key` on an agent. The lab seeds `user:team` when it creates the session, as an identity system would.

### 7.3 The engineered agent

```python
# service_desk_agent/agent_m02.py: the naive, engineered and memory Service Desk Agents
import os

from google.adk.agents import LlmAgent
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.tools.preload_memory_tool import PreloadMemoryTool

from .agent import INSTRUCTION as M01_INSTRUCTION
from .context_meter import ContextMeter
from .context_policy import caching, enforce_budget, make_compaction, trim_tool_output
from .memory_policy import remember_user_turns
from .ops_tools import fetch_pod_logs, get_runbook, save_incident_note, search_runbook
from .summary_prompt import INCIDENT_SUMMARY_PROMPT
from .team_memory import recall_team_conventions
from .tools import run_diagnostic, search_kb, search_tickets

MODEL = os.environ["AGENT_MODEL"]
APP_NAME = "service_desk_agent"          # matches the folder name, so adk web finds its sessions

# --- naive: everything in, nothing out ---------------------------------------
naive_agent = LlmAgent(
    name="service_desk_agent", model=MODEL, instruction=M01_INSTRUCTION,
    tools=[search_tickets, search_kb, run_diagnostic, get_runbook, fetch_pod_logs],
)

# --- engineered: stable prefix, templated suffix, budgeted tools --------------
STATIC_RULES = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about failing deployments and service incidents.

How to work:
1. If the question does not name a service you can act on, ask ONE clarifying
   question and stop. Do not guess a service name.
2. Check ticket history first, then the knowledge base, then run at most two
   diagnostics. Never call the same tool with the same arguments twice.
3. Cite every ticket (INC-...), article (KB-...) and deployment (DEP-...) you rely on.
4. If a tool returns status "error", read error_message and either fix the
   arguments once or tell the user what you could not check.
5. Your tools are read-only (POL-004). If asked to change something (restart,
   roll back, scale), decline in one sentence and call no tools.
6. For runbooks, call search_runbook with the symptom. Logs arrive trimmed to the
   signal lines; do not fetch the same deployment's logs twice.
7. The conversation may begin with a summary of earlier messages. Trust it for
   decisions and IDs; if it lacks something you need, say so instead of guessing.
   When a decision, owner, measurement or open action is stated, save it with
   save_incident_note.

Answer in at most five sentences: likely cause, evidence, next step."""

DYNAMIC_CONTEXT = """Caller: {user:display_name?} (team {user:team?}).
Incident notes so far: {incident_notes?}"""

engineered_agent = LlmAgent(
    name="service_desk_agent", model=MODEL,
    static_instruction=STATIC_RULES,          # identical on every call: cacheable prefix
    instruction=DYNAMIC_CONTEXT,              # templated per session; sent after the prefix
    tools=[search_tickets, search_kb, run_diagnostic, search_runbook, fetch_pod_logs, save_incident_note],
    after_tool_callback=trim_tool_output,
    before_model_callback=enforce_budget,
)

# --- memory: the engineered agent plus user and team long-term memory --------
MEMORY_RULES = """
Memory:
8. Past preferences may appear in a PAST_CONVERSATIONS block. Follow them unless
   the user overrides them now.
9. For how the caller's team prefers to run deployments and incidents, call
   recall_team_conventions. POL- policies outrank team conventions, and team
   conventions outrank the knowledge base."""

memory_agent = engineered_agent.clone(update={
    "static_instruction": STATIC_RULES + "\n" + MEMORY_RULES,
    "tools": [*engineered_agent.tools, PreloadMemoryTool(), recall_team_conventions],
    "after_agent_callback": remember_user_turns,
})


def build_app(agent: LlmAgent = memory_agent, *, compact: bool = True, cache: bool = False,
              summary_prompt: str | None = INCIDENT_SUMMARY_PROMPT) -> App:
    """One App per experiment arm; each gets its own ContextMeter (``app.plugins[0]``)."""
    return App(
        name=APP_NAME,
        root_agent=agent,
        plugins=[ContextMeter(), ReflectAndRetryToolPlugin(max_retries=2)],
        events_compaction_config=make_compaction(summary_prompt) if compact else None,
        context_cache_config=caching if cache else None,
    )


app = build_app()                          # the Module 2 Solution Build: what adk web serves
```
    )
```

The engineered agent keeps Module 1's five rules, including the read-only rule 5 from Module 1 Lab 03, so the frozen benchmark B01–B15 still passes (Lab 02 Part 5). The memory agent adds `PreloadMemoryTool`, `recall_team_conventions` and two rules, so arms B and C measure the context policy alone and arm D adds memory on top. Rule 8 settles one conflict in advance: memory is guidance, and the user's current words win. Rule 9 does the same for policy over team conventions and team conventions over the knowledge base. Add precedence rules like this wherever two context sources can disagree, rather than leaving the model to guess (§3.1, conflicting instructions).

### 7.4 Callbacks and plugins as context hooks

| Hook | Where you attach it | Signature (keyword names must match) | Context use |
| ---- | ------------------- | ------------------------------------ | ----------- |
| `before_model_callback` | Agent | `(callback_context, llm_request)` | Edit this request only: mask, trim, inject (§5.3) |
| `after_tool_callback` | Agent | `(tool, args, tool_context, tool_response)` | Shrink a result before it is stored (§5.3) |
| `after_agent_callback` | Agent | `(callback_context)` | Write to memory (§6.4) |
| Plugin `before_model_callback` | `App(plugins=[...])` | `(self, *, callback_context, llm_request)` | App-wide metering or filtering (§4.2) |
| Plugin `after_tool_callback` | `App(plugins=[...])` | `(self, *, tool, tool_args, tool_context, result)` | App-wide trimming policy |
| `ContextFilterPlugin(num_invocations_to_keep=n)` | `App(plugins=[...])` | Built in | Crude history cut: keep the last *n* invocations |

> **Common trap:** Copying an agent callback into a plugin. The agent's `after_tool_callback` receives `args` and `tool_response`; the plugin hook receives `tool_args` and `result`. ADK passes them by keyword, so a mismatched name is an error, not a silent rename. Plugins also run for every agent in the app, sub-agents included, which is what you want for a meter and not always what you want for trimming. They also run **before** the agent's own callbacks, so a plugin that records requests sees them before `enforce_budget` edits them (Lab 02 Part 3).

> **Outline vs current API:** In ADK 2.x, `google.adk.agents.callback_context.CallbackContext` is an alias of the unified `Context` class (verified: `CallbackContext is Context` on 2.15.1), so callbacks gain the memory helpers `add_events_to_memory`, `add_session_to_memory` and `search_memory`. Older code that imports `CallbackContext` keeps working.

### 7.5 Context caching on Vertex AI

```mermaid
flowchart TD
    Q1{"Is a large part of<br/>every request identical<br/>across calls?"} -->|no| NO["Caching cannot help:<br/>compress first"]
    Q1 -->|yes| Q2{"Is that prefix above<br/>the model's minimum,<br/>4,096 tokens on Gemini 3 and 4?"}
    Q2 -->|no| NO
    Q2 -->|yes| Q3{"Gemini 4 model?"}
    Q3 -->|yes| IMP["Implicit caching only:<br/>keep the prefix stable,<br/>put static content first"]
    Q3 -->|no| Q4{"Many calls reuse it<br/>within the TTL?"}
    Q4 -->|yes| EXP["Explicit cache:<br/>ContextCacheConfig<br/>or client.caches.create"]
    Q4 -->|no| IMP

    style Q1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q3 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q4 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style NO fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style IMP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style EXP fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

Caching does not shrink the context. It lowers the price, and usually the latency, of re-sending an identical prefix.

| | Implicit caching | Explicit caching |
| - | ---------------- | ---------------- |
| Enabled | By default, in every Google Cloud project | When you create a cache |
| Discount on cached input tokens | 90% | 90% on Gemini 2.5 and later (75% on Gemini 2.0) |
| Storage charge | None | Yes, for the time the cache is kept |
| Lifetime | Up to 24 hours; most entries are evicted earlier | Your TTL (60 minutes by default in the API; no maximum) |
| Minimum cacheable size | 4,096 tokens for Gemini 3 (with exceptions) and Gemini 4; 6,144 for some models, including 3.7 and 3.8 Flash; 2,048 for Gemini 2 | Same table |
| Gemini 4 models | Supported; prefixes of 4,096 tokens or more; durable caching on by default | **Not supported**: remove `cached_content` references |
| Your control | Keep the prefix stable and put static content first | Cache name, contents and TTL |

> **Outline vs current API:** The outline's "context caching on Vertex AI" now has two paths, and the model decides which one you get. On the `gemini-3.5-flash` lab model, explicit caching works. On the Gemini 4 models (`gemini-4-argon` is GA since 13 October 2026), explicit caching is not supported and only implicit caching applies. ADK's `ContextCacheConfig` docstring says it "has no effect on a model that does not support explicit context caching, such as Gemini 4". The caching overview also announces changes to Gemini 4 cache control from 12 January 2027, so re-check before you rely on either behaviour.

In ADK, explicit caching is one setting on the `App`:

```python
from google.adk.agents.context_cache_config import ContextCacheConfig

caching = ContextCacheConfig(min_tokens=4096, ttl_seconds=900, cache_intervals=10)
# App(..., context_cache_config=caching): see build_app(cache=True) in §7.3
```

| Setting | Default | Meaning (ADK 2.15.1) |
| ------- | ------- | -------------------- |
| `min_tokens` | 0 | Compared with the **previous** request's prompt token count, so the first request of a session is never cached. The model's own minimum always applies. |
| `ttl_seconds` | 1,800 | Cache lifetime |
| `cache_intervals` | 10 | Maximum uses before ADK refreshes the cache (1–100) |

ADK's explicit cache holds the system instruction, the tool declarations and the leading contents of the request. ADK fingerprints them and reuses the cache only while they are unchanged.

> **Common trap:** Enabling caching and compression and expecting both savings to add up. Compaction replaces early events with a summary, and masking rewrites earlier tool results. Both change the request's prefix, so the cache misses and is rebuilt. A compressed request is also small: in the lab, arm C's cacheable prefix is about 4,500 tokens, just above the 4,096-token minimum, so an explicit cache saves a little and is rebuilt after every compaction (Lab 04). Compress first. Then cache what remains stable and large: the static rules, the tool declarations and, in the stretch design (§8.1), a reference document. `enforce_budget` masks only when the request is over budget for exactly this reason.

---

## 8. Stretch: long context vs retrieval, and compaction for long-running tasks

### 8.1 Long context vs retrieval

```mermaid
flowchart LR
    subgraph LC["Long context"]
        direction TB
        LC1["Put the whole corpus<br/>in the window"] --> LC2["Simple, no retrieval misses,<br/>pays for every token,<br/>suffers rot"]
    end
    subgraph RT["Retrieval"]
        direction TB
        RT1["Fetch the relevant<br/>pieces per question"] --> RT2["Small, cheap requests,<br/>quality depends on<br/>retrieval recall"]
    end

    style LC fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style RT fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style LC1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style LC2 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style RT1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RT2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Gemini's windows are large: Gemini 3 models accept 1,048,576 input tokens, and Gemini 4 models have a unified 1,048,576-token limit that covers input and output together. Size is rarely the deciding factor.

| Factor | Favours long context | Favours retrieval |
| ------ | -------------------- | ----------------- |
| Corpus size | Fits comfortably, with room for history | Larger than the window, or growing |
| Reuse | The same corpus serves many questions (cache it) | Each question touches a different slice |
| Question type | Needs global synthesis ("summarise every change") | Needs a specific fact or section |
| Freshness | Static for the session | Changes during the session (tickets, status) |
| Auditability | Citation is hard to pin down | Each answer cites the retrieved chunk |
| Cost per question | High, unless cached | Low |
| Failure mode | Context rot, lost in the middle | Retrieval misses (Module 3 measures hit rate and MRR) |

A useful hybrid for the service desk: cache the stable, mid-sized reference material in the prefix, such as the payments-api runbook at about 7,100 tokens, which clears the caching minimum. Then retrieve everything that changes, such as tickets, status and logs. The cache makes the runbook cheap, but it does not make it free of attention cost, so measure C03 and C04 with and without it.

### 8.2 Compaction for long-running tasks

```mermaid
stateDiagram-v2
    [*] --> Raw: turns accumulate
    Raw --> Check: after each invocation
    Check --> Raw: below threshold
    Check --> Summarise: threshold or interval reached
    Summarise --> Raw: summary replaces the range, newest events kept
    Raw --> Notes: decision or owner stated
    Notes --> Raw: notes re-injected every turn

    classDef busy fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    classDef focus fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    classDef kept fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    class Raw,Check busy
    class Summarise focus
    class Notes kept
```

An incident that runs for hours, or an agent that works through a long task list, needs compaction to run repeatedly without losing the thread. ADK offers two triggers:

```python
from google.adk.apps.app import EventsCompactionConfig

by_tokens = EventsCompactionConfig(token_threshold=20_000, event_retention_size=10)   # §5.3
by_turns = EventsCompactionConfig(compaction_interval=5, overlap_size=1)   # every 5 new invocations
```

| Trigger | Fires | Good for | Watch out for |
| ------- | ----- | -------- | ------------- |
| Token threshold | When the request reaches a size | Bursty sessions with big tool results | Summaries come at irregular points |
| Sliding window (`compaction_interval`, `overlap_size`) | Every *n* new user invocations, overlapping *k* previous ones | Steady chat-like sessions | Small sessions get summarised for no gain |

Three practices keep long-running compaction honest:

1. **Notes alongside summaries.** Facts that must never drift belong in state (§5.1), not only in a summary of a summary. Anthropic's guide calls this structured note-taking.
2. **IDs verbatim.** Ask the summariser to copy IDs exactly. A summary that says "the earlier incident" instead of `INC-2017` breaks citations (Module 1 §8.3) and later tool calls.
3. **Re-verify, don't trust.** Rolling summaries carry errors forward. When a summarised fact drives an action, re-check it with a tool. Rule 6 in §7.3 tells the agent to say what is missing instead of guessing.

The LangChain equivalent is middleware on `create_agent`:

```python
import os

from langchain.agents import create_agent
from langchain.agents.middleware import ClearToolUsesEdit, ContextEditingMiddleware, SummarizationMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from service_desk_agent.ops_tools import fetch_pod_logs, search_runbook

agent = create_agent(
    model=f"google_genai:{os.environ['AGENT_MODEL']}",
    tools=[search_runbook, fetch_pod_logs],
    middleware=[
        SummarizationMiddleware(model=f"google_genai:{os.environ['AGENT_MODEL']}",
                                trigger=("tokens", 20_000), keep=("messages", 10)),
        ContextEditingMiddleware(edits=[ClearToolUsesEdit(trigger=8_000, keep=3)]),
    ],
    checkpointer=InMemorySaver(),       # short-term memory per thread_id
)
```

| ADK | LangChain 1.x middleware |
| --- | ------------------------ |
| `EventsCompactionConfig(token_threshold, event_retention_size)` | `SummarizationMiddleware(trigger=("tokens", n), keep=("messages", k))` |
| `enforce_budget` (observation masking) | `ContextEditingMiddleware(edits=[ClearToolUsesEdit(...)])` |
| `ContextFilterPlugin(num_invocations_to_keep=n)` | Trimming messages in a `@before_model` hook |

> **Outline vs current API:** `SummarizationMiddleware`'s older `max_tokens_before_summary` and `messages_to_keep` parameters are deprecated in favour of `trigger` and `keep`. If `trigger` is omitted, summarisation never runs automatically. The construction above was verified to return a `CompiledStateGraph` on `langchain` 1.5.2.

---

## 9. Hands-on lab: the 300-message incident thread

> **Runtime companion:** [`labs/module-02/`](../labs/module-02/README.md) runs everything in this section,
> starting from the Module 1 Solution Build. Every lab also runs offline on the scripted stand-in.
>
> | Lab | Level | Time | Covers |
> | --- | ----- | ---- | ------ |
> | [01 Measure the naive agent on the 300-message thread](../labs/module-02/lab-01-measure-naive-agent.md) | Beginner | 30 min | H1 · H2 (measure) |
> | [02 Apply a context policy: select, trim, budget and compact](../labs/module-02/lab-02-apply-context-policy.md) | Beginner → Intermediate | 30 min | H2 (budget, compaction, trimming) |
> | [03 Add long-term memory and compare before and after](../labs/module-02/lab-03-add-long-term-memory.md) | Intermediate | 25 min | H2 (memory, compare) · H4 |
> | [04 Measure context caching on and off](../labs/module-02/lab-04-context-caching.md) (extension) | Intermediate | 20 min | H3 |

| ID | Outline hands-on (verbatim) | Suggested minutes | Section |
| -- | --------------------------- | ----------------- | ------- |
| H1 | Use case: a 300-message agent incident thread with logs - the naive agent drowns in tokens; the engineered agent keeps a running summary, pulls only relevant runbook sections and trims tool output | 10 | §9.1 |
| H2 | Lab: measure tokens and quality with unmanaged context; apply a budget, compaction and trimming; add long-term memory of team preferences; compare before and after | 70 | §9.2 |
| H3 | Extension: measure Vertex AI context caching on and off for cost and latency | 20 | §9.3 |
| H4 | Solution Build: context policy; long-term memory for user and team preferences | 5 | §9.4 |

```mermaid
flowchart LR
    H1["H1 Use case<br/>naive vs engineered<br/>demo"] --> A["H2 Arm A<br/>naive baseline"]
    A --> B["H2 Arm B<br/>budget, select, trim"]
    B --> C["H2 Arm C<br/>+ compaction, notes"]
    C --> D["H2 Arm D<br/>+ user and team memory"]
    D --> H3["H3 Caching<br/>on vs off"]
    H3 --> H4["H4 Commit the<br/>context policy"]

    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style D fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

```text
labs/module-02/
├── README.md · lab-0N-*.md        # module guide and four lab guides
├── service_desk_agent/            # the Module 1 package (agent.py, tools.py) + the files below
│   ├── agent_m02.py               # naive_agent, engineered_agent, memory_agent, build_app(), app (§7.3)
│   ├── context_meter.py           # ContextMeter plugin (§4.2)
│   ├── context_policy.py          # trim_tool_output, enforce_budget, make_compaction, caching (§5.3, §7.5)
│   ├── summary_prompt.py          # INCIDENT_SUMMARY_PROMPT (§5.3)
│   ├── memory_policy.py           # memory_service(), remember_user_turns (§6.4)
│   ├── team_memory.py             # recall_team_conventions, remember_team_convention (§6.5)
│   └── ops_tools.py               # get_runbook, search_runbook, fetch_pod_logs, save_incident_note
├── data/                          # Module 1 fixtures + inc-2041-thread.jsonl (300 messages),
│                                  # runbooks/payments-api.md (8 sections), logs/DEP-8812.log (401 lines), probes.jsonl
├── measure.py                     # cost_usd, seed_thread, run_arm, thread_arm, memory_arm, breakdown
├── run_experiment.py              # arms A-D (--cache for H3); writes outputs/m02_context.jsonl
├── run_benchmark.py · harness.py  # B01-B15 against v1, engineered or memory agent
├── create_memory_bank.py          # §6.3 (trainer-run if the project is shared)
├── cache_check.py                 # §9.3
├── notebooks/ · solutions/ · templates/
└── outputs/                       # git-ignored (labs/**/outputs/)
```

Add to the repo-root `.env` (Module 1 §3.2 has the rest; all four are optional, and each has a fallback):

```ini
SUMMARY_MODEL=gemini-3.5-flash       # or a cheaper Flash-Lite model; empty means AGENT_MODEL
MEMORY_BANK_ID=<id from create_memory_bank.py>   # empty: ADK's in-memory store
PRICE_INPUT_PER_MTOK=<USD per 1M input tokens for AGENT_MODEL, from the pricing page>
PRICE_OUTPUT_PER_MTOK=<USD per 1M output tokens>   # empty: placeholder prices of 1 and 4
```

### 9.1 The use case (H1)

The trainer runs one question against both agents on the same seeded thread and shows the dev UI's request view for each.

| | Naive agent (Module 1 v1 plus raw tools) | Engineered agent |
| - | ---------------------------------------- | ---------------- |
| History sent | All 300 messages, about 48,000 tokens | A running summary plus the newest 10 events |
| Runbook | `get_runbook`: all 8 sections, about 7,100 tokens | `search_runbook`: 2 sections, about 800 tokens |
| Logs | 401 raw lines, about 5,300 tokens | 13 signal lines, about 270 tokens |
| Durable facts | Buried at messages 13, 41, 151 | `incident_notes` in state, next to the question |
| Preferences | Re-stated every session | Recalled from Memory Bank |

Token figures are the lab fixtures measured at four characters per token (Lab 01 Part 2).

### 9.2 The lab (H2)

**Step 1: the probes.** Seven questions with checkable answers, spread across the thread and across sessions, plus an unscored opening task T01 that makes the agent pull the runbook and the DEP-8812 logs, as an on-call engineer would. `measure.is_correct` normalises case, hyphens and durations ("41 seconds" becomes "41 s"), and `a|b` accepts either term:

```json
{"id": "C01", "arm": "thread", "position": "early", "question": "Who is the incident commander for INC-2041?", "expect": ["Priya"]}
{"id": "C03", "arm": "thread", "position": "middle", "question": "How long does payments-api take to start, and how much of that is cache warm-up?", "expect": ["41 s", "35 s"]}
{"id": "C07", "arm": "memory", "position": "new session", "question": "What does my team prefer for slow-starting pods?", "expect": ["startupProbe|startup probe"]}
```

**Step 2: the measurement harness.** `seed_thread` replays the 300 messages into a session without calling the model, which is cheap and identical for every arm. `run_arm` asks every probe in that one long-running session, as an on-call engineer would, and adds the summariser's usage that plugins cannot see (§4.2).

```python
# measure.py (excerpt): tokens, cost, latency and probe accuracy for one arm of the experiment
PRICE_IN = float(os.environ.get("PRICE_INPUT_PER_MTOK") or 1.0)     # USD per 1M input tokens (pricing page)
PRICE_OUT = float(os.environ.get("PRICE_OUTPUT_PER_MTOK") or 4.0)   # USD per 1M output (incl. thinking) tokens
CACHED_DISCOUNT = 0.90                                                # cached input on Gemini 2.5 and later


def cost_usd(prompt: int, cached: int, output: int) -> float:
    """Input tokens include cached ones; explicit-cache storage is billed separately."""
    fresh = prompt - cached
    return (fresh * PRICE_IN + cached * PRICE_IN * (1 - CACHED_DISCOUNT) + output * PRICE_OUT) / 1e6


async def seed_thread(session_service, app_name: str, user_id: str, session_id: str,
                      thread: Path = THREAD, state: dict | None = None):
    """Replay the 300-message thread into a session without calling the model."""
    session = await session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=session_id, state=state or {})
    for m in map(json.loads, thread.read_text(encoding="utf-8").splitlines()):
        await session_service.append_event(session, Event(
            author=m["author"], invocation_id=f"seed-{(m['seq'] + 1) // 2:03d}",
            content=types.Content(role="user" if m["author"] == "user" else "model",
                                  parts=[types.Part(text=m["text"])])))
    return session


async def run_arm(arm: str, runner: Runner, meter, probes: list[dict], user_id: str, session_id: str) -> list[dict]:
    """Ask every probe in one long-running session and return one measured row per probe."""
    rows, counted = [], set()
    for probe in probes:
        meter.calls.clear()
        started = time.perf_counter()
        answer = await ask(runner, user_id, session_id, probe["question"])
        latency = time.perf_counter() - started
        calls = list(meter.calls)
        session = await runner.session_service.get_session(
            app_name=runner.app_name, user_id=user_id, session_id=session_id)
        for e in session.events:            # summariser calls bypass plugins: read their usage here
            if e.actions.compaction and e.usage_metadata and e.id not in counted:
                counted.add(e.id)
                calls.append({"agent": "summariser", "prompt": e.usage_metadata.prompt_token_count or 0,
                              "cached": 0, "output": e.usage_metadata.candidates_token_count or 0})
        rows.append({
            "arm": arm, "id": probe["id"], "position": probe["position"],
            "correct": is_correct(answer, probe["expect"]),
            "model_calls": len(calls),
            "prompt_tokens": sum(c["prompt"] for c in calls),
            "cached_tokens": sum(c["cached"] for c in calls),
            "cache_hits": sum(1 for c in calls if c["cached"]),
            "max_request": max((c["prompt"] for c in calls), default=0),
            "cost_usd": round(sum(cost_usd(c["prompt"], c["cached"], c["output"]) for c in calls), 5),
            "latency_s": round(latency, 2),
            "answer": answer[:240],
        })
    return rows
```
```

**Step 3: the arms.** Each arm changes one layer of the policy, so the differences between arms are attributable:

```python
# run_experiment.py (excerpt): arms A-C on the seeded thread, then arm D (memory) in fresh sessions
async def run(arms: list[str], cache: bool) -> list[dict]:
    import measure
    from service_desk_agent.agent_m02 import build_app, engineered_agent, memory_agent, naive_agent
    from service_desk_agent.memory_policy import memory_service

    plan = {
        "A": ("A_naive", lambda c: build_app(naive_agent, compact=False, cache=c)),
        "B": ("B_budgeted", lambda c: build_app(engineered_agent, compact=False, cache=c)),
        "C": ("C_compacted", lambda c: build_app(engineered_agent, compact=True, cache=c)),
    }
    rows: list[dict] = []
    for arm in arms:
        if arm in plan:
            name, make = plan[arm]
            rows += await measure.thread_arm(name, make(False), memory_service())
            if cache and arm in ("A", "C"):
                rows += await measure.thread_arm(f"{name}+cache", make(True), memory_service())
        elif arm == "D":
            rows += await measure.memory_arm("D_memory", build_app(memory_agent), memory_service())
    return rows
```

`measure.thread_arm` seeds the thread with `CALLER_STATE` (`user:team`, `user:display_name`) and asks
T01 and C01–C05; `measure.memory_arm` states the preference *"Format for future answers: three bullets,
and always mention the rollback option."* in one session, seeds the team convention through the admin
path, and asks C06 and C07 in a new session. Run it all with `python run_experiment.py` from `labs/module-02`.
```

For C07 to pass, the team's convention must be seeded once through the admin path: `memory_arm` calls `remember_team_convention("payments-platform", "We prefer a startupProbe over longer readiness timeouts for slow-starting pods.")` (§6.5). Memory Bank extracts asynchronously, so the lab passes `wait_for_completion` before arm D reads it back.

Results of an offline run with the lab's stand-in model (four characters per token, deterministic) and **placeholder** prices of 1 and 4 USD per million input and output tokens, not Gemini's prices. The stand-in imitates lost-in-the-middle with a fixed rule (above 8,000 tokens it reads only the first 15% and the last 40% of the conversation), so treat the `correct` column as an illustration and measure your own on Gemini. Latency offline is simulated:

```text
A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755  latency 2.3s  failed C03,C04,C05
B_budgeted        correct 3/5  prompt tokens  403,545  largest request 50,800  cost $0.4047  latency 2.0s  failed C03,C04
C_compacted       correct 5/5  prompt tokens   83,551  largest request 47,270  cost $0.0857  latency 0.7s
D_memory          correct 2/2  prompt tokens    4,447  largest request  1,532  cost $0.0049  latency 0.1s
```

| Arm | Change | Prompt tokens, T01 + 5 probes | Middle probes C03, C04 | Reading the result |
| --- | ------ | ----------------------------- | ---------------------- | ------------------ |
| A | None: Module 1 agent, raw tools | ~474k | Fail | Every call re-sends about 48k tokens of thread plus 12k of raw tool output |
| B | `search_runbook`, `trim_tool_output`, `enforce_budget` | ~404k (15% fewer) | Fail | Trimming saved 12k per call and recovered C05, but the history is still the prompt. Budget masking cannot touch chat text. |
| C | B plus compaction and notes | ~84k (82% fewer) | Pass | The summariser reads about 47k tokens once; every later call is under 5,000. |
| D | C plus user and team memory, new session | ~4.4k for 2 probes | n/a | Preferences arrive without the thread |

**Step 4: rerun the Module 1 benchmark.** Run `python run_benchmark.py --agent engineered --compare outputs/m02_bench_v1.jsonl` from `labs/module-02` (Lab 02 Part 5); the baseline file comes from `--agent v1` (Lab 01 Part 1). Offline, both the engineered and the memory agent keep 15/15. The context policy must not regress B01–B15. Watch the ambiguous cases (B02, B07, B12): a too-small `event_retention_size` can drop the clarifying turn.

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| Arm B barely moves the token count | Budget per component; the history dominates | §4.1 |
| C03 and C04 fail in arm A but pass in arm C | Lost in the middle; context rot | §3.1 |
| Arm C's opening task costs more than its probes | The summariser reads the full thread once; meter it | §4.2, §5.3 |
| Prompt tokens stop dropping after the threshold | Summariser failure falls back silently | §5.3 |
| The memory probe C06 passes in a new session | Memory Bank extraction and preload | §6.2, §6.4 |
| A tool result in the request says `"status": "elided"` | Observation masking over budget | §5.3 |
| `ValueError: Cannot add events to memory` | Memory service missing on the `Runner` | §6.4 |

### 9.3 Extension: context caching on and off (H3)

Run arms A and C twice each: with `build_app(..., cache=False)` and with `cache=True`. Compare `cached_tokens`, cost and latency. Then confirm the effect outside ADK with the raw SDK:

```python
# cache_check.py: explicit cache with google-genai, outside ADK
import os

from google import genai
from google.genai import types

client = genai.Client()                                  # Vertex via the .env variables
runbook = open("data/runbooks/payments-api.md", encoding="utf-8").read()   # ~7,100 tokens: above the minimum
cache = client.caches.create(model=os.environ["AGENT_MODEL"], config=types.CreateCachedContentConfig(
    display_name="payments-api-runbook", ttl="900s",
    system_instruction="You are the Service Desk Agent. Answer from the runbook.",
    contents=[types.Content(role="user", parts=[types.Part(text=runbook)])]))
for question in ("What does the runbook say about slow start-up?", "How is a rollback approved?"):
    resp = client.models.generate_content(model=os.environ["AGENT_MODEL"], contents=question,
                                          config=types.GenerateContentConfig(cached_content=cache.name))
    u = resp.usage_metadata
    print(f"prompt={u.prompt_token_count} cached={u.cached_content_token_count}")
client.caches.delete(name=cache.name)                    # storage is billed until it expires or is deleted
```

Representative output on `gemini-3.5-flash`:

```text
prompt=7,1xx cached=7,0xx
prompt=7,1xx cached=7,0xx
```

| Arm | Explicit cache | Cached share of prompt tokens | Relative cost (offline) | Why |
| --- | -------------- | ----------------------------- | ----------------------- | --- |
| A naive | Off | 0% offline; on Gemini, implicit caching is on by default | 100 | The thread grows append-only, so implicit hits are likely but not guaranteed |
| A naive | On | 72% | 35 | A large, stable prefix: caching's best case |
| C compacted | Off | 0% | 18 | Compression removed the tokens instead of discounting them |
| C compacted | On | 30% | 13 | The prefix, about 4,500 tokens, is just above the 4,096-token minimum and is rebuilt after compaction |

> **Engineering takeaway:** Caching made the naive agent cheaper but not better: C03 and C04 still fail, because the model still reads 49k tokens. Compression made it cheaper *and* better. Caching is a pricing tool for context you have decided to keep.

If `AGENT_MODEL` names a Gemini 4 model, `client.caches.create` is rejected and ADK's `ContextCacheConfig` has no effect. Measure implicit caching only, by comparing `cached_content_token_count` across repeated calls with a stable prefix of at least 4,096 tokens.

### 9.4 Solution Build (H4)

Commit the context policy and memory wiring, plus a short `CONTEXT_POLICY.md` that records the decisions and the numbers that justify them. Lab 03 Part 5 writes it from your measurements; a reference is in `labs/module-02/solutions/CONTEXT_POLICY.md`:

| Policy item | Value | Evidence |
| ----------- | ----- | -------- |
| Request budget | 12,000 tokens (soft) | §4.1 table, arm C meter |
| Compaction | Token threshold 20,000; keep 10 events; incident summary prompt | Arm C, probes C01–C05 |
| Tool output | Logs trimmed to WARN/ERROR/start-up lines; runbooks by section | Arm B |
| Durable facts | `incident_notes` in session state, at most 12 | Ablation (§4.1) |
| User memory | Memory Bank, scope `{app_name, user_id}`, user turns only, preload | Probe C06 |
| Team memory | Memory Bank, scope `{team}`, admin writes only, read by tool | Probe C07 |
| Caching | Decided from Lab 04's numbers: on for the naive arm's long prefix; for the engineered agent only if it saves more than about 10% | H3 (Lab 04 Part 4) |

```bash
# (terminal)
git add labs/module-02/service_desk_agent labs/module-02/CONTEXT_POLICY.md
git commit -m "M02: context policy (budget, compaction, trimming) and user/team memory"
```

> **Production baseline:** Keep the probe set with the benchmark. Module 10 folds C01–C07 into the golden dataset next to B01–B15, and Module 12 turns the `ContextMeter` rows into cost per answer.

---

## 10. Bridging to the rest of the course

The rows follow the outline's teaching order. Module 4 (fine-tuning) is taught on Day 3, after the MCP modules (6–7), not between Modules 3 and 5.

| Question this module raises | Answered in | Day |
| --------------------------- | ----------- | --- |
| `search_runbook` is keyword matching. How should the agent retrieve, route across sources and check its own answer? | Module 3 — Agentic RAG | 2 |
| Incident notes live in session state. How does a long investigation survive a restart and pause for a human? | Module 5 — Durable Workflows with LangGraph | 2 |
| A tuned model needs fewer instruction tokens. When is tuning cheaper than context? | Module 4 — Fine-Tuning LLMs on Vertex AI | 3 |
| Isolation used one sub-agent. How do specialists with scoped toolsets keep their own context? | Module 8 — Specialist Agents | 3 |
| How do agents in a team share context without sharing everything? | Module 9 — Multi-Agent Systems & Human-in-the-Loop | 3 |
| The probes are a script. How do they become calibrated, regression-tested metrics? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| Team memory can be poisoned. How do you red-team memory and knowledge sources? | Module 11 — Security, Guardrails & Governance | 4 |
| The meter counts tokens. What is the cost per ticket, and where should you cut? | Module 12 — Observability, AI Economics & Cost Engineering | 4 |
| Sessions and memory run locally. What changes on Agent Runtime with managed sessions and Memory Bank? | Module 13 — Production Deployment & AgentOps | 4 |

```mermaid
flowchart LR
    M["Day 1 · Module 2:<br/>context policy<br/>+ memory"] --> NEXT["Day 2 · Module 3:<br/>agentic RAG"]
    NEXT --> DUR["Day 2 · Module 5:<br/>durable state"]
    DUR --> EVAL["Day 3 · Module 10:<br/>probes join<br/>the harness"]
    EVAL --> COST["Day 4 · Module 12:<br/>cost per answer"]

    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style DUR fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style EVAL fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style COST fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

---

## 11. Key takeaways

1. **The context window is working memory:** It is small, expensive and attention-limited, so compile a view for each call and keep the durable data outside it.
2. **Context fails long before the window is full:** Rot, distraction, conflicting instructions, poisoned or stale facts and lost-in-the-middle all appear at tens of thousands of tokens. Detect them with position-aware probes.
3. **Budget per component:** Give each part of the request a token ceiling, a technique that enforces it and an ablation result that justifies it.
4. **Write, select, compress, isolate:** Notes in state, just-in-time sections, trimmed results and running summaries, and sub-agents with their own windows each fix a different failure.
5. **Compress at the right layer:** `after_tool_callback` shrinks what is stored, `before_model_callback` shrinks one request, and `EventsCompactionConfig` replaces history with a summary.
6. **Meter everything, including the summariser:** Plugin hooks see agent model calls; compaction usage lives on the compaction event.
7. **State is for known keys; memory is for extracted knowledge:** Use `user:` state for identity facts and Memory Bank for preferences that emerge in conversation.
8. **Scope is a memory design decision:** ADK scopes memory to app and user. Team memory needs its own scope, controlled writes and IAM conditions.
9. **Only people's words go to memory:** Filtering to user turns keeps model guesses and tool output from becoming permanent, poisoned context.
10. **Compress first, then cache:** Caching lowers the price of a stable, large prefix. It does not fix rot, it misses when compaction rewrites the prefix, and Gemini 4 models support implicit caching only.

---

## 12. Glossary

| Term | Definition |
| ---- | ---------- |
| **Context engineering** | Curating and maintaining the set of tokens a model sees on each call, across instructions, history, tool results and memory |
| **Context window** | The maximum tokens a model accepts per request; the agent's working memory |
| **Working context** | The request actually sent on one model call, compiled from durable stores |
| **Context rot** | Falling recall and reasoning quality as input length grows, even far below the window limit |
| **Context distraction** | The model over-attending to long context, such as repeating past actions, instead of reasoning |
| **Context clash** | Conflicting information or instructions in the same context |
| **Context poisoning** | An error or hallucination that enters the context and is repeatedly reused |
| **Lost in the middle** | The tendency of models to use information at the start and end of a context better than in the middle |
| **Context budget** | A per-component token ceiling for the request, with the mechanism that enforces it |
| **Ablation** | Removing one context component and measuring the change in quality, to find its contribution |
| **Context probe** | A question about a fact planted at a known position in a long session, with a checkable answer |
| **Observation masking** | Replacing older tool results in a request with short stubs, keeping call and response pairs |
| **Event compaction** | ADK's replacement of a range of session events with an LLM-written summary in future requests |
| **Running summary** | The rolling summary that compaction keeps up to date as a session grows |
| **Incident notes** | Durable facts written to session state by a tool and templated into every request |
| **Just-in-time context** | Loading data through tools when a turn needs it, instead of up front |
| **`static_instruction`** | An ADK agent's fixed system instruction, sent unprocessed and suited to caching |
| **State prefix** | `temp:`, `user:` or `app:` on a state key, setting its scope and lifetime |
| **Long-term memory** | Knowledge kept across sessions, searched rather than read by key |
| **Memory Bank** | Google's managed service that extracts, consolidates and retrieves long-term memories by scope |
| **Memory scope** | The key–value identity that a memory belongs to; retrieval matches it exactly |
| **Memory topic** | A managed or custom category that decides which information Memory Bank keeps |
| **Consolidation** | Merging newly extracted facts with existing memories in the same scope |
| **Memory poisoning** | False or malicious information stored in long-term memory and recalled later |
| **Implicit caching** | Automatic, discounted reuse of a repeated prompt prefix, on by default |
| **Explicit caching** | A cache you create with contents and a TTL, referenced by name, with storage charges |
| **`ContextMeter`** | This module's plugin that records prompt, cached and output tokens and latency per model call |

---

## 13. References

**Google ADK**

- Context compression (event compaction) — <https://adk.dev/context/compaction/>
- Model context caching — <https://adk.dev/context/caching/>
- Agent context overview — <https://adk.dev/context/>
- Sessions — <https://adk.dev/sessions/session/>
- State — <https://adk.dev/sessions/state/>
- Memory — <https://adk.dev/sessions/memory/>
- Plugins — <https://adk.dev/plugins/>
- Callbacks — <https://adk.dev/callbacks/>
- `adk-python` releases — <https://github.com/google/adk-python/releases>
- Architecting efficient context-aware multi-agent framework for production (Google Developers Blog) — <https://developers.googleblog.com/architecting-efficient-context-aware-multi-agent-framework-for-production/>

**Google Cloud**

- Agent Platform Memory Bank overview — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank>
- Memory Bank API quickstart — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/api-quickstart>
- Set up Memory Bank (topics, TTL, models) — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/setup>
- Generate memories — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/generate-memories>
- Context caching overview — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/context-cache/context-cache-overview>
- Get started with Gemini 4 — <https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/start/get-started-with-gemini-4>
- Model versions and lifecycle — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions>
- Count tokens — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/get-token-count>

**LangChain & LangGraph**

- LangGraph memory concepts — <https://docs.langchain.com/oss/python/langgraph/memory>
- Short-term memory (LangChain agents) — <https://docs.langchain.com/oss/python/langchain/short-term-memory>
- Long-term memory (LangChain agents) — <https://docs.langchain.com/oss/python/langchain/long-term-memory>
- Built-in middleware — <https://docs.langchain.com/oss/python/langchain/middleware/built-in>
- Context engineering (LangChain blog) — <https://www.langchain.com/blog/context-engineering-for-agents>

**Engineering practice**

- Effective context engineering for AI agents (Anthropic) — <https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents>
- Context Rot: How Increasing Input Tokens Impacts LLM Performance (Chroma) — <https://www.trychroma.com/research/context-rot>
- How Long Contexts Fail (D. Breunig) — <https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html>
- How to Fix Your Context (D. Breunig) — <https://www.dbreunig.com/2025/06/26/how-to-fix-your-context.html>

**Papers**

- Liu, N. F. et al. (2023). *Lost in the Middle: How Language Models Use Long Contexts*. — <https://arxiv.org/abs/2307.03172>
- Packer, C. et al. (2023). *MemGPT: Towards LLMs as Operating Systems*. — <https://arxiv.org/abs/2310.08560>

---

> **Next module:** _Module 3 — Agentic RAG_, which turns retrieval into a tool the agent chooses to use. It routes questions across the knowledge base, ticket data and live tools, grades what it retrieves, verifies its answers, and measures hit rate and MRR against plain RAG on the benchmark set.
