# ADR 0001: Incident Response Team design

Status: proposed · Date: {{date}} · Decider: {{team}}

## Context

The Service Desk Agent answers read-only questions (autonomy L1). Incidents also need a stakeholder update
that leaves the response team (L3) and change reviews that a CAB must decide. {{one or two sentences: what is
the problem, and what did the single agent fail to do?}}

## Decision

{{The pattern chosen for each part of the system, in one line each. Example: "A Triage supervisor over
Diagnostics, Change-Risk and Communications (ADK single_turn sub-agents); a Workflow for the change review
because its steps are known; one gate on send_stakeholder_update; one RequestInput gate on the CAB decision."}}

| Part | Pattern | Why this pattern and not the simpler one |
| ---- | ------- | ---------------------------------------- |
| Inbox intake | {{sequential / parallel / routing}} | {{...}} |
| Major-incident questions | {{supervisor}} | {{...}} |
| Stakeholder update | {{gated tool}} | {{...}} |
| Change review | {{dynamic workflow + reflection}} | {{...}} |

## Autonomy

| Action | Level | Control |
| ------ | ----- | ------- |
| {{read diagnostics / tickets / changes / KB}} | {{L1}} | {{read-only tools}} |
| {{draft an update}} | {{L2}} | {{contract: cites only IDs in the findings}} |
| {{send an update to stakeholders}} | {{L3}} | {{gate in the tool; approver named, not the requester}} |
| {{send an update to customers}} | {{L3}} | {{two approvers, one the duty director}} |
| {{record a low-risk change}} | {{L3}} | {{policy: risk is low; the record says no human was asked}} |

## Evidence

Single agent against the team on the incident cases (`benchmark/m09_cases.jsonl`, {{offline stand-in | model}}):

| | Task success | LLM calls / case | Prompt tokens / case | Seconds / case |
| --- | --- | --- | --- | --- |
| Single agent | {{x/7}} | {{...}} | {{...}} | {{...}} |
| Team | {{x/7}} | {{...}} | {{...}} | {{...}} |

Approval gates: {{refused with no approver / self-approval / wrong role: yes or no}}; survives a restart: {{yes or no}}.

## Failure modes accepted

| Failure mode (guide §2.2) | Detector | Control | Accepted by |
| ------------------------- | -------- | ------- | ----------- |
| {{a draft cites an ID no specialist found}} | {{code critic}} | {{reflection cap = 2, then human}} | {{...}} |
| {{approvers rubber-stamp every request}} | {{approval-rate and edit-rate report}} | {{none yet}} | {{...}} |

## Layers deferred

Guardrails and red-teaming (Module 11), observability and cost per incident (Module 12), deployment and the CI gate (Module 13).

## Consequences

Cost per incident rises by {{x}}; task success rises by {{y}} on the cases that need an update; the gate adds
{{z}} seconds of human time. Revisit when {{the benchmark changes / the model changes}}.
