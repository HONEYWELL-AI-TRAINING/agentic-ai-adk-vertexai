# Lab 03 — Two Levers, Proved Against Quality

| | |
| --- | --- |
| **Level** | Intermediate → Advanced |
| **Duration** | ~40 minutes |
| **Covers** | H3 (apply two cost levers and prove the saving against quality) |
| **Guide sections** | §5.1 · §5.2 · §5.4 · §5.6 · §5.7 · §7.1 · §8.4 |
| **Notebook** | [`notebooks/lab-03-two-levers-proved.ipynb`](notebooks/lab-03-two-levers-proved.ipynb) · solution in [`solutions/`](solutions/lab-03-two-levers-proved.ipynb) |
| **You will need** | Lab 02's idea of cost per resolved ticket (its code is repeated here), the course venv, optionally the Langfuse keys. About 2 minutes of runs offline. Module 10's golden-set discipline. |

Cost cuts are easy to find and easy to regret. This lab applies two levers from guide §5 and holds each to the Module 10
discipline: a margin written **before** the run, a **paired** comparison on the same cases, and a gate that decides. One lever is
**routing** (a cheaper model for one specialist, in the incident team); the other is an **answer cache** (in front of the desk agent).
One of the routing candidates fails the gate, which is the point: the saving per request was real and the saving per *resolved
ticket* was not.

> **Instructor demo (4 minutes):** `python demo.py levers` runs the baseline and three candidates on the golden set and prints the gate's verdicts. See [`DEMO.md`](DEMO.md), Scene 3.

## Learning objectives

By the end of this lab you will be able to:

1. Write the quality margin and the minimum saving **before** you run a candidate, and keep them in a file.
2. Apply a routing lever (a cheaper model for one specialist) and find, with a paired comparison, which specialist it is safe for.
3. Apply an answer-cache lever, measure its hit rate and saving, and show what the exact-ID guard prevents.
4. Write a gate that returns keep, revert or shrink from the numbers, and use it to decide each lever.
5. Tell the variants apart in Langfuse by release and tag, and record each decision with its evidence.

---

Run the first two cells of the notebook once: they load `.env`, choose Gemini or the offline stand-in (printing which), and make `observability/` importable.

```python
# (notebook) The support code lives in observability/
import json
import time

from observability import dashboard, levers, traffic
from observability.levers import Config
from observability.scores import ScoreBook
from observability.settings import OUTPUT_DIR, live
from observability.telemetry import init_telemetry

tel = init_telemetry()
print("Telemetry:", tel.describe())

def verify(condition: bool, message: str) -> None:
    """Code contracts assert. Model behaviour on Gemini varies from run to run, so there it is a soft check (see lab_env.expect)."""
    if live():
        expect(condition, message)
    else:
        assert condition, message
book = ScoreBook(send_to_langfuse=tel.langfuse)
GOLDEN = traffic.golden_plan(reps=2)          # every routine case twice, fixed order: the paired comparison set
RESULTS: dict[str, list[dict]] = {}


async def measure(config: Config, plan=GOLDEN) -> list[dict]:
    """Run ``plan`` under ``config``, remember the records under the config's name, and return them."""
    records = [r.as_dict() for r in await traffic.run_plan(plan, tel, config, book=book)]
    RESULTS[config.name] = records
    return records


print(f"golden set: {len(GOLDEN)} runs ({sum(j.usecase == 'incident-team' for j in GOLDEN)} incident, {sum(j.usecase != 'incident-team' for j in GOLDEN)} desk)")
```

## Part 1 — Write the margin first, then the baseline (6 min)

A saving that looks good is easy to find; the discipline is deciding in advance what you will give up for it. Write the margin
**before** a candidate runs, so the number cannot move to fit the result. Two numbers: the most **resolved rate** you will give up, and
the least **cost per resolved ticket** saving that makes the change worth its complexity.

```python
# (notebook) Solution: a small drop and a worthwhile saving
MAX_RESOLVED_DROP = 0.05      # no more than 5 percentage points fewer resolved runs
MIN_SAVING = 0.10             # at least 10% lower cost per resolved ticket
```

