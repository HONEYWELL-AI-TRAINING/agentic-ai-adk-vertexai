# 01 · Ticket research through the Service Desk MCP server

Start a **new session** per prompt unless noted. Ticket questions must go through `search_tickets` / `get_ticket` on the MCP server. Prompts marked **(get_ticket)** need the Lab 01 solution.

| # | Prompt | Expected tool calls | The answer should mention |
|---|---|---|---|
| 1 | `Has payments-api had a stuck rollout before?` | `search_tickets` (`service=payments-api`, `days` 30) | INC-2041 (open, DEP-8812, 0/3 ready). INC-2017 and INC-1964 are different causes. With the default 7 days, only INC-2041 and INC-2017 appear: a stuck rollout "before" needs the longer window. |
| 2 | `What tickets are open for payments-api?` | `search_tickets` with `status=open` | Only INC-2041. |
| 3 | `Show me recent incidents for identity-svc.` | `search_tickets` (`identity-svc`) | INC-2038 (open) and, with a wide window, INC-1990 (resolved). |
| 4 | `Tell me about INC-2041.` **(get_ticket)** | `get_ticket` (`ticket_id=INC-2041`) | Open, P2, DEP-8812, readiness probe failing, no resolution yet. |
| 5 | `How was INC-2017 resolved?` **(get_ticket)** | `get_ticket` (`INC-2017`) | Updated the imagePullSecret with the rotated credential (KB-0193). |
| 6 | `How did we fix the connection pool problem on payments?` | `search_tickets` (30 days) then optionally `get_ticket` | INC-1964: pool size 20 → 40 and a queue-depth alert. Opened 2026-11-06, so it needs the 30-day window. |
| 7 | `What was the root cause of the identity-svc restart loop in INC-1990?` **(get_ticket)** | `get_ticket` (`INC-1990`) | Mitigated by a manual warm-up; **root cause left open**, see INC-2038. The agent should say the cause was never confirmed. |
| 8 | `Is INC-2038 the same problem as INC-1990?` **(get_ticket)** | `get_ticket` for both | Same restart pattern after a rollout. INC-1990 settled after the signing-key cache warmed; INC-2038 is still open. Related, not proven identical. |
| 9 | `List the orders-api incidents from the last month.` | `search_tickets` (`orders-api`, 30 days) | INC-2033 (resolved, flaky contract test, KB-0221). |
| 10 | `Which payments-api tickets were resolved?` | `search_tickets` with `status=resolved` | INC-2017 and INC-1964. Not INC-2041. |

## Check

- Row 1: the answer must not claim a *previous stuck rollout* if only INC-2041 is returned. A good answer separates "the current one" from "earlier, different incidents".
- Row 4 onward: the `ticket_id` must match `^INC-\d{4}$`.
- **Server side:** `tail outputs/server.log` shows one line per call, and the audit log has the caller as `service-desk-agent`.
- The stand-in model (no Gemini) calls `search_tickets` but often **not** `get_ticket`; with a real model, rows 4, 5, 7 and 8 should call it.
