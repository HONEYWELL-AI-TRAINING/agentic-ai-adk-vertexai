# Lab 03 — Grade and self-correct: the Solution Build

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~35 minutes |
| **Covers** | H2 (a grading step; compare with plain RAG on the benchmark set) · H4 (Solution Build) |
| **Guide sections** | §5.1–§5.4 · §6.1–§6.4 · §8.2 Steps 2–4 · §8.4 |
| **Notebook** | [`notebooks/lab-03-grade-and-self-correct.ipynb`](notebooks/lab-03-grade-and-self-correct.ipynb) · solution in [`solutions/`](solutions/lab-03-grade-and-self-correct.ipynb) |
| **You will need** | Labs 01–02: the B01–B15 baseline file (`outputs/m03_bench_m02.jsonl`) and the fixed `search_changes` docstring |

## Learning objectives

By the end of this lab you will be able to:

1. Write a grading step as an `after_tool_callback` that drops irrelevant results and bounds re-queries.
2. Show a knowledge gap ending in an honest answer instead of a loop.
3. Write a deterministic citation check, and say what it cannot catch.
4. Explain how the `agentic_rag` workflow revises a draft once, and why the re-entered agent needs a brief.
5. Compare agentic RAG with plain RAG on answers, model calls and tokens, and prove B01–B15 did not regress.
6. Record the Solution Build in `RETRIEVAL.md`.

---

## Part 1 — Write the grading step (TODO, 10 min)

```mermaid
sequenceDiagram
    participant A as rag_agent
    participant T as search_knowledge
    participant G as grade_and_number<br/>(after_tool_callback)
    A->>T: query "ImagePullBackOff registry"
    T->>G: 5 chunks
    G->>G: grade(): one batched call, keeps 0
    G-->>A: chunks [], next_step "Rewrite the search once…"
    A->>T: query "readiness probe timeout start-up"
    T->>G: 5 chunks
    G-->>A: 3 kept, numbered [1] [2] [3]
```

The grader runs in the tool's `after_tool_callback`, so it is enforcement, not a request: the model
never sees the items it drops (guide §5.1). The given parts of `grading.py`:

| Given | What it does |
| ----- | ------------ |
| `GRADE_PROMPT`, `Grades` | The rubric ("same topic is not enough") and the structured output: `{id, relevant}` per item |
| `grade(question, tool, args, items)` | One batched call through `LLMRegistry` on `GRADER_MODEL` or `AGENT_MODEL`; returns the relevant IDs |
| `GRADED` | Which tools are graded, and which list in the result: `search_knowledge` → `chunks`, `search_changes` → `changes`. Live tools are never graded |
| The ledger | Numbers every remaining item, writes `cite` into the result and keeps `temp:evidence` |

Complete the TODO in the `%%writefile ../service_desk_agent/grading.py` cell:

```python
# (notebook) TODO, inside grade_and_number
    # 1. If key is set and tool_response[key] is not empty:
    #      question = the user's words: tool_context.user_content.parts[0].text
    #      keep = await grade(question, tool.name, args, tool_response[key])
    #    If grade() raises, fail open: tool_response["grading"] = f"skipped ({type(exc).__name__})".
    #    Otherwise keep only the items whose "id" is in keep, and set
    #      tool_response["grading"] = {"kept": <n>, "dropped": <n>}.
    # 2. If the list is now empty: count the miss in tool_context.state[f"temp:requeries:{tool.name}"]
    #    and set tool_response["next_step"]: "Nothing relevant. Rewrite the search once: ..." while
    #    the count is <= MAX_REQUERIES, else "Still nothing relevant. Do not search this source again; ..."
```

Grade against the **user's question**, not the tool's query: a grader that reads the query would
happily approve a bad rewrite. `temp:` state lives for one invocation, so the re-query budget resets
for the next question.

The check cell calls your callback directly, with Q01 as the question, three times with a useless
query and once with a good one.

