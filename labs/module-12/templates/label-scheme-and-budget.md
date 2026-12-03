# Label scheme and budget proposal (one page)

Guide §6. Every dollar needs an owner, and every owner needs an alert before the month ends.

## 1. Label scheme

| Label key | Values | Set where | Reaches |
| --------- | ------ | --------- | ------- |
| `usecase` | `incident-team`, `service-desk-copilot` | `RunConfig(labels=...)` (done by `observability/runs.py`) and the Langfuse metadata | Cloud Billing (Vertex), Langfuse |
| `variant` | `baseline`, `routed-change-risk`, `cached`, ... | same | same |
| `team` | <owning team> | the service account or project label | Cloud Billing |
| `env` | `lab`, `staging`, `prod` | project | Cloud Billing, Langfuse environment |

Labels on a model request reach Cloud Billing on pay-as-you-go (guide §6.3). Check the current Vertex AI documentation for what is
exported for your usage tier before you promise a chargeback report.

## 2. Budget proposal

| Item | Value |
| ---- | ----- |
| Expected monthly volume | <tickets> |
| Cost per resolved ticket (Lab 02) | <USD> |
| Monthly token spend | <volume × cost> |
| Fixed costs not in the token bill | <tuning, endpoint, evaluation, guardrail screening> |
| Budget | <USD> · alerts at 50%, 90%, 100% |
| Who is told at 90% | <owner> |
| What happens at 100% | <e.g. iteration cap lowered; cheaper route forced; no automatic shut-off of the incident team> |
