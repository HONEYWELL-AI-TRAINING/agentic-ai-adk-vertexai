"""Instructor demo console for Module 13: three scenes, each mapped to a lab. Offline; no Google Cloud project needed.

    python demo.py deploy     # stage the team, prove it runs alone, build the deploy commands, check the MCP service is private  (Lab 01)
    python demo.py gate       # three hand-picked tickets say ship; the full benchmark says blocked                               (Lab 02)
    python demo.py push       # a git push of a regressed prompt is rejected, a good one is accepted                              (Lab 02)
    python demo.py show       # all three, no prompts
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "setup")]
os.environ.setdefault("AGENT_MODEL", "offline-stand-in")

from release import deploy, gate, mcpcheck, record, stage  # noqa: E402
from release.settings import PROMPTS  # noqa: E402

V1, V2, V3 = (PROMPTS / n for n in ("diagnostics.v1.txt", "diagnostics.v2-clearer.txt", "diagnostics.v3-faster.txt"))


def banner(text: str) -> None:
    print(f"\n{'=' * 100}\n{text}\n{'=' * 100}")


def scene_deploy() -> None:
    banner("Scene 1: ship it. Stage the team, prove it runs alone, build the commands")
    rec = record.current_release(V1)
    print(f"release {rec['release_id']}: prompt {rec['prompts']['diagnostics']} · tools {rec['tools']} · golden {rec['golden']} · models {set(rec['models'].values())}")
    with tempfile.TemporaryDirectory() as tmp:
        print("\nstaged with the package only (what --extra_packages ships if you forget the data):")
        print("  ", stage.smoke(stage.stage_team(Path(tmp) / "a", ("incident_team",))))
        print("staged with the package and its data:")
        out = stage.smoke(stage.stage_team(Path(tmp) / "b"))
        print("  ", {"ok": out["ok"], "text": out["text"]})
        print()
        cfg = deploy.DeployConfig.from_env()
        deploy.run(deploy.agent_engine_command(cfg, Path(tmp) / "b"))
    print()
    deploy.run(deploy.cloud_run_command(cfg, Path("labs/module-13/deploy/mcp_service")))
    print(f"\nanonymous request to the MCP service: {mcpcheck.anonymous_check()}  (401 = private by default)")


def scene_gate() -> None:
    banner("Scene 2: three hand-picked tickets vs the full benchmark")
    print("v3 'make diagnostics faster and cheaper' on the three tickets the developer tried:")
    base, cand = (gate.run_side(p, "x", ids=gate.SPOT_CHECK) for p in (V1, V3))
    from evalkit import scorecard
    print(scorecard.format_card(scorecard.scorecard(base), "v1"))
    print(scorecard.format_card(scorecard.scorecard(cand), "v3"))
    print("gate on those three:", gate.release_gate(base, cand) or "no reasons: SHIP")
    print("\nthe same change, on the whole golden set (41 cases x 3 repeats):")
    gate.main(["--candidate", str(V3)])


def scene_push() -> None:
    banner("Scene 3: a push through the gate")
    sys.path.insert(0, str(HERE / "ci"))
    import push_demo
    push_demo.main()


SCENES = {"deploy": scene_deploy, "gate": scene_gate, "push": scene_push}


def main() -> None:
    arg = sys.argv[1] if len(sys.argv) > 1 else "show"
    if arg == "show":
        for scene in SCENES.values():
            scene()
    elif arg in SCENES:
        SCENES[arg]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
