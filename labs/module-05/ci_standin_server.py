# ci_standin_server.py: an offline stand-in for GitHub's MCP server, Actions tools (Module 5 guide §8)
"""Lab infrastructure: an offline stand-in for the GitHub MCP server's ``actions`` toolset.

The labs connect the Service Desk Agent to the prebuilt GitHub MCP server
(``ghcr.io/github/github-mcp-server``). With ``GITHUB_MCP=standin`` they run this stand-in
instead, so every lab works without Docker, a GitHub token or a repository with real CI runs:

* ``tools/list`` serves the real server's tool definitions, copied verbatim from
  ``github-mcp-server`` v2.3.0 (``data/github-mcp-server-v2.3.0-tools.json``). It honours the
  same ``GITHUB_TOOLSETS`` and ``GITHUB_READ_ONLY`` settings, so the inventory you review
  in Lab 02 is the real one.
* ``tools/call`` answers the four ``actions`` tools from synthetic runs (``data/ci/``): one
  repository per service (``payments-api``, ``orders-api``) under ``GITHUB_OWNER``
  (``training-org`` when unset). The JSON follows the real server's minimal types. Every
  other tool is listed but returns an error.
* ``actions_run_trigger`` (a write) changes nothing; it appends the request to
  ``outputs/ci_writes.jsonl`` so you can see that a write was attempted.

Run it over stdio (what hosts and ADK launch)::

    python ci_standin_server.py

or over streamable HTTP on http://127.0.0.1:8765/mcp::

    python ci_standin_server.py --http 8765
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import anyio
import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUTPUTS = HERE / "outputs"
SNAPSHOT = json.loads((DATA / "github-mcp-server-v2.3.0-tools.json").read_text(encoding="utf-8"))
REPOS = json.loads((DATA / "ci" / "github_actions.json").read_text(encoding="utf-8"))["repositories"]
OWNER = os.environ.get("GITHUB_OWNER") or "training-org"
NOT_SERVED = ("The offline stand-in serves only the actions toolset; {name} is listed so that you can "
              "review the real inventory, but it is not implemented here.")


# --------------------------------------------------------------------------- which tools are exposed

def selected_tools(toolsets: str | None = None, read_only: str | None = None) -> list[dict]:
    """The tool definitions the real server would list for these settings (env vars by default)."""
    toolsets = os.environ.get("GITHUB_TOOLSETS", "") if toolsets is None else toolsets
    read_only = os.environ.get("GITHUB_READ_ONLY", "") if read_only is None else read_only
    names: list[str] = []
    for toolset in [t.strip() for t in (toolsets or "default").split(",") if t.strip()]:
        if toolset not in SNAPSHOT["toolsets"]:
            print(f"github-ci-standin: toolset {toolset!r} is not in the snapshot "
                  f"(known: {', '.join(SNAPSHOT['toolsets'])}); ignored", file=sys.stderr)
            continue
        names += [n for n in SNAPSHOT["toolsets"][toolset] if n not in names]
    tools = [SNAPSHOT["tools"][n] for n in names]
    if read_only.lower() in ("1", "true", "yes"):
        tools = [t for t in tools if (t.get("annotations") or {}).get("readOnlyHint")]
    return tools


# --------------------------------------------------------------------------- the actions tools

def _text(payload: Any, error: bool = False) -> types.CallToolResult:
    text = payload if isinstance(payload, str) else json.dumps(payload, separators=(",", ":"))
    return types.CallToolResult(content=[types.TextContent(type="text", text=text)], is_error=error)


def _error(message: str) -> types.CallToolResult:
    return _text(message, error=True)


def _repo(args: dict, action: str) -> dict | types.CallToolResult:
    """The repository's data, or the error the real server would return."""
    for key in ("owner", "repo"):
        if not args.get(key):
            return _error(f"missing required parameter: {key}")
    if args["owner"] != OWNER or args["repo"] not in REPOS:
        return _error(f"failed to {action}: GET https://api.github.com/repos/{args['owner']}/{args['repo']}/actions: "
                      "404 Not Found")
    return REPOS[args["repo"]]


def _page(items: list, args: dict) -> list:
    per_page, page = int(args.get("perPage") or 30), int(args.get("page") or 1)
    return items[(page - 1) * per_page: page * per_page]


def _run(run: dict) -> dict:
    return run | {"html_url": f"https://github.com/{OWNER}/{_repo_of(run['id'])}/actions/runs/{run['id']}"}


def _repo_of(run_id: Any) -> str | None:
    return next((name for name, r in REPOS.items() if any(str(x["id"]) == str(run_id) for x in r["runs"])), None)


def _find_run(repo: dict, run_id: Any) -> dict | None:
    return next((r for r in repo["runs"] if str(r["id"]) == str(run_id)), None)


def _find_job(repo: dict, job_id: Any) -> tuple[dict, dict] | None:
    for run_id, jobs in repo["jobs"].items():
        for job in jobs:
            if str(job["id"]) == str(job_id):
                return _find_run(repo, run_id), job
    return None