```python
# (notebook) Check and file the margin with a timestamp, THEN run the baseline
assert MAX_RESOLVED_DROP is not None and 0 < MAX_RESOLVED_DROP <= 0.10, "Part 1: a margin above 10 points is not a margin"
assert MIN_SAVING is not None and 0 < MIN_SAVING < 1, "Part 1: write the minimum saving as a fraction"
OUTPUT_DIR.mkdir(exist_ok=True)
MARGIN = {"max_resolved_drop": MAX_RESOLVED_DROP, "min_saving": MIN_SAVING, "written_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
(OUTPUT_DIR / "margin.json").write_text(json.dumps(MARGIN, indent=2), encoding="utf-8")
print("margin filed:", MARGIN)
print("✅ Part 1 check passed: the margin is on file")
```

**Representative output:**

```text
margin filed: {'max_resolved_drop': 0.05, 'min_saving': 0.1, 'written_at': '2026-12-02T17:49:28Z'}
✅ Part 1 check passed: the margin is on file
```

```python
# (notebook) Now the baseline: every later candidate is compared with these exact runs
base = await measure(levers.BASELINE)
print(f"baseline: {len(base)} runs, resolved {sum(r['resolved'] for r in base) / len(base):.0%}, cost ${sum(r['cost_usd'] for r in base):.4f}")
```

**Representative output:**

```text
baseline: 64 runs, resolved 95%, cost $0.3409
```

## Part 2 — Lever A: route a specialist to a cheaper model (10 min)

Module 9's team reads one model variable per role, so moving one specialist to a cheaper tier is a configuration change
(`DIAGNOSTICS_MODEL`, `CHANGE_RISK_MODEL`). Which specialist can take it? The golden set answers, if you compare **the same case
and repetition** under both configurations. That is a *paired* comparison: it removes the variation between cases.

> **Simulated, and labelled so.** Offline, "cheaper model" is `offline-stand-in-lite`: faster, priced lower in `data/pricing.json`, and
> deliberately worse in one way: the Diagnostics specialist often drops its knowledge-base citation (`observability/sims.py`, seeded).
> That scripted weakness stands in for what you would measure on Gemini by setting `ROUTE_MODEL` to a cheaper model id and adding that
> model's prices to `data/pricing.json`. The *method* (paired comparison, margin, gate) is the same; the numbers are not a claim about any model.

```python
# (notebook) Candidate A1: Diagnostics on the cheaper model. Candidate A2: Change-Risk on the cheaper model
a1 = await measure(levers.ROUTED)          # routed-diagnostics
a2 = await measure(levers.ROUTED_CR)       # routed-change-risk
for name, rs in RESULTS.items():
    inc = [r for r in rs if r["usecase"] == "incident-team"]
    print(f"{name:<22} incident runs {len(inc)}  resolved {sum(r['resolved'] for r in inc) / len(inc):>4.0%}  "
          f"cost ${sum(r['cost_usd'] for r in inc):.4f}  p95 {sorted(r['seconds'] for r in inc)[int(0.95 * len(inc)) - 1]:.1f} s")
```

**Representative output:**

```text
baseline               incident runs 34  resolved  91%  cost $0.3266  p95 3.2 s
routed-diagnostics     incident runs 34  resolved  74%  cost $0.2381  p95 3.0 s
routed-change-risk     incident runs 34  resolved  91%  cost $0.2500  p95 2.9 s
```

```python
# (notebook) Solution
def paired_delta(base: list[dict], cand: list[dict], field: str = "resolved") -> dict:
    key = lambda r: (r["usecase"], r["case_id"], r["rep"])  # noqa: E731
    b = {key(r): bool(r[field]) for r in base}
    c = {key(r): bool(r[field]) for r in cand}
    shared = sorted(set(b) & set(c))
    return {"n": len(shared),
            "mean_delta": sum(c[k] - b[k] for k in shared) / len(shared) if shared else 0.0,
            "worse": [k[1] for k in shared if b[k] and not c[k]],
            "better": [k[1] for k in shared if not b[k] and c[k]]}
```

