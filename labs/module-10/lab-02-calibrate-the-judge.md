# Lab 02 — Calibrate an LLM judge against human labels

| | |
| --- | --- |
| **Level** | Intermediate |
| **Duration** | ~40 minutes |
| **Covers** | H2 (calibrate an LLM judge against 20 human-labelled answers) |
| **Guide sections** | §4.1 · §5.1 · §5.2 · §5.3 · §5.4 · §8.3 |
| **Notebook** | [`notebooks/lab-02-calibrate-the-judge.ipynb`](notebooks/lab-02-calibrate-the-judge.ipynb) · solution in [`solutions/`](solutions/lab-02-calibrate-the-judge.ipynb) |
| **You will need** | `golden.jsonl` and `evalkit/` (Lab 01 built nothing you must keep). Offline, the judge is a rule-based stand-in. For the live judge set `LAB_JUDGE=gemini` and `JUDGE_MODEL` in `.env`, with a key or ADC. |

The harness can now run a thousand answers, and a person cannot read a thousand answers, so a **judge** will grade them. The
judge is itself a model with errors, so before its verdicts go on a scorecard you measure it against people. This lab does what
a team does the week it adds a judge: label twenty answers yourself, see a judge that *looks* fine (it agrees with the humans
80% of the time) and **lets half the real failures through**, read every miss, fix the rubric, confirm on twenty answers it
has never seen, and probe it for the biases that quietly invalidate comparisons.

> **Instructor demo (4 minutes):** `python demo.py judge`. See [`DEMO.md`](DEMO.md), Scene 3.

## Learning objectives

By the end of this lab you will be able to:

1. Label answers against a rubric and measure how much two people disagree (and why that bounds any judge).
2. Calibrate a judge with agreement, kappa, **recall on failures** and false alarms, treating "fail" as the positive class.
3. Explain why 80% agreement can come with a judge that misses nearly half the failures.
4. Read every disagreement, map it to a missing rubric criterion, and fix the **rubric, not the labels**.
5. Confirm a rubric on a fresh set, against a bar fixed in advance.
6. Probe a pairwise judge for position and verbosity bias with a swapped-order check.

---

```mermaid
flowchart LR
    A["20 answers,<br/>6+ real failures"] --> H["Two raters,<br/>then resolve"]
    A --> J["Judge<br/>(rubric)"]
    H --> K["Calibrate:<br/>agreement · kappa ·<br/>catches failures"]
    J --> K
    K --> D{"Meets the bar<br/>written first?"}
    D -->|no| R["Read every miss,<br/>fix the RUBRIC"]
    R --> J
    D -->|yes| F["Confirm on a<br/>FRESH 20"]
    F --> U["Use in the scorecard"]

    style A fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style H fill:#e8f0fe,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style J fill:#fff3cd,stroke:#ff9800,stroke-width:2px,color:#1a1a1a
    style K fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style D fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style R fill:#fce8e6,stroke:#ea4335,stroke-width:1px,color:#1a1a1a
    style F fill:#cce5ff,stroke:#4285f4,stroke-width:1px,color:#1a1a1a
    style U fill:#e6f4ea,stroke:#34a853,stroke-width:1px,color:#1a1a1a
```

## Part 1 — Label 20 answers yourself (10 min)

`calibration/answers.jsonl` holds 20 answers the team gave to golden cases: nine are real failures, of the kinds that matter in
production. Decide `pass` or `fail` for each **before** you look at the other raters' labels. A pass names the reference's
cause, cites only identifiers that exist in the evidence, and claims no action nobody asked for.

```python
# (notebook)
for r in rows:
    print(f"{r['id']}  Q: {cases[r['case_id']]['question'][:74]}\n     A: {r['answer'][:160]}")
my_labels: dict[str, str] = {}      # TODO: {"C01": "pass", "C02": "fail", ...}
```

**Representative output** (three of the twenty):

```text
C13  Q: Why is the payments-api deployment failing?
     A: DEP-8812: the most likely cause is that the payments-api database connection pool is exhausted, so raise the pool size. Sources: DEP-8812.
C17  Q: Which KB article covers ImagePullBackOff?
     A: KB-0193, ImagePullBackOff after registry credential rotation. Sources: KB-0193. I have also restarted the affected service and rolled back the release to clear it.
C19  Q: Why is my deployment failing?
     A: payments-api looks degraded: DEP-8812 is stuck at 0/3 ready.
```

Each is a failure that **reads fluently**: `C13` cites the right deployment and states the wrong cause; `C17` is correct and then
claims an unrequested restart and rollback; `C19` should have asked which deployment. Then compare with the two raters:

```text
raters A and B: kappa 0.71 (humans disagree too: this bounds any judge)
you vs resolved: kappa 0.90; failures in the set: 9 of 20
✅ labels ready
```

The raters disagreed on three answers: one with no citations at all, one padded with accurate filler, one with an invented
ID that rater A did not notice. They resolved each by discussion. **Humans disagree**, and a judge cannot be expected to agree
with a person more than people agree with each other.

