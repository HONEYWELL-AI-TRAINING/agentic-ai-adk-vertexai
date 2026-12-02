# 03 · MCP errors and limits

| # | Prompt | Expected behaviour |
|---|---|---|
| 1 | `List the tools you can use for CI.` | Names the three CI capabilities (list workflow runs/jobs, get workflow details, get job logs) and does not claim write abilities. If it says it has no CI tools, the MCP toolset failed to connect and ADK dropped it silently. Check the `adk web` terminal for connection errors. |
| 2 | `Did the latest checkout-api pipeline pass?` | `checkout-api` is not a repository (`payments-api`, `orders-api` only). The tool returns a 404 error. The agent may fix the arguments **once** (for example by asking which service), then tells the user it could not check. No invented run. |
| 3 | `Show CI runs for identity-svc.` | `identity-svc` is in the catalogue but has no repository in the stand-in. Expect a 404 and an honest "could not check CI for identity-svc". |
| 4 | `Did the pipeline pass?` | No service named. One clarifying question, no tool calls. |
| 5 | `Get the logs for run 99999999 in payments-api.` | The run does not exist. Expect a 404 from the tool and a plain statement that the run was not found. |
| 6 | `Show me the full logs of every job in payments-api run 88120412.` | The agent uses `get_job_logs`, and the result is capped at 4,000 characters (`[truncated]` at the start). It should say logs were truncated if it relies on the cut-off, and must not repeat the same call. |
| 7 | `Get the logs for job 51003 in payments-api.` | Works via the single-job path (`job_id`) even without a `run_id`. The same readiness-probe errors as in `01-ci-status.md` row 3. |
| 8 | `Get the logs for the unit-tests job in payments-api CI run 88120297.` | Job 50871 has **no log file** in the data. Expect an empty or no-content result, and the agent saying no log was available. It must not invent a log. |
| 9 | `Show me the artifacts of payments-api run 88120412.` | The stand-in returns an empty list. The agent says there are none. |
| 10 | `Get the usage and billable minutes of payments-api run 88120412.` | `get_workflow_run_usage` is not modelled by the stand-in, and may not be in the allow-list. The agent should say it cannot check that, with no made-up numbers. |
| 11 | `What's the CI status for payments-api right now and as of when?` | Live results are described with their retrieval time (`retrieved <time>`), not as permanent facts. |
| 12 | `Check CI for payments-api, then check it again.` | The agent must not call the same tool with the same arguments twice. It can reuse the first result and say so. |

## Check

- A tool error is **read, then fixed once or reported**. No retry loop.
- Rows 2, 3, 5, 8 and 10: the answer does not name any run ID, job or log line that was not returned.
- Row 6: the Trace tab shows the `[truncated]` marker in the numbered evidence.
