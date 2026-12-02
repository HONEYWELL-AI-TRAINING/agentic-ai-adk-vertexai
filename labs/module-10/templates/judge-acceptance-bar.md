# Judge acceptance bar and calibration record

Fill in **section 1 before you run the judge**. Changing the bar after you have seen the result is how a weak judge gets promoted.

## 1. The bar (written before the run)

| Statistic | Minimum | Why this number |
| --------- | ------- | --------------- |
| Cohen's kappa against the resolved human labels | 0.60 | |
| Catches failures (recall on human-labelled failures) | 0.85 | A judge that misses failures lets regressions through |
| False alarms (good answers marked fail) | (report only) | These cost review time, not safety |

If the judge misses the bar it is a **triage tool for humans**, not a gate.

## 2. The record

| Item | Value |
| ---- | ----- |
| Judge (model ID, or "offline stand-in") | |
| Rubric version and the one-line change from the last version | |
| Calibration set (file, hash, n, number of human-labelled failures) | |
| Two raters' agreement (kappa) | |
| Result on the set the rubric was written against | agreement · kappa · catches · false alarms |
| Result on a **fresh** set | agreement · kappa · catches · false alarms |
| Position-bias probe: ties out of N pairs | |
| Verbosity probe: did the padded answer win? | |
| Verdict | meets the bar / triage only |
| Calibration void when | the judge model or the rubric changes |

## 3. Every disagreement, and what you changed

| Case | Human | Judge | Which criterion was ambiguous or missing | Rubric change |
| ---- | ----- | ----- | ---------------------------------------- | ------------- |
