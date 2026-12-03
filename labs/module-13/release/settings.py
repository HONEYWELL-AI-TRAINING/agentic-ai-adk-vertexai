"""Paths and the one place that makes Modules 6, 9 and 10 importable (they are imported, not copied)."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # labs/module-13
LABS = HERE.parent
M06, M09, M10, SETUP = LABS / "module-06", LABS / "module-09", LABS / "module-10", LABS / "setup"
PROMPTS = HERE / "prompts"
OUTPUT_DIR = HERE / "outputs"
DEPLOY = HERE / "deploy"
BASELINE_PROMPT = PROMPTS / "diagnostics.v1.txt"       # what production runs today


def use_modules() -> None:
    """Put the Module 10 evaluation kit and the shared lab helpers on ``sys.path`` (idempotent)."""
    for path in (M10, SETUP):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
