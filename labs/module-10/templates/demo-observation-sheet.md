# Module 10 demo: observation sheet

Fill in while the trainer runs `python demo.py show` (a second of compute, ten minutes with talk).

| Scene | What happened | Your reading | The metric that showed it |
| ----- | ------------- | ------------ | ------------------------- |
| 1 · cases | The set has ___ cases; ___ % adversarial; one case was forced into dev because ______ | | tier mix · leakage check |
| 2 · flaky | The same case passed ___ of 5 runs. One run gave the right answer but ______ | | repeats · trajectory |
| 3 · judge | Rubric v1: agreement ___, caught ___ of the failures. Rubric v2 added criteria ___ and ___ | | kappa · catches failures |
| 3 · bias | A judge that always says "A" returned ______ ties; the verbose judge picked ______ | | `swap_check` |
| 4 · swap | The cheaper model saved ___ % of cost and lost ___ points of success, all of it in ______ | | paired change per specialist |
| 4 · gate | The gate said ______ because ______ | | non-inferiority margin |

**One question for the room:** the overall success only fell about 6 points. Who would have shipped it, and what would have broken?
