# Tool design sheet: Service Desk MCP server

> Module 6, Lab 01 Part 1 (H1). Fill it in **before** you write any code: the design is the security
> model. Guide §2.1–§2.4 has the worked example. The notebook checks your `DESIGN` dictionary against
> the same table.

## 1. Clients and what they must not do

| Client | Needs | Must not be able to | Token scopes it gets |
| ------ | ----- | ------------------- | -------------------- |
| Service Desk Agent (use case 1: incident research) | | | |
| An engineer in VS Code (use case 1, and opening a ticket) | | | |
| Module 4's escalation step (use case 2: approved escalation) | | | |

## 2. Granularity decision

The ticketing API has six endpoints: list, get, create, patch, escalate, delete.

| Option | Tools | What a scope or audit line can say | Verdict (keep / reject, and why) |
| ------ | ----- | ---------------------------------- | -------------------------------- |
| Mirror every endpoint | 6 | | |
| One generic `ticketing_request` | 1 | | |
| One tool per user intent | 5 | | |

## 3. The tools

| Tool | One-sentence job | Scope | Read-only? | Idempotent? | Inputs that need a bound, enum or pattern |
| ---- | ---------------- | ----- | ---------- | ----------- | ----------------------------------------- |
| `search_tickets` | | | | | |
| `get_ticket` | | | | | |
| `create_ticket` | | | | | |
| `update_ticket` | | | | | |
| `escalate_ticket` | | | | | |

Not exposed, and why: `DELETE /v1/tickets/{id}` — _______________________

## 4. What the model reads

For each tool, the description answers three questions. If you cannot, rewrite it.

1. What does it return?
2. When should I use it, and when another tool?
3. Which text in the result is data written by people, not instructions?