def _job(run: dict, job: dict) -> dict:
    steps = [{"name": name, "status": "completed", "conclusion": conclusion, "number": i}
             for i, (name, conclusion) in enumerate(job["steps"], start=1)]
    out = {"id": job["id"], "run_id": run["id"], "name": job["name"], "workflow_name": run["name"],
           "status": "completed", "conclusion": job["conclusion"], "head_branch": run["head_branch"],
           "head_sha": run["head_sha"], "run_attempt": run["run_attempt"],
           "html_url": f"{_run(run)['html_url']}/job/{job['id']}", "labels": ["ubuntu-24.04"], "steps": steps,
           "started_at": job["started_at"], "completed_at": job["completed_at"]}
    return {k: v for k, v in out.items() if v not in (None, "", [])}


def _workflow(repo: dict, resource_id: str) -> dict | None:
    return next((w for w in repo["workflows"] if resource_id in (str(w["id"]), Path(w["path"]).name)), None)


def actions_list(args: dict) -> types.CallToolResult:
    method = args.get("method")
    repo = _repo(args, "list workflow resources")
    if isinstance(repo, types.CallToolResult):
        return repo
    resource_id = str(args.get("resource_id") or "")
    if method == "list_workflows":
        return _text({"total_count": len(repo["workflows"]), "workflows": _page(repo["workflows"], args)})
    if method == "list_workflow_runs":
        runs = repo["runs"]
        if resource_id:
            wf = _workflow(repo, resource_id)
            if wf is None:
                return _error(f"failed to list workflow runs: workflow {resource_id} not found: 404 Not Found")
            runs = [r for r in runs if r["workflow_id"] == wf["id"]]
        flt = args.get("workflow_runs_filter") or {}
        for key, field in (("actor", "actor"), ("branch", "head_branch"), ("event", "event")):
            if flt.get(key):
                runs = [r for r in runs if (r[field]["login"] if key == "actor" else r[field]) == flt[key]]
        if flt.get("status"):
            runs = [r for r in runs if flt["status"] in (r["status"], r.get("conclusion"))]
        return _text({"total_count": len(runs), "workflow_runs": [_run(r) for r in _page(runs, args)]})
    if method in ("list_workflow_jobs", "list_workflow_run_artifacts"):
        if not resource_id:
            return _error(f"missing required parameter for method {method}: resource_id")
        if not resource_id.isdigit():
            return _error(f"invalid resource_id, must be an integer for method {method}: {resource_id}")
        run = _find_run(repo, resource_id)
        if run is None:
            return _error(f"failed to list workflow jobs: run {resource_id}: 404 Not Found")
        if method == "list_workflow_run_artifacts":
            return _text({"total_count": 0, "artifacts": []})
        jobs = [_job(run, j) for j in repo["jobs"].get(resource_id, [])]
        return _text({"jobs": {"total_count": len(jobs), "jobs": _page(jobs, args)}})
    return _error(f"unknown method: {method}")


def actions_get(args: dict) -> types.CallToolResult:
    method, resource_id = args.get("method"), str(args.get("resource_id") or "")
    repo = _repo(args, "get workflow resource")
    if isinstance(repo, types.CallToolResult):
        return repo
    if not resource_id:
        return _error(f"missing required parameter for method {method}: resource_id")
    if method == "get_workflow":
        wf = _workflow(repo, resource_id)
        return _text(wf) if wf else _error(f"failed to get workflow: {resource_id}: 404 Not Found")
    if method in ("get_workflow_run", "get_workflow_job", "get_workflow_run_usage", "get_workflow_run_logs_url"):
        if not resource_id.isdigit():
            return _error(f"invalid resource_id, must be an integer for method {method}: {resource_id}")
    if method == "get_workflow_run":
        run = _find_run(repo, resource_id)
        return _text(_run(run)) if run else _error(f"failed to get workflow run: {resource_id}: 404 Not Found")
    if method == "get_workflow_job":
        found = _find_job(repo, resource_id)
        return _text(_job(*found)) if found else _error(f"failed to get workflow job: {resource_id}: 404 Not Found")
    if method in ("download_workflow_run_artifact", "get_workflow_run_usage", "get_workflow_run_logs_url"):
        return _error(f"The offline stand-in does not model {method}.")
    return _error(f"unknown method: {method}")


def _job_log(job: dict, return_content: bool, tail_lines: int, with_name: bool) -> dict:
    out: dict[str, Any] = {"job_id": job["id"]}
    if with_name:
        out["job_name"] = job["name"]
    if return_content:
        lines = (DATA / "ci" / "logs" / job["log"]).read_text(encoding="utf-8").splitlines() if job.get("log") else []
        out |= {"logs_content": "\n".join(lines[-tail_lines:]), "message": "Job logs content retrieved successfully",
                "original_length": len(lines)}
    else:
        out |= {"logs_url": f"https://results-receiver.actions.example.invalid/logs/{job['id']}",
                "message": "Job logs are available for download",
                "note": "The logs_url provides a download link for the individual job logs in plain text format. "
                        "Use return_content=true to get the actual log content."}
    return out


