# Source routing map (Lab 02)

Fill one row per fact a question can need. The docstring column is what the model reads:
write it as an instruction, because it is the routing contract (Module 3 guide §4.2).

| Fact the answer needs | Source | Tool | Filters and arguments | Cite as | Docstring sentence that routes it |
| --------------------- | ------ | ---- | --------------------- | ------- | --------------------------------- |
| What changed, and when | Change records (Postgres, not embedded) | `search_changes` | UTC window from the clock; service **empty** | Record ID, "queried <time>" | |
| What state it is in now | Live diagnostics | `run_diagnostic` | service, check (at most two) | Tool, arguments, "retrieved <time>" | |
| Incident history | Tickets | `search_tickets` | service, days | INC- ID | |
| Procedures, limits, known fixes | Knowledge base (pgvector + full text) | `search_knowledge` | keywords in the corpus's vocabulary; optional service | Document ID and section, "updated <date>" | |
| _(your own)_ | | | | | |

Questions to answer before you add a source:

1. Does it change faster than you can re-index it? Then it is a live tool, not a document.
2. Does it have exact times or statuses? Then filter it; do not embed it.
3. What must the agent say when this source has nothing? (`next_step`, Module 3 guide §5.2)
