# Cost-per-ticket report: <system name>, <period>

> Fill from your traces, not from the invoice. Prices are configuration: record where they came from and the date.

## 1. Scope

| Item | Value |
| ---- | ----- |
| Traces covered | <n> over <period>, environment `<lab / staging / prod>`, release `<release>` |
| Use cases | <Incident Response Team · Service Desk Copilot> |
| Prices used | <USD per million tokens, input / output, per model> · source: <Vertex AI pricing page URL> · date: <YYYY-MM-DD> |
| What is **not** in these numbers | <tuning, endpoint hosting, evaluation runs, guardrail screening, human time> |

## 2. Where the tokens go

| Agent / model | Calls | Input tokens | Output tokens | Cost | Share |
| ------------- | ----- | ------------ | ------------- | ---- | ----- |
| | | | | | |

Largest cost and why (one or two sentences, with the evidence in the trace):

## 3. Unit cost

| Use case | Cost per request | Resolution rate | Cost per **resolved** ticket | Escalation rate |
| -------- | ---------------- | --------------- | ---------------------------- | --------------- |
| | | | | |

*Cost per resolved ticket* = everything spent (including failed, wrong and escalated runs) ÷ tickets resolved.

## 4. Skew

| Top 10% of tickets by cost | Cost | Traces | What the traces have in common |
| -------------------------- | ---- | ------ | ------------------------------ |
| | | | |

## 5. Static prefix

Estimated share of input tokens that is a repeated prefix: <%> (method: smallest input per agent × calls ÷ total input; an upper bound).
Lever this suggests: <context caching · shorter instruction · fewer tool declarations · none>.

## 6. Break-even of a cheaper or tuned model

| Input | Value | Source |
| ----- | ----- | ------ |
| Saving per ticket | | from section 2 and the price ratio |
| Fixed monthly cost | | **placeholder until measured** |
| Break-even volume | | fixed ÷ saving |
| Expected volume | | |

## 7. Decisions and next measurement

-
