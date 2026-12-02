# ADR 0001: Incident Response Team design

Status: proposed · Date: 2026-12-02 · Decider: incident-response working group · Model: offline-stand-in

## Context

The Service Desk Agent answers read-only questions (autonomy L1). Incidents also need a stakeholder update that leaves
the response team (L3) and change reviews that a CAB must decide. The single agent could diagnose and judge, but it could
not produce an update a human could validate and approve.

## Decision

A Triage supervisor over Diagnostics, Change-Risk and Communications (ADK single_turn sub-agents) with shared state keys diagnostics_finding, change_finding and update_result. The inbox and the CAB review are Workflows, because their steps are known; the change review is dynamic because its plan and fan-out are decided at run time. One tool-confirmation gate on send_stakeholder_update and one RequestInput gate on the CAB decision.

| Part | Pattern | Why |
| ---- | ------- | --- |
| Gather four independent evidence sources for a ticket | parallel | The sources do not depend on each other, so total time is the slowest one (3x faster in Lab 01). |
| Send each overnight ticket down the right path | router | The categories are known and the rules are objective, so code routes and a model only drafts. |
| Answer an open-ended incident question where the needed experts vary | supervisor | Which specialists run depends on the question, so the supervisor's model chooses, with shared state. |
| Check a draft's citations before a person sees it | reflection | The check is objective and cheap, so a code critic with a cap of two rounds. |
| Run only the checks a change needs, for a number of services known only at run time | dynamic workflow | The plan and the fan-out size are decided by the run; code validates the plan. |
| Stop before anything leaves the response team | human gate | A pause in the tool's execution path, with a named approver, cannot be skipped by the model. |
| Pass the conversation to an agent that should talk to the user directly | hand-off | Only here does the next agent need to answer the person; the team's supervisor keeps control instead. |

## Autonomy

| Action | Level | Control |
| ------ | ----- | ------- |
| Read diagnostics, tickets, changes, knowledge | L1 | read-only tools |
| Draft an update | L2 | typed Draft; cites only IDs found by a specialist |
| Send an update to stakeholders | L3 | gate in the tool; named approver who is not the requester |
| Send an update to customers | L3 | two approvers, one the duty director (POL-007) |
| Record a low-risk change | L4 | policy; the record states no person was asked |
| Decide a medium or high-risk change | L3 | RequestInput; CAB member, or the chair for high |

## Evidence

Single agent against the team on the seven cases in `benchmark/m09_cases.jsonl` (offline stand-in (scripted)):

| | Task success | LLM calls / case | Prompt tokens / case | Seconds / case |
| --- | --- | --- | --- | --- |
| Single agent | 5/7 | 3.9 | 3726 | 0.24 |
| Team | 7/7 | 7.3 | 6935 | 0.46 |

Gates: no approver, self-approval and a wrong role are refused in the tool; the pause survives a restart; a replayed
approval sends once (Lab 03 Parts 3 and 4).

## Failure modes accepted

| Failure mode | Detector | Control | Accepted by |
| ------------ | -------- | ------- | ----------- |
| A draft cites an ID no specialist found | code check on the Draft contract and the critic | reflection capped at 2, then a human | incident commander |
| Approvers rubber-stamp every request | approval-rate and edit-rate report (Lab 03 Part 5) | none yet | duty director |
| A change record carries an injected instruction | allow-list validation of the plan | refuse the step and log it | CAB chair |

## Layers deferred

Guardrails and red-teaming (Module 11), observability and cost per incident (Module 12), deployment and the CI gate (Module 13).

## Consequences

Cost per incident rises about 1.9x in prompt tokens; task success rises from 5/7 to 7/7 on the cases that need an approved update; the gate adds the approver's time (minutes), which the policy bounds with an expiry and an escalation.
