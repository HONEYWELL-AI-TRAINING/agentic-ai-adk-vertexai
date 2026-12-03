"""Module 13 tests: the release record, staging, the deploy commands, the private MCP service and the gate. No model, no network.

    python test_release.py            # from labs/module-13 (pytest also works if you have it)
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["AGENT_MODEL"] = "offline-stand-in"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from release import deploy, gate, mcpcheck, record, stage  # noqa: E402
from release.candidates import behaviour_of  # noqa: E402
from release.settings import M09, PROMPTS, use_modules  # noqa: E402

V1, V2, V3 = (PROMPTS / n for n in ("diagnostics.v1.txt", "diagnostics.v2-clearer.txt", "diagnostics.v3-faster.txt"))


def test_baseline_prompt_matches_module_09():
    sys.path.insert(0, str(M09))
    from incident_team.team import DIAGNOSTICS_INSTRUCTION
    assert V1.read_text(encoding="utf-8").strip() == DIAGNOSTICS_INSTRUCTION.strip()


def test_release_id_changes_with_any_pin():
    base = record.current_release(V1)
    assert record.current_release(V1) == base
    assert record.current_release(V2)["release_id"] != base["release_id"]
    other = record.release_record({"diagnostics": V1}, {**base["models"], "diagnostics": "gemini-x"}, None, base["tools"], base["golden"])
    assert other["release_id"] != base["release_id"]


def test_staging_needs_the_data_folder():
    with tempfile.TemporaryDirectory() as tmp:
        assert not stage.smoke(stage.stage_team(Path(tmp) / "a", ("incident_team",)))["ok"]
        ok = stage.smoke(stage.stage_team(Path(tmp) / "b"))
        assert ok["ok"] and "DEP-8807" in ok["text"]


def test_deploy_commands_use_real_flags_and_a_private_service():
    cfg = deploy.DeployConfig()
    cmd = deploy.agent_engine_command(cfg, Path("/tmp/s"))
    assert deploy.unknown_flags(cmd, deploy.adk_help()) == []
    assert "--otel_to_cloud" in cmd and cmd[-1].endswith("incident_response")
    assert "--no-allow-unauthenticated" in deploy.cloud_run_command(cfg, Path("src"))
    assert "--to-revisions=r-42=100" in deploy.rollback_command(cfg, "r-42")
    assert "roles/run.invoker" in deploy.invoker_command(cfg)[-1]


def test_mcp_service_refuses_anonymous_requests():
    assert mcpcheck.anonymous_check() == {"health": 200, "mcp_anonymous": 401}


def test_behaviour_reading_and_the_gate():
    assert behaviour_of(V1.read_text()) == behaviour_of(V2.read_text()) == "baseline"
    assert behaviour_of(V3.read_text()) == "regressed"
    base = gate.run_side(V1, "baseline")
    assert gate.release_gate(base, gate.run_side(V2, "candidate")) == []
    reasons = gate.release_gate(base, gate.run_side(V3, "candidate"))
    assert any(r.startswith("diagnostics:") for r in reasons)
    assert gate.release_gate(base, gate.run_side(V3, "c", ids=gate.SPOT_CHECK))[0].startswith("the two sides")


def test_three_hand_picked_tickets_cannot_see_the_regression():
    base, cand = (gate.run_side(p, "x", ids=gate.SPOT_CHECK) for p in (V1, V3))
    assert gate.release_gate(base, cand) == []


if __name__ == "__main__":
    use_modules()
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"ok  {name}")
    print(f"{len(tests)} passed")