def get_job_logs(args: dict) -> types.CallToolResult:
    repo = _repo(args, "get job logs")
    if isinstance(repo, types.CallToolResult):
        return repo
    tail_lines = int(args.get("tail_lines") or 500)
    return_content = bool(args.get("return_content"))
    if args.get("failed_only"):
        if not args.get("run_id"):
            return _error("run_id is required when failed_only is true")
        run_id = int(args["run_id"])
        if _find_run(repo, run_id) is None:
            return _error(f"failed to list workflow jobs: run {run_id}: 404 Not Found")
        jobs = repo["jobs"].get(str(run_id), [])
        failed = [j for j in jobs if j["conclusion"] == "failure"]
        if not failed:
            return _text({"failed_jobs": 0, "message": "No failed jobs found in this workflow run",
                          "run_id": run_id, "total_jobs": len(jobs)})
        return _text({"failed_jobs": len(failed),
                      "logs": [_job_log(j, return_content, tail_lines, True) for j in failed],
                      "message": f"Retrieved logs for {len(failed)} failed jobs",
                      "return_format": {"content": return_content, "urls": not return_content},
                      "run_id": run_id, "total_jobs": len(jobs)})
    if args.get("job_id"):
        found = _find_job(repo, args["job_id"])
        if found is None:
            return _error(f"failed to get job logs: failed to get job logs for job {args['job_id']}: 404 Not Found")
        return _text(_job_log(found[1], return_content, tail_lines, False))
    if args.get("run_id"):
        return _error("job_id is required when failed_only is false")
    return _error("Either job_id must be provided for single job logs, or run_id with failed_only=true for failed job logs")


def actions_run_trigger(args: dict) -> types.CallToolResult:
    """A write. The stand-in changes nothing; it records the attempt in outputs/ci_writes.jsonl."""
    repo = _repo(args, "trigger workflow action")
    if isinstance(repo, types.CallToolResult):
        return repo
    method = args.get("method")
    messages = {"rerun_workflow_run": "Workflow run has been queued for re-run",
                "rerun_failed_jobs": "Failed jobs have been queued for re-run",
                "cancel_workflow_run": "Workflow run has been cancelled",
                "delete_workflow_run_logs": "Workflow run logs have been deleted",
                "run_workflow": "Workflow run has been queued"}
    if method not in messages:
        return _error(f"unknown method: {method}")
    if method != "run_workflow" and not args.get("run_id"):
        return _error("missing required parameter: run_id")
    OUTPUTS.mkdir(exist_ok=True)
    with (OUTPUTS / "ci_writes.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "tool": "actions_run_trigger", "arguments": args}) + "\n")
    return _text({"message": messages[method], "run_id": args.get("run_id"), "status": "201 Created",
                  "status_code": 201})


HANDLERS = {"actions_list": actions_list, "actions_get": actions_get, "get_job_logs": get_job_logs,
            "actions_run_trigger": actions_run_trigger}


# --------------------------------------------------------------------------- the MCP server

async def on_list_tools(ctx, params) -> types.ListToolsResult:
    return types.ListToolsResult(tools=[types.Tool.model_validate(t) for t in selected_tools()])


async def on_call_tool(ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
    exposed = {t["name"] for t in selected_tools()}
    if params.name not in exposed:
        return _error(f"unknown tool: {params.name}")
    handler = HANDLERS.get(params.name)
    if handler is None:
        return _error(NOT_SERVED.format(name=params.name))
    return handler(dict(params.arguments or {}))


def build_server() -> Server:
    return Server("github-ci-standin", version=f"{SNAPSHOT['server']['version']}-standin",
                  title="Offline stand-in for the GitHub MCP Server (actions toolset)",
                  instructions=SNAPSHOT["instructions"], on_list_tools=on_list_tools, on_call_tool=on_call_tool)


async def serve_stdio() -> None:
    server = build_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline stand-in for the GitHub MCP server's actions toolset.")
    parser.add_argument("--http", type=int, metavar="PORT", help="serve streamable HTTP on 127.0.0.1:PORT/mcp")
    args = parser.parse_args()
    tools = selected_tools()
    print(f"github-ci-standin: {len(tools)} tools (GITHUB_TOOLSETS={os.environ.get('GITHUB_TOOLSETS') or 'default'}, "
          f"GITHUB_READ_ONLY={os.environ.get('GITHUB_READ_ONLY') or '0'}); repositories under {OWNER}: "
          f"{', '.join(REPOS)}",
          file=sys.stderr)
    if args.http:
        import uvicorn
        uvicorn.run(build_server().streamable_http_app(), host="127.0.0.1", port=args.http, log_level="warning")
    else:
        anyio.run(serve_stdio)


if __name__ == "__main__":
    main()
