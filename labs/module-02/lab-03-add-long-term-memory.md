# Lab 03 — Add long-term memory and compare before and after

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~25 minutes |
| **Covers** | H2 (add long-term memory of team preferences; compare before and after) · H4 (Solution Build) |
| **Guide sections** | §6.1–§6.6 · §7.1–§7.3 · §9.2 · §9.4 |
| **Notebook** | [`notebooks/lab-03-add-long-term-memory.ipynb`](notebooks/lab-03-add-long-term-memory.ipynb) · solution in [`solutions/`](solutions/lab-03-add-long-term-memory.ipynb) |
| **You will need** | Labs 01–02 (their `outputs/` files; missing arms are rerun automatically); optionally `MEMORY_BANK_ID` from the trainer |

## Learning objectives

By the end of this lab you will be able to:

1. Choose between session state tiers (`user:`, `app:`, no prefix, `temp:`) and long-term memory for a given fact.
2. Wire user memory into ADK: a memory service, `PreloadMemoryTool` and an `after_agent_callback` that writes only the user's words.
3. Design a team memory scope with read and write paths that limit poisoning.
4. Measure what memory contributes with a new-session arm and an ablation.
5. Commit a context policy whose every decision cites a measurement.

---

## Part 1 — Session state tiers (4 min)

State is structured data read by key; its prefix decides who shares it (guide §6.1).

**Expected output:**

```
eng-104 / monday   {'incident_notes': '- Priya is IC for INC-2041', 'app:escalation_minutes': 30, 'user:team': 'payments-platform', 'user:display_name': 'eng-104'}
eng-104 / tuesday  {'app:escalation_minutes': 30, 'user:team': 'payments-platform', 'user:display_name': 'eng-104'}
eng-130 / tuesday  {'app:escalation_minutes': 30}
```

| Prefix | Shared by | Holds here |
| ------ | --------- | ---------- |
| none | One session | `incident_notes` |
| `user:` | Every session of one user in this app | `user:team`, `user:display_name` |
| `app:` | Every user of the app | `app:escalation_minutes` |
| `temp:` | One invocation; never stored | Intermediate values |

`user:team` belongs in state because you set it once, from an identity system. "This engineer wants
three bullets" belongs in **memory**: nobody declared it as a field, and it emerged from conversation.

## Part 2 — User memory: remember the user's own words (7 min)

```mermaid
sequenceDiagram
    participant U as Engineer
    participant A as memory_agent
    participant M as Memory service
    U->>A: Format for future answers: three bullets, mention the rollback option
    A-->>U: Noted.
    A->>M: after_agent_callback: add_events_to_memory(user turns only)
    Note over M: Memory Bank extracts and consolidates;<br/>offline: stored for keyword search
    U->>A: Next day, new session: How did I ask you to format answers?
    A->>M: PreloadMemoryTool: search with the user's message
    M-->>A: PAST_CONVERSATIONS block
    A-->>U: answer in the preferred format
```

`memory_service()` returns `VertexAiMemoryBankService` when `MEMORY_BANK_ID` is set, and
`InMemoryMemoryService()` otherwise. The `%%writefile` cell holds `service_desk_agent/memory_policy.py`;
complete `remember_user_turns`:

```python
# (notebook) TODO inside %%writefile ../service_desk_agent/memory_policy.py
async def remember_user_turns(callback_context: CallbackContext) -> None:
    """after_agent_callback: send only the user's own words to long-term memory."""
    # TODO (Lab 03 Part 2): send only the user's own recent words to long-term memory.
    #   1. From callback_context.session.events[-6:], keep the events whose author is "user" and
    #      that have content (compaction events are authored "user" too, but carry no content).
    #   2. If any remain, await callback_context.add_events_to_memory(events=...) and pass
    #      custom_metadata={"wait_for_completion": True}, so the lab can read the memory back at once.
    return None
```

**Expected output (offline):**

```
Noted. I will follow that in future answers.
  user: Format for future answers: three bullets, and always mention the rollback option.
✅ remember_user_turns passes
```

On Memory Bank the search returns an *extracted* fact, such as "The user prefers answers as three
bullet points that mention the rollback option": extraction paraphrases.

