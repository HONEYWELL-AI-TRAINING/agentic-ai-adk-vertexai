# Production checklist: the incident team and the MCP service

| # | Check | Evidence | Done |
| - | ----- | -------- | ---- |
| 1 | Target chosen and written down (Agent Engine, Cloud Run, GKE) with the reason | | ☐ |
| 2 | The staged package runs alone in a clean interpreter (`release/stage.py` smoke test) | | ☐ |
| 3 | One service account per workload: agent, MCP service, pipeline | | ☐ |
| 4 | Agent has `roles/run.invoker` on the MCP service and nothing broader | | ☐ |
| 5 | MCP service deployed with `--no-allow-unauthenticated`; anonymous request returns 401 | | ☐ |
| 6 | No key in the image or the repository; secrets from Secret Manager at run time | | ☐ |
| 7 | Release record written and attached to the change | | ☐ |
| 8 | Evaluation gate runs on every pull request; margin written before the run | | ☐ |
| 9 | Gate blocks a deliberately regressed prompt (tested, not assumed) | | ☐ |
| 10 | Pipeline identity is guarded: it can update the agent | | ☐ |
| 11 | Canary or shadow plan; known-good revision named; rollback rehearsed | | ☐ |
| 12 | Retries use backoff with jitter and a cap; the iteration cap from Module 12 is set | | ☐ |
| 13 | Traces flow (Module 12); sampled runs are scored; confirmed failures become golden cases | | ☐ |
