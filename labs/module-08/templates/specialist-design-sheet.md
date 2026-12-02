# Specialist design sheet

> **Used in:** Lab 02 Part 1 (split the generalist) and Part 3 (write the descriptions)
> **Guide:** §2.2 (split by domain, toolset and risk) · §3 (anatomy of a specialist) · §4.1 (descriptions)

Fill one sheet per specialist before you write its code. If you cannot fill a row, you do not know where the
boundary is yet, and the router will not either.

## Specialist: `__________`

| Part | Your decision | Why |
| ---- | ------------- | --- |
| **Domain**: the questions a user asks, in their words | | |
| **Narrow instruction**: one job, one output shape (one sentence) | | |
| **Scoped toolset**: tools it may call (3–6), from which systems | | |
| **Credential**: which token, which scopes, which client-side `tool_filter` | | |
| **Knowledge scope**: what it may retrieve, what it must not | | |
| **Model**: `<ROLE>_MODEL`, `SPECIALIST_MODEL` or `AGENT_MODEL`, and why | | |
| **Risk**: the worst thing a tool in this group can do | | |
| **Not for**: the two nearest neighbours it must not answer | | |

## Description (four parts, guide §4.1)

| Part | Draft |
| ---- | ----- |
| What it does (the positive match) | |
| What it uses (the words a user is likely to type) | |
| What it is **not** for (the boundary) | |
| What it returns (so the parent can use the result) | |

## Check before you commit

- [ ] The description names what the specialist is **not** for, and a neighbour's description agrees with it.
- [ ] Every tool in the list belongs to this specialist's domain, not to the system it came from.
- [ ] No write tool. If one is needed later, it gets its own credential and an approval rule (Module 9).
- [ ] The credential comes from the shell, and the audit log will show this specialist's own name.
- [ ] At least three routing cases name this specialist, and one of them is a boundary case.
