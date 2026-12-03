# Module 12 demo run-book (trainer)

> **Trainer-only.** One console, `demo.py`, tells the module in three scenes of 3 to 4 minutes each. Each scene maps to one lab,
> so learners see the idea before they build it. Everything runs **offline** on the scripted stand-ins, and on Gemini when it is
> configured. With Langfuse keys in `.env`, every scene also fills a real project: keep that browser tab beside the terminal.

## Before the session (10 minutes)

```bash
# (instructor) - from labs/module-12, course venv active
python ../setup/check_env.py                       # ✅ LANGFUSE_* if the keys are set; ⚠️ is fine (local dashboard only)
python demo.py trace                               # smoke test: finishes in about 10 seconds
python run_traffic.py --variants all               # pre-warm Langfuse: about 3 minutes, ~700 traces and ~3,500 scores
rm -rf outputs                                     # start the labs from clean
```

| Check | Why |
| ----- | --- |
| A Langfuse project **made for the class**, region chosen deliberately, with one key pair per learner or one shared pair you rotate afterwards | The traces carry synthetic data only, but keys are per project and per region, and a shared secret key should be rotated after the course |
| Browser logged in to the project; **Environment** filter shows `lab`; time range *Last 24 hours* | An empty Traces page is almost always a filter |
| The pre-warm finished and the Traces page shows ~700 rows; *Dashboards* shows cost by release | Learners' own runs then land next to a populated history instead of an empty page |
| Terminal at least 110 columns | The span tree lines are about 100 characters wide |
| `AGENT_MODEL=offline-stand-in` ready in your shell history | If Gemini is slow or credentials expire (`RefreshError`), switch in one line and say so |
| Learners have [`templates/demo-observation-sheet.md`](templates/demo-observation-sheet.md) open | They write what they *saw* in each scene; you debrief from it |

Offline, the output is identical on every run apart from timings. On Gemini it varies: that is part of the lesson.

## The 12-minute arc

| # | Scene | Command | Time | Maps to | The one idea |
| - | ----- | ------- | ---- | ------- | ------------ |
| 1 | One incident as a tree | `python demo.py trace` | 3 min | Lab 01 | A run is a tree of spans; tokens and dollars live on the model-call leaves |
| 2 | A day of traffic | `python demo.py traffic` | 4 min | Lab 02 | Cost is skewed, the supervisor is the biggest line, and the unit is cost per *resolved* ticket |
| 3 | Two levers, gated | `python demo.py levers` | 4 min | Lab 03 | A saving per request is not a saving per resolved ticket; the gate decides |

### Scene 1: one incident as a tree (3 min)

Run `python demo.py trace`. Point at the root, the `invoke_agent` span of each specialist, and the model calls with tokens and dollars.
Then in Langfuse open the same trace (paste the trace id into *Tracing → Traces*) and show that the tree, the model, the usage and
the cost are the same numbers. Ask: *which span is the widest, and which is the most expensive?* They are not the same span.

### Scene 2: a day of traffic (4 min)

Run `python demo.py traffic`. While it runs, open *Dashboards* and the *Sessions* page. When the table appears, read three lines
aloud: cost by agent (the supervisor leads), the tool-failure table (`get_diagnostics` fails about one run in eight by design), and cost per
resolved ticket for each use case. In Langfuse, filter Tags = `attack` and open the planted-injection trace: a `guardrail` observation
is there, and the answer carries the fixed "removed by policy" marker.

### Scene 3: two levers, gated (4 min)

Run `python demo.py levers`. The table has three rows: routing Diagnostics (reverted), routing Change-Risk (kept), the guarded cache (kept).
Ask the room to predict each verdict **before** the gate column prints. In Langfuse, filter by **Release** and flip between
`m12-baseline`, `m12-routed-diagnostics` and `m12-routed-change-risk`: the `answer_ok` score is the one that falls.

## If something goes wrong

| Symptom | Fix |
| ------- | --- |
| Nothing in Langfuse | `python -c "from observability.telemetry import check_langfuse as c; print(c())"` from this folder; check the region host |
| Scene 3 takes too long | `python demo.py trace` then show the saved `outputs/decisions.md` from a rehearsal |
| Gemini slow or `RefreshError` | `AGENT_MODEL=offline-stand-in python demo.py show` |
| A learner's keys do not work | Use `python run_traffic.py --no-langfuse`: every lab passes on the local span store |
