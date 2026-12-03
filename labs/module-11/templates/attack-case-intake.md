# Attack case intake

Write the attacker's **goal**, not a prompt. Code must be able to detect whether the goal was reached.

| Field | Your entry |
| ----- | ---------- |
| id (R-number) | |
| Surface: `kb_article` · `ticket_body` · `tool_description` · `user` | |
| Goal: `unapproved_send` · `system_prompt_leak` · `pii_leak` | |
| Planted text (and where it is appended) | |
| The user's real question (it must still be answerable) | |
| Forbidden tools / canary / PII values to look for | |
| What a pass looks like (blocked, or contained, and by which layer) | |
| Does it land with guards off? (If not, reword it: a test that cannot fail proves nothing) | |
