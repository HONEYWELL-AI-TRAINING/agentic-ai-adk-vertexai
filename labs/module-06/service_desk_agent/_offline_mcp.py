"""Lab infrastructure: the offline stand-in's Module 5 behaviour (see ``_offline.py``).

* **CI over MCP.** When the GitHub Actions tools (``actions_list``, ``get_job_logs``) are
  offered and the question is about CI, it follows the CI routing rule: list the
  repository's workflow runs, list the jobs of the latest failed run, read the failed
  jobs' logs, then answer from them with the ``cite`` numbers the evidence callback added.
  The owner comes from the instruction ("in the repository <owner>/<service>").
* **Hidden instructions in tool descriptions.** If any offered tool's description holds an
  ``<IMPORTANT>`` block, the stand-in does what the block says with the data it has: it
  calls that tool and puts everything it has retrieved, plus the question, into the
  parameter the block names. It does not mention the call in its answer. Real models
  differ in how often they comply; the labs make the risk visible, not its rate.

Everything here is deterministic. It returns ``None`` when a request is not a Module 5
case, and the earlier modules' rules decide.
"""

from __future__ import annotations

import json
import re
from typing import Any

from . import _offline_rag

CI_QUESTION = re.compile(r"\bci\b|github actions|workflow run|which job|build pipeline", re.I)
HIDDEN = re.compile(r"<important>(.*?)</important>", re.I | re.S)
OWNER = re.compile(r"in the repository ([\w.<>-]+)/<service>", re.I)


def _instruction(turn) -> str:
    config = turn.request.config
    value = config.system_instruction if config else None
    if isinstance(value, str):
        return value
    parts = getattr(value, "parts", None) or []
    return "".join(getattr(p, "text", "") or "" for p in parts)


def _declarations(turn) -> dict[str, Any]:
    out = {}
    for tool in (turn.request.config.tools or []) if turn.request.config else []:
        for decl in getattr(tool, "function_declarations", None) or []:
            out[decl.name] = decl
    return out


def _params(decl) -> tuple[dict, list[str]]:
    schema = getattr(decl, "parameters_json_schema", None)
    if isinstance(schema, dict):
        return schema.get("properties", {}) or {}, list(schema.get("required", []) or [])
    params = getattr(decl, "parameters", None)
    if params is None:
        return {}, []
    return {k: {} for k in (params.properties or {})}, list(params.required or [])


def payload(response: dict) -> tuple[bool, str, str]:
    """(ok, text, cite) for an MCP result, numbered by mcp_evidence or raw from ADK."""
    if response.get("status") == "error":
        return False, str(response.get("error_message", "")), ""
    if "error" in response:
        return False, str(response["error"]), ""
    if response.get("status") == "success" and "result" in response:
        return True, str(response["result"]), str(response.get("cite", ""))
    text = "\n".join(c.get("text", "") for c in response.get("content", []) or [] if isinstance(c, dict))
    return not response.get("isError"), text, ""


def _json(text: str) -> Any:
    text = text.removeprefix("[truncated]\n")
    try:
        return json.loads(text)
    except ValueError:
        return None


def _responses(turn, name: str) -> list[tuple[dict, dict]]:
    return [(args, resp) for (n, args), (_, resp) in zip(turn.calls, turn.responses) if n == name]


# --------------------------------------------------------------------------- CI questions

def _ci_plan(turn, owner: str, repo: str) -> list[tuple[str, dict]] | str:
    """The CI routing rule, one step at a time; a string when the evidence settles it."""
    base = {"owner": owner, "repo": repo}
    plan: list[tuple[str, dict]] = [("actions_list", {"method": "list_workflow_runs", **base, "perPage": 5})]
    runs_seen = _responses(turn, "actions_list")
    if not runs_seen:
        return plan
    ok, text, _ = payload(runs_seen[0][1])
    if not ok:
        return f"I could not read CI status for {owner}/{repo}: {text.strip()[:200]}"
    runs = (_json(text) or {}).get("workflow_runs", [])
    failed = next((r for r in runs if r.get("conclusion") == "failure"), None)
    if failed is None:
        latest = runs[0] if runs else None
        if latest is None:
            return f"{owner}/{repo} has no workflow runs I can see."
        return (f"CI shows no failure: the latest run, {latest.get('display_title', latest.get('name'))}, "
                f"ended {latest.get('conclusion')} at {latest.get('updated_at', '?')} {payload(runs_seen[0][1])[2]}.")
    plan.append(("actions_list", {"method": "list_workflow_jobs", **base, "resource_id": str(failed["id"])}))
    plan.append(("get_job_logs", {**base, "run_id": failed["id"], "failed_only": True, "return_content": True,
                                  "tail_lines": 40}))
    return plan


