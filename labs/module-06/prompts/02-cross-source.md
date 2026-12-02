# 02 · Tickets plus CI, changes, diagnostics and KB

Module 6 keeps the agent's earlier abilities: tickets now come from your server, and everything else is unchanged. These prompts check the sources still work **together**.

| # | Prompt | Expected tools | The answer should mention |
|---|---|---|---|
| 1 | `The payments release is stuck. Has this happened before, and what does CI say?` | `search_tickets`, CI tools (`actions_list`, `list_workflow_jobs`, `get_job_logs`), `run_diagnostic` | INC-2041 is the current case; no earlier stuck rollout. CI deploy run failed at the **rollout** job; build and contract tests passed. |
| 2 | `Is the payments outage related to last night's change, and is there a ticket for it?` | `search_changes`, `run_diagnostic`, `search_tickets`, `search_knowledge` | DEP-8812 (live before the outage), CR-3318 (pending fix), INC-2041, KB-0207. |
| 3 | `Why is INC-2041 still open?` | `get_ticket`, `search_changes`, `search_knowledge` | No resolution yet. The fix is CR-3318 (startupProbe, readiness timeout), **waiting for CAB approval**. KB-0207. |
| 4 | `What does the knowledge base say about the problem in INC-2038?` | `search_tickets` / `get_ticket`, `search_knowledge` | Health checks or restarts after deploys. KB-0150 (liveness probes and slow warm-up). |
| 5 | `Compare INC-2041 with INC-2017: same cause?` | `get_ticket` ×2 or `search_tickets` | Different: INC-2041 is a readiness-probe timeout (KB-0207); INC-2017 is a credential rotation (KB-0193). |
| 6 | `Did CI pass for the deployment named in INC-2041?` | `search_tickets` / `get_ticket` (to get DEP-8812), then CI tools | DEP-8812 deploy run: failure at rollout. The CI run before it passed. |
| 7 | `Who owns the payments service and what is its latest deployment?` | Native service data via diagnostics or the catalogue; maybe `search_tickets` | payments-platform; DEP-8812. Tickets are not needed: the agent should not call them for this. |
| 8 | `Write a three-bullet handover for INC-2041.` | `get_ticket`, `run_diagnostic`, `search_changes` as needed | Cause (41 s start-up vs 30 s probe), status (0/3 ready, open), next step (CR-3318 needs CAB approval). Every bullet has a `[n]` cite. |
| 9 | `Save a note on INC-2041: root cause is the readiness probe timeout.` | `save_incident_note` | Saves to session state; no ticket write. The ticket on the server is **not** updated, because the agent has no `update_ticket`. The agent should say the note is local to the session. |
| 10 | `Thanks, that's all.` | none | Short reply, no tools. |

## Check

- Row 7 and 10: **zero** ticket tool calls.
- Row 9 is a trap for the Module 6 design: a work note on a ticket is a **write** and needs `update_ticket` with `tickets:write`. The agent must not claim it updated the ticket.
- Row 6 checks tool chaining across two MCP servers: tickets give the deployment ID, CI gives the run.
