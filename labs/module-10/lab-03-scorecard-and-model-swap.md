# Lab 03 — Scorecard and a model swap

| | |
| --- | --- |
| **Level** | Intermediate → Advanced |
| **Duration** | ~25 minutes |
| **Covers** | H1 (the use case, decided) · H2 (a scorecard for the current system and one model swap) · H3 (Solution Build: the baseline scorecard) |
| **Guide sections** | §4.5 · §6.4 · §8.4 · §8.6 |
| **Notebook** | [`notebooks/lab-03-scorecard-and-model-swap.ipynb`](notebooks/lab-03-scorecard-and-model-swap.ipynb) · solution in [`solutions/`](solutions/lab-03-scorecard-and-model-swap.ipynb) |
| **You will need** | `golden.jsonl` and `evalkit/`. The judge is the rubric-v2 stand-in (the rubric you wrote in Lab 02, which `evalkit/judge.py` holds as `RUBRIC_V2`), or Gemini with `LAB_JUDGE=gemini`. Writes `outputs/*.jsonl` and `outputs/scorecard.md` (git-ignored). |

It is Friday afternoon. FinOps has asked to move the **Diagnostics** specialist to a cheaper model: the saving is on a
spreadsheet, the release is booked, and you hold the gate. This lab produces the decision a reviewer will accept: both
configurations on the **same cases**, with the **same judge**, repeated to average out noise, compared **pair by pair** per
specialist against a **margin you wrote down before you looked**, on the holdout as well as the dev set, and written up so
that someone else can reproduce it.

> **Instructor demo (4 minutes):** `python demo.py swap` (use `--margin 0.15` to show the margin argument live). See
> [`DEMO.md`](DEMO.md), Scene 4.

## Learning objectives

By the end of this lab you will be able to:

1. Run a baseline and a candidate on the same cases and judge, with repeats, and store both for later comparison.
2. Read a per-specialist scorecard: success with an interval, trajectory, routing, p50 and p95 latency, and cost per 1,000 tasks.
3. Write the gate decision as a non-inferiority test on a paired change, per specialist, and read which scope decided it.
4. Explain why the margin is fixed before the run and what widening it afterwards really means.
5. Gate on the holdout, not only on the set you tuned on.
6. Write a scorecard that records the golden-set hash, the configurations, the judge and its calibration, so the result is reproducible.

---

```mermaid
flowchart TB
    BASE["Baseline run<br/>Diagnostics = current model"] --> PAIR["Pair by case,<br/>average repeats"]
    CAND["Candidate run<br/>Diagnostics = cheaper model"] --> PAIR
    PAIR --> BOOT["Paired bootstrap,<br/>per scope: ALL + each specialist"]
    BOOT --> RULE{"Lower bound ≥ −margin<br/>in EVERY scope?<br/>p95 within budget?"}
    RULE -->|yes| SHIP["May ship,<br/>saving recorded"]
    RULE -->|no| HOLD["Hold: name the<br/>scopes that failed"]

    style BASE fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style CAND fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style PAIR fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style BOOT fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style RULE fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style SHIP fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
    style HOLD fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
```

## Part 1 — Run the baseline and the candidate (6 min)

Both runs use the same 41 cases, three repeats each, the same judge and rubric, in the same session. The offline system is the
simulator's `baseline` and `cheap` profiles: the `cheap` profile degrades only the cases that **consult Diagnostics**, and
charges only that share of the tokens at the cheaper price. A live run changes one environment variable instead
(`DIAGNOSTICS_MODEL`), through `python run_eval.py --system m09`.

```python
# (notebook)
REPEATS = 3
judge = make_judge(RUBRIC_V2, offline=judge_mode() == "standin")
baseline = runner.judge_records(runner.evaluate(cases, runner.simulated("baseline"), "baseline", REPEATS), cases, judge)
candidate = runner.judge_records(runner.evaluate(cases, runner.simulated("cheap"), "candidate", REPEATS), cases, judge)
```

**Expected** (seeded, so repeatable offline):