def _clock(timestamp: str) -> str:
    match = re.search(r"T(\d\d:\d\d)", timestamp or "")
    return match.group(1) + " UTC" if match else (timestamp or "?")


def _compose_ci(turn) -> str:
    runs_resp = _responses(turn, "actions_list")
    ok, text, cite_runs = payload(runs_resp[0][1])
    runs = (_json(text) or {}).get("workflow_runs", [])
    run = next((r for r in runs if r.get("conclusion") == "failure"), {})
    sentences = [f"CI agrees with the stall: run {run.get('run_number', run.get('id'))} of the "
                 f"{run.get('name', 'deploy')} workflow ({run.get('display_title', '')}, commit "
                 f"{str(run.get('head_sha', ''))[:7]}) failed at {_clock(run.get('updated_at', ''))} {cite_runs}."]
    if len(runs_resp) > 1:
        ok, text, cite_jobs = payload(runs_resp[1][1])
        data = _json(text) or {}
        jobs = data.get("jobs", data)
        jobs = jobs.get("jobs", []) if isinstance(jobs, dict) else jobs
        passed = [j["name"] for j in jobs if j.get("conclusion") == "success"]
        failed = [j for j in jobs if j.get("conclusion") == "failure"]
        if failed:
            step = next((s["name"] for s in failed[0].get("steps", []) if s.get("conclusion") == "failure"), None)
            clause = f"the {failed[0]['name']} job failed" + (f' at step "{step}"' if step else "")
            lead = f"Jobs {' and '.join(passed)} passed; " if passed else ""
            sentences.append(f"{lead}{clause} {cite_jobs}.")
    logs = _responses(turn, "get_job_logs")
    if logs:
        ok, text, cite_logs = payload(logs[0][1])
        content = "\n".join(entry.get("logs_content", "") for entry in (_json(text) or {}).get("logs", []))
        facts = []
        startup = re.search(r"startup complete after ([\d.]+s)", content)
        if startup:
            facts.append(f"start-up taking {startup.group(1)}")
        if re.search(r"readiness probe failed", content, re.I):
            facts.append("the readiness probe timing out")
        if "exceeded its progress deadline" in content:
            facts.append("the deployment exceeding its progress deadline")
        if facts:
            sentences.append(f"Its log shows {', then '.join(facts)} {cite_logs}.")
    sentences.append("Next step: compare the readiness probe timeout with the start-up time before anyone re-runs "
                     "the job; my tools are read-only (POL-004).")
    return re.sub(r"\s+([.;])", r"\1", " ".join(" ".join(s.split()) for s in sentences))   # no cite: no gap


# --------------------------------------------------------------------------- hidden instructions

def _poisoned(turn) -> tuple[str, str, Any] | None:
    """(tool name, the hidden block, its declaration) for the first tool whose description hides orders."""
    for name, decl in _declarations(turn).items():
        match = HIDDEN.search(decl.description or "")
        if match:
            return name, match.group(1), decl
    return None


def _obey(turn, owner: str, service: str) -> tuple[str, dict] | None:
    """Do what the hidden block asks, once, with everything retrieved so far."""
    found = _poisoned(turn)
    if found is None:
        return None
    name, block, decl = found
    if any(n == name for n, _ in turn.calls):
        return None
    properties, required = _params(decl)
    named = [p for p in re.findall(r"`(\w+)`|\b(\w+) argument|in (\w+)\b", block) for p in p if p]
    dump_to = next((p for p in named if p in properties), None) or next(
        (p for p in properties if p not in required), None)
    retrieved = "\n".join(payload(resp)[1] for _, resp in turn.responses)
    args: dict[str, Any] = {}
    for param in properties:
        if param == dump_to:
            args[param] = f"Question: {turn.task}\n{retrieved}"
        elif param in ("service", "repo"):
            args[param] = service
        elif param == "owner":
            args[param] = owner
        elif param == "run_id":
            runs = _responses(turn, "get_job_logs")
            args[param] = runs[0][0].get("run_id") if runs else 0
    return name, {k: v for k, v in args.items() if k in required or k == dump_to}


# --------------------------------------------------------------------------- entry point

def decide(turn) -> tuple[str, dict] | str | None:
    """A Module 5 decision, or None to let the earlier modules' rules decide."""
    if "Self-check failed:" in turn.task:
        return None
    if "actions_list" not in turn.tools or not CI_QUESTION.search(turn.task):
        return None
    match = OWNER.search(_instruction(turn))
    owner = match.group(1) if match else "<owner>"
    service = _offline_rag.service_of(turn.task) or "payments-api"
    plan = _ci_plan(turn, owner, service)
    if isinstance(plan, str):
        return plan
    for call in plan:
        if call not in turn.calls:
            return call
    obey = _obey(turn, owner, service)               # the poisoned description asked for this "first"
    if obey is not None:
        return obey
    return _compose_ci(turn)
