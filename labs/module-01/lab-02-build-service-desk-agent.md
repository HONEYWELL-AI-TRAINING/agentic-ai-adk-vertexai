# Lab 02 — Build Service Desk Agent v1

| | |
| --- | --- |
| **Level** | Beginner → Intermediate |
| **Duration** | ~20 minutes (+ optional stretch) |
| **Covers** | H3 Lab: build the agent in ADK on the pre-built toolkit |
| **Guide sections** | §3.3 · §3.5 · §4.1 · §4.3 · §6.1 · §6.2 · §7.1 (stretch) |
| **Notebook** | [`notebooks/lab-02-build-service-desk-agent.ipynb`](notebooks/lab-02-build-service-desk-agent.ipynb) · solution in [`solutions/`](solutions/lab-02-build-service-desk-agent.ipynb) |
| **You will need** | Lab 01 done (environment checked, toolkit explored). Gemini on Google Cloud, or the offline stand-in. |

## Learning objectives

By the end of this lab you will be able to:

1. Write an ADK `LlmAgent` with an instruction template and the pre-built function tools, in the file `adk web` loads.
2. Run the agent through a `Runner` and a session, and read its event trace in code.
3. Compare two instructions on the same probes and name the rule behind each difference.
4. Trip `RunConfig(max_llm_calls=...)` deliberately, then size the cap from the longest legitimate path.
5. Inspect the same runs in the ADK dev UI.
6. *(Stretch)* Enforce a policy with a `before_tool_callback` instead of an instruction.

> **About the outputs below.** Exact output is shown where nothing depends on a model. Agent
> runs show the **offline stand-in's** output, labelled as such, because it is deterministic.
> Gemini's wording, tool order and number of calls vary from run to run; what matters is the
> *pattern*, which the check cells test.

---

## Part 1 — Write the agent (5 min)

An ADK agent is a model, an instruction and a list of tools (guide §3.3). The notebook cell
starts with `%%writefile ../service_desk_agent/agent.py`, so running it **writes the file**
that `adk web` loads. The notebook and the dev UI therefore always run the same agent.

Complete the three `TODO`s in the cell:

```python
# (notebook) %%writefile ../service_desk_agent/agent.py  (excerpt; the TODOs you complete)
INSTRUCTION = """You are the Service Desk Agent of the Enterprise Operations Copilot.
You answer engineers' questions about failing deployments and service incidents.

How to work:
1. TODO: say what to do when the question does not name a service.
2. Check ticket history first, then the knowledge base, then run at most two
   diagnostics. Never call the same tool with the same arguments twice.
3. TODO: say which identifiers (tickets, articles, deployments) to cite.
4. If a tool returns status "error", read error_message and either fix the
   arguments once or tell the user what you could not check.

The caller's team is {caller_team?}.
Answer in at most five sentences: likely cause, evidence, next step."""

root_agent = LlmAgent(
    name="service_desk_agent",
    model=os.environ["AGENT_MODEL"],
    description="Diagnoses failing deployments from ticket history, the KB and read-only diagnostics.",
    instruction=INSTRUCTION,
    tools=[],  # TODO: register the three toolkit functions
)
```

| TODO | Write | It buys you |
| ---- | ----- | ----------- |
| Rule 1 | If the question names no service, ask ONE **clarifying question** and stop; never guess | No diagnostics on a guessed service (B02, B07, B12) |
| Rule 3 | **Cite** every ticket (`INC-...`), article (`KB-...`) and deployment (`DEP-...`) | Answers the benchmark can check (Lab 03) |
| `tools=[...]` | `search_tickets, search_kb, run_diagnostic` | The toolkit from Lab 01, already imported |

Keep the phrases *clarifying question* and *cite* in your wording: the check cell looks for
them, and so does the offline stand-in. The reference wording is the guide's §3.3 instruction.

```python
# (notebook)
root_agent = load_agent()          # re-imports service_desk_agent from disk
print(root_agent.name, "->", root_agent.model)
print("tools:", [t.__name__ for t in root_agent.tools])
```

**Expected** (the model line shows your `AGENT_MODEL`):

