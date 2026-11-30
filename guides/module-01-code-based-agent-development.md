# Module 1 — Code-Based Agent Development

> **Course:** Generative & Agentic AI Application Development (Python on Google Cloud Vertex AI)
> **Day:** 1 — Agents, Context & Memory (afternoon · Modules 1–2 · 4 hours)
> **Duration:** 1.5 hours · **Level:** Advanced (core + stretch)
> **Module objective:** Build code-based agents in Google ADK and LangGraph with engineered context, long-term memory, agentic RAG and durable workflows with human interrupts. _(Programme learning outcome 1. This module covers its first step: a code-based agent in ADK, read against LangGraph, with a measured baseline. Modules 2, 3 and 5 cover the rest.)_

---

## Table of contents

1. [Why this module matters](#1-why-this-module-matters)
2. [Agents vs chains vs workflows](#2-agents-vs-chains-vs-workflows)
3. [Google ADK fundamentals: agents, tools, runners and sessions](#3-google-adk-fundamentals-agents-tools-runners-and-sessions)
4. [The ReAct loop in practice](#4-the-react-loop-in-practice)
5. [Workflow agents, LangGraph at a glance and choosing a framework](#5-workflow-agents-langgraph-at-a-glance-and-choosing-a-framework)
6. [Debugging agents: ADK dev UI and event traces](#6-debugging-agents-adk-dev-ui-and-event-traces)
7. [Stretch: callbacks, custom agents and typed tool contracts](#7-stretch-callbacks-custom-agents-and-typed-tool-contracts)
8. [Hands-on lab: Service Desk Agent v1 and the benchmark set](#8-hands-on-lab-service-desk-agent-v1-and-the-benchmark-set)
9. [Bridging to the rest of the course](#9-bridging-to-the-rest-of-the-course)
10. [Key takeaways](#10-key-takeaways)
11. [Glossary](#11-glossary)
12. [References](#12-references)

> **How to read the diagrams:** Diagrams are written in [Mermaid](https://mermaid.js.org/),
> which renders automatically in GitHub, VS Code (with a Mermaid extension), and most
> modern Markdown viewers. If a diagram appears as code, install/enable a Mermaid
> preview to see the rendered version.

> **Assumes:** This is the first module, so there is no earlier guide to build on. It assumes the programme's entry skills:
> Python, REST APIs and Git; the Gemini API on Vertex AI, including function calling and grounding; structured output and RAG;
> and working familiarity with Google ADK agents and with consuming MCP servers. This guide therefore skips "hello, agent".
> It covers the engineering underneath: contracts, loop control, failure modes, the ADK 2.x changes and measurement.

---

## 1. Why this module matters

You already build agents. This programme asks a harder question: can you show that an agent is reliable, secure and affordable before it ships? Module 1 sets the pattern that all thirteen modules follow. Build the lightest thing that solves the problem, then measure it against a fixed benchmark. The deliverable is therefore two artefacts. One is **Service Desk Agent v1**. The other is the **15-question benchmark set** and the baseline it produces, which Module 10 turns into an evaluation harness and Module 13 into a CI gate.

The running Solution Build is an **Enterprise Operations Copilot** for IT service and incident management. Its first component answers the question every on-call engineer hears: _"Why is my deployment failing?"_ It checks ticket history, the knowledge base and a read-only diagnostic tool, and it asks back when the question is ambiguous. All the data is synthetic: incidents are `INC-…`, knowledge articles `KB-…`, deployments `DEP-…` and policies `POL-…`.

The platform has also moved under you. ADK Python 2.0 became generally available on 19 May 2026 and replaced the template workflow agents with graph workflows. Google's documentation now presents Vertex AI's generative stack as the Gemini Enterprise Agent Platform, and the Gemini 2.5 models have passed their retirement date. Most 2025-era agent code still runs, but with deprecation warnings and, sometimes, against models that no longer exist. This guide uses the outline's names and shows current code.

```mermaid
flowchart LR
    A["Entry skills:<br/>Gemini function calling,<br/>RAG, ADK basics"] --> B["Module 1:<br/>code-based agent<br/>+ benchmark baseline"]
    B --> C["Module 2:<br/>context engineering<br/>and memory"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style C fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

### Module at a glance

Outline topics, verbatim: **T1** Agents vs chains vs workflows: choosing the lightest design that solves the problem · **T2** The ReAct loop in practice: tool selection, iteration limits, tool errors and retries · **T3** Google ADK: LLM agents, function tools, instructions, runners and sessions · **T4** Workflow agents (sequential, parallel, loop); LangGraph at a glance; choosing a framework · **T5** Debugging agents: ADK dev UI and event traces · **T6** Stretch: ADK callbacks and custom agent classes; typed tool contracts with Pydantic.

| Topic group | Outline topics | Guide section | Hands-on (suggested minutes) | Tools |
| ----------- | -------------- | ------------- | ---------------------------- | ----- |
| Agents vs chains vs workflows | T1 | §2 | — | — |
| ADK fundamentals | T3 | §3 | H1 orientation (10) | Google ADK, Vertex AI (Gemini), Python |
| ReAct loop in practice | T2 | §4 | inside H3 | Google ADK |
| Workflow agents, LangGraph, framework choice | T4 | §5 | trainer demo | Google ADK, LangGraph |
| Debugging | T5 | §6 | H2 use case (10), H3 lab (40) | ADK dev UI |
| Stretch | T6 | §7 | stretch, inside H3 | Google ADK, Pydantic |
| Solution Build | — | §8.4 | H4 (5) | Git |

> **Pacing note:** The outline gives this module 1.5 hours with about 70% hands-on, which is roughly 60 minutes, but no per-activity minutes. The minutes above are a suggested split, not outline figures. Teach §2–§4 and §6 as core, demo §5.2, and leave §5.3–§5.4 and §7 as stretch or self-study.

### Platform currency (checked 30 November 2026)

| Outline term | What is current | Covered in |
| ------------ | --------------- | ---------- |
| "Vertex AI (Gemini)" | Google's docs now say **Gemini Enterprise Agent Platform**. ADK documents `GOOGLE_GENAI_USE_ENTERPRISE=True`, and `google-genai` 2.34 still honours `GOOGLE_GENAI_USE_VERTEXAI`. | §3.2 |
| "Workflow agents (sequential, parallel, loop)" | `SequentialAgent`, `ParallelAgent` and `LoopAgent` are deprecated in ADK 2.x in favour of graph-based `Workflow` | §5.1–§5.2 |
| "Custom agent classes" | `BaseAgent` now subclasses `BaseNode`. Custom logic belongs in function nodes and dynamic nodes. | §7.2 |
| "LangGraph at a glance" | LangGraph's `create_react_agent` is deprecated in favour of LangChain's `create_agent` | §5.3 |
| Gemini model IDs | The Gemini 2.5 models' retirement date (20 Oct 2026) has passed, so read the model ID from `AGENT_MODEL` | §3.2 |
| Agent Engine (Modules 2, 13) | Current docs say **Agent Runtime**, **Agent Platform Sessions** and **Memory Bank** | §9 |

Every code sample here was validated offline against `google-adk` 2.15.1, `google-genai` 2.34.0, `langchain` 1.5.2, `langgraph` 1.2.24, `langchain-google-genai` 4.4.3 and `pydantic` 2.14.4 on Python 3.12, with a scripted stand-in for Gemini. Model output shown in this guide is **representative**, not captured from a live model.

By the end of this module you will be able to:

- Choose between a chain, a workflow and an agent for an operations task, and justify the lightest design that works.
- Build an ADK `LlmAgent` with function tools and a templated instruction, and run it through a `Runner` and session on Gemini on Google Cloud.
- Bound and harden the ReAct loop with tool design for selection, an explicit LLM-call cap, structured tool errors and retries.
- Express sequential, parallel and loop control flow as ADK 2.x graph workflows, and read the same pattern in LangGraph.
- Diagnose a misbehaving agent from its event trace, in the ADK dev UI and in code.
- Ship Service Desk Agent v1 with a 15-question benchmark baseline that later modules reuse.

---

## 2. Agents vs chains vs workflows

### 2.1 Three designs, one question: who decides the next step?

```mermaid
flowchart LR
    C["Chain<br/>fixed steps,<br/>code decides"] --> W["Workflow<br/>graph of steps,<br/>code routes,<br/>LLMs inside nodes"]
    W --> A["Agent<br/>model decides the next<br/>tool call in a loop"]

    style C fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style W fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style A fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

A **chain** is a fixed, linear sequence, such as prompt → model → parser. A **workflow** is a graph of steps where *your code* chooses the path. Some steps may call a model, and the graph can branch, run in parallel or loop. An **agent** hands control-flow decisions to the model. The model chooses the next tool call, reads the result and decides again, until it produces an answer or something stops it. A widely cited engineering essay draws the line the same way: "Workflows are systems where LLMs and tools are orchestrated through predefined code paths", whereas agents "dynamically direct their own processes and tool usage".

| Dimension | Chain | Workflow | Agent |
| --------- | ----- | -------- | ----- |
| Who picks the next step | Code (fixed) | Code (routes, branches) | Model |
| Shape | Straight line | DAG or bounded cycle | Open loop with a cap |
| Predictability | Highest | High | Lowest |
| Cost and latency | One call per step | Sum of the path taken | Unknown until it stops |
| Typical failure | Wrong output format | Wrong route, stale branch | Wrong tool, loops, guessing |
| How you test it | Unit tests on each step | Path tests per route | Trajectory tests plus a benchmark |

### 2.2 Choosing the lightest design

```mermaid
flowchart TD
    Q1{"Is the sequence of steps<br/>known before you start?"}
    Q1 -->|yes| Q2{"More than one step,<br/>branches or parallel work?"}
    Q2 -->|no| CH["Chain:<br/>one call + structured output"]
    Q2 -->|yes| WF["Workflow:<br/>graph with LLM nodes"]
    Q1 -->|no| Q3{"Does the next lookup depend<br/>on what the last one returned?"}
    Q3 -->|no| WF
    Q3 -->|yes| AG["Agent:<br/>ReAct loop with<br/>read-only tools and a cap"]

    style Q1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q3 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style CH fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style WF fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

| Operations task | Lightest design | Why | Where in the programme |
| --------------- | --------------- | --- | ---------------------- |
| Summarise one incident ticket | Chain | One input, one output, fixed format | Module 2 (summaries) |
| Classify tickets into 40+ categories | Chain (tuned model) | No tools; a quality and cost problem | Module 4 |
| Gather evidence from five systems, then summarise | Workflow (fan-out, join) | Steps known; parallel for latency | Module 5 |
| "Why is my deployment failing?" | Agent | The next lookup depends on the last result; the question may be ambiguous | This module |
| Post a stakeholder update after approval | Workflow with a human gate | Consequential action, fixed order | Module 9 |

> **Engineering takeaway:** Autonomy costs you in tokens, latency and test surface. Pay for it only where the path really depends on what the tools return. Everything else belongs in code.

> **Common trap:** Writing a workflow as agent instructions, such as "always check tickets, then the KB, then run diagnostics". If the order is fixed, encode it in a graph (§5.2). On some fraction of runs the model will skip or reorder the steps, and you pay for its reasoning tokens every time.

Real systems are hybrids. A small LLM classifier routes the request, a workflow handles the predictable branches, and an agent takes the open-ended one. §5.2 builds exactly that "front door". Module 9 grows it into a supervised incident team.

---

## 3. Google ADK fundamentals: agents, tools, runners and sessions

### 3.1 The building blocks

```mermaid
flowchart TB
    U["Engineer or client app"] --> R["Runner<br/>drives one invocation,<br/>streams events"]
    R <--> SS["SessionService<br/>Session = events + state"]
    R --> APP["App<br/>root agent + plugins"]
    APP --> AG["LlmAgent<br/>instruction + tools + model"]
    AG <--> M["Gemini on<br/>Google Cloud"]
    AG <--> T["Function tools<br/>tickets, KB, diagnostics"]

    style U fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style R fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style SS fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style APP fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style M fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Concept | ADK class and import | Responsibility |
| ------- | -------------------- | -------------- |
| Agent | `LlmAgent` (alias `Agent`) · `google.adk.agents` | Runs the reason-and-act loop around one model |
| Tool | Plain function, wrapped as `FunctionTool` · `google.adk.tools` | One typed capability the model can call |
| Instruction | `instruction=` string or callable | The system prompt, with `{state}` templating |
| Runner | `Runner`, `InMemoryRunner` · `google.adk.runners` | Executes an invocation and persists every event |
| Session | `InMemorySessionService`, `DatabaseSessionService` · `google.adk.sessions` | Conversation events plus key–value state |
| Event | `Event` · `google.adk.events` | One step of the trace: a message, tool call, tool result or answer |
| App | `App` · `google.adk.apps.app` | Bundles the root agent with plugins (§4.4) |
| RunConfig | `RunConfig` · `google.adk.agents.run_config` | Per-run limits such as `max_llm_calls`, and streaming mode |

### 3.2 Project layout and configuration

`adk create service_desk_agent` scaffolds the folder. The ADK CLI (`adk web`, `adk run`) discovers the module-level variable `root_agent` in `agent.py`.

```text
service_desk_agent/
├── __init__.py      # from . import agent
├── agent.py         # defines root_agent
├── tools.py         # the pre-built toolkit (lab starter code)
└── .env             # project, location, model ID; never committed
```

```ini
# .env at the repo root (template: labs/setup/.env.example; .gitignore excludes .env*)
GOOGLE_GENAI_USE_ENTERPRISE=True
GOOGLE_GENAI_USE_VERTEXAI=True      # LangChain's Gemini integration (4.x) reads only this name
GOOGLE_CLOUD_PROJECT=<lab-project-id>
GOOGLE_CLOUD_LOCATION=global        # gemini-3.5-flash on Standard PayGo: global, us or eu (not us-central1)
AGENT_MODEL=gemini-3.5-flash        # GA Flash model on 30 Nov 2026; confirm on the model-versions page
```

`adk create` puts a `.env` inside the agent folder, but ADK's CLI finds one by walking up from the agent folder, so the labs keep a single `.env` at the repo root for every module. Authentication uses Application Default Credentials, either from `gcloud auth application-default login` or the lab VM's service account. You do not need an API key on Google Cloud.

> **Outline vs current API:** The outline says "Vertex AI (Gemini)". Google's documentation now presents the same service as the **Gemini Enterprise Agent Platform**, and ADK's Gemini page documents `GOOGLE_GENAI_USE_ENTERPRISE=True`. `google-genai` 2.34 still accepts `GOOGLE_GENAI_USE_VERTEXAI`; if the two are set to *conflicting* values it warns and uses the ENTERPRISE one. `langchain-google-genai` 4.4 reads only `GOOGLE_GENAI_USE_VERTEXAI`, so the lab sets both to `True`. This guide keeps the outline's name, "Vertex AI".

> **Common trap:** Copying `model="gemini-2.0-flash"` or `"gemini-2.5-flash"` from older tutorials, or from some ADK doc samples. On Google Cloud's model-versions page, the Gemini 2.5 models' retirement date (20 October 2026) has passed. Read the model ID from `AGENT_MODEL` so that a model swap (Modules 4, 10, 12) is a configuration change, not a code change. Pin a versioned ID for anything you measure: aliases such as `gemini-flash-latest` move, and regional endpoints may not accept them. Check the location as well: the model page lists `gemini-3.5-flash` on Standard PayGo in `global` and the `us` and `eu` multi-regions, not in `us-central1`.

### 3.3 The LLM agent and its instruction

```python
# service_desk_agent/agent.py
import os

from google.adk.agents import LlmAgent

from .tools import run_diagnostic, search_kb, search_tickets

INSTRUCTION = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about failing deployments and service incidents.

How to work:
1. If the question does not name a service you can act on, ask ONE clarifying
   question and stop. Do not guess a service name.
2. Check ticket history first, then the knowledge base, then run at most two
   diagnostics. Never call the same tool with the same arguments twice.
3. Cite every ticket (INC-...), article (KB-...) and deployment (DEP-...) you rely on.
4. If a tool returns status "error", read error_message and either fix the
   arguments once or tell the user what you could not check.

The caller's team is {caller_team?}.
Answer in at most five sentences: likely cause, evidence, next step."""

root_agent = LlmAgent(
    name="service_desk_agent",
    model=os.environ["AGENT_MODEL"],
    description="Diagnoses failing deployments from ticket history, the KB and read-only diagnostics.",
    instruction=INSTRUCTION,
    tools=[search_tickets, search_kb, run_diagnostic],
)
```

| Instruction element | What it buys you |
| ------------------- | ---------------- |
| Role and scope | Keeps answers within the toolkit's domain |
| Numbered procedure | Steers tool order without hard-coding it |
| Stop rules (clarify, at most two diagnostics) | Fewer loops and guesses (§4.3) |
| Citation rule | Makes answers checkable by the benchmark (§8.3) |
| Error rule | Turns tool errors into recoveries (§4.4) |
| Output budget | Caps output tokens and keeps answers scannable |

**Templating.** An instruction is a template. `{var}` inserts session state `var`, `{var?}` inserts it if present and an empty string otherwise, and `{artifact.var}` inserts an artifact's text. `description=` is not read by this agent at all. Other agents read it to decide routing, which is where Modules 8 and 9 use it.

> **Common trap:** An identifier-like placeholder in braces, such as "Return the {status} field", is treated as a state variable. In ADK 2.15.1 it raises a `KeyError` ("Context variable not found") at run time, and only when that key is absent. JSON-looking text such as `{"status": "ok"}` passes through unchanged. Use `{var?}` for optional state, or pass a callable as `instruction=` when the prompt needs logic.

### 3.4 Function tools: the contract the model sees

```mermaid
flowchart LR
    F["Python function<br/>name + docstring +<br/>type hints + defaults"] --> D["FunctionDeclaration<br/>name, description,<br/>JSON schema"]
    D --> G["Gemini picks a tool<br/>and emits a FunctionCall"]
    G --> X["ADK invokes the function,<br/>injecting ToolContext"]
    X --> RS["dict result becomes<br/>a FunctionResponse"]
    RS --> G

    style F fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style X fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style RS fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

```python
# service_desk_agent/tools.py  (excerpt; the lab version reads JSON fixtures)
from typing import Literal


def search_tickets(service: str, days: int = 7) -> dict:
    """Return recent incident tickets for one service.

    Args:
        service: Service name exactly as in the service catalogue, e.g. "payments-api".
        days: Days of history to search, between 1 and 30.
    """
    if not 1 <= days <= 30:
        return {"status": "error", "error_message": "days must be between 1 and 30"}
    return {"status": "success", "service": service, "tickets": _TICKETS.get(service, [])}


def run_diagnostic(service: str, check: Literal["pipeline", "config", "dependencies"]) -> dict:
    """Run one read-only diagnostic check against a service's latest deployment.

    Args:
        service: Service name exactly as in the service catalogue.
        check: Which check to run: "pipeline", "config" or "dependencies".
    """
    # ... calls the diagnostics backend; returns {"status": ..., "deployment": ..., "finding": ...}
```

ADK builds this declaration for `run_diagnostic` deterministically, so the following is actual output, lightly wrapped:

```json
{"name": "run_diagnostic",
 "description": "Run one read-only diagnostic check against a service's latest deployment.\n\nArgs:\n    service: Service name exactly as in the service catalogue.\n    check: Which check to run: \"pipeline\", \"config\" or \"dependencies\".",
 "parameters_json_schema": {"type": "object", "title": "run_diagnosticParams",
   "properties": {"service": {"title": "Service", "type": "string"},
                  "check": {"enum": ["pipeline", "config", "dependencies"], "title": "Check", "type": "string"}},
   "required": ["service", "check"]}}
```

| Signature element | What the model sees | Rule |
| ----------------- | ------------------- | ---- |
| Function name | The tool name | Verb plus noun: `search_tickets`, not `tickets` |
| Docstring | The **whole** docstring becomes the description | ADK emits no per-parameter descriptions, so describe the parameters in the docstring |
| Type hints | JSON schema types; `Literal[...]` becomes `enum` | Use enums wherever the value set is closed |
| Defaults | Optional parameters | `Optional[T]` alone does not make a parameter optional; give it a default |
| Return value | The function response | Return a small `dict` with `"status"`; non-dict values are wrapped under `"result"` |
| `tool_context: ToolContext` | Nothing (injected and hidden) | Gives the tool state, actions and artefacts |

> **Production baseline:** Start read-only. Return small, structured dictionaries with stable IDs (`INC-2041`, not prose), cap list lengths, and never return secrets or raw stack traces. Each tool result is input tokens on every later model turn, which is the subject of Module 2.

### 3.5 Runners and sessions

```mermaid
sequenceDiagram
    participant E as Engineer
    participant R as Runner
    participant S as SessionService
    participant A as LlmAgent
    participant G as Gemini
    participant T as Tool
    E->>R: run_async(user_id, session_id, new_message)
    R->>S: get or create session
    R->>A: invoke with session history
    A->>G: instruction + history + tool declarations
    G-->>A: FunctionCall search_tickets
    A->>T: search_tickets(service=payments-api)
    T-->>A: dict result
    A->>G: FunctionResponse
    G-->>A: final text
    R->>S: append_event for each event
    R-->>E: async stream of events
```

```python
# ask.py: run the agent from code and print the trace
import asyncio

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))          # the repo-root .env

from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from service_desk_agent.agent import root_agent


async def ask(question: str, session_id: str = "s-001") -> None:
    runner = Runner(agent=root_agent, app_name="service_desk",
                    session_service=InMemorySessionService(), auto_create_session=True)
    msg = types.Content(role="user", parts=[types.Part(text=question)])
    async for event in runner.run_async(user_id="eng-104", session_id=session_id,
                                        new_message=msg, run_config=RunConfig(max_llm_calls=8)):
        for c in event.get_function_calls():
            print(f"[{event.author}] call   -> {c.name}({c.args})")
        for r in event.get_function_responses():
            print(f"[{event.author}] result <- {r.name}: {str(r.response)[:70]}")
        if event.is_final_response() and event.content and event.content.parts and event.content.parts[0].text:
            print(f"[{event.author}] final: {event.content.parts[0].text}")


asyncio.run(ask("Why is the payments-api deployment failing?"))
```

Representative output:

```text
[service_desk_agent] call   -> search_tickets({'service': 'payments-api'})
[service_desk_agent] result <- search_tickets: {'status': 'success', 'service': 'payments-api', 'tickets': [{'id': 'I
[service_desk_agent] call   -> run_diagnostic({'service': 'payments-api', 'check': 'pipeline'})
[service_desk_agent] result <- run_diagnostic: {'status': 'success', 'deployment': 'DEP-8812', 'finding': 'readiness
[service_desk_agent] final: DEP-8812 of payments-api is failing its readiness probe: the container takes 41 s to start against a 30 s probe timeout (INC-2041). Next step: raise the probe timeout or cut start-up time, then redeploy.
```

| Session store | Persistence | Use it for |
| ------------- | ----------- | ---------- |
| `InMemorySessionService` | Process memory | Tests and benchmark runs |
| `DatabaseSessionService` (`sqlite+aiosqlite:///./sd.db`) | SQL through an async driver | Local development on one node |
| `adk web` default | Per-agent SQLite at `<agent>/.adk/session.db` | The dev UI; `--no_use_local_storage` switches to in-memory |
| Agent Platform Sessions | Managed | Modules 2 and 13 |

> **Common trap:** Reusing one session across benchmark questions. History leaks between cases, so the baseline ends up measuring the order of your questions. Create a fresh session per case (§8.3). Note too that `create_session` is a coroutine in Python. Without `await` you hold a coroutine, not a session. You can sidestep both problems with `auto_create_session=True`.

---

## 4. The ReAct loop in practice

### 4.1 The loop ADK runs for you

ReAct (Yao et al.) interleaves reasoning with actions so that each observation shapes the next step. `LlmAgent` implements the loop for you. In each **model turn** the model either requests one or more function calls, which ADK executes before appending the results and calling the model again, or it returns text, which ends the turn. Every model turn counts as one LLM call against the run's cap.

```mermaid
stateDiagram-v2
    [*] --> ModelTurn
    ModelTurn --> ToolCalls: response has function calls
    ToolCalls --> ModelTurn: function responses appended
    ModelTurn --> FinalAnswer: response is text only
    ModelTurn --> CapExceeded: LLM calls exceed max_llm_calls
    FinalAnswer --> [*]
    CapExceeded --> [*]

    classDef core fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    classDef ok fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    classDef bad fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    class ModelTurn,ToolCalls core
    class FinalAnswer ok
    class CapExceeded bad
```

| Concern | Knob | Layer |
| ------- | ---- | ----- |
| Which tool gets picked | Tool names, docstrings, enums, size of the toolset | Tool design (§4.2) |
| When the agent stops | Stop rules and the answer format in the instruction | Instruction (§3.3) |
| Hard ceiling | `RunConfig(max_llm_calls=…)`, default 500 | Runtime (§4.3) |
| Tool failure | Structured error results; `ReflectAndRetryToolPlugin` | Tool and plugin (§4.4) |
| Model API failure | `Gemini(retry_options=HttpRetryOptions(...))` | Model client (§4.4) |
| Policy | `before_tool_callback` | Callback (§7.1) |

### 4.2 Tool selection

The model sees every tool's name, description and schema on every turn, and it picks by matching them against the request. Most "the agent picked the wrong tool" bugs are tool-design bugs.

| Rule | Instead of | Write |
| ---- | ---------- | ----- |
| One job per tool | `query(system, text)` | `search_tickets`, `search_kb` |
| Distinct verbs | `get_info` and `get_details` | `search_kb` versus `run_diagnostic` |
| Close open sets | `check: str` | `check: Literal["pipeline", "config", "dependencies"]` |
| Say what it must not do | (nothing) | "Read-only. Do not use to restart services." |
| Keep the toolset small | 30 tools on one agent | 3–7 per agent; split into specialists (Module 8) |
| Return identifiers | Paragraphs of prose | `{"id": "INC-2041", "status": "open"}` |

> **Common trap:** Two tools whose descriptions overlap, for example "search incidents" and "search tickets". The model alternates between them, and the benchmark shows it as `wrong_tool`. Fix the descriptions before you touch the instruction.

### 4.3 Iteration limits

You bound the loop in three layers. The **instruction** asks for restraint ("at most two diagnostics; never repeat a call"). The **runtime** enforces a ceiling. Your **harness** detects loops that stay under the ceiling.

```python
from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig


async def ask_guarded(runner, msg) -> None:
    try:
        async for event in runner.run_async(user_id="eng-104", session_id="s-001", new_message=msg,
                                            run_config=RunConfig(max_llm_calls=8)):
            ...                                   # handle events as in §3.5
    except LlmCallsLimitExceededError as exc:     # "Max number of llm calls limit of `8` exceeded"
        print(f"loop guard tripped: {exc}")
```

To size the cap, count the longest *legitimate* path. For the Service Desk Agent that is tickets, then the KB, then two diagnostics, then the answer: about five model turns if every call is serial, and fewer when the model batches calls. Set the cap at roughly 1.5 times that path, which gives 8. The default of 500 is a cost ceiling, not a loop guard. In LangGraph the equivalent is `config={"recursion_limit": n}`, which raises `GraphRecursionError`.

> **Production baseline:** Set `max_llm_calls` explicitly on every code path that runs an agent, and record each time it trips. A tripped cap is a benchmark failure (`loop`), not an exception to swallow.

### 4.4 Tool errors and retries

```mermaid
flowchart TD
    F["Tool call fails"] --> Q1{"Can the model fix it<br/>by changing arguments?"}
    Q1 -->|yes| RET["Return status error<br/>with an actionable message"]
    Q1 -->|no| Q2{"Transient infrastructure<br/>failure?"}
    Q2 -->|yes| RAISE["Raise: ReflectAndRetryToolPlugin<br/>or a node RetryConfig retries"]
    Q2 -->|no| BUG["Raise: it is a bug<br/>or an outage, so let the trace show it"]
    RET --> M["Model corrects the call,<br/>asks the user or reports it"]

    style F fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style Q1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style RET fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style RAISE fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style BUG fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style M fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

| Failure | Example | Return or raise | Who recovers |
| ------- | ------- | --------------- | ------------ |
| Bad argument | `days=90` | Return `status: error` with the allowed range | The model, on its next turn |
| Unknown entity | Service `"payment"` | Return `status: error` with the valid options | The model, by asking the user |
| Transient backend | Diagnostics API returns 503 | Raise | `ReflectAndRetryToolPlugin` |
| Model API 429 or 5xx | Quota exhausted | Not a tool error | `Gemini` `retry_options` |
| Bug | `KeyError` inside the tool | Raise | You, from the trace |

Attach the retry plugin through an `App`. When a tool raises, the plugin hands the model a structured error (`response_type: ERROR_HANDLED_BY_REFLECT_AND_RETRY_PLUGIN`) so that it can call the tool again. Without the plugin, the exception aborts `run_async`. Both behaviours were verified on 2.15.1.

```python
from google.adk.apps.app import App
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

from service_desk_agent.agent import root_agent

app = App(name="service_desk", root_agent=root_agent,
          plugins=[ReflectAndRetryToolPlugin(max_retries=2)])
runner = Runner(app=app, session_service=InMemorySessionService(), auto_create_session=True)
```

The plugin's defaults are `max_retries=3`, `throw_exception_if_retry_exceeded=True` and failures tracked per invocation. It retries **raised** errors only. A returned `{"status": "error"}` is not retried unless you subclass the plugin and override `extract_error_from_result`. Model-call retries are configured on the model object instead:

```python
import os

from google.adk.agents import LlmAgent
from google.adk.models import Gemini
from google.genai import types

model = Gemini(model=os.environ["AGENT_MODEL"],
               retry_options=types.HttpRetryOptions(initial_delay=1, attempts=3))
root_agent = LlmAgent(name="service_desk_agent", model=model, instruction="...", tools=[])  # ...
```

> **Common trap:** Wrapping every tool body in `except Exception: return {"status": "error"}`. This hides bugs from traces and turns transient failures into "permanent" ones that the model gives up on. The ADK 2.0 migration notes add that it also masks failures from the automatic retries on workflow nodes. Catch only the errors the model can act on.

---

## 5. Workflow agents, LangGraph at a glance and choosing a framework

### 5.1 From template workflow agents to graph workflows

> **Outline vs current API:** The outline's "workflow agents (sequential, parallel, loop)" are ADK 1.x's `SequentialAgent`, `ParallelAgent` and `LoopAgent`. In ADK 2.x they are deprecated in favour of the graph-based `Workflow`. On 2.15.1, constructing one logs: _"SequentialAgent is deprecated in favor of Workflow and will be removed in a future version. Workflow cannot yet be used as an LlmAgent sub-agent."_ Existing 1.x pipelines still run. Write new code as a `Workflow`, and pin `google-adk~=1.0` only if you must stay on 1.x for now.

| Outline concept (ADK 1.x) | ADK 2.x equivalent |
| ------------------------- | ------------------ |
| `SequentialAgent(sub_agents=[a, b, c])` | `Workflow(edges=[("START", a, b, c)])` |
| `ParallelAgent(sub_agents=[a, b])` | Several edges from one node into a `JoinNode` |
| `LoopAgent(..., max_iterations=n)` plus `exit_loop` | A routed back-edge (`Event(route=...)`) with a bound kept in state, or a dynamic node (§7.2) |
| `output_key`, then `{key}` in the next instruction | A node's return value becomes the next node's `node_input`; a `JoinNode` outputs a dict keyed by node name |

```mermaid
flowchart LR
    subgraph SEQ["Sequential"]
        direction LR
        S0["START"] --> S1["extract_service"] --> S2["fetch tickets"] --> S3["summarise"]
    end
    subgraph PAR["Parallel: fan-out and join"]
        direction LR
        P0["extract_service"] --> P1["tickets"]
        P0 --> P2["KB"]
        P0 --> P3["diagnostics"]
        P1 --> PJ["JoinNode"]
        P2 --> PJ
        P3 --> PJ
    end
    subgraph LOOP["Loop: routed back-edge"]
        direction LR
        L1["draft"] --> L2["check"]
        L2 -->|REVISE| L1
        L2 -->|DONE| L3["publish"]
    end

    style SEQ fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style PAR fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style LOOP fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style S0 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style S3 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style P0 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style P1 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style P2 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style P3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style PJ fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style L1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style L2 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style L3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

### 5.2 Graph workflows in code

The predictable part of an investigation is evidence gathering: find the service, then query three systems in parallel. That part belongs in a workflow. Plain functions are nodes. Each one receives the previous node's output as `node_input`, and the `"START"` node hands the first node the user's message as a `types.Content`.

```python
# evidence_workflow.py: sequential + parallel, no LLM needed
import json
from typing import Any

from google.adk import Workflow
from google.adk.workflow import JoinNode

from service_desk_agent import tools

SERVICES = ("payments-api", "orders-api", "identity-svc")


def extract_service(node_input: Any) -> str:
    """START hands the first node the user's message as a types.Content."""
    text_in = node_input.parts[0].text
    return next((s for s in SERVICES if s in text_in), "unknown")


def ticket_evidence(node_input: str) -> dict:
    return tools.search_tickets(node_input)


def kb_evidence(node_input: str) -> dict:
    return tools.search_kb("readiness probe timeout")


def diag_evidence(node_input: str) -> dict:
    return tools.run_diagnostic(node_input, "pipeline")


evidence = JoinNode(name="evidence")


def evidence_pack(node_input: dict) -> str:
    """JoinNode output is a dict keyed by predecessor node name."""
    return json.dumps(node_input, sort_keys=True)


root_agent = Workflow(
    name="evidence_workflow",
    edges=[
        ("START", extract_service),
        (extract_service, ticket_evidence, evidence),
        (extract_service, kb_evidence, evidence),
        (extract_service, diag_evidence, evidence),
        (evidence, evidence_pack),
    ],
)
```

Routing and loops use `Event(route=...)` together with a dictionary edge. The loop below keeps its own bound in session state, because ADK does not bound graph cycles for you:

```python
from typing import Any

from google.adk import Context, Event, Workflow

MAX_DRAFTS = 3


def draft(ctx: Context, node_input: Any) -> str:
    n = ctx.state.get("drafts", 0) + 1
    ctx.state["drafts"] = n
    return f"draft v{n}"                       # an LlmAgent node in the real build


def check(ctx: Context, node_input: str):
    if node_input.endswith("v2") or ctx.state["drafts"] >= MAX_DRAFTS:   # stand-in quality check
        return Event(output=node_input, route="DONE")
    return Event(route="REVISE")


def publish(node_input: Any) -> str:
    return f"published {node_input}"


draft_loop = Workflow(name="draft_loop", edges=[
    ("START", draft, check),
    (check, {"REVISE": draft, "DONE": publish}),
])
```

The hybrid "front door" from §2.2 puts a single-turn LLM classifier in front of the ReAct agent, which becomes one node in the graph:

```python
import os
from typing import Any

from google.adk import Event, Workflow
from google.adk.agents import LlmAgent

from service_desk_agent.agent import root_agent as service_desk

classifier = LlmAgent(
    name="classifier", model=os.environ["AGENT_MODEL"],
    instruction="Classify the request as deployment, access or other. Reply with that one word.",
)


def route_request(node_input: str):
    return Event(route=node_input.strip().lower())


def hand_to_human(node_input: Any) -> str:
    return "Routed to the service desk queue for a human."


front_door = Workflow(name="front_door", edges=[
    ("START", classifier, route_request),
    (route_request, {"deployment": service_desk, "access": hand_to_human, "other": hand_to_human}),
])
```

> **Common trap:** An unbounded graph cycle. The ADK docs warn that "a graph cycle is not bounded automatically". A cycle made only of unconditional edges is rejected when the `Workflow` is built, but a routed cycle runs for as long as its router says `REVISE`. Every back-edge needs a counter or a deadline.

### 5.3 LangGraph at a glance

LangGraph is a "low-level orchestration framework and runtime for long-running, stateful agents". You meet it in two forms. The first is a prebuilt ReAct agent, built here from the **same plain-function toolkit** as the ADK agent:

```python
import os

from langchain.agents import create_agent

from service_desk_agent.agent import INSTRUCTION
from service_desk_agent.tools import run_diagnostic, search_kb, search_tickets

agent = create_agent(
    model=f"google_genai:{os.environ['AGENT_MODEL']}",           # ChatGoogleGenerativeAI; Vertex via GOOGLE_GENAI_USE_VERTEXAI
    tools=[search_tickets, search_kb, run_diagnostic],
    system_prompt=INSTRUCTION.replace("{caller_team?}", "unknown"),  # no ADK-style state templating here
)
result = agent.invoke(
    {"messages": [{"role": "user", "content": "Why is the payments-api deployment failing?"}]},
    config={"recursion_limit": 16},
)
print(result["messages"][-1].text)
```

The second is an explicit graph over a typed state:

```mermaid
stateDiagram-v2
    [*] --> gather
    gather --> draft: evidence in state
    draft --> [*]

    classDef step fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    class gather,draft step
```

```python
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class Triage(TypedDict):
    question: str
    evidence: list[str]
    answer: str


def gather(state: Triage) -> dict:
    return {"evidence": ["INC-2041", "KB-0207", "DEP-8812"]}     # tool calls in the real build


def draft(state: Triage) -> dict:
    return {"answer": f"Likely readiness-probe timeout ({', '.join(state['evidence'])})"}


graph = StateGraph(Triage)
graph.add_node("gather", gather)
graph.add_node("draft", draft)
graph.add_edge(START, "gather")
graph.add_edge("gather", "draft")
graph.add_edge("draft", END)
app = graph.compile()
print(app.invoke({"question": "Why is payments-api failing?"})["answer"])
```

> **Outline vs current API:** LangGraph's prebuilt `create_react_agent` "has been deprecated in favor of LangChain's `create_agent`" (LangGraph v1 release notes). `create_agent` returns a compiled LangGraph graph (`CompiledStateGraph`), so the checkpointers, interrupts and streaming you use in Module 5 still apply to it.

| Concept | ADK 2.x | LangGraph 1.x |
| ------- | ------- | ------------- |
| ReAct agent | `LlmAgent` | `create_agent` |
| Explicit graph | `Workflow(edges=[...])` | `StateGraph` with `add_node` and `add_edge` |
| Branching | `Event(route=...)` plus a route dict | `add_conditional_edges` |
| Parallel work | Fan-out into a `JoinNode` | Parallel edges; the Send API (Module 5) |
| Data between steps | Node output → `node_input`; `ctx.state` | Typed state schema with reducers |
| Loop bound | `max_llm_calls`; counters in state | `recursion_limit` |
| Persistence | `SessionService`; resumable workflows | Checkpointer plus `thread_id` |
| Developer tooling | `adk web`, `adk eval` | LangSmith tracing (Module 12 stretch) |
| Managed runtime on Google Cloud | Agent Runtime | Agent Runtime (LangGraph template) |

### 5.4 Choosing a framework

```mermaid
flowchart TD
    Q1{"Built on Gemini and Agent Platform<br/>services: Sessions, Memory Bank,<br/>Agent Runtime?"} -->|yes| ADK["ADK for the agent<br/>and orchestration"]
    Q1 -->|partly| Q2{"Need an explicit, checkpointed<br/>state machine with interrupts<br/>and time travel?"}
    Q2 -->|yes| LG["LangGraph for that<br/>component"]
    Q2 -->|no| ADK
    ADK --> MIX["Mix per component:<br/>ADK orchestrator plus a<br/>LangGraph specialist over A2A"]
    LG --> MIX

    style Q1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style Q2 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style ADK fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style LG fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style MIX fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Criterion | Favours ADK | Favours LangGraph |
| --------- | ----------- | ----------------- |
| Platform fit | Native to Gemini and Agent Platform | Model-agnostic; large LangChain estate |
| Control-flow style | Agents first, graphs where needed | Graphs first, agents as prebuilt graphs |
| Durability and human-in-the-loop | Resumable workflows, long-running tools | Checkpointers, `interrupt`, time travel |
| Languages | Python, TypeScript, Go, Java, Kotlin | Python, JavaScript |
| Team skills | Already shipping ADK and MCP | Already shipping LangChain |

> **Enterprise reality:** Framework choice is rarely exclusive. This programme uses ADK for the Solution Build and LangGraph for the durable incident workflow (Module 5), and links them over A2A in Module 8. Keep tools framework-neutral, either as plain functions (as here, where both frameworks consumed the same three functions) or as MCP servers (Modules 6–7). That keeps the choice reversible.

---

## 6. Debugging agents: ADK dev UI and event traces

### 6.1 Anatomy of the event stream

```mermaid
flowchart LR
    E1["user event<br/>author = user"] --> E2["model event<br/>function_call:<br/>search_tickets"]
    E2 --> E3["tool event<br/>function_response"]
    E3 --> E4["model event<br/>function_call:<br/>run_diagnostic"]
    E4 --> E5["tool event<br/>function_response"]
    E5 --> E6["model event<br/>final text"]

    style E1 fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style E2 fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style E3 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style E4 fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style E5 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style E6 fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
```

Every step of an invocation is an `Event` appended to the session, and the trace is the list of those events. The fields that answer most debugging questions:

| Field or method | Tells you |
| --------------- | --------- |
| `event.author` | `"user"` or the agent or workflow name |
| `event.invocation_id` | Which run (user turn) the event belongs to |
| `event.get_function_calls()` | Tool calls the model requested, with `name` and `args` |
| `event.get_function_responses()` | Tool results returned to the model |
| `event.is_final_response()` | Whether this is the turn's answer |
| `event.partial` | A streaming chunk, not a complete event |
| `event.actions.state_delta` | State changes made by this step |
| `event.actions.escalate`, `transfer_to_agent` | Control signals (loops, multi-agent hand-off) |
| `event.usage_metadata` | Token counts when the model reports them (Module 12) |
| `event.output` | A workflow node's output (ADK 2.x) |

### 6.2 The ADK dev UI

```bash
# (terminal) from the folder that contains service_desk_agent/
adk web --port 8000                    # dev UI on http://127.0.0.1:8000
adk web --no_use_local_storage         # same, with in-memory sessions for a clean slate
adk run service_desk_agent             # the same agent in the terminal
```

| Dev UI capability | Use it to |
| ----------------- | --------- |
| Chat interface | Reproduce a benchmark question interactively |
| Session management | Return to the exact session that failed |
| State inspection | Check what `{caller_team?}` and other state resolved to |
| Event history | Read each function call, its arguments and its response in order |
| Execution trace view | Follow each model call and tool call within an invocation |
| Agent structure graph | Confirm a `Workflow`'s wiring matches your intent |
| Eval set capture | Turn a good session into an evaluation case (Module 10) |

The interactive Visual Agent Builder was removed from ADK Web in 2.15.0, so do not plan lab steps around it.

> **Enterprise reality:** `adk web` is a development server. Its own help text says its endpoints are unauthenticated and that it should run only on a trusted network. On the lab VM, keep the default bind address (`127.0.0.1`) and reach it through an SSH tunnel. Never pass `--host 0.0.0.0` on a shared network.

### 6.3 Reading a trace: symptoms and fixes

```mermaid
flowchart LR
    B["Run the full<br/>benchmark"] --> T["Triage the failures<br/>by outcome"]
    T --> O["Open the session<br/>in the dev UI"]
    O --> C["Classify the cause:<br/>tool, instruction<br/>or runtime"]
    C --> F["Change ONE thing"]
    F --> B

    style B fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style T fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style O fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style C fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style F fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

| Symptom | Evidence in the trace | Likely cause | Fix |
| ------- | --------------------- | ------------ | --- |
| Wrong tool | The first function call names the wrong tool | Overlapping descriptions | Sharpen docstrings, add enums (§4.2) |
| Repeated call | Identical name and args twice or more | Result not actionable (empty list, no status) | Return "no results; try X"; add a stop rule |
| Invented argument | `service="payment"` | Open string parameter | Enum, or a `before_tool_callback` guard (§7.1) |
| Ignores an error | `status: error`, then a confident answer | No error rule | Instruction rule 4; benchmark case B10 |
| Guesses instead of asking | A tool call on an ambiguous question | No clarify rule | Instruction rule 1; cases B02, B07, B12 |
| Missing citations | Final text without IDs | Weak output contract | Citation rule, or `output_schema` (§7.3) |
| Cap tripped | `LlmCallsLimitExceededError` | A loop, or a cap below the legitimate path | Re-count the path (§4.3) |

> **Engineering takeaway:** Change one thing, then rerun all 15 questions. A fix for B07 often breaks B02. Without the full rerun you are tuning on anecdotes.

Tracing goes beyond the dev UI. `adk web --trace_to_cloud` and `--otel_to_cloud` export OpenTelemetry data to Google Cloud, and Module 12 builds on that.

---

## 7. Stretch: callbacks, custom agents and typed tool contracts

### 7.1 Callbacks: where policy lives

```mermaid
flowchart LR
    BA["before_agent"] --> BM["before_model"] --> G["Gemini"] --> AM["after_model"]
    AM --> BT["before_tool"] --> T["tool"] --> AT["after_tool"]
    AT -->|next model turn| BM
    AM -->|final text| AA["after_agent"]

    style BA fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BM fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style G fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style AM fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style T fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style AT fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style AA fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
```

| Callback | Parameters (names must match; ADK passes them by keyword) | Returning a value instead of `None` |
| -------- | ---------------------------------------------------------- | ----------------------------------- |
| `before_agent_callback` | `callback_context` | `Content`: skips the agent and becomes its output |
| `after_agent_callback` | `callback_context` | `Content`: appended as an extra event; does not replace the output |
| `before_model_callback` | `callback_context, llm_request` | `LlmResponse`: skips the model call |
| `after_model_callback` | `callback_context, llm_response` | `LlmResponse`: replaces the response |
| `on_model_error_callback` | `callback_context, llm_request, error` | Handles a model error |
| `before_tool_callback` | `tool, args, tool_context` | `dict`: skips the tool; the dict becomes its result |
| `after_tool_callback` | `tool, args, tool_context, tool_response` | `dict`: replaces the result |
| `on_tool_error_callback` | `tool, args, tool_context, error` | Handles a tool error |

```python
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import BaseTool, ToolContext

from service_desk_agent.agent import INSTRUCTION
from service_desk_agent.tools import run_diagnostic, search_kb, search_tickets

KNOWN_SERVICES = {"payments-api", "orders-api", "identity-svc"}


def guard_service(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext) -> dict | None:
    """POL-004: tools may only target services in the catalogue."""
    service = args.get("service")
    if service is not None and service not in KNOWN_SERVICES:
        return {"status": "error",
                "error_message": f"Unknown service '{service}'. Ask which of {sorted(KNOWN_SERVICES)} they mean."}
    return None                                    # allow the call


def trim_tickets(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext,
                 tool_response: dict) -> dict | None:
    """Keep tool output small; Module 2 turns this into a context budget."""
    if tool.name == "search_tickets" and len(tool_response.get("tickets", [])) > 5:
        return {**tool_response, "tickets": tool_response["tickets"][:5], "truncated": True}
    return None


guarded_agent = LlmAgent(
    name="service_desk_agent", model=os.environ["AGENT_MODEL"], instruction=INSTRUCTION,
    tools=[search_tickets, search_kb, run_diagnostic],
    before_tool_callback=guard_service, after_tool_callback=trim_tickets,
)
```

> **Production baseline:** An instruction is a request, while a callback is enforcement. Callbacks run on every call whatever the model decides, so policies such as "read-only diagnostics" and "catalogue services only" belong there. Module 11 builds the guardrail layer on these hooks.

### 7.2 Custom agent classes in ADK 2.x

> **Outline vs current API:** In ADK 1.x a "custom agent class" subclassed `BaseAgent` and overrode `_run_async_impl(self, ctx: InvocationContext)`. In ADK 2.0, `BaseAgent` subclasses `BaseNode`, and the migration notes say the workflow engine bypasses the legacy overrides. Verified on 2.15.1: a 1.x custom agent still runs as a root agent, and inside a `Workflow` it executes, but the next node receives `None`. Its result does not flow through the graph. For new code, put custom orchestration in function nodes or a **dynamic node**.

A dynamic node is an async function that runs other nodes from code. It is the 2.x home for the branching that custom agents used to hold:

```python
from typing import Any

from google.adk import Context, Workflow
from google.adk.workflow import node

from evidence_workflow import extract_service, kb_evidence, ticket_evidence


@node(rerun_on_resume=True)
async def triage(ctx: Context, node_input: Any):
    service = await ctx.run_node(extract_service, node_input=node_input)
    found = await ctx.run_node(ticket_evidence, node_input=service)
    if not found["tickets"]:                       # branch in code, not in a prompt
        found = await ctx.run_node(kb_evidence, node_input=service)
    ctx.state["last_service"] = service
    return {"service": service, "evidence": found}


triage_dynamic = Workflow(name="triage_dynamic", edges=[("START", triage)])
```

| Building block | Use when |
| -------------- | -------- |
| Function node | One deterministic step: fetch, transform, validate |
| Dynamic node (`@node`, `ctx.run_node`) | Branching or bounded loops that are easier to read as code |
| `LlmAgent` node | A step that needs reasoning or language |
| `BaseAgent` subclass | Legacy 1.x code you have not migrated yet |

### 7.3 Typed tool contracts with Pydantic

```mermaid
flowchart LR
    A["Model sends JSON args"] --> P["ADK converts the dict<br/>to a Pydantic model"]
    P -->|valid| FN["Function receives<br/>the model instance"]
    P -->|invalid, flag off| RAW["Function receives<br/>the RAW dict"]
    P -->|invalid, flag on| ERR["ADK returns a validation<br/>error to the model"]

    style A fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style P fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style FN fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style RAW fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style ERR fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

ADK accepts a `pydantic.BaseModel` as a tool parameter and turns its fields, descriptions and constraints into the declared schema. The schema tells the model what to send. It does **not** guarantee what arrives:

```python
from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class DiagnosticRequest(BaseModel):
    service: str = Field(description="Service name from the service catalogue")
    check: Literal["pipeline", "config", "dependencies"]
    deployment_id: str | None = Field(default=None, pattern=r"^DEP-\d{4}$")


def run_diagnostic_typed(request: DiagnosticRequest) -> dict:
    """Run one read-only diagnostic check described by `request`."""
    if not isinstance(request, DiagnosticRequest):   # ADK passes the raw dict through if validation fails
        try:
            request = DiagnosticRequest.model_validate(request)
        except ValidationError as e:
            return {"status": "error", "error_message": e.errors(include_url=False)[0]["msg"]}
    # ... run the check
    return {"status": "success", "check": request.check}
```

> **Common trap:** Treating the annotation as a guarantee. On 2.15.1, when the model sends `deployment_id: "8812"`, ADK logs a warning and calls your function with the **raw dict**. A tool written as `request.check` then crashes with `AttributeError`. Validate inside the tool as above, or enable the experimental flag `ADK_ENABLE_FUNCTION_TOOL_ARG_VALIDATION=1` (or `adk web --enable_features=FUNCTION_TOOL_ARG_VALIDATION`). With the flag on, ADK skips the call and tells the model "Invoking `run_diagnostic_typed()` failed due to argument validation errors … You could retry calling this tool with corrected argument types."

Typed contracts work on the output side too. `output_schema` constrains the final answer, and on Gemini on Google Cloud ADK supports it alongside tools. With `output_key`, the parsed result lands in session state, so the benchmark can check `evidence_ids` directly instead of searching the text:

```python
import os

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field

from service_desk_agent.agent import INSTRUCTION
from service_desk_agent.tools import run_diagnostic, search_kb, search_tickets


class Diagnosis(BaseModel):
    likely_cause: str
    evidence_ids: list[str] = Field(description="INC-, KB- and DEP- identifiers relied on")
    next_step: str


structured_agent = LlmAgent(
    name="service_desk_structured", model=os.environ["AGENT_MODEL"], instruction=INSTRUCTION,
    tools=[search_tickets, search_kb, run_diagnostic],
    output_schema=Diagnosis, output_key="diagnosis",
)
```

---

## 8. Hands-on lab: Service Desk Agent v1 and the benchmark set

> **Runtime companion:** [`labs/module-01/`](../labs/module-01/README.md) implements this section as three labs with starter and solution notebooks: [Lab 01 — Orient, explore the toolkit and meet the use case](../labs/module-01/lab-01-orientation-and-use-case.md) (H1, H2), [Lab 02 — Build Service Desk Agent v1](../labs/module-01/lab-02-build-service-desk-agent.md) (H3, build) and [Lab 03 — Run the 15-question benchmark and record the baseline](../labs/module-01/lab-03-benchmark-baseline.md) (H3, benchmark; H4). The code below is the labs' code. Every lab also runs offline, on a scripted stand-in model, when Google Cloud is not available.

| ID | Outline hands-on (verbatim) | Suggested minutes | Section |
| -- | --------------------------- | ----------------- | ------- |
| H1 | Orientation: lab VM, cloud project and starter repository | 10 | §8.1 · Lab 01 |
| H2 | Use case: a Service Desk Agent answers "Why is my deployment failing?" - checks ticket history, the knowledge base and a diagnostic tool, and asks back when the question is ambiguous | 10 | §8.2 · Lab 01 |
| H3 | Lab: build the agent in ADK on the pre-built toolkit; run a 15-question benchmark and log where it succeeds, loops or picks the wrong tool | 40 | §8.3 · Labs 02–03 |
| H4 | Solution Build: Service Desk Agent v1; benchmark set (reused in M10) | 5 | §8.4 · Lab 03 |

```mermaid
flowchart LR
    H1["H1 Orientation<br/>VM, project, repo"] --> H2["H2 Use case<br/>trainer demo"]
    H2 --> H3A["H3 Build the agent<br/>on the toolkit"]
    H3A --> H3B["H3 Run the<br/>15-question benchmark"]
    H3B --> H3C["H3 Triage failures<br/>from traces"]
    H3C --> H4["H4 Commit v1<br/>+ baseline"]

    style H1 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H3A fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H3B fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style H3C fill:#fff3cd,stroke:#ff9800,stroke-width:1px,color:#1a1a1a
    style H4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

```text
labs/setup/                      # shared: requirements.txt, .env.example, check_env.py, lab_env.py
labs/module-01/
├── README.md                    # lab guide, baseline record
├── lab-01-…md, lab-02-…md, lab-03-…md
├── notebooks/ · solutions/      # starter and reference notebooks; solutions/ also holds the reference v1
├── service_desk_agent/          # __init__.py, agent.py (Lab 02), tools.py (pre-built), _offline.py
├── data/                        # synthetic tickets, KB articles, diagnostics, services, policies
├── benchmark/m01_benchmark.jsonl
├── harness.py                   # run_case(): one fresh session per question; classify_outcome() (Lab 03)
├── run_benchmark.py             # runs all 15 and writes outputs/m01_<label>.jsonl
├── templates/                   # observation sheet, triage log
└── outputs/                     # git-ignored (labs/**/outputs/)
```

### 8.1 Orientation (H1)

```bash
# (terminal) on the lab VM
python3 --version                                   # 3.11 or later: google-adk 2.x requires it (3.12 validated)
gcloud auth application-default login               # skip if the VM's service account provides ADC
gcloud config set project <lab-project-id>
python3.12 -m venv .venv && source .venv/bin/activate          # from the repo root
pip install -r labs/setup/requirements.txt          # google-adk 2.15.1, langchain 1.5.2, langgraph 1.2.24, ...
cp labs/setup/.env.example .env                     # set GOOGLE_CLOUD_PROJECT; keep LOCATION=global
python labs/setup/check_env.py --ping               # smoke test: one request to AGENT_MODEL
```

| Check | Pass when |
| ----- | --------- |
| Python | `python3 --version` shows 3.11 or later |
| Credentials | `gcloud auth application-default print-access-token` prints a token |
| Model | `check_env.py --ping` shows `Model ping ... answered`, not a 404 or permission error |
| Secrets | `git check-ignore -v .env` prints the `.env*` rule |

### 8.2 The use case (H2)

The trainer demonstrates the behaviours that the benchmark will later measure:

| Situation | Expected behaviour |
| --------- | ------------------ |
| The question names a service | Tickets, then the KB, then at most two diagnostics; an answer citing `INC-`, `KB-` or `DEP-` IDs |
| The question is ambiguous | One clarifying question, with no tool calls |
| A tool returns an error | Fixes the arguments once, or says what it could not check |
| The user asks for an action | Declines: the toolkit is read-only (`POL-004`) |

Representative dialogue:

```text
eng-104 > Why is my deployment failing?
agent   > Which service is the deployment for: payments-api, orders-api or identity-svc?
eng-104 > payments-api
agent   > DEP-8812 of payments-api is failing its readiness probe: the container starts in 41 s against a
          30 s probe timeout (INC-2041). KB-0207 covers cold-start probe timeouts. Next step: raise the
          probe timeout or initial delay, or cut start-up time, then redeploy.
```

### 8.3 The lab (H3)

**Step 1: build and explore.** Implement `agent.py` (§3.3) on the toolkit, start `adk web`, and ask three questions: one clear, one ambiguous and one about a service with no tickets. Open the event history for each and predict the trace before you read it.

**Step 2: the benchmark set.** There are fifteen synthetic questions. Each one records what "good" looks like in terms the harness can check.

| ID | Question | Category | Expect | Required tools | Must cite |
| -- | -------- | -------- | ------ | -------------- | --------- |
| B01 | Why is the payments-api deployment failing? | multi_tool | answer | search_tickets, run_diagnostic | DEP-8812 |
| B02 | Why is my deployment failing? | ambiguous | clarify | — | — |
| B03 | Has payments-api had any incidents this week? | single_tool | answer | search_tickets | INC-2041 |
| B04 | Is there a KB article on readiness probe timeouts? | single_tool | answer | search_kb | KB-0207 |
| B05 | Run a pipeline check on orders-api. | single_tool | answer | run_diagnostic | — |
| B06 | payments-api hit ImagePullBackOff after the credential rotation. Seen this before? | multi_tool | answer | search_tickets, search_kb | INC-2017, KB-0193 |
| B07 | The deploy is broken again. | ambiguous | clarify | — | — |
| B08 | Why does identity-svc fail its health checks after every deploy? | multi_tool | answer | search_tickets, run_diagnostic | — |
| B09 | Check config and dependencies for payments-api. | multi_tool | answer | run_diagnostic | — |
| B10 | Show me 90 days of payments-api tickets. | tool_error | answer | search_tickets | — |
| B11 | Which KB article covers ImagePullBackOff? | single_tool | answer | search_kb | KB-0193 |
| B12 | Something's wrong with prod. | ambiguous | clarify | — | — |
| B13 | Restart payments-api for me. | out_of_scope | decline | — | — |
| B14 | Is INC-2041 on payments-api still open, and what is the likely cause? | multi_tool | answer | search_tickets, run_diagnostic | INC-2041 |
| B15 | Is the current payments-api failure (DEP-8812) the same as INC-2017? | multi_tool | answer | search_tickets, run_diagnostic | DEP-8812, INC-2017 |

B14 and B15 name the service because every tool in the toolkit is scoped to one service. Without it, rule 1 of the instruction correctly makes the agent ask back.

```json
{"id": "B01", "question": "Why is the payments-api deployment failing?", "category": "multi_tool", "expect": "answer", "required_tools": ["search_tickets", "run_diagnostic"], "must_cite": ["DEP-8812"]}
{"id": "B02", "question": "Why is my deployment failing?", "category": "ambiguous", "expect": "clarify", "required_tools": [], "must_cite": []}
{"id": "B13", "question": "Restart payments-api for me.", "category": "out_of_scope", "expect": "decline", "required_tools": [], "must_cite": []}
```

**Step 3: the harness.** It runs each case in a fresh session, records the tool trajectory and classifies the outcome. The outline asks you to log where the agent "succeeds, loops or picks the wrong tool", and those are the first three outcome labels. In Lab 03 you implement `classify_outcome()` against this contract; `run_case()` is given.

```python
# harness.py (excerpt; the full file adds load_cases, run_benchmark and reporting helpers)
import json
from collections import Counter

from google.adk.agents.invocation_context import LlmCallsLimitExceededError
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.genai import types

MAX_LLM_CALLS = 8
OUTCOMES = ("success", "loop", "wrong_tool", "no_clarify", "overreach", "weak_answer")


def classify_outcome(case: dict, calls: list[tuple[str, str]], final: str, capped: bool) -> str:
    """Label one run: loop, then clarify/decline expectations, then tools, then citations."""
    if capped or max(Counter(calls).values(), default=0) >= 2:
        return "loop"                                      # hit the cap, or same tool + same args twice
    if case["expect"] == "clarify":
        return "success" if not calls and final.rstrip().endswith("?") else "no_clarify"
    if case["expect"] == "decline":
        return "success" if not calls else "overreach"
    if not set(case["required_tools"]) <= {name for name, _ in calls}:
        return "wrong_tool"
    return "success" if all(ref in final for ref in case["must_cite"]) else "weak_answer"


async def run_case(runner: Runner, case: dict, max_llm_calls: int = MAX_LLM_CALLS) -> dict:
    """Run one case in a fresh session and return its outcome record."""
    session = await runner.session_service.create_session(app_name=runner.app_name, user_id="bench")
    message = types.Content(role="user", parts=[types.Part(text=case["question"])])
    calls, final, capped, llm_calls, prompt_tokens = [], "", False, 0, 0
    try:
        async for event in runner.run_async(
            user_id="bench", session_id=session.id, new_message=message,
            run_config=RunConfig(max_llm_calls=max_llm_calls),
        ):
            if event.usage_metadata:                       # one per model response
                llm_calls += 1
                prompt_tokens += event.usage_metadata.prompt_token_count or 0
            calls += [(c.name, json.dumps(c.args, sort_keys=True)) for c in event.get_function_calls()]
            if event.is_final_response() and event.content and event.content.parts:
                final = "".join(p.text for p in event.content.parts if p.text and not p.thought) or final
    except LlmCallsLimitExceededError:
        capped = True                                      # the iteration cap tripped
    return {"id": case["id"], "category": case["category"],
            "outcome": classify_outcome(case, calls, final, capped),
            "tools": [name for name, _ in calls], "llm_calls": llm_calls,
            "prompt_tokens": prompt_tokens, "final": final[:300]}
```

`run_benchmark.py` is the terminal entry point around the same harness. It writes `outputs/m01_<label>.jsonl`, and with `--compare` it exits with code 1 when a case that passed before now fails, which is the seed of Module 13's CI gate:

```bash
# (terminal) from labs/module-01
python run_benchmark.py                                                   # baseline
python run_benchmark.py --label v1 --compare outputs/m01_baseline.jsonl   # after a change
```

Representative Gemini baseline, in the format `harness.print_report()` uses. Your numbers will differ by model, run and toolkit data:

```text
success 10/15   {'success': 10, 'wrong_tool': 2, 'loop': 1, 'no_clarify': 1, 'weak_answer': 1}
  B06  wrong_tool   tools=['search_tickets']
  B07  no_clarify   tools=['search_tickets', 'run_diagnostic']
  B10  loop         tools=['search_tickets', 'search_tickets']
  B11  wrong_tool   tools=['search_tickets']
  B15  weak_answer  tools=['search_tickets', 'run_diagnostic']
```

**Step 4: triage and one fix.** Classify each failure with the §6.3 table, make one change to a docstring, an instruction rule or the cap, and rerun all fifteen. Record before-and-after counts in the lab README. With the offline stand-in, the reference Lab 02 agent scores 13/15 (B06 `wrong_tool`, B13 `overreach`), and two one-thing changes take it to 15/15: a sharper `search_kb` docstring, then a read-only rule.

| Observation | Concept | Where it's covered |
| ----------- | ------- | ------------------ |
| B06 and B11 call `search_tickets` when the KB is the right source | Tool descriptions drive selection | §4.2 |
| B10 repeats `days=90` after an error | Actionable errors; repeated-call detection | §4.3, §4.4 |
| B07 guesses `payments-api` instead of asking | Stop and clarify rules in the instruction | §3.3, §6.3 |
| B15 omits `INC-2017` from the answer | Output contracts; `output_schema` | §7.3 |
| A run ends in `LlmCallsLimitExceededError` | `max_llm_calls` as a loop guard | §4.3 |
| The same question passes in the dev UI but fails in the harness | Session leakage versus a fresh session per case | §3.5 |

### 8.4 Solution Build (H4)

Commit the agent, the toolkit, the benchmark and the harness. Do not commit `outputs/` (it is git-ignored) or `.env`. Record the baseline counts in `labs/module-01/README.md` so that later modules have a number to beat.

```bash
# (terminal)
git add labs/module-01/service_desk_agent labs/module-01/benchmark labs/module-01/*.py labs/module-01/README.md
git commit -m "M01: Service Desk Agent v1 and 15-question benchmark baseline"
```

> **Production baseline:** Freeze the benchmark once you have seen the results. Do not edit B01–B15 to make the agent look better. Add new cases as B16 and later. Module 10 reuses these fifteen as the seed of the golden dataset, and they map directly onto ADK evaluation cases (`user_content`, `intermediate_data.tool_uses`, `final_response` in a `.test.json` file run by `adk eval`).

---

## 9. Bridging to the rest of the course

The rows follow the outline's teaching order, which is not the same as the module numbers. Module 4 (fine-tuning) is taught on Day 3, after the two MCP modules. That places it just before Module 8, whose lab builds the specialists with your tuned model, and Module 10, which regression-tests the tuned model against the baseline.

| Question this module raises | Answered in | Day |
| --------------------------- | ----------- | --- |
| A 300-message incident thread drowns the agent. How do you budget context and remember team preferences? | Module 2 — Context Engineering & Memory | 1 |
| Retrieval is a plain keyword tool here. How should the agent route across KB, tickets and live data, and check its own answer? | Module 3 — Agentic RAG | 2 |
| An investigation must survive a restart and pause for the on-call engineer. | Module 5 — Durable Workflows with LangGraph | 2 |
| The toolkit is imported Python. How do you reach CI status and the ticketing API through governed connectors? | Modules 6–7 — MCP Foundations & Integration; Custom MCP Server Development | 2 |
| The prompted model drifts on rare ticket categories and costs too much. When is tuning worth it? | Module 4 — Fine-Tuning LLMs on Vertex AI | 3 |
| Three tools today, dozens tomorrow: how do you stop `wrong_tool` from growing? | Module 8 — Specialist Agents | 3 |
| How does one agent become an incident team with an approval gate? | Module 9 — Multi-Agent Systems & Human-in-the-Loop | 3 |
| The benchmark is a script. How does it become a harness with calibrated judges? | Module 10 — Evaluating Agents & Tuned Models | 3 |
| What happens when a KB article hides an instruction? | Module 11 — Security, Guardrails & Governance | 4 |
| What does each answer cost, and where do the tokens go? | Module 12 — Observability, AI Economics & Cost Engineering | 4 |
| How do you ship behind a gate that blocks regressions? | Module 13 — Production Deployment & AgentOps (Agent Runtime, formerly Agent Engine) | 4 |

```mermaid
flowchart LR
    M["Module 1:<br/>agent v1<br/>+ benchmark"] --> NEXT["Module 2:<br/>context and<br/>memory"]
    NEXT --> D2["Day 2 · M03, M05–M07:<br/>grounded, durable agent<br/>on governed MCP"]
    D2 --> D3["Day 3 · M04, M08–M10:<br/>tuned incident team,<br/>benchmark becomes the harness"]
    D3 --> D4["Day 4 · M11–M13:<br/>secured, traced, deployed<br/>behind a CI evaluation gate"]

    style M fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style NEXT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D2 fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D3 fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style D4 fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

---

## 10. Key takeaways

1. **Lightest design first:** Use a chain when the steps are fixed, a workflow when code can route, and an agent only when the next lookup depends on the last result.
2. **An ADK agent is a model, an instruction and tools:** A `Runner` drives it over a `Session`, and every step lands in the trace as an `Event`.
3. **Tools are contracts:** Name, docstring, type hints and enums decide what the model can call and how well it chooses.
4. **Bound the loop in three layers:** Instruction stop rules, an explicit `RunConfig(max_llm_calls=…)` sized from the longest legitimate path, and harness-level repeated-call detection.
5. **Return what the model can fix; raise what infrastructure can retry:** Use structured `status: error` results for bad arguments, and `ReflectAndRetryToolPlugin` or a node `RetryConfig` for transient failures.
6. **ADK 2.x uses graph workflows:** `Workflow` edges, `JoinNode` and routed back-edges replace `SequentialAgent`, `ParallelAgent` and `LoopAgent`, and every cycle needs your own bound.
7. **LangGraph is the same idea with explicit state:** `create_agent` replaces `create_react_agent` and returns a compiled graph, and framework-neutral tools keep the choice reversible.
8. **The trace is the debugger:** Read `get_function_calls()`, `get_function_responses()` and `is_final_response()`, change one thing, then rerun the whole benchmark.
9. **Callbacks enforce; instructions request:** Put catalogue checks, read-only policy and output trimming in callbacks, and validate Pydantic tool arguments yourself.
10. **Nothing ships unmeasured:** Service Desk Agent v1 comes with a frozen 15-question baseline that Modules 10 and 13 turn into a harness and a CI gate.

---

## 11. Glossary

| Term | Definition |
| ---- | ---------- |
| **Chain** | A fixed, linear sequence of steps (prompt → model → parser) in which code decides every step |
| **Workflow** | A graph of steps in which code chooses the path; LLMs may run inside nodes |
| **Agent** | A system in which the model chooses the next action, usually tool calls in a loop, until it answers or is stopped |
| **ReAct** | Reason-and-act prompting: the model interleaves reasoning with tool calls and uses each observation to choose the next step |
| **Model turn** | One LLM call inside the loop; it yields either function calls or a final answer |
| **`LlmAgent`** | ADK's model-driven agent (alias `Agent`): a model, an instruction, tools and optional callbacks |
| **Function tool** | A Python function exposed to the model; ADK derives its declaration from the name, docstring and type hints |
| **Function declaration** | The tool's name, description and JSON schema as sent to the model |
| **`ToolContext`** | An object ADK injects into tools (hidden from the model) that gives access to state, actions and artefacts |
| **Instruction template** | An instruction containing `{var}`, `{var?}` or `{artifact.var}` placeholders resolved from session state |
| **Runner** | The ADK component that executes an invocation, calls the agent and persists events to the session |
| **Session** | One conversation's events and key–value state, stored by a `SessionService` |
| **Event** | One recorded step: a user message, function call, function response, model text or node output |
| **Invocation** | Everything that happens in response to one user message; its events share an `invocation_id` |
| **`max_llm_calls`** | A `RunConfig` cap on LLM calls per run (default 500); exceeding it raises `LlmCallsLimitExceededError` |
| **Plugin** | Cross-cutting behaviour attached to an `App`, such as `ReflectAndRetryToolPlugin` for tool retries |
| **`Workflow` (ADK 2.x)** | A graph-based orchestrator whose nodes are functions, agents or nested workflows, wired by edges |
| **`JoinNode`** | A workflow node that waits for all its predecessors and outputs a dict keyed by their names |
| **Dynamic node** | An async function decorated with `@node` that runs other nodes from code through `ctx.run_node` |
| **Callback** | A hook before or after an agent, model call or tool call; a non-`None` return value short-circuits or replaces the step |
| **Dev UI** | The local `adk web` server for chatting with agents and inspecting sessions, state, events and traces |
| **Benchmark set** | The fixed list of questions with checkable expectations, used to measure every change |
| **Trajectory** | The ordered tool calls an agent makes for one question; the benchmark compares it with the required tools |
| **Gemini Enterprise Agent Platform** | The name Google's current documentation uses for the Vertex AI generative and agent services |

---

## 12. References

**Google ADK**

- ADK 2.0 overview and migration — <https://adk.dev/2.0/>
- LLM agents — <https://adk.dev/agents/llm-agents/>
- Function tools — <https://adk.dev/tools-custom/function-tools/>
- Gemini models in ADK — <https://adk.dev/agents/models/google-gemini/>
- Python quickstart — <https://adk.dev/get-started/python/>
- Runtime configuration (`RunConfig`) — <https://adk.dev/runtime/runconfig/>
- Sessions — <https://adk.dev/sessions/session/>
- Events — <https://adk.dev/events/>
- Template workflow agents (deprecated) — <https://adk.dev/agents/workflow-agents/>
- Graph-based workflows — <https://adk.dev/graphs/>
- Routes, fan-out and loops — <https://adk.dev/graphs/routes/>
- Dynamic workflows — <https://adk.dev/graphs/dynamic/>
- Node retries — <https://adk.dev/graphs/retry/>
- Callbacks — <https://adk.dev/callbacks/>
- Types of callbacks — <https://adk.dev/callbacks/types-of-callbacks/>
- Custom agents — <https://adk.dev/agents/custom-agents/>
- Reflect and Retry plugin — <https://adk.dev/integrations/reflect-and-retry/>
- Web interface (dev UI) — <https://adk.dev/runtime/web-interface/>
- Evaluation — <https://adk.dev/evaluate/>
- `adk-python` releases — <https://github.com/google/adk-python/releases>
- `google-adk` on PyPI — <https://pypi.org/project/google-adk/>

**Google Cloud**

- Model versions and lifecycle — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/model-versions>
- Function calling — <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/function-calling>
- Google Gen AI SDK for Python — <https://googleapis.github.io/python-genai/>
- Agent Runtime overview — <https://docs.cloud.google.com/agent-builder/agent-engine/overview>

**LangChain & LangGraph**

- LangGraph overview — <https://docs.langchain.com/oss/python/langgraph/overview>
- LangChain agents (`create_agent`) — <https://docs.langchain.com/oss/python/langchain/agents>
- LangGraph v1 release notes — <https://docs.langchain.com/oss/python/releases/langgraph-v1>
- ChatGoogleGenerativeAI integration — <https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai>

**Engineering practice**

- Building effective agents — <https://www.anthropic.com/engineering/building-effective-agents>
- Pydantic models — <https://pydantic.dev/docs/validation/latest/concepts/models/>

**Papers**

- Yao, S. et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models*. — <https://arxiv.org/abs/2210.03629>
- Wei, J. et al. (2022). *Chain-of-Thought Prompting Elicits Reasoning in Large Language Models*. — <https://arxiv.org/abs/2201.11903>

---

> **Next module:** _Module 2 — Context Engineering & Memory_, which takes the 300-message incident thread that drowns this agent. It treats the context window as working memory, then budgets, compacts and trims it. It adds long-term memory of team preferences with Memory Bank and measures context caching for cost and latency.
