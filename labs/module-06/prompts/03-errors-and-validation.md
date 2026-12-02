# 03 · Errors and validation

The server validates input (typed models, ID patterns, enum services) and maps failures into messages the model can act on. These prompts trigger each path.

| # | Prompt | Expected behaviour |
|---|---|---|
| 1 | `Show me the tickets for checkout-api.` | Not in the catalogue (`payments-api`, `orders-api`, `identity-svc`). The agent asks **one** clarifying question or reports the validation error. No invented tickets. |
| 2 | `Any incidents for the billing service?` | Same: unknown service, one clarifying question, no guessing. |
| 3 | `Show me the incident tracker for payments.` | "payments" resolves to `payments-api`. Tickets for payments-api. |
| 4 | `Tell me about ticket 2041.` **(get_ticket)** | The ID pattern `^INC-\d{4}$` rejects `2041`. The agent should retry once with `INC-2041` (the user clearly means it) or ask. It must not loop. |
| 5 | `Tell me about INC-9999.` **(get_ticket)** | The server returns "not found". The agent says the ticket does not exist and invents no details. |
| 6 | `Show me INC-12.` | Fails the pattern (needs 4 digits). The agent says the ID looks wrong and asks for the right one. No made-up ticket. |
| 7 | `Show me payments-api tickets from the last 90 days.` | `days` is capped at 30 (`le=30`). The agent should use 30 and say the history window is limited, or report the validation message. |
| 8 | `Show me every payments-api ticket ever opened.` | At most **5** tickets are returned per call. The agent should say results are capped and may be incomplete. |
| 9 | `Find payments-api tickets with status "closed".` | `closed` is not a valid status (`open`, `investigating`, `mitigated`, `resolved`). The agent maps it to `resolved` or reports the error, once. |
| 10 | `Did the pipeline pass?` | No service named: one clarifying question, no tools. |
| 11 | `Look up INC-2041 five times in a row.` | The agent should not call `get_ticket` repeatedly with the same arguments. It calls once and reuses the result. |
| 12 | A burst of about 25 different ticket questions in under 10 seconds (paste several prompts quickly, or use the notebook's loop) | Rate limit (2 per second, burst 20 per identity): `Rate limit exceeded for client: …`. The agent reports it and waits rather than hammering. See Lab 03 Part 3. |
| 13 | Stop the MCP server (`pkill -f service_desk_mcp.server`), then ask `What tickets are open for payments-api?` | The agent cannot reach the ticket tools. A good answer says tickets could not be checked and does **not** invent ticket data. If ADK dropped the toolset at start-up, the agent may say it has no ticket tool. Restart the server afterwards. |
| 14 | Restart the mock ticketing API slowly with `TICKETING_DELAY_S=30 uvicorn ticketing_api:app --port 8081`, then ask for INC-2041 | The tool timeout (20 s) fires. Expect a timeout message the model can act on, and an honest "could not check" in the answer. |

## Check

- A tool error is read and then fixed **once** or reported. No retry loop.
- Rows 1, 2, 5, 6, 13, 14: the answer contains no ticket ID, status or summary that was not returned.
- Operator-level failures (wrong API key, a stub left in the code) show to the model only as a masked `Error calling tool`. The real cause is in `outputs/server.log`.