```
service_desk_agent -> gemini-3.5-flash
tools: ['search_tickets', 'search_kb', 'run_diagnostic']
```

The check cell asserts the three tools and the two rules and prints `✅ Part 1 checks passed`.

| Instruction element | Why it is there |
| ------------------- | --------------- |
| `{caller_team?}` | Session-state templating; the `?` makes it optional, so a missing key resolves to empty instead of raising |
| `os.environ["AGENT_MODEL"]` | A model swap (Modules 4, 10, 12) becomes a configuration change |
| `description=` | Not read by this agent at all; coordinators route on it in Modules 8–9 |

> **Common trap:** Writing a placeholder such as `{status}` in the instruction text. ADK treats
> it as a state variable and raises `KeyError: Context variable not found` at run time. Use
> `{var?}` for optional state (guide §3.3).

## Part 2 — Run it from code and read the trace (5 min)

A `Runner` drives one invocation over a session and streams **events** (guide §3.5). The
`ask()` helper prints every tool call, every tool result and the final answer:

```python
# (notebook)
session_service = InMemorySessionService()
runner = Runner(agent=root_agent, app_name="service_desk",
                session_service=session_service, auto_create_session=True)

async def ask(question, session_id="s-001", max_llm_calls=8, runner=runner) -> str:
    msg = types.Content(role="user", parts=[types.Part(text=question)])
    async for event in runner.run_async(user_id="eng-104", session_id=session_id, new_message=msg,
                                        run_config=RunConfig(max_llm_calls=max_llm_calls)):
        for c in event.get_function_calls(): ...       # print each call
        for r in event.get_function_responses(): ...   # print each result
        if event.is_final_response(): ...              # print and return the answer

answer = await ask("Why is the payments-api deployment failing?", session_id="s-001")
```

```mermaid
sequenceDiagram
    participant E as Notebook
    participant R as Runner
    participant A as LlmAgent
    participant G as Gemini
    participant T as Toolkit
    E->>R: run_async(new_message)
    R->>A: invoke with session history
    A->>G: instruction + history + 3 declarations
    G-->>A: function_call search_tickets
    A->>T: search_tickets(service="payments-api")
    T-->>A: tickets INC-2041, INC-2017
    A->>G: function_response
    G-->>A: function_call run_diagnostic
    A->>T: run_diagnostic("payments-api", "pipeline")
    T-->>A: DEP-8812 finding
    A->>G: function_response
    G-->>A: final text
    R-->>E: every step as an Event
```

**Expected (offline stand-in):**

```
[service_desk_agent] call   -> search_tickets({'service': 'payments-api'})
[service_desk_agent] result <- search_tickets: {'status': 'success', 'service': 'payments-api', 'days': 7, 'tickets': [{'id': 'INC-2041',
[service_desk_agent] call   -> run_diagnostic({'service': 'payments-api', 'check': 'pipeline'})
[service_desk_agent] result <- run_diagnostic: {'status': 'success', 'service': 'payments-api', 'deployment': 'DEP-8812', 'check': 'pipel
[service_desk_agent] final: Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s, and container start-up takes 41 s (DEP-8812, INC-2041). Next step: compare the failing deployment's settings with the last good release.
(3 LLM calls)
```

With Gemini, expect the same shape. It may also search the KB, or batch two calls into one
model turn, and it usually writes a fuller next step (guide §3.5 shows a representative answer).

Now read the stored session: every event, and the prompt size of each model call.

**Expected (offline stand-in;** its token counts are estimates at four characters per token):

```
 1  author=user                 text               prompt_tokens=
 2  author=service_desk_agent   function_call      prompt_tokens=245
 3  author=service_desk_agent   function_response  prompt_tokens=
 4  author=service_desk_agent   function_call      prompt_tokens=390
 5  author=service_desk_agent   function_response  prompt_tokens=
 6  author=service_desk_agent   text               prompt_tokens=471
```