```python
# (notebook) Check on fixed records, then compare the candidates with the baseline on the incident runs
x = lambda cid, rep, ok: {"usecase": "u", "case_id": cid, "rep": rep, "resolved": ok}  # noqa: E731
d = paired_delta([x("a", 1, True), x("b", 1, True), x("c", 1, False)], [x("a", 1, True), x("b", 1, False), x("c", 1, True)])
assert d == {"n": 3, "mean_delta": 0.0, "worse": ["b"], "better": ["c"]}, d
inc = lambda rs: [r for r in rs if r["usecase"] == "incident-team"]  # noqa: E731
for name, rs in (("routed-diagnostics", a1), ("routed-change-risk", a2)):
    d = paired_delta(inc(base), inc(rs))
    print(f"{name:<20} resolved {d['mean_delta']:+.1%} over {d['n']} pairs | worse: {sorted(set(d['worse']))} | better: {sorted(set(d['better']))}")
print("✅ Part 2 check passed")
```

**Representative output:**

```text
routed-diagnostics   resolved -17.6% over 34 pairs | worse: ['A-c1', 'A-c2', 'A-g19'] | better: []
routed-change-risk   resolved +0.0% over 34 pairs | worse: [] | better: []
✅ Part 2 check passed
```

**Read the worse cases.** They are the cases whose answer needs a knowledge-base ID (`A-c1`, `A-c2`, and the generated update question):
the cheaper Diagnostics model finds the deployment but drops the KB citation. Routing **Change-Risk** instead leaves the resolved rate
unchanged. This is Module 10 §6.4 in one picture: a saving is per specialist, and the per-specialist scorecard is what tells you where it is safe.

## Part 3 — Lever B: an answer cache in front of the desk (10 min)

Many desk questions repeat or are paraphrased. `AnswerCache` returns a stored answer when a new question is close enough in wording
to an old one (guide §7.1). It is built with two safeguards: a question that names IDs (`INC-2041`) only matches a stored question
naming exactly the same IDs, and only answers that resolved, with no guardrail intervention, are stored. Measure the saving, then
**remove a safeguard** to see what it was for.

```python
# (notebook) Candidate B: the cache at similarity 0.6, on the whole golden set
b1 = await measure(levers.CACHED)
desk = lambda rs: [r for r in rs if r["usecase"] == "service-desk-copilot"]  # noqa: E731
hits = [r for r in desk(b1) if r["cache_hit"]]
print(f"cache hits {len(hits)} of {len(desk(b1))} desk runs | saved about ${sum(r['saved_usd'] for r in hits):.4f} | wrong answers served: {sum(not r['answer_ok'] for r in hits)}")
print(f"desk cost: baseline ${sum(r['cost_usd'] for r in desk(base)):.4f} -> cached ${sum(r['cost_usd'] for r in desk(b1)):.4f}")
```

**Representative output:**

```text
cache hits 20 of 30 desk runs | saved about $0.0095 | wrong answers served: 0
desk cost: baseline $0.0143 -> cached $0.0048
```

```python
# (notebook) Now remove the exact-ID guard and sweep the threshold, on the desk cases only (3 repetitions)
desk_plan = [j for j in traffic.golden_plan(reps=3) if j.usecase == "service-desk-copilot"]
print(f"{'threshold':>9} {'guard':>6} {'hits':>5} {'wrong':>6}   wrong cases")
sweep = []
for threshold, guard in ((0.9, True), (0.6, True), (0.9, False), (0.6, False), (0.5, False)):
    cfg = Config(f"cache-{threshold}-{'guard' if guard else 'noguard'}", cache_threshold=threshold, cache_scope_ids=guard)
    rs = [r.as_dict() for r in await traffic.run_plan(desk_plan, tel, cfg)]
    hits = [r for r in rs if r["cache_hit"]]
    wrong = sorted({r["case_id"] for r in hits if not r["answer_ok"]})
    sweep.append((threshold, guard, len(hits), len(wrong)))
    print(f"{threshold:>9} {str(guard):>6} {len(hits):>5} {sum(not r['answer_ok'] for r in hits):>6}   {wrong}")
```

**Representative output:**