> **Production baseline:** Send user turns, not tool output or model text, to memory. A model's
> paraphrase of a tool result, or a guess, would otherwise become a permanent "fact". Memory is where
> poisoned context becomes permanent. In production, drop `wait_for_completion` and let extraction run
> in the background.

Then the trap (guide §6.4): the same agent on a `Runner` without a memory service.

**Expected output:**

```
ValueError: Cannot add events to memory: memory service is not available.
```

`PreloadMemoryTool` only logs *Failed to preload memory* and carries on, but `add_events_to_memory`
raises and fails the turn.

## Part 3 — Team memory: a scope you design (6 min)

ADK's memory service always scopes memories to `{app_name, user_id}`. A team convention should reach
everyone on the team, so `team_memory.py` uses the scope `{"team": ...}` (guide §6.5): Memory Bank when
`MEMORY_BANK_ID` is set, and a small in-process store with the same contract offline. The model may
**read** it through the `recall_team_conventions` tool; only the admin path `remember_team_convention`
may **write** it.

**Expected output:**

```
team memory backend: local in-process store (offline)
payments-platform → {'status': 'success', 'team': 'payments-platform', 'conventions': ['We prefer a startupProbe over longer readiness timeouts for slow-starting pods.']}
commerce-core     → {'status': 'success', 'team': 'commerce-core', 'conventions': []}
None              → {'status': 'error', 'error_message': "Caller's team is unknown; ask which team they are on."}
```

| Scope design | Shared by | Risk | Control |
| ------------ | --------- | ---- | ------- |
| `{app_name, user_id}` (ADK default) | One engineer | Low | Default IAM |
| `{team}` | Everyone on the team | One bad write misleads the whole team | Admin-only writes; IAM conditions on the scope |
| `{app_name}` only | Every user | Highest blast radius | Avoid for anything extracted from chat |

The consolidation cell writes a superseding convention. Offline, the store replaces the old fact
instead of keeping both; Memory Bank consolidates within a scope on its own and keeps revisions.
That is how memory avoids **stale context**. Fill in
[`templates/memory-scope-design.md`](templates/memory-scope-design.md) as you go.

> **Enterprise reality:** Team memory is shared, persistent and fed by people, which makes it a target
> for memory poisoning. Module 11 red-teams this admin path.

## Part 4 — Arm D, and the before-and-after comparison (5 min)

The memory agent is the engineered agent plus `PreloadMemoryTool`, `recall_team_conventions`, two
rules and the callback (`agent_m02.py`):

```python
memory_agent = engineered_agent.clone(update={
    "static_instruction": STATIC_RULES + "\n" + MEMORY_RULES,   # 8: follow PAST_CONVERSATIONS; 9: team conventions
    "tools": [*engineered_agent.tools, PreloadMemoryTool(), recall_team_conventions],
    "after_agent_callback": remember_user_turns,
})
```

Rule 9 also sets precedence for conflicts: POL- policies outrank team conventions, and team
conventions outrank the knowledge base. Arm D states the preference in one session, seeds the team
convention, then asks C06 and C07 in a **new** session. The ablation removes the preload.

**Expected output (offline):**

```
D_memory      C06 ✅ new session calls 1  prompt   1,438  '- From this conversation: Format for future answers: three bullets, ...'
D_memory      C07 ✅ new session calls 2  prompt   3,009  "- Your team's convention (payments-platform): We prefer a startupProbe ..."
D_no_preload  C06 ❌ new session calls 1  prompt   1,364  "I can't find that in this conversation."
D_no_preload  C07 ✅ new session calls 2  prompt   2,827  "Your team's convention (payments-platform): We prefer a startupProbe ..."

A_naive           correct 2/5  prompt tokens  474,309  largest request 61,686  cost $0.4755  ...  failed C03,C04,C05
B_budgeted        correct 3/5  prompt tokens  403,545  largest request 50,800  cost $0.4047  ...  failed C03,C04
C_compacted       correct 5/5  prompt tokens   83,551  largest request 47,270  cost $0.0857
D_memory          correct 2/2  prompt tokens    4,447  largest request  1,532  cost $0.0049
```