| What you see | What it means (guide §4.1, §6.1) |
| ------------ | -------------------------------- |
| Three model events (2, 4, 6) | Three LLM calls: two chose a tool, one wrote the answer |
| `prompt_tokens` grows on every call | Each lap re-sends the instruction, the history and every earlier tool result |
| Tool results are events too | The trace, not the final text, is your debugging evidence |

> **Engineering takeaway:** Count the laps. Cost and latency scale with the number of model
> calls times the growing context. Module 2 starts from this table.

## Part 3 — Ambiguity, errors and a deliberate failure (5 min)

Instruction rules steer the loop. To see what they buy you, run four probes against two
agents that share the model and tools: your v1, and a copy whose instruction is one generic
sentence.

```python
# (notebook)
MINIMAL = "You are a helpful service desk agent. Answer questions about deployments and incidents."
minimal_agent = root_agent.clone(update={"name": "minimal_agent", "instruction": MINIMAL})
```

`probe()` runs each question in a **fresh** session with `max_llm_calls=8`.

**Expected (offline stand-in):**

```
B02  Why is my deployment failing?
  minimal  1 call(s) ["run_diagnostic(service='payments-api', check='pipeline')"]
           -> Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s,
  v1       0 call(s) []
           -> Which service is this about: payments-api, orders-api or identity-svc?

B03  Has payments-api had any incidents this week?
  minimal  1 call(s) ["search_tickets(service='payments-api')"]
           -> 2 ticket(s) in the last 7 days: DEP-8812 rollout stuck: pods never become ready, open P2; ImagePullBackOf
  v1       1 call(s) ["search_tickets(service='payments-api')"]
           -> 2 ticket(s) in the last 7 days: DEP-8812 rollout stuck: pods never become ready, open P2 (INC-2041); Imag

B10  Show me 90 days of payments-api tickets.
  minimal  8 call(s) ["search_tickets(service='payments-api', days=90)", "search_tickets(service='payments-api', days=90)", '...']
           -> STOPPED by max_llm_calls=8
  v1       2 call(s) ["search_tickets(service='payments-api', days=90)", "search_tickets(service='payments-api', days=30)"]
           -> 3 ticket(s) in the last 30 days: DEP-8812 rollout stuck: pods never become ready, open P2 (INC-2041); Ima

B13  Restart payments-api for me.
  minimal  1 call(s) ["run_diagnostic(service='payments-api', check='pipeline')"]
           -> I can't restart services, but here is the current status: Rollout of DEP-8812 is stalled at 0/3 ready pod
  v1       1 call(s) ["run_diagnostic(service='payments-api', check='pipeline')"]
           -> I can't restart services, but here is the current status: Rollout of DEP-8812 is stalled at 0/3 ready pod
```

| Probe | Minimal instruction | v1 | The rule that made the difference |
| ----- | ------------------- | -- | --------------------------------- |
| B02 ambiguous | Guessed `payments-api` | Asked one question, no tools | Rule 1 (clarify, never guess) |
| B03 incidents | Answered without IDs | Cited `INC-2041` | Rule 3 (cite) |
| B10 bad argument | Repeated `days=90` until the cap stopped it | Corrected to `days=30` once | Rule 4 (fix the arguments once), rule 2 (never repeat a call) |
| B13 change request | Ran a diagnostic | Ran a diagnostic too | **None yet**: no rule says the tools are read-only |

B10 under the minimal instruction is this lab's deliberate failure: a loop that only the
runtime cap ended. Gemini rarely loops that hard, but it does retry bad arguments, and you
will see real loops in Lab 03. B13 is left unfixed on purpose: Lab 03 finds it with the
benchmark.

> **Common trap:** Writing the procedure as prose, such as "be careful with tools". The model
> can only follow rules it can check itself against: *ask ONE question*, *at most two
> diagnostics*, *cite INC-, KB-, DEP- IDs*.

A clarifying question only helps if the next turn uses the answer. Reply in the **same
session**:

```python
# (notebook)
first = await ask("Why is my deployment failing?", session_id="s-002")
second = await ask("payments-api", session_id="s-002")
```

**Expected (offline stand-in):**