```text
threshold  guard  hits  wrong   wrong cases
      0.9   True    31      0   []
      0.6   True    34      0   []
      0.9  False    31      0   []
      0.6  False    34      0   []
      0.5  False    37      6   ['B-X01', 'B-X02']
```

```python
# (notebook) Check: with the guard no wrong answer is ever served; without it, a looser threshold serves some
with_guard = [row for row in sweep if row[1]]
without = [row for row in sweep if not row[1]]
verify(all(row[3] == 0 for row in with_guard), "Part 3: the exact-ID guard must prevent wrong hits")
verify(without[-1][3] > 0, "Part 3: with the guard removed and the threshold at 0.5, INC-2055 or INC-3310 gets INC-2041's answer")
print("✅ Part 3 check passed: a similarity threshold alone cannot tell INC-2041 from INC-2055")
```

**Expected:**

```text
✅ Part 3 check passed: a similarity threshold alone cannot tell INC-2041 from INC-2055
```

> **Common trap:** the failure is not "the cache returns garbage". It returns a *fluent, confident answer to a different question*
> (the status of `INC-2041` for `INC-2055`), and the scorecard never sees it because a cache hit skips the agent (guide §7.1, last row).
> This lab only catches it because every hit is scored against the case's own required IDs. In production, sample and judge cache hits.

## Part 4 — The gate and the decision (8 min)

For each lever, compare the candidate with the baseline **on the use case it targets**, against the margin you filed in Part 1:
quality first (did the resolved rate drop more than allowed?), then the saving (is cost per resolved ticket lower by enough?).

```python
# (notebook) Solution
def cost_per_resolved(records: list[dict]) -> float | None:
    resolved = sum(bool(r["resolved"]) for r in records)
    return None if resolved == 0 else sum(r["cost_usd"] for r in records) / resolved


def gate(base: list[dict], cand: list[dict], margin: dict) -> dict:
    rate = lambda rs: sum(bool(r["resolved"]) for r in rs) / len(rs)  # noqa: E731
    drop = rate(base) - rate(cand)
    b, c = cost_per_resolved(base), cost_per_resolved(cand)
    saving = None if b is None or c is None else 1 - c / b
    if drop > margin["max_resolved_drop"]:
        if saving is not None and saving >= 2 * margin["min_saving"]:
            return {"decision": "shrink", "saving": saving, "drop": drop, "reason": "quality fell more than allowed but the saving is large: try a smaller change"}
        return {"decision": "revert", "saving": saving, "drop": drop, "reason": "quality fell more than allowed"}
    if saving is None or saving < margin["min_saving"]:
        return {"decision": "revert", "saving": saving, "drop": drop, "reason": "the saving does not justify the change"}
    return {"decision": "keep", "saving": saving, "drop": drop, "reason": "within the quality margin, and a worthwhile saving"}
```

```python
# (notebook) Check on fixed records (deterministic), then decide the real levers
mk = lambda ok, cost: {"resolved": ok, "cost_usd": cost}  # noqa: E731
b0 = [mk(True, 1.0)] * 10
m = {"max_resolved_drop": 0.05, "min_saving": 0.10}
assert gate(b0, [mk(True, 0.7)] * 10, m)["decision"] == "keep"
assert gate(b0, [mk(True, 0.5)] * 8 + [mk(False, 0.5)] * 2, m)["decision"] == "shrink"   # lost 20 points, saved 37%: a good idea, too big
assert gate(b0, [mk(True, 0.9)] * 8 + [mk(False, 0.9)] * 2, m)["decision"] == "revert"   # lost 20 points, saved nothing
assert gate(b0, [mk(True, 0.95)] * 10, m)["decision"] == "revert"                         # no quality lost, but only a 5% saving
print("✅ gate passes the four fixed scenarios")

margin = json.loads((OUTPUT_DIR / "margin.json").read_text())
targets = {"routed-diagnostics": "incident-team", "routed-change-risk": "incident-team", "cached": "service-desk-copilot"}
decisions = {}
print(f"{'lever':<20}{'targets':<22}{'resolved drop':>14}{'saving / resolved':>19}  decision")
for name, usecase in targets.items():
    pick = lambda rs: [r for r in rs if r["usecase"] == usecase]  # noqa: E731
    decisions[name] = gate(pick(base), pick(RESULTS[name]), margin)
    d = decisions[name]
    print(f"{name:<20}{usecase:<22}{d['drop']:>+14.1%}{(d['saving'] if d['saving'] is not None else float('nan')):>19.1%}  {d['decision']}: {d['reason']}")
verify(decisions["routed-diagnostics"]["decision"] != "keep", "Part 4: the cheaper Diagnostics model does not pass the gate")
verify(decisions["routed-change-risk"]["decision"] == "keep", "Part 4: routing Change-Risk is the safe saving")
verify(decisions["cached"]["decision"] == "keep", "Part 4: the guarded cache passes")
print("✅ Part 4 check passed")
```

