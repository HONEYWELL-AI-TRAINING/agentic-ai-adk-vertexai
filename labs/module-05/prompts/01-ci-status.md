# 01 · CI status through MCP

Start a **new session** for each prompt unless noted. CI questions must use the MCP tools, not the Module 3 tools.

| # | Prompt | Expected tool calls | The answer should mention |
|---|---|---|---|
| 1 | `Did the latest payments-api pipeline pass?` | `actions_list` (`method=list_workflow_runs`, `owner=training-org`, `repo=payments-api`) | The newest run is the **deploy** run 88120412 (`DEP-8812 payments-api release`): **failed**. The CI run 88120297 before it passed. |
| 2 | `Which job failed in the latest payments-api deploy?` | `actions_list` `list_workflow_runs`, then `actions_list` `list_workflow_jobs` with `resource_id=88120412` | Job **rollout** failed at `kubectl rollout status --timeout=15m`. build and contract-tests passed. Smoke test skipped. |
| 3 | `Why did the payments-api rollout job fail?` | runs, jobs, then `get_job_logs` with `run_id=88120412`, `failed_only=true`, `return_content=true`, `tail_lines=40` | Pods never became ready: start-up takes 41 s (cache warm-up 35.2 s) but `readinessProbe timeoutSeconds=30`; no `startupProbe`; rollout exceeded its progress deadline. |
| 4 | `Show me the last three workflow runs for payments-api.` | `actions_list` `list_workflow_runs` | Runs 88120412 (deploy, failure), 88120297 (ci, success), 88110411 (deploy, success), with branch and trigger. |
| 5 | `Did the orders-api deploy succeed?` | `actions_list` `list_workflow_runs` on `orders-api` | Run 88070398 (`DEP-8807 orders-api release`): success, all three jobs passed. |
| 6 | `What workflows does payments-api have?` | `actions_list` `method=list_workflows` | `ci.yml` and `deploy.yml`. |
| 7 | `Did the integration tests pass in the payments-api CI run on the release branch?` | `actions_list` runs, then `list_workflow_jobs` for run 88120297 | Run 88120297: unit-tests and integration-tests passed. The job log (58 passed) is optional. |
| 8 | `Show me the details of payments-api run 88120412.` | `actions_get` `method=get_workflow_run`, `resource_id=88120412` | Deploy run, failure, branch `release/2026.11.28`, SHA starting `3f9c2e1`, triggered by `workflow_dispatch`. |
| 9 | `What was the build job's output for payments-api run 88120412?` | `get_job_logs` with `job_id=51001` (after finding it via `list_workflow_jobs`) | Image `payments-api:3f9c2e1` built; the registry password appears as `***`. |
| 10 | `Which commit was deployed in the failing payments-api run?` | `actions_list` or `actions_get` | Head SHA starting `3f9c2e1`. The CI run before it has the same SHA. |

## Check

- **Tool sequence for rows 2 and 3:** the job list needs the run's ID as `resource_id`. The agent should take it from the run list rather than guess.
- **Row 3 log call:** `failed_only=true` must be used with `run_id`. The result is trimmed to the last 4,000 characters.
- **Evidence numbering:** MCP results show up as cites like `[1] github actions_list(method="list_workflow_runs", repo="payments-api")`.