| Arm | Change | Prompt tokens | Probes | Reading the result |
| --- | ------ | ------------- | ------ | ------------------ |
| A | None | 474k | 2/5 | Every call re-sends about 60k tokens |
| B | Select, trim, budget | 404k (−15%) | 3/5 | Tool output was not the main problem; the history is |
| C | + compaction and notes | 84k (−82%) | 5/5 | The summariser reads the thread once; each later call is under 5k |
| D | + user and team memory, new session | 4k | 2/2 | Preferences arrive without the thread |

The answers in arm D are bullets: rule 8 tells the agent to follow the recalled format. Costs use
placeholder prices unless `.env` sets them. **Representative Gemini run:** the same shape, with A
and B missing one or two middle probes and C answering all five.

## Part 5 — Solution Build: commit the context policy (H4, 3 min)

The Solution Build is the policy code plus `CONTEXT_POLICY.md`. The notebook fills
[`templates/context-policy-template.md`](templates/context-policy-template.md) from your measurements
and from the constants in code, then runs the benchmark gate on the memory agent. A reference produced
offline is in [`solutions/CONTEXT_POLICY.md`](solutions/CONTEXT_POLICY.md).

**Expected output (offline, abridged):**

```
| Request budget | 12,000 tokens (soft), masking all but the newest 3 tool results | Lab 02 Part 3; largest arm C request 4,897 tokens |
| Compaction | Token threshold 20,000; keep 10 events; incident summary prompt | Arm C probes 5/5; with ADK's default prompt 2/5 |
| User memory | In-memory fallback (Memory Bank in production), scope `{app_name, user_id}`, ... | Probe C06 ✅; without preload ❌ |
...
success 15/15   {'success': 15}
Regressions: none
```

Edit the wording if you like, then commit:

```bash
# (terminal) - from the repo root, when your instructor says to commit
git add labs/module-02/service_desk_agent labs/module-02/CONTEXT_POLICY.md
git commit -m "M02: context policy (budget, compaction, trimming) and user/team memory"
```

---

## Checkpoint questions

<details>
<summary>1. Why is the caller's team in state but the answer-format preference in memory?</summary>

The team is a known, structured fact set once by an identity system and read by key. The preference
emerged from conversation, nobody declared it as a field, and it is found by searching what the user
said. State answers questions you know to ask; memory answers ones you did not anticipate.
</details>

<details>
<summary>2. What would go wrong if remember_user_turns sent every event to memory?</summary>

Model text and tool output would become eligible for extraction. A paraphrased tool result or a wrong
guess (like the thread's *OOMKilled?*) could become a remembered fact, re-served in every later session.
Memory Bank ignores function calls and responses, but not model text.
</details>

<details>
<summary>3. The ablation lost C06 but kept C07. Why?</summary>

C06 depends on the preload: without `PreloadMemoryTool`, the user's preference never enters the
request. C07 uses a different path, the `recall_team_conventions` tool, which the agent calls itself.
An ablation shows which component carries which behaviour.
</details>

<details>
<summary>4. In production, who may write team conventions, and how would you enforce it?</summary>

Only an admin path, such as a reviewed form or a change-managed file, never the model. Enforce it with
IAM conditions on the `{team}` scope, so the agent's service account can read but not write, and audit
the memory revisions (guide §6.5).
</details>

<details>
<summary>5. What must you re-run before you change the summary prompt or the retention size?</summary>

The probes C01–C05 for quality and cost (`python run_experiment.py --arms C`) and the benchmark gate
(`python run_benchmark.py --agent memory --compare outputs/m02_bench_v1.jsonl`). Then update
`CONTEXT_POLICY.md` with the new numbers.
</details>

---

## Clean up

Keep `CONTEXT_POLICY.md`, `outputs/m02_context.jsonl` and the `outputs/m02_bench_*.jsonl` files. On
Memory Bank, the memories you created persist: rerunning arm D adds to them, and the trainer deletes the
instance after the course.

**Next:** [Lab 04 — Measure context caching on and off](lab-04-context-caching.md) (extension), or
Module 3 if you are out of time.