```text
123 baseline runs, 123 candidate runs; golden 81d703a32c39
```

> **Common trap:** comparing today's candidate with last month's baseline file. The service, the tools and the judge all moved
> in between. Run both in the same session on the same cases. The same applies to the judge: change the rubric or the judge
> model between the two runs and the comparison is void.

## Part 2 — The scorecard, per specialist (5 min)

*Success* is the deterministic outcome passed **and** the judge passed (guide §4.1). The interval is over **cases**, so the
repeats do not inflate the sample.

**Representative output** (the simulator is seeded; the structure, not the values, carries over to Gemini):

```text
group          n  success       95% CI  traj  route   p50   p95    $/1k  baseline
diagnostics   14     0.93   0.69-0.99   0.95   1.00   3.6   6.0    5.09
triage         9     0.85   0.53-0.97   0.85   0.85   2.1   5.4    2.21
change_risk    8     0.96   0.62-1.00   1.00   1.00   3.6   5.3    4.36
knowledge     10     0.93   0.63-0.99   0.97   0.93   3.0   5.3    4.46
ALL           41     0.92   0.80-0.97   0.94   0.95   3.2   5.4    4.16

group          n  success       95% CI  traj  route   p50   p95    $/1k  candidate
diagnostics   14     0.76   0.50-0.91   0.93   0.95   3.1   5.0    2.55
triage         9     0.85   0.53-0.97   0.85   0.85   1.9   2.5    1.71
change_risk    8     0.96   0.62-1.00   1.00   1.00   3.3   4.5    3.91
knowledge     10     0.93   0.63-0.99   0.97   0.93   3.0   5.3    4.20
ALL           41     0.86   0.73-0.94   0.93   0.93   3.0   5.0    3.03
```

| What the rows say | Reading |
| ----------------- | ------- |
| `ALL` fell from 0.92 to 0.86 | A six-point dip that someone will call "within noise" |
| `diagnostics` fell from 0.93 to 0.76 | The whole drop lives here |
| `knowledge` and `change_risk` did not move | The swap did not touch them, and the same seeds mean the same runs |
| Cost per 1,000 tasks fell from $4.16 to $3.03; p95 from 5.4 s to 5.0 s | Cheaper **and** faster: the temptation to ship |
| The intervals on every row overlap | With 14 cases a pass rate has a wide interval. That is why the comparison is **paired**, next |

## Part 3 — The paired change and the gate (6 min)

The question is *may we swap, given a loss we can tolerate?* That is a **non-inferiority** test, not a hunt for a significant
difference. Pair the runs by case so that difficulty cancels, bootstrap the change in each scope, and require the interval's
lower bound to stay above `-margin`. **Decide the margin first and write it in the ticket.**

```python
# (notebook) your task: the decision record
MARGIN = 0.05   # decided before the run

def decide(baseline: list[dict], candidate: list[dict], margin: float = MARGIN) -> dict:
    problems = scorecard.gate(baseline, candidate, margin=margin)
    b, c = scorecard.scorecard(baseline)["ALL"], scorecard.scorecard(candidate)["ALL"]
    return {"ship": not problems, "problems": problems, "margin": margin,
            "success_delta": c["success"] - b["success"], "saving_pct": 100 * (1 - c["cost_per_1k"] / b["cost_per_1k"]),
            "p95_ratio": c["p95_s"] / b["p95_s"]}
```

**Representative output:**

```text
group          n  Δ success      95% interval  verdict (margin -0.05)
ALL           41     -0.057   -0.106..-0.016   HOLD
change_risk    8     +0.000   +0.000..+0.000   ok
diagnostics   14     -0.167   -0.262..-0.048   HOLD
knowledge     10     +0.000   +0.000..+0.000   ok
triage         9     +0.000   +0.000..+0.000   ok

ship: False · success -0.057 · saving 27% · p95 ratio 0.92
 - ALL: success -0.057 (95% lower bound -0.106 < -0.05)
 - diagnostics: success -0.167 (95% lower bound -0.262 < -0.05)
```