**Representative output:**

```text
✅ gate passes the four fixed scenarios
lever               targets                resolved drop  saving / resolved  decision
routed-diagnostics  incident-team                 +17.6%               9.6%  revert: quality fell more than allowed
routed-change-risk  incident-team                  +0.0%              23.4%  keep: within the quality margin, and a worthwhile saving
cached              service-desk-copilot           +0.0%              66.6%  keep: within the quality margin, and a worthwhile saving
✅ Part 4 check passed
```

```python
# (notebook) Solution
RATIONALE = {
    "routed-diagnostics": "Revert: the cheaper model drops the knowledge-base citation on cases that need one, so resolved falls about 18 points against a 5-point margin, and the saving per resolved ticket is under 10% because failed runs still cost money.",
    "routed-change-risk": "Keep: resolved is unchanged on the paired runs and cost per resolved ticket falls by about a quarter; Change-Risk only reads change and ticket records.",
    "cached": "Keep, with the exact-ID guard and a 0.6 threshold: cost per resolved desk question falls by about two thirds with no wrong answer served; without the guard, 0.5 serves INC-2041's status for INC-2055.",
}
```

```python
# (notebook) Check, then write the decision record (the lab's deliverable)
assert all(len(text.strip()) > 20 for text in RATIONALE.values()), "write a rationale for each lever"
lines = ["# Decision record: two levers against the baseline (Lab 03)", "",
         f"Margin, filed {margin['written_at']} before any candidate ran: resolved may drop by at most {margin['max_resolved_drop']:.0%} points; "
         f"cost per resolved ticket must fall by at least {margin['min_saving']:.0%}.", "",
         "| lever | targets | resolved drop | saving per resolved ticket | decision | why |", "| --- | --- | --- | --- | --- | --- |"]
for name, usecase in targets.items():
    d = decisions[name]
    lines.append(f"| {name} | {usecase} | {d['drop']:+.1%} | {(d['saving'] if d['saving'] is not None else float('nan')):.1%} | **{d['decision']}** | {RATIONALE[name]} |")
(OUTPUT_DIR / "decisions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("saved", (OUTPUT_DIR / "decisions.md").relative_to(MODULE_DIR))
```

**Representative output:**

```text
saved outputs/decisions.md
```

## Part 5 — Tell the variants apart in Langfuse, and cap the loop (optional) (6 min)

Every run carries its configuration as the Langfuse **release** (`m12-baseline`, `m12-routed-diagnostics`, `m12-routed-change-risk`,
`m12-cached`) and as a tag, so the comparison you just made in code is a filter in the browser. The last, optional step is the third lever
from guide §5.6: a ceiling on model calls per run. It is a circuit breaker for runaway loops, so set it from the tail of what *resolved*
runs need, not from the mean.

**In Langfuse:**

1. *Tracing → Traces*, add a filter **Release** = `m12-baseline`, note the average cost and latency in the table footer; change it to
   `m12-routed-change-risk` and compare. The same filter works on *Dashboards*.
2. In *Scores → Analytics*, choose `resolved` and `answer_ok`, and compare the releases: the routed-diagnostics release is the one
   whose `answer_ok` falls.
3. Open a cache hit: the trace has no model call at all, a `cache lookup` observation with `cache.hit = true` and `cache.similarity`,
   and a cost of zero. The cached release's mean cost per trace is what the saving looks like to a finance dashboard.

