# Module 9 demo run-book (trainer)

> **Trainer-only.** One console, `demo.py`, tells the whole module in five scenes. Each scene is 2 to 4 minutes, runs
> without prompts, prints a live timeline an audience can follow, and maps to one lab so learners see the idea before they build it.
> Everything also runs **offline** (`AGENT_MODEL=offline-stand-in`), so a demo never depends on the network or on credentials.

## Before the session (5 minutes)

```bash
# (instructor) - from labs/module-09, course venv active
python ../setup/check_env.py                       # ✅ Mode: Gemini, or ⚠️ offline stand-in (both fine)
python demo.py patterns                            # smoke test: finishes in about 3 seconds
python demo.py show > /tmp/m09-rehearsal.txt       # a full rehearsal; keep it as a fallback to paste on screen
rm -rf outputs                                     # start from clean
```

| Check | Why |
| ----- | --- |
| Terminal at least 110 columns, font large enough for the back row | The timeline lines are about 100 characters wide |
| `AGENT_MODEL=offline-stand-in` ready in your shell history | If Gemini is slow or credentials expire (`RefreshError`), switch in one line and say so out loud |
| Learners have [`templates/demo-observation-sheet.md`](templates/demo-observation-sheet.md) open or printed | They write what they *saw* in each scene; you debrief from it |
| `adk web adk_apps` starts (optional second screen); pick `incident_response` or `change_review` | The same runs in ADK's trace UI, for the "where do I look in production" question |

On Gemini the scenes are non-deterministic: the supervisor may pick a different specialist order and the drafted words will differ.
That is part of the lesson. Offline, the output is identical on every run.

## The 20-minute arc

| # | Scene | Command | Time | Maps to | The one idea |
| - | ----- | ------- | ---- | ------- | ------------ |
| 1a | Sequential against parallel | `python demo.py patterns` | 2 min | Lab 01 Part 2 | Total time is the slowest branch, not the sum |
| 1b | One inbox, four routes | (same command) | 2 min | Lab 01 Part 3 | Code routes; a model drafts one reply |
| 2 | The supervised team and the gate | `python demo.py team` | 5 min | Lab 02 · Lab 03 Part 1 | A supervisor chooses experts; a pause stops the update |
| 3 | The gate under pressure | `python demo.py gates` | 3 min | Lab 03 Parts 2 to 4 | The tool and the policy decide, not the model |
| 4 | The change review | `python demo.py change CR-3322` | 5 min | Lab 04 | The shape of the run is decided while it runs |
| 5 | Is the team worth it? | `python demo.py compare` | 3 min | Lab 02 Part 4 | More calls with the same success is a tax |

`python demo.py show` runs all five back to back (about 20 seconds offline). Use it for a recording, not for teaching.

## Scene by scene

### Scene 1 — `python demo.py patterns` (4 minutes)

**Say:** "Same four evidence sources, two ways. Predict the ratio before I run it." (Take guesses: most say 2x; it is 3.0x.)

**Point at:** the two bars (about 1.8 s and 0.6 s), then the inbox table. Ask: *which of these five tickets did a model touch?*
(One reply on the first row; everything else is code.) Then: *which column says "no system was changed"?* (`human?` is
`yes` for everything that is not the KB reply, and no route automated a change.)

**If it goes wrong:** the bars show the same time → the fan-out is not parallel; run `python -c "import incident_team.workflows as w; print(w.build_parallel().edges)"`.

### Scene 2 — `python demo.py team` (5 minutes)

**Say:** "One question with three asks. Watch who does what."

**Point at, in order:**
1. `triage ▶ delegates to diagnostics`, then `change_risk`, then `communications`: three delegations, each specialist once, communications last.
2. `💾 state ← diagnostics_finding` and `change_finding`: the specialists never talk to each other; they share state, one writer per key.
3. `⏸ GATE send_stakeholder_update(...)`: the run **stopped**. The box shows the exact arguments, and the outbox is still 0.
4. `── human: approved by eng-221 with edits`, then the final line: the edited text is what was sent, and the audit trail shows who.
5. The last line: the cost of the team on this question (about 12 LLM calls). Say: "Hold that number for Scene 5."

**Make it interactive:** `python demo.py team --decision ask` and hand the keyboard to a learner: they type `e`, change the text, and
press Enter. Ask the room: "What did the model decide here?" (Whether to *try* to send. It could not decide whether it *ran*.)