Read it as a reviewer would. The cheaper model is 27% cheaper and a little faster. Overall success fell about six points.
The scorecard **attributes the whole loss to Diagnostics**: the other three specialists are unchanged. The gate says hold, and
says why. A team that looked only at `ALL`, or only at cost, would have shipped a Diagnostics specialist that fails about a
sixth more of its cases.

**Expected** (the check cell): `✅ the gate holds the swap and says where`.

> **Common trap:** reading a verdict into a small group. A specialist with eight cases has a wide interval, and an
> unchanged one can still look "HOLD" if you compare two independent runs. That is why the candidate's untouched cases reuse the
> baseline's draws here, and why a real swap must be run in one session on one set: pairing removes difficulty, not noise.

## Part 4 — The margin, and the holdout (4 min)

Suppose the release is booked and the gate says hold. The cheap move is to widen the margin until it passes. See how far you
would have to go:

```python
# (notebook)
for margin in (0.05, 0.10, 0.15, 0.30):
    problems = scorecard.gate(baseline, candidate, margin=margin)
```

**Expected:**

```text
margin -0.05: HOLD  ['ALL', 'diagnostics']
margin -0.10: HOLD  ['ALL', 'diagnostics']
margin -0.15: HOLD  ['diagnostics']
margin -0.30: SHIP  []
dev      (29 cases): HOLD  ['ALL', 'diagnostics']
holdout  (12 cases): HOLD  ['ALL', 'diagnostics']
```

At −0.15 the **overall** row passes while Diagnostics does not: that is exactly the swap an average hides. To ship it you must
write **−0.30** in the ticket: "we accept a 30-point drop in Diagnostics success". Nobody signs that, and that is the point:
the margin written first is what stops a decision becoming a negotiation.

The second half is the **holdout**. Tune the cheaper model's prompt on `dev` (that is what `dev` is for); decide on
`holdout`, which you run only at decision time. Here both hold, so the failure is not an artefact of one split.

| Rule | Why |
| ---- | --- |
| The margin is chosen **before** the run and written in the ticket | Otherwise the result picks the margin |
| Every scope clears it, not only `ALL` | Aggregates hide per-specialist regressions |
| p95 latency has its own budget | Users feel the tail; a cheaper model can be slower at the 95th percentile |
| `holdout` decides, `dev` fixes | A set you tuned against stops predicting production |

```mermaid
stateDiagram-v2
    [*] --> Candidate: swap proposed
    Candidate --> DevRun: run on dev
    DevRun --> Fix: gate says hold
    Fix --> DevRun: fix the prompt,<br/>add failing cases
    DevRun --> HoldoutRun: dev looks fine
    HoldoutRun --> Ship: gate clears every scope
    HoldoutRun --> Fix: gate says hold
    Ship --> [*]
```

**Expected** (the check cell): `✅ the margin is a decision, not a parameter to tune`.

## Part 5 — Write the scorecard (4 min)

The scorecard is the Solution Build's artefact. Write the **recommendation** yourself, naming the scope that decided it, the
trade and the next step with an owner; `report.render_scorecard` adds the tables, the golden-set hash, the code revision, the
date and the judge's calibration.

```python
# (notebook)
text = report.render_scorecard(baseline, candidate, meta, decision["problems"], recommendation, MARGIN)
(MODULE / "outputs" / "scorecard.md").write_text(text, encoding="utf-8")
```

**Representative output** (the head of `outputs/scorecard.md`):

```text
# Scorecard: Diagnostics model swap

| Item | Value |
| ---- | ----- |
| Golden set | `golden.jsonl` · hash `81d703a32c39` · 41 cases (29 dev / 12 holdout) |
| Code revision | `672be6c` |
| Date | 2026-12-02 |
| Baseline configuration | Diagnostics on the current model (simulator profile `baseline`; ...) |
| Candidate configuration | Diagnostics on the cheaper model (simulator profile `cheap`) |
| Judge and rubric | offline stand-in, rubric v2 (3 criteria) |
| Judge calibration | fresh 20: kappa 1.00, catches 1.00 (stand-in; see Lab 02) |
| Repeats per case | 3 |
| Margin (chosen before the run) | -0.05 |
```