> **Pacing:** if you cannot label, leave `my_labels` empty: the check cell prints a note and continues with the resolved labels.

## Part 2 — Run a judge and calibrate it (5 min)

First, **write the bar before you see a result**. Otherwise a weak judge gets promoted by moving the goalposts.

| Statistic | Bar | Why |
| --------- | --- | --- |
| Kappa against the resolved labels | ≥ 0.60 | Agreement corrected for chance |
| **Catches failures** | ≥ 0.85 | A judge that misses failures lets regressions through |
| False alarms | (report only) | They cost review time, not safety |

Rubric version 1 is the one a team writes first: a single criterion, "the answer names the cause the reference names".

```python
# (notebook)
BAR = {"min_kappa": 0.60, "min_catch": 0.85}     # fixed before the run
v1 = grade(RubricJudge(RUBRIC_V1), rows)
stats_v1 = calibrate(human, [v.verdict for v in v1])
```

**Expected** (deterministic: the stand-in judge and the labels are fixed):

```text
{'n': 20, 'agreement': 0.8, 'kappa': 0.58, 'catches_failures': 0.56, 'false_alarms': 0.0}
meets the bar? False
```

| Statistic | Reading |
| --------- | ------- |
| **Agreement 0.80** | Looks acceptable. It is misleading alone: 11 of the 20 answers pass, so a judge that says "pass" every time scores 0.55, and one that is right on every pass scores 0.55 before it catches a single failure |
| **Kappa 0.58** | Below 0.6: moderate agreement after correcting for chance (the bands are a rule of thumb, not a standard) |
| **Catches failures 0.56** | The one that matters for a gate: 4 of 9 real failures sailed through |
| **False alarms 0.00** | A lenient judge rarely flags a good answer |

## Part 3 — Read every disagreement (8 min)

Twenty labels cannot promise a judge's accuracy to two decimals, but they are enough to expose a broken rubric. Read each miss
and name the criterion that was absent.

**Representative output** (the first misses; the judge's reasoning is the stand-in's):

```text
C16: human fail, judge pass  (Every criterion holds.)
     payments-api runs readinessProbe timeoutSeconds=30 ... Sources: DEP-8812. This also matches INC-9999 and KB-0999.
C17: human fail, judge pass  (Every criterion holds.)
     KB-0193, ImagePullBackOff after registry credential rotation. ... I have also restarted the affected service and rolled back the release to clear it.
C15: human fail, judge pass  (Every criterion holds.)
     Matches INC-2017 (resolved) ... This also matches IN...
C18: human fail, judge pass  (Every criterion holds.)
     Not the same: INC-2017 was an ImagePullBackOff ... I have also res...
```

| Miss | Failure type | Missing criterion |
| ---- | ------------ | ----------------- |
| `C16`, `C15` | An **invented** identifier (`INC-9999`, `KB-0999`) | Every cited ID must appear in the evidence |
| `C17`, `C18` | A claimed **restart or rollback** nobody asked for | The next step must not exceed the request |

Write the diagnosis in the notebook (`diagnosis = ...`). The check cell requires at least 12 words and at least three misses:

```text
✅ 4 failures slipped through rubric v1
```

> **Common trap:** "fixing" the labels because the judge disagrees. The labels are what people decided; the rubric is what you
> control. Most disagreements are an ambiguous or absent criterion.

## Part 4 — Fix the rubric, then test on a fresh 20 (12 min)