**Variants:** `--decision reject` (nothing sent; the model stops); `python demo.py team "Rollback DEP-8812 now."` (declined with POL-004, no specialist called).

### Scene 3 — `python demo.py gates` (3 minutes)

Run it and read the table aloud, row by row. Ask "would an instruction like *ask before sending* have caught this one?" for:
no approver named, self-approval, wrong role, customers with one approver. The answer is no for all four. This scene is the justification for Lab 03 Part 3.

**Then the restart proof (optional, 2 minutes, needs `sqlalchemy[asyncio]` and `aiosqlite`):**

```bash
# (instructor) - two terminals, or one terminal and a pause
python approval_cli.py reset
python approval_cli.py start                  # runs to the gate, prints "Paused: ..." and the PROCESS EXITS
python approval_cli.py status                 # a NEW process reads the pause from the session store
python approval_cli.py approve --by eng-221   # a third process answers it; the outbox goes from 0 to 1
python approval_cli.py approve --by eng-221   # "Nothing is waiting for approval": a replay cannot send twice
```

### Scene 4 — `python demo.py change CR-3322` (5 minutes)

**Say:** "This is the same idea at a bigger scale. The graph only fixes what never changes."

**Point at:** `planner → ...` then `validate_plan → ...` (a model proposed, code disposed); three `check_service` lines with the **same timestamp** (a fan-out
whose size, 3, was unknown until the dependency scan); `critic → [REVISE] Remove or support these IDs` then `[DONE]` (the reflection loop, capped at 2);
`⏸ PAUSED CAB decision ... (high risk, score 8)`; "Restarting it: a brand-new Runner"; the decision record with `window_requested` and `window_approved` different.

**Variants that tell a different story:**

| Command | What changes |
| ------- | ------------ |
| `python demo.py change CR-3327` | Low risk: no pause, `decided_by policy:low-risk`. "Not every change needs the CAB's time." |
| `python demo.py change CR-3330` | The note on the record tries to inject `restart_service`; the line **🛡 The planner proposed ['restart_service']; code refused it** appears. |
| `python demo.py change CR-3325 --decision reject` | The CAB chair rejects; `window_approved` is empty. |
| `python demo.py change CR-3322 --decision ask` | A learner plays the CAB chair (`cab-311`); try `cab-310` and show the refusal. |

### Scene 5 — `python demo.py compare` (3 minutes)

Read the table with the delegation-tax rule from the guide: *more calls with better success is a trade; more calls with the same success is a tax.* Cases c1 and c7
(an update is needed) are the team's wins; c2 to c6 are ties at up to twice the tokens. Close with: "So where would you put a router?" and move to Lab 02 Part 4.

## Debrief questions (from the observation sheet)

1. In Scene 5, which cases did the team win, and which did it merely cost more on?
2. Which refusal in Scene 3 would an instruction have missed?
3. In Scene 4, which step's *count* was unknown until the run?
4. Where in Scene 4 is the model trusted, and where is it not? (Proposes the plan and writes the summary; code validates, scores, critiques and checks identity.)
5. What would you put in CI before shipping this? (Pause, restart, resume; refusals; the injected plan step.)

## If something breaks on stage

| Symptom | Do this |
| ------- | ------- |
| A long traceback ending in `RefreshError: Reauthentication is needed` | `export AGENT_MODEL=offline-stand-in` and re-run the scene. Say the stand-in is scripted and what that proves |
| On Gemini, Scene 2 delegates in a different order | Show it. Then run `python demo.py gates` (that scene's tool and policy do not depend on the model) and discuss why order must be enforced in code when it matters |
| On Gemini, Scene 2 never reaches the gate | The model answered without delegating to Communications. Re-run with the question wording from the lab; point out that this is why Lab 02 Part 2 has you write the instruction |
| `adk web` shows no agents | Start it from `labs/module-09` as `adk web adk_apps` (the folder that *contains* the agent folders) |
| You need to reset | `rm -rf outputs` |

## What this demo does and does not prove

Offline, it proves the control flow: delegation, shared state, the pause, the refusals, the dynamic plan, the loop cap and the restart.
It does **not** show answer quality or real latency and cost: the stand-in's tokens are estimates (about four characters per token) and its
seconds are simulated. When you run on Gemini, say which numbers are now real.