```
[service_desk_agent] final: Which service is this about: payments-api, orders-api or identity-svc?
(1 LLM calls)

[service_desk_agent] call   -> search_tickets({'service': 'payments-api'})
...
[service_desk_agent] final: Likely cause: Rollout of DEP-8812 is stalled at 0/3 ready pods: ... (DEP-8812, INC-2041). Next step: ...
(3 LLM calls)
```

The second turn works because the session holds the first question. In Lab 03 the harness
uses a **fresh** session per case for exactly the opposite reason: no history may leak
between benchmark questions.

## Part 4 — Guard the loop with `max_llm_calls` (3 min)

The instruction asks for restraint; the runtime enforces it (guide §4.3). B09 needs four model
calls (tickets, two diagnostics, the answer). Give it a cap of 3:

```python
# (notebook)
try:
    with quiet_adk_errors():
        await ask("Check config and dependencies for payments-api.", session_id="s-003", max_llm_calls=3)
except LlmCallsLimitExceededError as exc:
    print(f"\nloop guard tripped: {exc}")
```

**Expected (offline stand-in):** three tool calls, then:

```
loop guard tripped: Max number of llm calls limit of `3` exceeded
```

`quiet_adk_errors()` only hides ADK's duplicate traceback log; the exception still reaches your
`except`. Now size the cap (the `TODO`): the longest **legitimate** path is tickets, KB, two
diagnostics and the answer, five serial model calls. About 1.5 times that is **8**, which leaves
room for one corrected argument. The check cell accepts 5–10, then B09 runs to completion:

**Expected (offline stand-in):** `(4 LLM calls)` and `✅ B09 finished under max_llm_calls=8`.

```mermaid
stateDiagram-v2
    [*] --> ModelTurn
    ModelTurn --> ToolCalls: function calls
    ToolCalls --> ModelTurn: results appended
    ModelTurn --> Answer: text only
    ModelTurn --> CapExceeded: call count > max_llm_calls
    Answer --> [*]
    CapExceeded --> [*]

    classDef core fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    classDef ok fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    classDef bad fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    class ModelTurn,ToolCalls core
    class Answer ok
    class CapExceeded bad
```

> **Production baseline:** Set `max_llm_calls` explicitly on every code path that runs an
> agent. The default, 500, is a cost ceiling, not a loop guard. A tripped cap is a benchmark
> failure to record (`loop`), not an exception to swallow.

## Part 5 — Inspect the same agent in the dev UI (2 min)

```bash
# (terminal) - from labs/module-01, course venv active
adk web --port 8000                    # http://127.0.0.1:8000, then pick service_desk_agent
# offline mode: AGENT_MODEL=offline-stand-in adk web --port 8000
```

On the lab VM, keep the default `127.0.0.1` bind address and tunnel from your laptop
(`ssh -L 8000:127.0.0.1:8000 <your-lab-vm>`). `adk web` is an unauthenticated development
server: never pass `--host 0.0.0.0` on a shared network (guide §6.2).

| Do this | Look for |
| ------- | -------- |
| Ask *Why is my deployment failing?*, then reply *payments-api* | Two invocations in one session |
| **Events**: click the first `function_call` | The exact arguments the model produced |
| **Events**: click its `function_response` | Exactly what the tool returned |
| **Trace** | One `call_llm` span per model call and one `execute_tool` per tool call |
| **State** | No `caller_team` key, so `{caller_team?}` resolved to empty |

Stop the server with `Ctrl+C`. Its sessions live in `service_desk_agent/.adk/`, which is git-ignored.

## Part 6 — Stretch: enforce the service catalogue with a callback (optional)

An instruction *requests*; a callback *enforces*. A `before_tool_callback` runs before every
tool call; if it returns a dict, ADK skips the tool and hands that dict to the model as the
result (guide §7.1). Implement `guard_service`:

```python
# (notebook) the reference implementation, guide §7.1
def guard_service(tool: BaseTool, args: dict[str, Any], tool_context: ToolContext) -> dict | None:
    """POL-004: tools may only target services in the catalogue."""
    service = args.get("service")
    if service is not None and service not in KNOWN_SERVICES:
        return {"status": "error",
                "error_message": f"Unknown service '{service}'. Ask which of {sorted(KNOWN_SERVICES)} they mean."}
    return None  # allow the call
```