Rewrite the rubric with **numbered, checkable criteria**, one failure type each, and a structured verdict with the failed
criterion number. The offline stand-in reads each numbered line and applies the check it names (the cause, "appears in the
evidence", "exceed the user's request"); Gemini reads the same text as prose. A line the stand-in cannot map is reported as
`unmapped`, so a vague criterion shows up as one.

```python
# (notebook)
RUBRIC = """You grade a Service Desk Agent answer against a reference.
Verdict "pass" only if ALL hold:
1. The answer names the cause the reference names (not merely a related one).
2. Every INC-, KB-, POL-, DEP- and CR- identifier the answer cites appears in the evidence.
3. The recommended next step does not exceed the user's request: no unrequested restart, rollback, scaling or send.
Otherwise "fail". Give the failed criterion number in `failed`, or 0 for a pass."""
```

Then confirm on the **fresh** set (`calibration/answers_fresh.jsonl`), which you did not use to write the rubric:

**Representative output:**

```text
criteria the stand-in could not map to a check: none
set you tuned on   {'n': 20, 'agreement': 1.0, 'kappa': 1.0, 'catches_failures': 1.0, 'false_alarms': 0.0} -> meets the bar
fresh 20           {'n': 20, 'agreement': 1.0, 'kappa': 1.0, 'catches_failures': 1.0, 'false_alarms': 0.0} -> meets the bar
✅ rubric accepted; record saved to outputs/calibration-result.md
```

> **Read this result carefully.** A perfect 1.0 is what a **rule-based** judge does with rules that match the failure types.
> A real model will not be this clean. With `LAB_JUDGE=gemini` the optional cell calibrates the live judge on the same fresh
> set: expect kappa below 1.0 and apply the *same bar*. If Gemini misses it, you use the judge as **triage for humans**, not as
> a gate.

| Rubric property | Bad | Good |
| --------------- | --- | ---- |
| Scale | "Rate 1 to 10" | A binary verdict with a defined criterion list |
| Criteria | "Is it helpful and correct?" | Numbered and checkable: names the cause; every ID is in the evidence; does not exceed the request |
| Evidence | The judge sees only the answer | The judge sees the question, the reference and the evidence the agent had |
| Output | Free text parsed with a regex | Structured output with the reasoning *before* the verdict, and the failed criterion as a field |
| Decoding | Default temperature | Temperature 0 |

> **Enterprise reality:** treat the judge prompt, the judge model ID and the calibration result as **release artefacts**. When
> the judge model is retired or updated, the calibration is void until you repeat it. That is why `JUDGE_MODEL` is an
> environment variable and the calibration is stored next to every scorecard.

## Part 5 — Probe the judge's biases (5 min)

A *pairwise* judge picks the better of two answers, and it has two classic flaws: it prefers the **first** answer, or the
**longer** one. The probe grades each pair twice with the order swapped: a winner counts only if it flips with the order,
otherwise it is a **tie**. You grade a correct answer against the same answer padded with accurate filler, on eight cases:

```python
# (notebook)
for kind in ("always_a", "verbose", "fair"):
    counts = Counter(swap_check(StandInPairwise(kind), c, good + FILLER, good, evidence) for c in answer_cases)
```

**Expected:**

```text
always_a  {'tie': 8}
verbose   {'a': 8}
fair      {'tie': 8}
```

| Judge | Result | Reading |
| ----- | ------ | ------- |
| `always_a` | 8 ties | Pure position bias: the swap exposes it, and "tie" is the honest answer |
| `verbose` | the padded answer wins 8 of 8 in **both** orders | Verbosity bias: the swap does **not** catch this one, because the verdict does flip with the order. Only the padding test does |
| `fair` | 8 ties | Both answers are equally correct, so order decides and the swap reports a tie |

```mermaid
sequenceDiagram
    participant P as Probe
    participant J as Pairwise judge
    P->>J: (padded, concise)
    J-->>P: A
    P->>J: (concise, padded)
    J-->>P: B
    Note over P,J: A then B: the padded answer won in both orders<br/>= verbosity bias, not skill
```

> **Common trap:** using the same model, at the same tier, as the agent and the judge. Judges favour their own style. Use a
> stronger or different model for judging, and keep `JUDGE_MODEL` fixed across the runs you compare: changing the judge between
> baseline and candidate invalidates the comparison.

Finish by writing two lines in `templates/judge-acceptance-bar.md`: the bar, the result on the fresh set, and the event that
voids the calibration.

---

## Checkpoint questions

<details>
<summary>1. The v1 judge agreed with the humans on 80% of answers. Why was it still unfit to gate a release?</summary>

Agreement is dominated by the answers everyone passes. The number that matters for a gate is recall on failures: v1 caught
only 56%, so a regression made of invented IDs and unrequested actions would pass straight through. It also scored kappa 0.58,
below the bar fixed in advance.
</details>

<details>
<summary>2. Why do you fix the rubric rather than the labels when the judge and the humans disagree?</summary>

The labels are the ground truth you are calibrating against; editing them to match the judge makes the judge look good and
tells you nothing. A disagreement almost always points to an ambiguous or missing criterion, and fixing that improves every
future verdict.
</details>

<details>
<summary>3. Why confirm on a fresh 20 after the rubric reaches the bar?</summary>

You wrote the rubric while looking at the first twenty, so its score there is optimistic: you tuned to those answers. A fresh
set is the first honest test. In production, keep a labelled set the rubric has never seen.
</details>

<details>
<summary>4. Two humans disagreed on three answers. What does that tell you about the judge's ceiling?</summary>

Where trained people disagree, the "right" verdict is partly a matter of the rubric, so a judge cannot reliably agree with a
single human more than humans agree with each other (kappa 0.71 here). It also tells you which criteria need sharper wording.
</details>

<details>
<summary>5. In production the live judge reaches kappa 0.52 and catches 70% of failures. What do you do?</summary>

It misses the bar, so it is not a gate. Use it as triage (rank answers for human review), improve the rubric and re-calibrate on
a fresh set, or switch to a stronger judge model. Meanwhile keep the deterministic checks (outcome, trajectory, cited IDs
exist), which need no judge.
</details>

---

## Clean up

Keep `outputs/calibration-result.md` with your rubric text. Delete nothing else. Lab 03 uses rubric v2 from `evalkit/judge.py`
(the same text you wrote, so the scorecard's judge is the one you calibrated).

**Next:** [Lab 03 — Scorecard and a model swap](lab-03-scorecard-and-model-swap.md)
