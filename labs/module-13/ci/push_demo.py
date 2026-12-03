#!/usr/bin/env python
"""Wire the pipeline into a git push and push two prompt changes: one good, one regressed.

Everything happens in a temporary directory: a bare "remote", a clone with a ``pre-push`` hook that runs ``run_ci.py``, and two
commits. The hook stands in for the CI server (a real one runs ``agent-ci.yml`` on the pull request and blocks the merge).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
GIT = ["git", "-c", "user.name=lab", "-c", "user.email=lab@example.com", "-c", "init.defaultBranch=main"]


def git(*args: str, cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run([*GIT, *args], cwd=cwd, capture_output=True, text=True, check=check)


def make_repo(root: Path) -> Path:
    """A clone whose ``pre-push`` hook runs the pipeline on ``prompts/diagnostics.txt``. Returns the clone."""
    remote, work = root / "origin.git", root / "work"
    git("init", "--bare", str(remote), cwd=root)
    git("clone", str(remote), str(work), cwd=root)
    (work / "prompts").mkdir()
    shutil.copy(HERE / "prompts" / "diagnostics.v1.txt", work / "prompts" / "diagnostics.txt")
    git("add", ".", cwd=work)
    git("commit", "-m", "diagnostics prompt v1", cwd=work)
    git("push", "-u", "origin", "main", cwd=work)          # the first push has no hook yet: v1 is what production runs
    hook = work / ".git" / "hooks" / "pre-push"
    hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{HERE / "ci" / "run_ci.py"}" --skip-tests '
                    f'--candidate "$(git rev-parse --show-toplevel)/prompts/diagnostics.txt"\n')
    hook.chmod(0o755)
    return work


def push_change(work: Path, prompt: str, message: str) -> subprocess.CompletedProcess:
    shutil.copy(HERE / "prompts" / prompt, work / "prompts" / "diagnostics.txt")
    git("commit", "-am", message, cwd=work)
    return git("push", "origin", "main", cwd=work, check=False)


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="m13-push-"))
    work = make_repo(root)
    for prompt, message in (("diagnostics.v2-clearer.txt", "clearer citation wording"),
                            ("diagnostics.v3-faster.txt", "make diagnostics faster and cheaper")):
        print(f"\n$ git commit -m {message!r} && git push origin main")
        out = push_change(work, prompt, message)
        print((out.stdout + out.stderr).rstrip())
        print(f"-> push exit code {out.returncode} ({'accepted' if out.returncode == 0 else 'REJECTED by the gate'})")
        if out.returncode:
            git("reset", "--hard", "HEAD~1", cwd=work)       # the blocked change never reaches main
    shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    sys.exit(main())