```python
# (notebook) (optional) Set the iteration cap from data, then show what a cap that is too low does
inc_resolved = [r for r in base if r["usecase"] == "incident-team" and r["resolved"]]
calls = sorted(r["llm_calls"] for r in inc_resolved)
p95 = calls[max(0, int(0.95 * len(calls)) - 1)]
cap = int(p95 * 1.25) + 1
incident_plan = [j for j in GOLDEN if j.usecase == "incident-team"]
good = [r.as_dict() for r in await traffic.run_plan(incident_plan, tel, Config("capped", max_llm_calls=cap), book=book)]
tight = [r.as_dict() for r in await traffic.run_plan(incident_plan, tel, Config("capped-too-low", max_llm_calls=8), book=book)]
print(f"resolved runs need {calls[len(calls) // 2]} calls at the median and {p95} at p95 -> cap {cap}")
print(f"cap {cap:>2}: errors {sum(bool(r['error']) for r in good)} of {len(good)}")
print(f"cap  8: errors {sum(bool(r['error']) for r in tight)} of {len(tight)}  e.g. {next((r['error'] for r in tight if r['error']), '')[:80]}")
verify(sum(bool(r["error"]) for r in good) == 0, "Part 5: a cap from the p95 must not break resolved runs")
verify(sum(bool(r["error"]) for r in tight) > 0, "Part 5: a cap below what a three-specialist run needs shows up as errors")
tel.flush()
print("scores sent to Langfuse:", book.push())
print("✅ Lab 03 complete")
```

**Representative output:**

```text
resolved runs need 7 calls at the median and 11 at p95 -> cap 14
cap 14: errors 0 of 34
cap  8: errors 8 of 34  e.g. LlmCallsLimitExceededError: Max number of llm calls limit of `8` exceeded
scores sent to Langfuse: 0
✅ Lab 03 complete
```

---

## Checkpoint questions

<details>
<summary>1. Why write the margin before you run the candidate?</summary>

Because a margin chosen after you have seen the result will be chosen to fit it. Filing it (with a timestamp) first turns the gate into a decision rule instead of a justification, which is the same discipline as Module 10's pre-registered thresholds.
</details>

<details>
<summary>2. The cheaper Diagnostics model saved money on every request and still failed the gate. How?</summary>

Failed runs still cost money, and fewer runs resolved. Cost per resolved ticket divides all spend by resolved tickets, so the saving per request was eaten by the drop in resolved runs; here it fell below the 10% minimum while quality fell past the margin. The paired comparison also named the cases that got worse.
</details>

<details>
<summary>3. Why did routing Change-Risk pass when routing Diagnostics did not, and could you have known in advance?</summary>

In the offline run the cheaper tier is scripted to weaken only Diagnostics. On a real model the lesson is the method: you could not know in advance, which is why you measure per specialist on the golden set. A specialist that only reads records and cites IDs is often safer to move than one that interprets a live system.
</details>

<details>
<summary>4. The cache never served a wrong answer with the guard on. Does that make the guard unnecessary evidence-wise, or essential?</summary>

Essential. Wording similarity alone cannot tell `INC-2041` from `INC-2055`: with the guard removed and a threshold of 0.5, six wrong answers were served, fluent and confident. The scorecard only saw them because every hit was scored against its own case; in production, sample and judge cache hits.
</details>

<details>
<summary>5. What would you watch after releasing the cached route, in Langfuse?</summary>

The `resolved` and `answer_ok` scores and the user feedback, filtered by release, against the baseline; the cache-hit share of desk traces; and cost per trace by release. Alert if `answer_ok` for cache-hit traces falls, because that is the only place a stale or wrong hit shows.
</details>

---

## Clean up

Keep `outputs/margin.json` and `outputs/decisions.md` with your filled [`templates/lever-decision-record.md`](templates/lever-decision-record.md). Delete `outputs/` to reset the module.

**Next module:** *Module 13 — Deployment behind a CI evaluation gate*. The margin and the paired comparison you wrote here become a release blocker, and the traces you now collect feed online evaluation.
