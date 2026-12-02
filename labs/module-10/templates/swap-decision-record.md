# Model swap decision record

| | |
| --- | --- |
| **Change** | Move the ______ specialist from ______ to ______ |
| **Requested by · reason** | (for example, FinOps: cost per 1,000 tasks) |
| **Decision owner** | |
| **Date** | |

## Decided before the run (do not edit afterwards)

| Item | Value |
| ---- | ----- |
| Margin: the largest drop in success we accept, per scope | -____ |
| Scopes that must each clear the margin | ALL and every specialist |
| Latency budget | p95 no more than ____× baseline |
| Golden set and hash | |
| Judge, rubric version, calibration result | |
| Repeats per case | |
| Which split decides | holdout (dev is for fixing the candidate) |

## Result

| Scope | Baseline | Candidate | Paired change (95% interval) | Clears margin? |
| ----- | -------- | --------- | ---------------------------- | -------------- |
| ALL | | | | |
| diagnostics | | | | |
| change_risk | | | | |
| knowledge | | | | |
| triage | | | | |

Cost per 1,000 tasks: ______ → ______ · p95 latency: ______ → ______

## Decision

- [ ] Ship · [ ] Hold · [ ] Ship for a subset (name it): ______

Reason, in two sentences, naming the scope that decided it:

Follow-up (a case added to the golden set, a prompt to fix, a re-run date):
