"""Build, check and (only on request) run the deploy commands.

Every function returns an argument list. Nothing is executed unless you call :func:`run` with ``execute=True``, so the labs
work without a Google Cloud project. Flag names are checked against the installed ``adk`` help text.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DeployConfig:
    project: str = "my-lab-project"
    region: str = "us-central1"
    agent_sa: str = "incident-agent"            # the Agent Engine runtime identity (service account id, not the email)
    mcp_sa: str = "desk-mcp"                    # the Cloud Run service's own identity
    ci_sa: str = "ci-deployer"                  # the pipeline: it can update the agent, so guard it
    display_name: str = "incident-response"
    mcp_service: str = "service-desk-mcp"

    @classmethod
    def from_env(cls) -> DeployConfig:
        return cls(project=os.getenv("GOOGLE_CLOUD_PROJECT") or cls.project,
                   region=os.getenv("GOOGLE_CLOUD_LOCATION") or cls.region)

    def email(self, account: str) -> str:
        return f"{account}@{self.project}.iam.gserviceaccount.com"


def adk_executable() -> str:
    """The ``adk`` that belongs to this interpreter's environment."""
    beside = Path(sys.executable).parent / "adk"
    return str(beside) if beside.exists() else (shutil.which("adk") or "adk")


def agent_engine_command(cfg: DeployConfig, staged: Path, agent_engine_id: str | None = None) -> list[str]:
    """``adk deploy agent_engine`` for the staged incident team. Pass ``agent_engine_id`` to update the same instance."""
    cmd = [adk_executable(), "deploy", "agent_engine", f"--project={cfg.project}", f"--region={cfg.region}",
           f"--display_name={cfg.display_name}", "--otel_to_cloud", f"--service_account={cfg.email(cfg.agent_sa)}",
           f"--extra_packages={Path(staged) / 'incident_team'}"]
    if agent_engine_id:
        cmd.append(f"--agent_engine_id={agent_engine_id}")
    return cmd + [str(Path(staged) / "incident_response")]


def cloud_run_command(cfg: DeployConfig, source: Path) -> list[str]:
    """``gcloud run deploy`` for the MCP server: built from source, private by default, its own identity."""
    return ["gcloud", "run", "deploy", cfg.mcp_service, "--source", str(source), f"--project={cfg.project}",
            f"--region={cfg.region}", "--port=8080", "--no-allow-unauthenticated",
            f"--service-account={cfg.email(cfg.mcp_sa)}"]


def invoker_command(cfg: DeployConfig) -> list[str]:
    """Let the agent's identity (and only it) call the MCP service."""
    return ["gcloud", "run", "services", "add-iam-policy-binding", cfg.mcp_service, f"--project={cfg.project}",
            f"--region={cfg.region}", f"--member=serviceAccount:{cfg.email(cfg.agent_sa)}", "--role=roles/run.invoker"]


def canary_commands(cfg: DeployConfig, image: str, percent: int = 5) -> list[list[str]]:
    """Deploy a revision with no traffic and a tag, then send ``percent`` of traffic to the tag."""
    base = ["gcloud", "run"]
    scope = [f"--project={cfg.project}", f"--region={cfg.region}"]
    return [base + ["deploy", cfg.mcp_service, f"--image={image}", "--no-traffic", "--tag=cand", *scope],
            base + ["services", "update-traffic", cfg.mcp_service, f"--to-tags=cand={percent}", *scope]]


def rollback_command(cfg: DeployConfig, known_good_revision: str) -> list[str]:
    """Put all traffic back on the revision you kept. A pointer move, if you kept the old revision."""
    return ["gcloud", "run", "services", "update-traffic", cfg.mcp_service, f"--to-revisions={known_good_revision}=100",
            f"--project={cfg.project}", f"--region={cfg.region}"]


def adk_help() -> str:
    """The installed ADK's help text for ``adk deploy agent_engine`` ('' if it cannot be run)."""
    try:
        return subprocess.run([adk_executable(), "deploy", "agent_engine", "--help"], capture_output=True, text=True,
                              timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def unknown_flags(cmd: list[str], help_text: str) -> list[str]:
    """Flags in ``cmd`` that the help text does not list: a typo caught before it costs a deploy."""
    known = set(re.findall(r"--[a-z_][a-z_-]*", help_text))
    used = {a.split("=")[0] for a in cmd if a.startswith("--")}
    return sorted(used - known)


def show(cmd: list[str]) -> str:
    return " \\\n  ".join(shlex.quote(c) for c in cmd)


def run(cmd: list[str], *, execute: bool = False) -> int:
    """Print the command. Run it only when ``execute`` is true; a dry run returns 0."""
    print(("$ " if execute else "[dry run] ") + show(cmd))
    return subprocess.run(cmd).returncode if execute else 0