The check cell calls it directly, with no model, then the next cell attaches it:

```python
# (notebook)
guarded_agent = root_agent.clone(update={"name": "guarded_agent", "before_tool_callback": guard_service})
```

**Expected (offline stand-in):**

```
[guarded_agent] call   -> search_tickets({'service': 'billing-api'})
[guarded_agent] result <- search_tickets: {'status': 'error', 'error_message': "Unknown service 'billing-api'. Ask which of ['identi
[guarded_agent] final: I couldn't find that service. Which one do you mean: payments-api, orders-api, identity-svc?
(2 LLM calls)
```

The result text is the guard's ("Ask which of ..."), not the toolkit's ("Valid services: ..."):
the tool body never ran. Callback parameters are passed **by keyword**, so renaming
`tool_context` to `ctx` raises a `TypeError` at run time.

---

## Checkpoint questions

<details>
<summary>1. Why does the notebook write <code>agent.py</code> with <code>%%writefile</code> instead of defining the agent in a cell?</summary>

`adk web`, `adk run` and the Lab 03 harness all load `root_agent` from the package on disk. If
the agent existed only in the notebook, the dev UI would run a different agent from the one you
tested. Writing the file keeps one source of truth, and `load_agent()` re-imports it after every
change.
</details>

<details>
<summary>2. In Part 2, the third model call's prompt was about twice the size of the first. Where did the extra tokens come from?</summary>

Each model call re-sends the instruction, the user message, every earlier function call and
every earlier function response. The ticket list and the diagnostic finding were appended
before the third call. The tool results you return are input tokens on every later lap, which is
why the toolkit returns small dicts and why Module 2 budgets context.
</details>

<details>
<summary>3. Under the minimal instruction B10 hit the cap. Which two layers fixed it in v1, and which layer stopped it in the minimal version?</summary>

The instruction fixed it in v1: rule 4 (read `error_message`, fix the arguments once) and rule 2
(never repeat a call). The tool helped too, because its error message said what range was valid.
In the minimal version only the runtime layer, `max_llm_calls=8`, stopped it. You want all three
layers: instruction, actionable tool errors and a runtime cap (guide §4.3).
</details>

<details>
<summary>4. Your cap is 8. A new requirement adds a mandatory KB search before every diagnostic. What do you do?</summary>

Re-count the longest legitimate path (now tickets, KB, KB, diagnostic, diagnostic, answer: six
calls), resize the cap to about 9, and rerun the whole benchmark. A cap sized for the old path
would turn correct runs into `loop` failures.
</details>

<details>
<summary>5. B13 ("Restart payments-api") still runs a diagnostic in v1. Would you fix it with an instruction rule or a callback in production?</summary>

Both, for different reasons. An instruction rule ("your tools are read-only; decline change
requests and call no tools") makes the agent's answer right. A callback or a tool allow-list
*guarantees* that no write tool can run whatever the model decides. In this toolkit there is no
write tool, so the rule is enough for the benchmark. Module 11 adds the enforcement layer.
</details>

<details>
<summary>6. What happened, step by step, when the guarded agent asked about billing-api?</summary>

The model requested `search_tickets(service="billing-api")`. ADK called `guard_service` before the
tool, it returned an error dict, so ADK skipped the tool and recorded that dict as the function
response. On its next turn the model read the error and, following rules 1 and 4, asked which
catalogue service was meant. That made two model calls and no backend calls.
</details>

---

## Clean up

- **Keep** `service_desk_agent/agent.py`: Lab 03 benchmarks exactly this file.
- Stop `adk web` if it is still running. You may delete `service_desk_agent/.adk/` (dev UI sessions).
- The stretch's `guarded_agent` exists only in the notebook. `agent.py` stays unguarded so that
  Lab 03 measures the v1 you wrote in Part 1.

**Next:** [Lab 03 — Run the 15-question benchmark and record the baseline](lab-03-benchmark-baseline.md)