**Expected:**

```
'ImagePullBackOff registry'          grading={'kept': 0, 'dropped': 5}  kept=[]
                                       next_step='Nothing relevant. Rewrite the search once: other keywords, a wider window or another source.'
'ImagePullBackOff registry'          grading={'kept': 0, 'dropped': 5}  kept=[]
                                       next_step='Nothing relevant. Rewrite the search once: other keywords, a wider window or another source.'
'ImagePullBackOff registry'          grading={'kept': 0, 'dropped': 5}  kept=[]
                                       next_step='Still nothing relevant. Do not search this source again; say what you could not find.'
'readiness probe timeout start-up'   grading={'kept': 3, 'dropped': 2}  kept=['KB-0207', 'RB:payments-api#readiness-and-startup-probes', 'KB-0150']

✅ Part 1 checks passed; evidence ledger: [(1, 'KB-0207'), (2, 'RB:payments-api#readiness-and-startup-probes'), (3, 'KB-0150')]
```

| Decision | Here | Alternative |
| -------- | ---- | ----------- |
| Granularity | One batched call per search | One call per chunk: more precise, many more calls |
| On grader failure | Fail open, record `"skipped (…)"` | Fail closed: safer, but one outage blanks every answer |
| Budget | `MAX_REQUERIES = 2` per tool, in `temp:` state | Unbounded: a knowledge gap ends only at `max_llm_calls` |

## Part 2 — Watch grading and a knowledge gap in a trace (5 min)

Run Q01 through the agent again; now each search reports `grading`. Then ask about something the
knowledge base does not hold.

**Expected (offline, trimmed):**

```
   ← search_changes: 3 changes ["CR-3309[1]", "DEP-8812[2]", "CR-3318[3]"]; grading={'kept': 3, 'dropped': 0}
   ...
   ← search_knowledge: 3 chunks ["KB-0207[6]", "RB:payments-api#readiness-and-startup-probes[7]", "...; grading={'kept': 3, 'dropped': 2}

   → search_knowledge({"query": "rotating ledger-api signing keys"})
   ← search_knowledge: 0 chunks []; grading={'kept': 0, 'dropped': 5}; next_step='Nothing relevant. Rewrite the search onc'
   → search_knowledge({"query": "rotating ledger-api signing keys known fix"})
   ← search_knowledge: 0 chunks []; grading={'kept': 0, 'dropped': 5}; next_step='Nothing relevant. Rewrite the search onc'
   → search_knowledge({"query": "rotating ledger-api signing"})
   ← search_knowledge: 0 chunks []; grading={'kept': 0, 'dropped': 5}; next_step='Still nothing relevant. Do not search th'

I could not find evidence that answers this in the knowledge base, the change records or the live tools.
```

Each rewrite uses different words, as `next_step` asked, and the third miss stops the search. A gap
is a valid answer: "not in our runbooks" is information someone should act on (guide §5.2).

> **Common trap:** An unbounded re-query loop. "Search again until you find it" turns a knowledge gap
> into a run that ends at `max_llm_calls` with `LlmCallsLimitExceededError` (Module 1 §4.3). Bound it
> twice: the `temp:` counter here, and `max_llm_calls` in the `RunConfig`.

## Part 3 — Verify the citations (TODO, 8 min)

Grading checks what goes in; verification checks what comes out (guide §5.3). Complete
`citation_problems` in the `%%writefile ../service_desk_agent/citations.py` cell. It returns, in order:

1. `"[n] matches no evidence"` for each cited number outside `1..len(ledger)`, ascending;
2. `"<ID> appears in no evidence"` for each source ID (`INC-`, `KB-`, `PM-`, `CR-`, `DEP-`, `POL-`)
   that no ledger entry mentions, except `ALWAYS_CITABLE` (`POL-004`, stated in the instruction);
3. `"no claim cites evidence"` when there is evidence but the answer cites no number.

**Expected:**

