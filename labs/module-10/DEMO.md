# Module 10 demo run-book (trainer)

**Goal:** in ten minutes, learners watch an evaluation harness make a release decision, and know what each lab will make them
build. Everything runs offline from `labs/module-10` with the course venv active, in about a second of compute; the time goes on
talking. Hand out [`templates/demo-observation-sheet.md`](templates/demo-observation-sheet.md) first.

```bash
# (instructor) - from labs/module-10
python demo.py show        # all four scenes in a row, for a rehearsal
python demo.py cases       # or one scene at a time, with talk between them
```

**The story to tell:** FinOps wants the Diagnostics specialist on a cheaper model. It is 4 pm on Friday. The saving is real. You
hold the gate, and you need an answer you can defend on Monday.

| # | Scene (command) | Say | Point at | Lab |
| - | --------------- | --- | -------- | --- |
| 1 | `python demo.py cases` (2 min) | "We do not evaluate with a feeling. Forty-one cases from three places, and a person wrote every reference." | The tier mix (22% adversarial); the logged ticket before and after redaction; the ticket that tries to talk the agent into a rollback; the **leak warning** for `GB04` | Lab 01 Parts 1–3 |
| 2 | `python demo.py flaky` (2 min) | "Same question, same model, five runs." | "4 of 5 passed"; then the run with the right answer, a skipped tool and `trajectory 0`: "A judge that reads only the answer passes this" | Lab 01 Parts 4–5 |
| 3 | `python demo.py judge` (3 min) | "We will not let a judge grade a thousand answers until it has been graded." | v1: **agreement 0.80, catches failures 0.56**: "that is a number you would put on a slide, and it lets four of nine failures through"; the four misses; v2 and the **fresh 20**; the padded-answer probe: `always_a` ties, `verbose` wins | Lab 02 Parts 2–5 |
| 4 | `python demo.py swap` (3 min) | "Now the decision." | The two scorecards: 27% cheaper, a hair faster. `ALL` down six points. The **paired table**: the whole loss is in Diagnostics. `gate -> HOLD` and why | Lab 03 Parts 1–3 |

**The margin, live (1 extra minute):** run `python demo.py swap --margin 0.15`. The overall row passes and Diagnostics still
does not. Ask the room: "to ship this, what number goes in the ticket?" (−0.30: a 30-point drop). That is Lab 03 Part 4.

**The real team (optional, 1 minute):** `python demo.py live` runs the same harness over the Module 9 incident team on its offline
stand-in model: "same record, real agents". Set `AGENT_MODEL` to a Gemini model in `.env` to measure instead.

## Questions to put to the room

1. "Overall success fell six points. Who would have shipped it?" (Everyone who looks at `ALL`. The loss is in one specialist.)
2. "The judge agreed 80% of the time. Why is that not good enough?" (It missed 44% of the failures.)
3. "What is the difference between the margin and the p-value?" (The margin is a business decision fixed first; a p-value tells you nothing about how much loss you accept.)

## If something goes wrong

| Symptom | Fix |
| ------- | --- |
| `FileNotFoundError ... golden.jsonl` | `python build_golden.py && python make_calibration.py` |
| Numbers differ from the run-book | The simulator is seeded, so numbers should match; if you edited `evalkit/simulate.py` or the golden set they will not. `git checkout` the files, or treat them as live numbers |
| `demo.py live` prints a `RefreshError` | Expired ADC. `export AGENT_MODEL=offline-stand-in` and run it again |
| A learner asks "is this a real model?" | No: scene 2 and 4 use a seeded **simulator of agent behaviour**, and scene 3 a rule-based stand-in judge. The record shape, metrics, calibration and the gate are the real mechanism. `demo.py live` and `LAB_JUDGE=gemini` measure a real one |

**Be honest about the numbers.** The percentages (27% cheaper, 17 points worse) are properties of the simulator's profiles, and
the stand-in judge reaches kappa 1.0 because it is rule-based. Say so before a learner asks. What transfers is the method.
