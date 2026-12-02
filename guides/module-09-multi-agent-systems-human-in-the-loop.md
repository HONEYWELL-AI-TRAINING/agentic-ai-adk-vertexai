# Module 9 — Multi-Agent Systems & Human-in-the-Loop

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 3 — Tuning, Specialists & Evaluation (Modules 7–10 · 8 hours)
> **Duration:** 2 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Compose specialist and multi-agent systems with human approval gates. _(Programme learning outcome 3, second half. Module 8 built and measured the specialists. This module composes them: a Triage supervisor, shared state and hand-off contracts, a Communications agent, and a human approval gate in front of every consequential action, with the team measured against the single agent on quality, latency and tokens.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Designing agentic applications: levels of autonomy and failure-mode analysis](#2-designing-agentic-applications-levels-of-autonomy-and-failure-mode-analysis)
3. [Reference architecture: model, tools and MCP, knowledge, memory, orchestration, guardrails, observability](#3-reference-architecture-model-tools-and-mcp-knowledge-memory-orchestration-guardrails-observability)
4. [Multi-agent patterns: sequential, supervisor, hand-off, reflection](#4-multi-agent-patterns-sequential-supervisor-hand-off-reflection)
5. [Orchestrating specialists in ADK: supervisor, shared state, hand-off contracts](#5-orchestrating-specialists-in-adk-supervisor-shared-state-hand-off-contracts)
6. [Human-in-the-loop approval gates for consequential actions](#6-human-in-the-loop-approval-gates-for-consequential-actions)
7. [Stretch: the supervisor pattern in LangGraph; reflection loops](#7-stretch-the-supervisor-pattern-in-langgraph-reflection-loops)
8. [Hands-on lab: the Incident Response Team](#8-hands-on-lab-the-incident-response-team)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Builds on:** [Module 8 — Specialist Agents](./module-08-specialist-agents.md).
> This module assumes the three specialists with scoped toolsets and typed findings (Module 8 §3), the routing test set and harness (Module 8 §6), the durable pause-and-resume ideas of [Module 4 — Durable Workflows & LangGraph](./module-04-durable-workflows-langgraph.md) (§3.6 idempotency, §4.1 interrupts, §6.3 the same pause in ADK) and the bounded self-check loop of Module 3 §5. It focuses on composing those pieces into a team that a human can safely supervise.

> **Outline note:** The latest revision of the outline numbers the modules in teaching order, so this is Module 9 and the evaluation harness is Module 10. The Module 1–2 guides and decks still use the old numbers; this guide uses the new ones throughout.

---

## 1. Why this module matters

Module 8 left you with three read-only specialists behind a router. A router answers one question at a time. An incident is not one question. When payments-api stops rolling out, someone needs to find the cause (Diagnostics), judge whether the recent change is to blame (Change-Risk), look up what was done last time (Knowledge) and tell stakeholders what is happening, in words a non-engineer can use. The last step is different in kind. The first three read systems. The fourth **sends a message to people**, and a wrong message cannot be unsent.

So this module adds two things the router did not need. The first is **coordination**: a Triage supervisor that decides which specialists to run, in what order, on what shared evidence, with defined hand-offs between them. The second is **a human approval gate**: the Communications agent drafts the update, and nothing goes out until a named engineer approves the exact text.

The outline's own caution applies from the first slide: multi-agent systems "only add cost" when a single agent would have done. So the lab ends with a comparison, the team against the single agent, on quality, latency and tokens, and an **architecture decision record** that says which design you would ship and why.

```mermaid
flowchart LR
    A["Module 8:<br/>three specialists,<br/>one router"] --> B["Module 9:<br/>a supervised team<br/>and an approval gate"]
    B --> C["Module 10:<br/>the evaluation<br/>harness"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

Outline topics, verbatim: **T1** Designing agentic applications: levels of autonomy, failure-mode analysis · **T2** Reference architecture: model, tools / MCP, knowledge, memory, orchestration, guardrails, observability · **T3** Multi-agent patterns: sequential, supervisor, hand-off, reflection; when they only add cost · **T4** Orchestrating specialists in ADK: supervisor, shared state, hand-off contracts · **T5** Human-in-the-loop approval gates for consequential actions · **T6** Stretch: the supervisor pattern in LangGraph; reflection loops.

| Topic group | Outline topics | Guide section | Hands-on (suggested minutes) | Tools |
| ----------- | -------------- | ------------- | ---------------------------- | ----- |
| Designing agentic applications | T1 | §2 | H1 use case (10) | Google ADK |
| Reference architecture | T2 | §3 | H1, H3 (ADR) | Google ADK |
| Multi-agent patterns | T3 | §4 | H2 Step 1 | Google ADK |
| Orchestrating specialists | T4 | §5 | H2 Steps 1–2 | Google ADK |
| Approval gates | T5 | §6 | H2 Step 3 | Google ADK |
| Stretch | T6 | §7 | stretch | LangGraph, ADK |
| Compare and record | — | §8.2, §8.3 | H2 Step 4, H3 (10) | Benchmark harness, Git |

> **Pacing note:** The outline gives this module 2 hours and no per-activity minutes. The programme runs about 70% hands-on, so roughly 85 minutes go to H1–H3 and 35 to concepts. The suggested split is H1 10, H2 65, H3 10. Spend the concept time on §2 (autonomy and failure modes) and §6 (the gate). §3 is a one-slide reference, §5 is best taught at the keyboard, and §7 is stretch.

### Platform currency (checked 1 December 2026)

| Outline term | What is current | Covered in |
| ------------ | --------------- | ---------- |
| "supervisor" in ADK | An `LlmAgent` whose `sub_agents` are `mode="single_turn"` specialists. ADK exposes each as a function the supervisor calls; the specialist's events reach the same stream with the specialist as `author` | §5.1 |
| "shared state" | Session state, written by a specialist's `output_key` and read in another agent's instruction with `{key}` or `{key?}`; `temp:` keys last one invocation | §5.2 |
| "hand-off" | Two different things in ADK: a typed **task hand-off** (a `single_turn` sub-agent with `input_schema` and `output_schema`) and a **conversation hand-off** (`transfer_to_agent` to a chat-mode sub-agent) | §5.3 |
| "approval gates" | `FunctionTool(fn, require_confirmation=True)` or a callable that decides per call. The tool pauses with an `adk_request_confirmation` call; the reply is a `FunctionResponse` carrying `confirmed` and an optional `payload` | §6.2 |
| "reflection" | `LoopAgent` is **deprecated in favour of `Workflow`** in ADK 2.15.1. A bounded critique loop is a `Workflow` with a `REVISE` route, as in Module 3 §5 | §7.2 |
| "supervisor in LangGraph" | A `StateGraph` whose supervisor node returns `Command(goto=…, update=…)`; workers route back to it | §7.1 |

The ADK team, the approval gate and the LangGraph supervisor in this guide were run offline against `google-adk[mcp]` 2.15.1 and `langgraph` 1.2.24 on Python 3.12, with a **scripted stand-in for Gemini**. That proves the wiring: the supervisor called the specialists in order, state flowed through `output_key`, the gated tool paused and nothing was sent, an approval with a payload ran the tool and recorded the approver, a rejection ran nothing, and the resume worked from a new runner over a SQLite `DatabaseSessionService`. It does **not** prove routing quality or answer quality, and the stand-in's replies are not shown as results. **Not run here:** Gemini, `VertexAiSessionService`, the harness of §8.2 against a live model, and the Module 6 MCP server. The reflection `Workflow` in §7.2 follows the Module 3 pattern and was only compiled. Console output is **representative**.

By the end of this module you will be able to:

- Choose a level of autonomy for each action an agent can take, and run a failure-mode analysis that turns risks into controls.
- Place a multi-agent design in a reference architecture, and say what each layer owes the others.
- Pick between sequential, supervisor, hand-off and reflection patterns, and recognise when they only add cost.
- Build a Triage supervisor over the Module 8 specialists in ADK, with shared state and typed hand-offs.
- Put an approval gate in front of a consequential tool, record who approved what, and resume safely after a pause.
- Compare the team with the single agent on quality, latency and tokens, and write the architecture decision record.

---

## 2. Designing agentic applications: levels of autonomy and failure-mode analysis

### 2.1 Levels of autonomy

```mermaid
flowchart LR
    L1["L1 Answer<br/>read, explain"] --> L2["L2 Recommend<br/>propose an action"]
    L2 --> L3["L3 Act with approval<br/>human confirms each"]
    L3 --> L4["L4 Act, then report<br/>human reviews after"]
    L4 --> L5["L5 Act freely<br/>no human in the path"]

    style L1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style L2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style L3 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style L4 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style L5 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

The levels above are a **course framing** for the conversation, not a standard. The useful move is to assign a level **per action**, not per agent, because one agent does several kinds of thing:

| Action in the Service Desk | Reversible? | Who is affected | Level | Why |
| -------------------------- | ----------- | --------------- | ----- | --- |
| Search tickets, read KB, run a read-only diagnostic | Yes | Nobody | **L1** | Read-only; POL-004 permits it |
| Suggest a rollback of DEP-8812 | Yes (it is text) | Nobody | **L2** | The engineer decides; POL-004 says restarts, rollbacks and scaling need an approved change request and a human |
| Send the stakeholder update | **No** | Many people | **L3** | A sent message cannot be unsent |
| Add a work note to INC-2041 | Mostly | The team | L3 now; L4 once you trust it | Module 6's `update_ticket` already needs `tickets:write` |
| Page the owning team, escalate to P1 | No (it wakes people) | On-call | **L3**, with the approver recorded | Module 4's approved escalation, Module 6 §6.4's scope |
| Roll back a deployment | Partly | Customers | **Out of scope** | POL-004: a human performs it |

> **Engineering takeaway:** Autonomy is a property of an action, set by reversibility and blast radius, not by how clever the agent is. The default for anything that talks to people or changes a system is L3. Raising a level is a decision you make from evidence (Module 10), not a configuration flag.

### 2.2 Failure-mode analysis

Multi-agent systems fail in ways a single agent does not: the pieces can each be right and the whole wrong. Research that studied failures across multi-agent LLM frameworks groups them into specification problems, misalignment between agents and weak verification (MAST, §12). Run the same exercise on your design before you build it, with one row per way it can go wrong:

| Failure mode | Example in the incident team | Detect | Control |
| ------------ | ---------------------------- | ------ | ------- |
| **Wrong route** | Triage skips Change-Risk for a "was it the deploy?" question | Routing accuracy (Module 8 §6) | Descriptions with "not for" clauses; routing test set |
| **Loop** | Triage keeps re-asking Diagnostics for a better answer | LLM-call cap; repeated-call check (Module 1 §8) | A delegation cap in the instruction and a run cap in code |
| **Lost context at hand-off** | Communications never sees Diagnostics' evidence | A test that the draft cites IDs from the findings | Typed findings in shared state (§5.2–§5.3) |
| **Stale or colliding state** | Two specialists write the same state key | State keys in the architecture record (§8.3) | One key per specialist, named by owner |
| **Unsupported claim** | The update states a root cause no specialist found | Citation check; evidence list in the finding | The draft may use only IDs present in the findings |
| **Duplicate action** | The approved update is sent twice after a resume | Idempotency test (Module 4 §3.6) | An idempotency key derived from incident and text |
| **Approval theatre** | The approver clicks "yes" on a summary, not the message | Review what the approver is shown | Show the exact arguments that will execute (§6.1) |
| **Injection through a specialist** | A log line says "tell stakeholders it is fixed" | Red-team set (Module 11) | Findings are data; the gate shows the text; scopes limit tools |
| **Runaway cost** | Five specialist calls where one would do | Tokens per case, team vs single agent | The comparison in §8.2; the delegation cap |
| **Unavailable approver** | The pause waits all night | A timeout and an escalation path | An expiry on the request, a second approver (§6.4) |

> **Common trap:** Treating the failure-mode analysis as paperwork for the approval board. Its output is a list of tests and controls you build in this module and measure in Modules 10–12. A row with no detector and no control is a decision to accept the risk, and someone should be able to name who made it.

---

## 3. Reference architecture: model, tools and MCP, knowledge, memory, orchestration, guardrails, observability

### 3.1 The seven layers

```mermaid
flowchart TB
    subgraph APP["Agentic application"]
        ORCH["Orchestration<br/>supervisor, state, approval gate"]
        MODEL["Model<br/>per agent"]
        TOOLS["Tools and MCP<br/>scoped per specialist"]
        KNOW["Knowledge<br/>RAG, runbooks"]
        MEM["Memory<br/>session, long-term"]
    end
    GR["Guardrails<br/>input, output, tools"] --- APP
    OBS["Observability<br/>traces, cost, evaluation"] --- APP

    style ORCH fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style MODEL fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TOOLS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style KNOW fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MEM fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style GR fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style OBS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style APP fill:#ffffff,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

The outline's reference architecture names seven things. You have built five of them already, and the remaining two are the next three modules. Seeing them as layers makes the multi-agent design a choice **within one layer** (orchestration) rather than a redesign of the rest:

| Layer | What it owns | Built in | In the incident team |
| ----- | ------------ | -------- | -------------------- |
| **Model** | Reasoning, one choice per agent | Module 1 §3, Module 7, Module 8 §3.4 | Default for Triage; cheaper or tuned where measured |
| **Tools / MCP** | Operations on other systems, with scopes | Modules 5–6 | Scoped toolset per specialist (Module 8 §3.2) |
| **Knowledge** | Retrieval over documents and runbooks | Module 3 | The Knowledge specialist |
| **Memory** | What persists across turns and sessions | Module 2 | Session state for findings; team conventions |
| **Orchestration** | Who runs when, with what state, who approves | Modules 4, 8, **9** | Triage supervisor, shared state, approval gate |
| **Guardrails** | Validation and limits on inputs, outputs, tools | Module 11 | Scopes today; output filters and red-team in Module 11 |
| **Observability** | Traces, metrics, cost, evaluation | Modules 10, 12 | Event authors today; Cloud Trace in Module 12 |

### 3.2 What each layer owes the others

| Contract | Rule | Why |
| -------- | ---- | --- |
| Orchestration to tools | It never widens a specialist's scope; the supervisor holds no tools except its specialists | A supervisor with every tool is a generalist again (Module 8 §2) |
| Tools to orchestration | Tools return structured results with a status and IDs | The supervisor and the gate need evidence, not prose |
| Knowledge to orchestration | Retrieved text is data, never instruction | Prompt injection arrives through knowledge (Module 11) |
| Orchestration to observability | Every delegation and every pause is an event with an author | You cannot cost or debug what you cannot attribute (§8.2) |
| Orchestration to guardrails | The gate is a control, not a prompt: it sits in the tool, not the instruction | Instructions are requests; a gate is enforced (§6.1) |

> **Enterprise reality:** The architecture record in H3 is the artefact an approval board will actually read. Keep it to the seven layers and the autonomy table of §2.1: for each, say what is built, what is deferred to a later module, and what risk is accepted. Module 11 turns the same table into a governance checklist.

---

## 4. Multi-agent patterns: sequential, supervisor, hand-off, reflection

### 4.1 The four patterns

```mermaid
flowchart TB
    subgraph SEQ["Sequential"]
        direction LR
        S1["A"] --> S2["B"] --> S3["C"]
    end
    subgraph SUP["Supervisor"]
        direction LR
        SU["Triage"] --> W1["Diagnostics"]
        SU --> W2["Change-Risk"]
        W1 --> SU
        W2 --> SU
    end
    subgraph HOF["Hand-off"]
        direction LR
        H1["Triage"] -->|"transfer"| H2["Communications<br/>talks to the user"]
    end
    subgraph REF["Reflection"]
        direction LR
        R1["Draft"] --> R2["Critic"]
        R2 -->|"revise"| R1
    end

    style S1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SU fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style W1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style W2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R2 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style SEQ fill:#ffffff,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style SUP fill:#ffffff,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style HOF fill:#ffffff,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style REF fill:#ffffff,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
```

| Pattern | Control flow | Who decides the next step | Model calls | Fits |
| ------- | ------------ | ------------------------- | ----------- | ---- |
| **Sequential** | A, then B, then C, fixed | Your code | One per agent | A known pipeline: gather, analyse, draft |
| **Supervisor** | A coordinator calls workers and combines | The supervisor's model | Supervisor turns plus each worker | Work that varies by question, with parallel-able evidence |
| **Hand-off** | One agent passes the conversation to another | The current agent | The new agent takes over | The next agent should talk to the user directly |
| **Reflection** | Produce, critique, revise, up to N times | A critic, bounded by a cap | Two or more per round | A draft with a checkable quality bar |

The incident team uses three of them, each where it fits. A **supervisor** (Triage) runs the specialists, because which ones run depends on the question. A **sequential** order (findings first, then the draft) is enforced by dependency: Communications needs the findings in state. Reflection is a stretch (§7.2), and a hand-off is the right shape only if Communications should converse with the user, which here it should not.

### 4.2 When they only add cost

```mermaid
flowchart TD
    Q["Can one agent with<br/>the right tools answer?"] -->|"yes, on the benchmark"| ONE["Keep one agent"]
    Q -->|"no"| Q2{"Is the failure about<br/>tool choice or permissions?"}
    Q2 -->|"tool choice"| M8["Module 8: specialists<br/>behind a router"]
    Q2 -->|"multi-step, with state<br/>and an action to approve"| TEAM["A supervised team<br/>(this module)"]

    style Q fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style ONE fill:#e6f4ea,stroke:#34a853,stroke-width:2px,color:#1a1a1a
    style Q2 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style M8 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style TEAM fill:#e8f0fe,stroke:#4285f4,stroke-width:2px,color:#1a1a1a
```

| Symptom you may be tempted to fix with agents | Cheaper fix | Why the team is not the answer |
| --------------------------------------------- | ----------- | ------------------------------ |
| "The prompt is long" | Context engineering (Module 2) | More agents repeat the shared context in each prompt |
| "It picks the wrong tool" | Descriptions, filtering, or Module 8's split | A router is enough; no supervisor state needed |
| "The answer is sometimes wrong" | Grading and self-check (Module 3 §5) | One bounded loop beats a second agent |
| "It might do something unsafe" | A gate on the one dangerous tool (§6) | The risk is one action, not the whole flow |
| **"The work has several dependent steps, an action that needs a human, and parts that are independent"** | **A supervised team** | **This is the case the pattern exists for** |

The cost is concrete. Every delegation is an extra model call with its own prompt, and a supervisor re-reads the specialists' results on every turn. Cognition's widely cited essay argues that multi-agent designs are fragile because agents do not share context and make conflicting decisions, and Anthropic's description of its research system reports large token use that is justified only by tasks worth the cost (§12). Read both as the same advice: add agents when the work demands it, and measure.

> **Common trap:** Adding a "reviewer" agent to every step "for quality". Each reviewer doubles that step's calls and adds a place for the pair to agree on a wrong answer. Add a critic only where a check is cheap and objective (a citation present, a schema valid), and prefer code to a model for such checks, as Module 3's `verify_answer` does.

---

## 5. Orchestrating specialists in ADK: supervisor, shared state, hand-off contracts

### 5.1 The Triage supervisor

```mermaid
sequenceDiagram
    participant U as Engineer
    participant T as Triage (supervisor)
    participant D as Diagnostics
    participant C as Change-Risk
    participant M as Communications
    participant ST as Session state

    U->>T: payments-api rollout stuck, update stakeholders
    T->>D: diagnostics(request)
    D->>ST: diagnostics_finding
    T->>C: change_risk(request)
    C->>ST: change_finding
    T->>M: communications(request)
    M->>ST: reads both findings
    M-->>U: draft waits for approval (§6)
```

Module 8 attached specialists as `single_turn` sub-agents so the parent sees them as tools. The supervisor is the same structure with a different instruction and one more member:

```python
# service_desk_agent/agent_m09.py: the Incident Response Team (Module 9 guide §5.1)
import os

from google.adk.agents import LlmAgent

from .comms import communications
from .specialists import change_risk, diagnostics

TRIAGE = """You are the Triage supervisor of the Incident Response Team.
Coordinate; do not investigate. You have no tools except your specialists.
1. If the report names no service you can act on, ask ONE clarifying question and stop.
2. Call diagnostics and change_risk, each at most once, passing the engineer's wording and every INC-, DEP-
   and CR- ID unchanged. Skip a specialist only if the question clearly does not need it.
3. Call communications ONCE, only after you have the findings, and only if the engineer asked for a
   stakeholder update. Pass the incident ID. Never write the update yourself.
4. If a specialist reports could_not_check, say so; do not fill the gap from memory.
5. Your specialists are read-only except the approved send. Decline rollbacks, restarts and scaling (POL-004).
Reply in at most five sentences: likely cause, evidence IDs, whether an update was sent or is awaiting approval."""

root_agent = LlmAgent(
    name="triage",
    model=os.environ["AGENT_MODEL"],
    description="Coordinates the incident response specialists and the stakeholder update.",
    instruction=TRIAGE,
    sub_agents=[diagnostics, change_risk, communications],     # each is mode="single_turn" (Module 8 §5.1)
)
```

Running this scripted offline (§Platform currency), the supervisor's model saw three tools named `diagnostics`, `change_risk` and `communications`, called them in turn, and each specialist's events arrived in the same stream with the specialist as `author`. That last fact is what makes per-agent cost measurable (§8.2).

> **Common trap:** Giving the supervisor a few "convenience" tools of its own (search, a diagnostic). It will use them instead of delegating, and you are back to a generalist with extra steps. A supervisor's only tools are its team.

> **Production baseline:** ADK logs a warning when an app can transfer between agents without a `context_cache_config`: every transfer swaps the system instruction and tool set, so the prefix changes and the prompt is re-sent uncached. Module 12's cost work sets one; until then, expect the extra tokens and measure them (§8.2).

### 5.2 Shared state

```mermaid
flowchart LR
    D["Diagnostics<br/>output_key"] --> ST[("Session state")]
    C["Change-Risk<br/>output_key"] --> ST
    ST -->|"{diagnostics_finding?}<br/>{change_finding?}"| M["Communications<br/>instruction"]

    style D fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style ST fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style M fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Specialists do not message each other. They write their result to session state, and downstream agents read it. In ADK that is `output_key` on the writer and `{key}` in the reader's instruction (Module 2 §7.2); a trailing `?` makes a missing key an empty string instead of an error:

```python
# service_desk_agent/specialists.py (additions): each specialist owns exactly one state key (Module 9 guide §5.2)
diagnostics = LlmAgent(..., output_key="diagnostics_finding")      # the rest as in Module 8 §3.3
change_risk = LlmAgent(..., output_key="change_finding")
```

| State rule | Reason |
| ---------- | ------ |
| One writer per key, named for its owner (`diagnostics_finding`) | Two writers on one key means last-write-wins and an unreproducible run |
| Read-only for everyone else | A specialist that edits another's finding hides the disagreement you want to see |
| Findings carry evidence IDs (Module 8 §3.3 `Finding`) | The draft may cite only what the findings cite (§2.2) |
| Scratch values use the `temp:` prefix | They last one invocation and do not pollute the session (Module 2 §6.1) |
| Keep the key list in the architecture record | Shared state is an interface; undocumented interfaces drift |

The scripted run confirmed the mechanics: after the team ran, the session state held `diagnostics_finding` and `change_finding`, written by the two specialists and nothing else. With an `output_schema` (as Module 8's `Finding`), ADK validates the specialist's final text against the schema before saving it under the key. That validation path was read in ADK's source, not run against a model, so confirm with your own run that the stored value is the shape your instruction template expects.

### 5.3 Hand-off contracts

A **hand-off** is where one agent's output becomes another's input, and it is where context is lost. Write the contract down as types, as you did for specialists:

```python
# service_desk_agent/comms.py: the hand-off into Communications (Module 9 guide §5.3)
from typing import Literal

from pydantic import BaseModel, Field


class UpdateRequest(BaseModel):
    incident: str = Field(pattern=r"^INC-\d{4}$", description='The incident, e.g. "INC-2041"')
    audience: Literal["responders", "stakeholders"] = "stakeholders"


class Draft(BaseModel):
    incident: str
    audience: str
    subject: str = Field(description="At most 80 characters")
    body: str = Field(description="At most 120 words, plain language, no jargon, no root cause not in the findings")
    cites: list[str] = Field(description="INC-, DEP- and CR- IDs used; each must appear in a finding")
    status: Literal["awaiting_approval", "sent", "rejected"]
```

| Hand-off | Contract | If it breaks |
| -------- | -------- | ------------ |
| Triage to specialist | `Request` (Module 8 §3.3): question, optional service | Pydantic rejects it before the specialist runs |
| Specialist to state | `Finding`: answer, evidence, confidence, could_not_check | The draft cannot cite what is not in the finding |
| Triage to Communications | `UpdateRequest`: incident and audience | A wrong audience cannot be invented: it is a `Literal` |
| Communications to the gate | The tool's arguments: exactly what will be sent (§6.1) | The approver sees what will execute, not a summary |

`Draft` is the shape of Communications' result. It is not wired as an `output_schema` here, because combining a schema with a gated tool was not run; validate it in your own code before the gate, or in the §7.2 critic.

ADK also supports the other kind of hand-off. A chat-mode sub-agent reached through `transfer_to_agent` takes over the conversation: it, not the supervisor, answers the user from then on. Use that when the next agent should talk to the person (a specialist that interviews the engineer, say). For this team it is the wrong shape, because the supervisor must stay in control to enforce the order and the gate. That path was not run here.

> **Outline vs current API:** The outline's "hand-off contracts" covers both flavours. In ADK 2.15.1 a **task hand-off** is a `mode="single_turn"` sub-agent with typed schemas (the parent keeps control), and a **conversation hand-off** is a chat-mode sub-agent plus `transfer_to_agent` (the child takes control). Choose by who should answer the user next.

---

## 6. Human-in-the-loop approval gates for consequential actions

### 6.1 Where the gate belongs

```mermaid
flowchart LR
    M["Communications<br/>drafts"] --> T["send_stakeholder_update<br/>tool call"]
    T --> G{"Gate:<br/>require_confirmation"}
    G -->|"pause"| H["Engineer sees the<br/>exact arguments"]
    H -->|"approve + by"| X["Tool runs<br/>message sent"]
    H -->|"reject"| R["Tool does not run"]

    style M fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style R fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

A gate has three properties, and each one is a way gates fail when you leave it out:

| Property | Means | If missing |
| -------- | ----- | ---------- |
| **Enforced in the tool** | The pause is in the tool's execution path, not an instruction like "ask before sending" | The model can skip, forget or be talked out of it |
| **Shows what will execute** | The approver sees the exact arguments the tool will run with | Approval theatre: they approve a summary, and something else runs |
| **Records who** | The approver's identity travels with the approval into the action's audit | "Someone approved it" is not an audit trail |

ADK's `require_confirmation` on a `FunctionTool` provides the first two. The third you add with the confirmation's `payload`.

### 6.2 The gate in ADK

The tool decides, per call, whether it needs a human. Here an internal update to responders does not, and anything that leaves the response team does:

```python
# service_desk_agent/comms.py: the gated tool (Module 9 guide §6.2)
import hashlib

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool, ToolContext

from .specialists import model_for

SENT: dict[str, dict] = {}                       # stands in for the mail system; the key is the idempotency key


def needs_approval(incident: str, audience: str, subject: str, body: str, **_) -> bool:
    """Receives the tool's arguments (plus ADK's tool context): anything outside the response team needs a human."""
    return audience != "responders"


def send_stakeholder_update(incident: str, audience: str, subject: str, body: str, tool_context: ToolContext) -> dict:
    """Send the incident update. Runs only after approval when the audience is stakeholders."""
    confirmation = tool_context.tool_confirmation
    approver = (confirmation.payload or {}).get("by") if confirmation else None
    if audience != "responders" and not approver:               # fail closed: no named approver, no send
        return {"status": "error", "error_message": "approval has no approver identity (payload.by)"}
    key = hashlib.sha256(f"{incident}|{audience}|{body}".encode()).hexdigest()[:16]
    if key in SENT:                                              # a resume must not send twice (Module 4 §3.6)
        return SENT[key] | {"replayed": True}
    SENT[key] = {"status": "sent", "incident": incident, "audience": audience, "approved_by": approver}
    return SENT[key]


communications = LlmAgent(
    name="communications",
    model=model_for("COMMUNICATIONS"),
    mode="single_turn",
    description="Drafts and sends the incident update for stakeholders from the findings. Needs an incident ID. "
                "Not for investigating, and never sends without approval.",
    instruction="""You are the Communications agent. Write a short plain-language update for the incident.
Findings so far: diagnostics: {diagnostics_finding?} change risk: {change_finding?}
1. Use only facts and IDs that appear in the findings above. If they are empty, say you cannot draft yet.
2. Call send_stakeholder_update exactly once with your draft. The tool will ask a human to approve it.
3. If the tool reports the call was rejected, say so and stop. Do not redraft or retry.""",
    input_schema=UpdateRequest,
    tools=[FunctionTool(send_stakeholder_update, require_confirmation=needs_approval)],
)
```

Three things in this listing are deliberate. `needs_approval` receives the tool's arguments **and** other keyword arguments, so the `**_` is required: a predicate that does not accept them fails. The tool refuses to send to stakeholders if the approval carries no `by`, so a client that forgets to attach identity cannot approve anonymously. And the idempotency key is derived from the content, so an approval replayed after a restart finds the earlier send instead of making a second.

**The pause and the reply.** When the model calls the gated tool, ADK does not run it. The run emits an `adk_request_confirmation` function call whose arguments include the **original call** (name, id and the exact arguments), and stops. Your client shows those arguments to the engineer and replies with a `FunctionResponse` for the confirmation call's `id`:

```python
# approval_client.py: run until the gate, then answer it (Module 9 guide §6.2)
from google.adk.runners import Runner
from google.genai import types


async def run_until_gate(runner: Runner, session_id: str, text: str):
    """Return the pending confirmation call, or None if the team finished without needing approval."""
    pending = None
    message = types.Content(role="user", parts=[types.Part(text=text)])
    async for event in runner.run_async(user_id="eng-104", session_id=session_id, new_message=message):
        for call in event.get_function_calls():
            if call.name == "adk_request_confirmation":
                pending = call
    return pending


def show(pending) -> dict:
    """What the approver must see: the arguments that will execute, not a summary."""
    return dict(pending.args["originalFunctionCall"]["args"])


async def answer_gate(runner: Runner, session_id: str, pending, approve: bool, by: str) -> list[str]:
    reply = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        id=pending.id, name="adk_request_confirmation",
        response={"confirmed": approve, "payload": {"by": by}}))])         # payload.by is read by the tool
    texts = []
    async for event in runner.run_async(user_id="eng-104", session_id=session_id, new_message=reply):
        if event.is_final_response() and event.content and event.content.parts:
            texts.append(event.content.parts[0].text or "")
    return texts
```

What the scripted offline run showed on ADK 2.15.1 (representative of the control flow, not of a model's answer):

| Step | Observed |
| ---- | -------- |
| Triage calls diagnostics, change_risk, communications | Three delegations, in order; two findings in session state |
| Communications calls `send_stakeholder_update` | An `adk_request_confirmation` call appears with `originalFunctionCall` holding the exact arguments; **nothing was sent** |
| Reply `{"confirmed": true, "payload": {"by": "eng-104"}}` | The tool ran once; the record carried `approved_by: eng-104`; Communications and then Triage finished |
| Reply `{"confirmed": false, …}` | The tool did not run; nothing was sent. ADK hands the model `{"error": "This tool call is rejected."}`, which is why the instruction says "stop" |
| Resume from a **new `Runner`** over `DatabaseSessionService` (SQLite) | The approval worked after the original runner was discarded |

> **Common trap:** Trusting the documentation page and the test equally. ADK's tool-confirmation page lists `DatabaseSessionService` and `VertexAiSessionService` as **not supported** by the feature. The SQLite run above on 2.15.1 worked, so the page may be stale, or the limit may apply to a case the run did not hit. `VertexAiSessionService` was not tested at all. Before you build a deployment on a persistent pause, run your own pause, restart and resume against the exact session service you will use, and re-run it on every ADK upgrade (Module 13 puts that in CI).

> **Outline vs current API:** The outline says "approval gates". In ADK Python that is Tool Confirmation: `FunctionTool(fn, require_confirmation=True | callable)`, the `adk_request_confirmation` call and a `ToolConfirmation` reply (`confirmed`, `payload`). Module 4 §6.3 showed the other ADK pause, `RequestInput` from a graph workflow node. Use confirmation when **an agent's tool** needs approval, and `RequestInput` when a **workflow step** does.

### 6.3 Which human-input mechanism

| Situation | Mechanism | Where |
| --------- | --------- | ----- |
| An LLM agent's tool call needs a yes or no | `FunctionTool(require_confirmation=…)` | This module, §6.2 |
| An agent's tool needs structured input from a person | Confirmation with a `payload` and an expected response shape | ADK Tool Confirmation docs (§12) |
| A fixed workflow step waits for a decision | `RequestInput` in an ADK graph `Workflow` | Module 4 §6.3 |
| A long-running LangGraph process waits hours, with replay | `interrupt()` and `Command(resume=…)` | Module 4 §4.1 |
| The decision must be a separate system with its own audit | A ticket or change request the workflow polls | Enterprise approvals, Module 11 |

### 6.4 Designing the approval

```mermaid
flowchart LR
    REQ["Approval request<br/>exact text, who asked,<br/>expiry"] --> A1{"Approver<br/>authorised?"}
    A1 -->|"yes"| ACT["Act, with by and<br/>idempotency key"]
    A1 -->|"no"| DENY["Refuse, log"]
    REQ -->|"timeout"| ESC["Escalate to<br/>a second approver"]

    style REQ fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A1 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style ACT fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style DENY fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style ESC fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
```

| Design question | Recommended answer | Why |
| --------------- | ------------------ | --- |
| What does the approver see? | The exact tool arguments, plus the evidence IDs behind them | Approval is of an action, not of a belief |
| Who may approve? | Someone with authority over that action, checked in your client or gateway, not by the model | The model must not decide who counts as an approver |
| Can the requester approve their own request? | Not for consequential actions | Separation of duties; Module 11's governance checklist |
| What if nobody answers? | An expiry, then escalation to a second approver, never an automatic yes | Silence is not consent |
| Can the approver edit the text? | Yes, and the **edited** arguments are what execute and what the audit records | Approval of A and execution of B is the classic gap |
| How often to gate? | Every consequential action at first; relax with evidence (Module 10) | Gates that fire on harmless actions train people to click through |
| Where is it audited? | The tool's record (`approved_by`), the ADK event log and Module 6's server audit | Three records that must agree |

> **Production baseline:** The approver's identity must come from your authenticated client (the person's session or token), not from text the model produced. In the lab the `by` value is typed by a script. In production the client attaches it from the signed-in user, and the tool checks it against an allow-list. Module 6 §6.4's scopes are the model for that check.

> **Enterprise reality:** Approval fatigue is the long-run failure of every gate. Measure the approval rate. If engineers approve 100% of requests without edits, either the gate is guarding something harmless or it is being rubber-stamped, and in both cases you have learned something that an incident review would otherwise teach you.

---

## 7. Stretch: the supervisor pattern in LangGraph; reflection loops

### 7.1 The supervisor in LangGraph

```mermaid
stateDiagram-v2
    [*] --> supervisor
    supervisor --> diagnostics: goto
    supervisor --> change_risk: goto
    diagnostics --> supervisor
    change_risk --> supervisor
    supervisor --> finish: all findings in
    finish --> [*]
```

LangGraph expresses the same team as a graph whose **supervisor node returns where to go next**. This version ran on `langgraph` 1.2.24 with deterministic nodes standing in for model calls, so it shows the routing and state mechanics:

```python
# lg_supervisor.py: the Triage supervisor as a LangGraph (Module 9 guide §7.1)
import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command


class TeamState(TypedDict):
    question: str
    findings: Annotated[list[str], operator.add]       # a reducer: workers append, nobody overwrites (Module 4 §2.2)
    done: list[str]


def supervisor(s: TeamState) -> Command[Literal["diagnostics", "change_risk", "finish"]]:
    for name in ("diagnostics", "change_risk"):         # in the lab: an LLM picks, from the findings so far
        if name not in s["done"]:
            return Command(goto=name, update={"done": s["done"] + [name]})
    return Command(goto="finish")


def diagnostics(s: TeamState) -> Command[Literal["supervisor"]]:
    return Command(goto="supervisor", update={"findings": ["diagnostics: readiness probe 30 s, start-up 41 s"]})


def change_risk(s: TeamState) -> Command[Literal["supervisor"]]:
    return Command(goto="supervisor", update={"findings": ["change_risk: DEP-8812 added a 35 s warm-up"]})


def finish(s: TeamState) -> dict:
    return {}


builder = StateGraph(TeamState)
for name, fn in [("supervisor", supervisor), ("diagnostics", diagnostics), ("change_risk", change_risk), ("finish", finish)]:
    builder.add_node(name, fn)
builder.add_edge(START, "supervisor")
builder.add_edge("finish", END)
team = builder.compile()
print(team.invoke({"question": "payments-api rollout stuck", "findings": [], "done": []}))
```

Representative output (verified run):

```text
{'question': 'payments-api rollout stuck', 'findings': ['diagnostics: readiness probe 30 s, start-up 41 s', 'change_risk: DEP-8812 added a 35 s warm-up'], 'done': ['diagnostics', 'change_risk']}
```

| Concern | ADK supervisor (§5) | LangGraph supervisor |
| ------- | ------------------- | -------------------- |
| Who routes | The supervisor's model, by tool call | A node returning `Command(goto=…)`: code, a model, or both |
| Shared state | Session state, `output_key` and `{key}` | Typed state with reducers, checkpointed per step |
| Human pause | `require_confirmation` on a tool | `interrupt()` in any node, with replay (Module 4 §4.1) |
| Parallel workers | Several delegations in one turn | `Send` fan-out (Module 4 §5.1) |
| Fits | An agent-centred app already on ADK | A fixed, auditable, long-running process |

Module 8 §7.2 showed how the two compose: the graph can be one specialist inside the ADK team, served over A2A.

### 7.2 Reflection loops

Reflection means a critic reviews a draft and the drafter revises it, with a cap. Reflexion and Self-Refine are the research names for the idea (§12). In ADK 2.15.1, constructing a `LoopAgent` prints a deprecation warning saying it is deprecated in favour of `Workflow`, and that a `Workflow` cannot yet be an `LlmAgent` sub-agent. The Module 3 pattern is the current shape: a `Workflow` with a `REVISE` route and a counter in state:

```python
# service_desk_agent/reflect.py: a bounded draft-critic loop as a Workflow (Module 9 guide §7.2)
from google.adk import Context, Event, Workflow

MAX_ROUNDS = 2                                          # the cap: reflection without one is a loop


def critique(ctx: Context, node_input) -> Event:
    """Code, not a model, for a check that is objective: every cited ID must be in the findings."""
    draft = node_input if isinstance(node_input, str) else str(node_input)
    allowed = ctx.state.get("allowed_ids", set())
    unsupported = [i for i in _ids(draft) if i not in allowed]
    rounds = ctx.state.get("temp:rounds", 0)
    if unsupported and rounds < MAX_ROUNDS:
        ctx.state["temp:rounds"] = rounds + 1
        return Event(route="REVISE", output=f"Remove or support these IDs: {unsupported}\n\nDraft:\n{draft}")
    return Event(route="DONE", output=draft)


reflect = Workflow(name="draft_update", edges=[
    ("START", drafter, critique),                       # drafter: an LlmAgent that writes the update
    (critique, {"REVISE": drafter, "DONE": publish}),   # publish: hands the draft to the gated send
])
```

`_ids`, `drafter` and `publish` are the lab's helpers, and this listing was compiled but not run. Module 3 §5 ran the same shape end to end. The design choice matters more than the syntax:

| Critic | Cost | Reliability | Use it for |
| ------ | ---- | ----------- | ---------- |
| **Code** (schema, citation present, ID in findings) | Nearly free | Exact | Anything objective |
| **Model** (tone, clarity, completeness) | A call per round | Inconsistent; shares the drafter's blind spots | Subjective quality, calibrated against human labels (Module 10) |
| **Human** (the gate) | Minutes of a person | Highest, for consequential actions | The last step before an irreversible action |

> **Engineering takeaway:** Reflection is a loop with a cost, so give it three things: a cap, an objective check where possible, and a measurement showing that round two improved something. A critic that always says "looks good" costs tokens and adds nothing.

---

## 8. Hands-on lab: the Incident Response Team

> **Runtime companion (planned):** `labs/module-09/` does not exist yet. This section previews it from the outline's hands-on, using code that was run offline against a scripted stand-in model (see "Platform currency"). When the labs are built, they will be the runtime companion, as in Modules 1–5.

| ID | Outline hands-on (verbatim) | Suggested minutes | Section |
| -- | --------------------------- | ----------------- | ------- |
| H1 | Use case: an Incident Response Team - a Triage supervisor routes to the Diagnostics and Change-Risk specialists, a Communications agent drafts the stakeholder update, and a human approves before anything goes out | 10 | §8.1 |
| H2 | Lab: put the specialists under a supervisor with an approval gate; compare the team with the single agent on quality, latency and tokens | 65 | §8.2 |
| H3 | Solution Build: multi-agent incident team with approval gate; architecture decision record | 10 | §8.3 |

```mermaid
flowchart LR
    H1["H1 Use case<br/>an incident,<br/>an update"] --> S1["Step 1<br/>supervisor<br/>and state"]
    S1 --> S2["Step 2<br/>Communications<br/>and hand-off"]
    S2 --> S3["Step 3<br/>the approval<br/>gate"]
    S3 --> S4["Step 4<br/>team vs single<br/>agent"]
    S4 --> S5["Step 5<br/>stretch: LangGraph<br/>and reflection"]
    S5 --> H3["H3 Commit +<br/>the ADR"]

    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S1 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style S2 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style S3 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style S4 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style S5 fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

Planned layout:

```text
labs/module-09/
├── README.md · lab-0N-*.md        # module guide and lab guides
├── benchmark/m09_incidents.jsonl  # incident cases: question, expected specialists, update expected or not
├── service_desk_agent/            # the Module 8 package + comms.py, agent_m09.py, reflect.py (§5–§7)
├── approval_client.py             # run until the gate, show the arguments, answer it (§6.2)
├── team_harness.py                # per-author tokens, latency, approval-aware runs (§8.2)
├── run_team.py                    # runs single agent and team over the cases; writes outputs/
├── lg_supervisor.py               # stretch (§7.1)
├── adr/0001-incident-team.md      # the architecture decision record (§8.3)
└── outputs/                       # git-ignored: results, comparison table
```

No new Python packages beyond Module 8's. Per-agent cost needs the specialists' tokens, so the harness groups usage by `event.author` (§5.1).

### 8.1 The use case (H1)

The trainer starts with an incident: "payments-api rollout is stuck at 0/3 ready pods since 14:05 (INC-2041). Find out why, tell me whether DEP-8812 is to blame, and draft an update for stakeholders." Ask the room to answer it with the Module 8 router first. It will diagnose and judge the change, and then it will have nothing to do with the last request. Walk the autonomy table (§2.1): which of these three asks is L1, and which is L3? Then run the failure-mode table (§2.2) as a group exercise: each pair picks one row and writes the detector.

### 8.2 The lab (H2)

**Step 1: the supervisor and shared state** (15 min). Add `output_key` to the two specialists and write `agent_m09.py` (§5.1–§5.2). Run the H1 incident in `adk web` and read the trace: three delegations, two state keys. Find the `author` on each event.

**Step 2: Communications and the hand-off** (15 min). Write the `UpdateRequest` and `Draft` contracts and the `communications` agent (§5.3, §6.2). Check that the draft cites only IDs that appear in the findings. Break it on purpose: clear `diagnostics_finding` from state and confirm Communications says it cannot draft yet.

**Step 3: the approval gate** (15 min). Wire `send_stakeholder_update` with `require_confirmation=needs_approval`. Run the incident and stop at the pause. Print `show(pending)`: this is what the approver sees. Approve with `by="eng-104"`, then repeat with a rejection, and then approve with no `by` and watch the tool refuse. Restart the process between the pause and the reply and confirm it still resumes. Run it on the session service you plan to deploy with, and note the result (§6.2).

**Step 4: team versus single agent** (15 min). Run the incident cases through the Module 5 single agent and through the team, approving every gate automatically in the harness (below), and print one table: task success, wall-clock per case, LLM calls and prompt tokens per case, split by `event.author` for the team.

```python
# team_harness.py: cost and latency for the team, approving gates automatically (Module 9 guide §8.2)
import time
from collections import defaultdict

from google.genai import types

from approval_client import answer_gate


async def run_team_case(runner, case: dict, approver: str = "eng-104") -> dict:
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="eng-104")
    tokens, calls = defaultdict(int), defaultdict(int)
    pending, started = None, time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    async for event in runner.run_async(user_id="eng-104", session_id=session.id, new_message=message):
        if event.usage_metadata:                                    # one per model response, authored by the caller
            calls[event.author] += 1
            tokens[event.author] += event.usage_metadata.prompt_token_count or 0
        for call in event.get_function_calls():
            if call.name == "adk_request_confirmation":
                pending = call
    if pending is not None and case.get("approve", True):           # a test harness approves; a person would not
        await answer_gate(runner, session.id, pending, approve=True, by=approver)
    return {"id": case["id"], "seconds": round(time.perf_counter() - started, 2),
            "paused_for_approval": pending is not None,
            "llm_calls": dict(calls), "prompt_tokens": dict(tokens),
            "total_prompt_tokens": sum(tokens.values())}
```

(The second leg's usage is not added in this short version; count it the same way if you want the whole cost, and mark any harness that auto-approves as a test, never as a deployment pattern.) Read the table with Module 8 §6.4's reading rules: more calls with better success is a trade, and more calls with the same success is the delegation tax.

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| Team success is no better than the single agent | The cases do not need coordination | Add cases with dependent steps and an update request, or accept the single agent (§4.2) |
| Team uses far more prompt tokens | Each specialist re-reads shared context; transfer re-sends the prefix | Narrow the `Request`; set `context_cache_config` (Module 12) |
| The draft cites an ID no specialist found | The instruction allows free text | Restrict to the findings; add the code critic (§7.2) |
| The gate never fires | `needs_approval` returned False, or its signature rejected the arguments | Test the predicate directly; keep `**_` |
| The send happens twice after a resume | Idempotency key too loose, or missing | Derive it from the content (§6.2) |
| The pause is lost after a restart | The session service does not persist the pause | Test your service; the docs and 2.15.1 disagree (§6.2) |

**Step 5 (stretch): LangGraph and reflection** (take-home). Run `lg_supervisor.py` (§7.1) and replace its deterministic supervisor with a model call. Add the reflection `Workflow` (§7.2) in front of the gated send and measure whether round two removes unsupported IDs.

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| The router could not do the third ask | A team adds coordination and an action | §1, §4.2 |
| Each action gets an L-level | Autonomy is per action | §2.1 |
| Every failure row has a detector and a control | Failure-mode analysis | §2.2 |
| The supervisor holds only its team | Supervisor discipline | §5.1 |
| Two state keys, one writer each | Shared state as an interface | §5.2 |
| The draft cites only IDs in the findings | Typed hand-offs | §5.3 |
| An `adk_request_confirmation` call appears and nothing is sent | A gate enforced in the tool | §6.1, §6.2 |
| The approver sees the exact arguments | Approve the action, not a summary | §6.1 |
| Approval with no `by` is refused | Identity is part of the approval | §6.2, §6.4 |
| A resume does not send twice | Idempotency | §6.2, Module 4 §3.6 |
| The team costs more per case; success may rise | The delegation tax | §4.2, Module 8 §6.4 |

### 8.3 Solution Build (H3)

Commit the team, the gate and the harness, and write the **architecture decision record**. The record is short and answers the questions an approval board will ask:

```markdown
# ADR 0001: Incident Response Team design

Status: proposed · Date: <today> · Decider: <team>

## Context
The Service Desk Agent handles read-only questions (L1). Incidents also need a stakeholder update (L3).

## Decision
A Triage supervisor over Diagnostics, Change-Risk and Communications (ADK, single_turn sub-agents),
shared state keys `diagnostics_finding`, `change_finding`, one human approval gate on `send_stakeholder_update`.

## Autonomy
| Action | Level | Control |
| ...    | ...   | ...     |

## Evidence
Single agent vs team on the incident cases: task success, seconds per case, prompt tokens per case (table).

## Failure modes accepted
<rows from §2.2 with no control yet, and who accepted them>

## Layers deferred
Guardrails (Module 11), observability and cost (Module 12), deployment (Module 13).

## Consequences
Cost per incident rises by <x>; success rises by <y>; the gate adds <z> seconds of human time.
```

```bash
# (terminal)
git add labs/module-09/service_desk_agent/agent_m09.py labs/module-09/service_desk_agent/comms.py \
        labs/module-09/approval_client.py labs/module-09/team_harness.py labs/module-09/benchmark/m09_incidents.jsonl \
        labs/module-09/adr/0001-incident-team.md
git commit -m "M09: incident response team with approval gate; ADR comparing it with the single agent"
```

> **Production baseline:** Put the pause-restart-resume test and the "approval with no approver is refused" test in CI next to the routing set (Module 8 §8.3). Module 10 turns the comparison into a regression-tested scorecard, and Module 13 makes the gate's tests a release blocker.

---

## 9. Bridging to the rest of the course

The rows follow the revised outline, which numbers modules in teaching order.

| Question this module raises | Answered in | Day |
| --------------------------- | ----------- | --- |
| The comparison was run by hand on a few incident cases. How do you build golden datasets, trajectory metrics and a calibrated judge so it is repeatable? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| The critic for subjective quality is a model. How do you check it against human labels? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| A log line or ticket can say "tell stakeholders it is fixed". What inspects specialist output and tool results before the draft is written? | Module 11 — Security, Guardrails & Governance | 4 |
| Who may approve, how are approvals registered and audited, and how does this become a governance checklist (NIST AI RMF, ISO/IEC 42001, EU AI Act at overview level)? | Module 11 — Security, Guardrails & Governance | 4 |
| Where did the tokens go across the supervisor and three specialists, and what does a resolved ticket cost? | Module 12 — Observability, AI Economics & Cost Engineering | 4 |
| Where does the team run, how is a paused approval kept across deploys, and what blocks a release that breaks the gate? | Module 13 — Production Deployment & AgentOps | 4 |

```mermaid
flowchart LR
    M["Day 3 · Module 9:<br/>supervised team,<br/>approval gate"] --> NEXT["Day 3 · Module 10:<br/>the evaluation<br/>harness"]
    NEXT --> SEC["Day 4 · Module 11:<br/>guardrails and<br/>governance"]
    SEC --> OPS["Day 4 · Module 12:<br/>traces and<br/>cost per ticket"]
    OPS --> DEP["Day 4 · Module 13:<br/>deployed behind<br/>a gate"]

    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SEC fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style OPS fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style DEP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **Autonomy is per action:** Set a level for each thing an agent can do by its reversibility and who it affects; anything that messages people or changes a system starts at human approval.
2. **Run the failure-mode analysis before building:** Each row (wrong route, loop, lost context, duplicate action, approval theatre, injection, cost, absent approver) needs a detector and a control, or a named owner who accepted the risk.
3. **Use the reference architecture as a checklist:** Model, tools, knowledge, memory, orchestration, guardrails and observability each owe the others a contract; multi-agent design is a choice inside the orchestration layer only.
4. **Add agents only when the work demands it:** A team earns its cost when steps depend on each other, parts are independent and an action needs a human; otherwise sharper descriptions, filtering or one bounded self-check is cheaper.
5. **The supervisor holds only its team:** Give it the specialists and no tools of its own, a delegation cap and an instruction to coordinate rather than investigate, or you rebuild the generalist.
6. **Shared state is an interface:** One writer per key, named for its owner, read-only for the rest, carrying evidence IDs, and listed in the architecture record.
7. **Type every hand-off:** Task hand-offs use typed schemas and keep the supervisor in control; conversation hand-offs transfer control and belong where the next agent should talk to the user.
8. **A gate is enforced in the tool:** `require_confirmation` pauses the tool call itself, shows the exact arguments that will run, and the approval carries the approver's identity so the action can be audited.
9. **Make the approved action safe to resume:** Fail closed without an approver, derive an idempotency key from the content, and test pause, restart and resume on the session service you will deploy, because documentation and versions can disagree.
10. **Measure the team against the single agent:** Compare success, latency and tokens per author, record the decision and the accepted risks in an ADR, and treat reflection loops as costly features that need a cap and evidence.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **Levels of autonomy** | A course framing (L1 answer to L5 act freely) for how much an agent may do without a human, assigned per action |
| **Failure-mode analysis** | Listing the ways a design can fail, with a detector and a control for each, before building it |
| **Reference architecture** | The seven layers of an agentic application: model, tools and MCP, knowledge, memory, orchestration, guardrails, observability |
| **Orchestration** | The layer that decides which agents run, in what order, on what shared state, and where a human approves |
| **Sequential pattern** | Agents run in a fixed order, each consuming the previous result |
| **Supervisor pattern** | A coordinator agent calls specialist workers and combines their results |
| **Hand-off** | Passing work or the conversation from one agent to another |
| **Task hand-off** | A typed delegation where the parent keeps control, as with a `single_turn` sub-agent |
| **Conversation hand-off** | Transferring the conversation to another agent, which then answers the user (`transfer_to_agent`) |
| **Reflection** | A draft-critique-revise loop with a cap, after Reflexion and Self-Refine |
| **Delegation tax** | The extra model calls and tokens a supervised team spends compared with one agent |
| **Shared state** | Session state that agents write and read, such as `diagnostics_finding` set through `output_key` |
| **`output_key`** | An `LlmAgent` setting that saves the agent's final result under a session-state key |
| **`single_turn` mode** | A sub-agent mode for completing a task without chatting with the user, exposed to the parent as a tool |
| **Approval gate** | A control that pauses a consequential action until a named human approves the exact action |
| **Tool confirmation** | ADK's mechanism (`require_confirmation`, `adk_request_confirmation`, `ToolConfirmation`) for pausing a tool call for approval |
| **Confirmation payload** | Extra data returned with an approval, used here to carry the approver's identity (`by`) |
| **Approval theatre** | Approval that looks like control but is of a summary, or is rubber-stamped, rather than of the executed action |
| **Separation of duties** | The rule that the requester of a consequential action is not its sole approver |
| **Idempotency key** | A value derived from an action's content so that a repeat after a resume is recognised and not executed twice |
| **Architecture decision record (ADR)** | A short document recording a design decision, its evidence, the risks accepted and the layers deferred |
| **Supervisor node (LangGraph)** | A graph node that returns `Command(goto=…, update=…)` to choose the next worker |
| **`LoopAgent`** | ADK's earlier looping agent, deprecated in 2.15.1 in favour of a `Workflow` with a bounded route |

---

## 12. References

**Google ADK**

- ADK: multi-agent systems — <https://adk.dev/agents/multi-agents/>
- ADK: workflow agents — <https://adk.dev/agents/workflow-agents/>
- ADK: workflows (ADK 2.0) — <https://adk.dev/workflows/>
- ADK: session state — <https://adk.dev/sessions/state/>
- ADK: get action confirmation for tools (Tool Confirmation) — <https://adk.dev/tools-custom/confirmation/>
- ADK: LLM agents — <https://adk.dev/agents/llm-agents/>
- ADK: evaluation — <https://adk.dev/evaluate/>

**LangChain & LangGraph**

- LangGraph: workflows and agents — <https://docs.langchain.com/oss/python/langgraph/workflows-agents>
- LangChain: multi-agent — <https://docs.langchain.com/oss/python/langchain/multi-agent>
- LangGraph: interrupts (human-in-the-loop) — <https://docs.langchain.com/oss/python/langgraph/interrupts>

**Anthropic**

- Building effective agents — <https://www.anthropic.com/engineering/building-effective-agents>
- How we built our multi-agent research system — <https://www.anthropic.com/engineering/multi-agent-research-system>

**Agent design essays**

- Cognition: Don't build multi-agents — <https://cognition.ai/blog/dont-build-multi-agents>

**Security & governance**

- OWASP Top 10 for LLM Applications: LLM06 Excessive Agency — <https://genai.owasp.org/llmrisk/llm062025-excessive-agency/>
- NIST AI Risk Management Framework — <https://www.nist.gov/itl/ai-risk-management-framework>

**Papers**

- Cemri et al. (2025). *Why Do Multi-Agent LLM Systems Fail?* — <https://arxiv.org/abs/2503.13657>
- Wu et al. (2023). *AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation*. — <https://arxiv.org/abs/2308.08155>
- Hong et al. (2023). *MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework*. — <https://arxiv.org/abs/2308.00352>
- Du et al. (2023). *Improving Factuality and Reasoning in Language Models through Multiagent Debate*. — <https://arxiv.org/abs/2305.14325>
- Shinn et al. (2023). *Reflexion: Language Agents with Verbal Reinforcement Learning*. — <https://arxiv.org/abs/2303.11366>
- Madaan et al. (2023). *Self-Refine: Iterative Refinement with Self-Feedback*. — <https://arxiv.org/abs/2303.17651>
- Yao et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models*. — <https://arxiv.org/abs/2210.03629>

---

> **Next module:** _Module 10 — Evaluating Agents & Tuned Models_, which explains why agents are hard to evaluate, builds golden datasets from the benchmark and logged runs, defines task-success, trajectory, routing, faithfulness, latency and cost metrics, calibrates an LLM judge against human labels, and produces a baseline scorecard for the current system and one model swap using the Vertex AI Gen AI evaluation service.