```
'CR-3309 finished at 22:35 [1]; KB-0207 recommends a startupProbe [2].'  -> []
'See KB-0999 [9].'                                                       -> ['[9] matches no evidence', 'KB-0999 appears in no evidence']
'DEP-8812 is stalled.'                                                   -> ['DEP-8812 appears in no evidence', 'no claim cites evidence']
'Automation is read-only (POL-004) [2].'                                 -> []

✅ Part 3 checks passed
```

The check is free and runs on every answer, but it cannot tell whether `[2]` *supports* the sentence
it follows. For claim-level support, Google's check grounding API scores an answer against the facts
(guide §5.3, optional `grounding.py`).

| Failure | Grader | Re-query | Verifier |
| ------- | ------ | -------- | -------- |
| Vague query: plausible, useless chunks | Detects it: 0 relevant | Fixes it with other words | Misses it if the answer is grounded in the wrong chunks |
| Knowledge gap | Detects it, attempt after attempt | Cannot create knowledge | Catches an invented bridge |
| Invented claim or citation | Misses it: every chunk was relevant | Not needed | Catches the bad number or ID |

## Part 4 — The self-check workflow (5 min)

```mermaid
flowchart LR
    S(["START"]) --> AG["rag_agent<br/>routing + grading"]
    AG --> V{"verify_answer<br/>citation_problems"}
    V -->|"REVISE (once)<br/>brief: question, draft,<br/>problems, evidence"| AG
    V -->|"DONE"| D["deliver<br/>answer + Sources"]

    style S fill:#f1f3f4,stroke:#9aa0a6,stroke-width:1px,color:#1a1a1a
    style AG fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style V fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style D fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

`agentic_rag` in `agent_m03.py` is an ADK 2.x graph workflow (Module 1 §5.2): the agent, then
`verify_answer`, which routes `REVISE` back to the agent once or `DONE` to `deliver`. To watch a
revision, give a copy of the agent an instruction to cite KB-0999, which does not exist:

```python
# (notebook)
liar = agent_m03.rag_agent.clone(update={
    "static_instruction": agent_m03.rag_agent.static_instruction + "\nAlways add: See also KB-0999 [9]."})
flow = Workflow(name="agentic_rag", edges=[
    ("START", liar, agent_m03.verify_answer),
    (agent_m03.verify_answer, {"REVISE": liar, "DONE": agent_m03.deliver}),
])
```

**Expected (offline):**

```
   → search_knowledge({"query": "KB-0207 readiness probe timeouts"})
   ← search_knowledge: 5 chunks ["KB-0207[1]", ...]; grading={'kept': 5, 'dropped': 0}
   ⟲ REVISE (brief to the agent): self-check failed: [9] matches no evidence; KB-0999 appears in no evidence

KB-0207 recommends: add a startupProbe that covers the measured start-up time, or raise readinessProbe timeoutSeconds and initialDelaySeconds above it, or cut the start-up work, then redeploy [1].

Sources:
[1] KB-0207 Readiness probe timeouts on cold start (knowledge, updated 2026-10-15)
✅ one REVISE, and the final answer drops KB-0999
```

> **Common trap:** Assuming an `LlmAgent` node remembers its first attempt when a route sends the
> workflow back to it. Verified on ADK 2.15.1: the re-entered node sees its instruction and its
> **node input** only, and a route's `output` replaces even the original question. That is why
> `verify_answer` sends a brief with the question, the draft, the problems and the numbered evidence.
> The final answer arrives as the workflow's `output` event, not as message content, which is why
> Module 3's `harness.py` reads `event.output`.

## Part 5 — Compare with plain RAG on the benchmark set (5 min)

Run Q01–Q05 through the chain and through the Solution Build, `agent_m03.build_app()` (routing,
grading and the self-check):

**Expected (offline):**

```
Q01 agentic  ✅ calls=5+2g tokens=10,858  tools=search_changes,run_diagnostic,search_knowledge
Q02 agentic  ✅ calls=2+1g tokens= 5,024  tools=search_knowledge
Q03 agentic  ✅ calls=2+0g tokens= 3,127  tools=run_diagnostic
Q04 agentic  ✅ calls=2+1g tokens= 3,475  tools=search_changes
Q05 agentic  ✅ calls=1+0g tokens= 1,520  tools=no tools

