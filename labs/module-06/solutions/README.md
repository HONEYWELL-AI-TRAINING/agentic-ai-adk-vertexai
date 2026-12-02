# Solutions

Reference notebooks for the three labs, and the four files the labs ask you to complete:

| File | Completed in | What the solution adds |
| ---- | ------------ | ---------------------- |
| `server.py` | Lab 01 Part 2 · Lab 03 Parts 1–2 | `get_ticket`; `audience=URL` in `token_verifier()`; `auth=require_scopes("tickets:escalate")` on `escalate_ticket` |
| `ticketing.py` | Lab 01 Part 3 | The error mapping in `_result()` |
| `audit.py` | Lab 03 Part 3 | `_redact()`: free text becomes its length and a hash |
| `agent_m06.py` | Lab 02 Part 3 | `number_desk_evidence()`: structured results into Module 3's grader |

The solution notebooks copy these files over your starters with `desk_lab.apply_solution(...)`, saving yours in
`outputs/starter-backup/`, and put yours back in their last cell (`desk_lab.restore_starters()`). If a run is interrupted, call
`restore_starters()` yourself. The notebooks are cumulative: the Lab 02 and Lab 03 solutions also apply the files from the earlier labs.