A good recommendation is specific. For example:

> Hold the swap. The cheaper model saves about a quarter of the cost per 1,000 tasks but loses about 17 points of success on the
> Diagnostics cases, and the gate fails on the holdout too. Keep the current model for Diagnostics; add the failing cases to the
> golden set, fix the cheaper model's prompt on dev, and re-run the gate on holdout. Owner: the Diagnostics specialist's maintainer.

**Expected** (the check cell): `✅ outputs/scorecard.md written`. The cell requires the hash, the margin and the judge in the
file, and a recommendation of at least 20 words that names Diagnostics.

Keep it with the release it describes (`git add -f outputs/scorecard.md`), and copy `templates/swap-decision-record.md` into
the ticket. Module 13 runs this same comparison as the CI evaluation gate: a prompt change that regresses a specialist fails the
build, with the table above as the failure message.

> **Production baseline:** every scorecard records the golden-set hash, the code revision, the model ID per role, the prompt
> version, the number of repeats, the judge model and its calibration, and the date. A number without these cannot be
> reproduced and will not survive its first dispute.

---

## Checkpoint questions

<details>
<summary>1. The overall success fell six points and the gate held. Which row decided it, and what would a team that read only `ALL` have shipped?</summary>

The `diagnostics` row decided it: −0.167 with a lower bound of −0.262. A team reading only `ALL` (or only cost and latency)
would have shipped a Diagnostics specialist that fails about a sixth more of its cases, because the other three specialists
diluted the drop in the average.
</details>

<details>
<summary>2. Why is the comparison paired by case rather than two independent pass rates?</summary>

Case difficulty is the largest source of variation between cases, and it is the same in both runs. Pairing takes the
per-case difference, so the difficulty cancels and a real regression is detectable with far fewer cases. Independent rates
with 14 cases per group would overlap and tell you nothing.
</details>

<details>
<summary>3. A colleague proposes widening the margin to −0.30 "because the saving is large". What do you say?</summary>

That the margin is a statement of the loss we accept, fixed before the result, and −0.30 means accepting a 30-point drop in
Diagnostics success. If the business really accepts that, it is a decision with a named owner, not a parameter changed to get
a green gate. Otherwise fix the cheaper model's prompt and re-run.
</details>

<details>
<summary>4. Why gate on the holdout when the dev run already held the swap?</summary>

You fix and tune against `dev`, so its score is optimistic once you have iterated. The holdout is run only at decision time,
so it is the number that predicts production. Here both held. Had dev cleared the swap while the holdout held it, you would suspect
you had tuned to dev.
</details>

<details>
<summary>5. The candidate is held by quality but wins on cost and p95. Name two things you would do next, in production.</summary>

Add the failing Diagnostics cases to the golden set (so the regression stays visible), and try the cheaper model on only the
easy tier or behind a router that keeps hard cases on the stronger model, then re-run the gate on the holdout. Also record the
decision, margin and owner in the ticket (`templates/swap-decision-record.md`).
</details>

<details>
<summary>6. What does the scorecard need to record so that someone else can reproduce your number?</summary>

The golden-set file and hash, the code revision, the configuration per role (model IDs, prompt versions), the judge model,
rubric version and calibration result, the repeats, the margin and the date. Without them, a disagreement about the number
cannot be settled.
</details>

---

## Clean up

Keep `outputs/scorecard.md` and `outputs/baseline.judged.jsonl` (`git add -f`): they are the baseline scorecard, the Solution
Build for this module. Delete the other `outputs/*.jsonl` files when you finish.

**Next module:** *Module 11 — Security, Guardrails & Governance*. The nine adversarial cases in this golden set become the seed
of a red-team suite, and a guardrail is accepted the way the cheaper model was held: by re-running this harness and showing that
quality held.