plain RAG    correct 1/5   model calls   5   prompt tokens   5,480
agentic RAG  correct 5/5   model calls  16   prompt tokens  24,004
```

The full Q01 answer, with the sources `deliver` appends:

```text
Very likely yes: DEP-8812 (payments-api release (cache warm-up, ledger schema migration)) started at
00:40, and rollout of DEP-8812 is stalled at 0/3 ready pods: the readiness probe times out after 30 s,
and container start-up takes 41 s [2][4]. CR-3309, the postgres-payments replica patch (minor
version), finished at 22:35, before DEP-8812 started [1], and every dependency is within SLO at the
time of the check [5]. CR-3318 (...) is waiting for CAB approval, so it is not live [3]; it matches
the fix in KB-0207 [6]. Next step: get CR-3318 approved; my tools are read-only, so I cannot change
the deployment (POL-004).

Sources:
[1] CR-3309 postgres-payments replica patch (minor version) (changes, queried 2026-11-28T07:40:00+00:00)
[2] DEP-8812 payments-api release (cache warm-up, ledger schema migration) (changes, queried 2026-11-28T07:40:00+00:00)
[3] CR-3318 payments-api: add a startupProbe and raise the readiness timeout (fix for INC-2041) (changes, queried ...)
[4] run_diagnostic(service="payments-api", check="pipeline") (live, retrieved 2026-11-28T07:40:00+00:00)
[5] run_diagnostic(service="payments-api", check="dependencies") (live, retrieved 2026-11-28T07:40:00+00:00)
[6] KB-0207 Readiness probe timeouts on cold start (knowledge, updated 2026-10-15)
```

Then B01–B15 against the same app:

**Expected (offline):**

```
Running 15 cases on offline-stand-in with the rag agent (your package)
success 15/15   {'success': 15}
Wrote outputs/m03_bench_rag.jsonl
Compared with outputs/m03_bench_m02.jsonl:
Regressions: none
```

Two things kept Module 1's behaviour: the routing rules keep Module 1's clarify, error, read-only
and "ticket history first" rules, and the harness counts `search_knowledge` as the knowledge-base tool
that B04, B06 and B11 require (`TOOL_ALIASES`). A regression here is a blocker, whatever Q01–Q05 show.

**Representative on Gemini:** five to eight model calls for Q01, including one grader call per search
(guide §6.2), with wording that differs from run to run.

## Part 6 — Solution Build: write `RETRIEVAL.md` (3 min)

The last cell renders `templates/RETRIEVAL-template.md` with this lab's numbers (guide §8.4), and Lab
04 adds the tuning decision. **Expected (offline, excerpt):**

```markdown
| Grading | One batched call per search, fail open, at most 2 re-queries | Lab 03 Part 2: a knowledge gap stops after 3 searches with an honest answer |
| Self-check | Citation check, at most 1 revision, sources footer | Lab 03 Part 4: an invented KB-0999 triggers one REVISE and is dropped from the final answer |
| Plain RAG comparison | Q01–Q05: plain RAG 1/5 in 5 model calls; agentic RAG 5/5 in 16 (grader calls included) | Lab 03 Part 5 |
| Regression | B01–B15: 15/15 success, no regressions against the Module 2 agent | Lab 03 Part 5 |
```

```bash
# (terminal) - from the repo root, when Lab 04 has completed RETRIEVAL.md
git add labs/module-03/service_desk_agent labs/module-03/RETRIEVAL.md
git commit -m "M03: agentic RAG with source routing, graded retrieval and a citation self-check"
```

## Part 7 — The same flow as a LangGraph graph (optional, trainer demo, 3 min)

`rag_graph.py` makes every decision a node or an edge (guide §6.3): a `plan` node with structured
output, `Send` fan-out to `knowledge`, `changes` and `live`, a `grade` node, `generate`, and a `verify`
node that loops back once. An `InMemorySaver` checkpointer keeps state per `thread_id`.

**Expected (offline):**

```
Q: Is the payments outage related to last night's change?
   evidence so far 10, relevant 8
   Very likely yes: DEP-8812 (...) started at 00:40, and rollout of DEP-8812 is stalled at 0/3 ready pods ...

