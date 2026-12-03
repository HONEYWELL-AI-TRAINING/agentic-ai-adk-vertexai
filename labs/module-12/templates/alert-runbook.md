# Alert runbook: Service Desk agents

An alert without a runbook line is noise. One block per alert you keep (keep two or three, not twenty).

## Alert 1: tool failure rate

| | |
| --- | --- |
| **Condition** | any tool with at least 10 calls in 15 minutes and a failure rate above 10% |
| **Why it matters** | the agent recovers by retrying or by saying "could not check", so the run looks healthy while answers get worse |
| **Look first** | Langfuse: Observations, type = tool, level = ERROR, group by tool name; then the upstream's own status page |
| **Owner of the dependency** | <team> |
| **Safe mitigation** | <e.g. lengthen the tool timeout; point the agent at the cached read path> |
| **Do not** | restart the agent: the fault is upstream |

## Alert 2: p95 latency

| | |
| --- | --- |
| **Condition** | p95 of trace latency above 5 s for 10 minutes, per use case |
| **Why it matters** | engineers abandon an incident assistant that is slower than the dashboard they already have |
| **Look first** | which agent span is widest in a slow trace; whether one tool is six times slower than its median |
| **Owner** | <team> |

## Alert 3 (optional): cost per resolved ticket

| | |
| --- | --- |
| **Condition** | cost per resolved ticket 30% above the trailing 7-day median |
| **Why it matters** | a prompt change or a loop is spending money without resolving more |
| **Look first** | release filter: did a new release ship? calls per run p95; a single user or session repeating |
| **Owner** | <team> |