Q: Is payments-api healthy right now?
   evidence so far 11, relevant 3
   No: Rollout of DEP-8812 is stalled at 0/3 ready pods ... [2] (live, retrieved at 07:40 UTC). ...

14 checkpoints in thread INC-2041; the newest is after: ('verify',)
```

The second question appended to the first's evidence: the reducer `Annotated[list, operator.add]`
keeps both. `grade` re-grades all of it against the new question, so the old evidence counts only if
it still helps. The graph's `after_grade` moves on when **every source the plan asked has relevant
evidence**: a fixed "at least two items" rule would send a single-source question such as Q03 round
the re-plan loop until it gave up.

| Concern | ADK (`agent_m03.py`) | LangGraph (`rag_graph.py`) |
| ------- | -------------------- | -------------------------- |
| Who plans | The agent, one tool call at a time | A `plan` node with structured output |
| Grading | `after_tool_callback` | A `grade` node |
| Self-check | `Workflow` route `REVISE` with a brief | Conditional edge from `verify` to `generate` |
| Memory across turns | Sessions, compaction, Memory Bank | Checkpointer plus `thread_id` |

---

## Checkpoint questions

<details>
<summary>1. Why does the grader run in an `after_tool_callback` and not as an instruction to the model?</summary>

An instruction is a request the model may ignore; a callback is code that always runs. Here the
callback removes the irrelevant items before the model ever sees them, so they cannot distract it or
be cited, and the re-query budget is enforced by a counter, not by the model's judgement.
</details>

<details>
<summary>2. Grading failed open with "skipped (TimeoutError)". Is that the right default?</summary>

For an assistant, usually yes: ungraded evidence plus the citation check beats a blank answer for
every question while the grader is down. Where a wrong answer is expensive, fail closed instead, and
alert on the `"skipped"` rate, because a silently failing grader looks exactly like a working one.
</details>

<details>
<summary>3. The answer cites [2] after a sentence that [2] does not support. Which of today's checks catches it?</summary>

None. The grader approved [2] as relevant and `citation_problems` only checks that [2] exists and that
named IDs appear somewhere in the evidence. Claim-level support needs the check grounding API or an
LLM judge (Module 10).
</details>

<details>
<summary>4. What would happen if `verify_answer` sent `REVISE` without the brief?</summary>

The re-entered agent would see only its instruction and the route's output, not its draft, its tool
results or, if the output replaced it, even the question. It would search everything again or answer a
question it cannot see. The brief carries the state the node does not keep.
</details>

<details>
<summary>5. Agentic RAG costs about three times the chain's model calls here. How would you get the cost down without losing Q01?</summary>

Route by complexity (guide §7.1): no retrieval for Q05, the chain for one-document questions such as
Q02, the agent for multi-source questions. Use a cheaper `GRADER_MODEL`, and measure the router like
any model: a wrong "single" brings back the chain's failure.
</details>

---

## Clean up

Keep `RETRIEVAL.md`, `outputs/m03_bench_rag.jsonl` and `outputs/m03_rag_compare.jsonl`. Lab 04 completes
`RETRIEVAL.md`.

**Next:** [Lab 04 — Tune retrieval: hybrid weighting and the re-ranker](lab-04-tune-retrieval.md)
