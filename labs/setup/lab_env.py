"""Shared notebook helpers for the course labs.

Every lab notebook starts with::

    lab = configure(work_dir=Path.cwd().parent)

which loads the repo-root ``.env``, decides whether the lab runs on Gemini on
Google Cloud or on the offline stand-in, makes the module folder importable and
prints a one-screen status table. Nothing here prints secret values.
"""

from __future__ import annotations

import contextlib
import importlib
import logging
import os
import sys
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

OFFLINE_MODEL = "offline-stand-in"
CLOUD_VARS = ("GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION", "AGENT_MODEL")
# ADK logs a full traceback when a run fails, even when the caller catches the error.
ADK_ERROR_LOGGERS = (
    "google_adk.google.adk.runners",
    "google_adk.google.adk.workflow._node_runner",
)


@dataclass(frozen=True)
class LabConfig:
    """What the notebook is running against."""

    mode: str  # "gemini" or "offline"
    model: str
    work_dir: Path

    @property
    def offline(self) -> bool:
        return self.mode == "offline"


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes"}


def adc_status() -> tuple[bool, str]:
    """Return whether Application Default Credentials resolve, without printing them."""
    try:
        import google.auth

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # user ADC warns about a missing quota project
            credentials, _ = google.auth.default()
        return True, type(credentials).__name__
    except Exception as exc:  # DefaultCredentialsError and friends
        return False, exc.__class__.__name__


def cloud_problems() -> list[str]:
    """List what stops a Gemini-on-Google-Cloud run, or [] when everything is set."""
    problems = [f"{name} is not set" for name in CLOUD_VARS if not os.getenv(name)]
    if not (_truthy(os.getenv("GOOGLE_GENAI_USE_ENTERPRISE")) or _truthy(os.getenv("GOOGLE_GENAI_USE_VERTEXAI"))):
        problems.append("GOOGLE_GENAI_USE_ENTERPRISE / GOOGLE_GENAI_USE_VERTEXAI are not True")
    ok, detail = adc_status()
    if not ok:
        problems.append(f"Application Default Credentials not found ({detail})")
    return problems


def configure(work_dir: Path) -> LabConfig:
    """Load .env, choose Gemini or the offline stand-in, and make ``work_dir`` importable."""
    load_dotenv(find_dotenv(usecwd=True))
    warnings.filterwarnings("ignore", category=UserWarning, module=r"google\.adk.*")
    warnings.filterwarnings("ignore", message=r".*quota project.*")  # user ADC on a laptop
    work_dir = Path(work_dir).resolve()
    if str(work_dir) not in sys.path:
        sys.path.insert(0, str(work_dir))

    model = os.getenv("AGENT_MODEL", "")
    if model.startswith("offline-"):
        mode, note = "offline", "AGENT_MODEL selects the offline stand-in."
    else:
        problems = cloud_problems()
        if problems:
            os.environ["AGENT_MODEL"] = model = OFFLINE_MODEL
            mode = "offline"
            note = "Google Cloud is not configured (" + "; ".join(problems) + "). Switched to the offline stand-in."
        else:
            mode, note = "gemini", "Gemini on Google Cloud through Application Default Credentials."

    rows = [
        ("Mode", "✅ Gemini" if mode == "gemini" else "⚠️  offline stand-in (scripted, not a model)"),
        ("AGENT_MODEL", model),
        ("GOOGLE_CLOUD_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION") or "—"),
        ("GOOGLE_CLOUD_PROJECT", "set" if os.getenv("GOOGLE_CLOUD_PROJECT") else "not set"),
        ("Working folder", _short(work_dir)),
    ]
    width = max(len(k) for k, _ in rows)
    for key, value in rows:
        print(f"{key:<{width}}  {value}")
    print(f"\nNote: {note}")
    return LabConfig(mode=mode, model=model, work_dir=work_dir)


def _short(path: Path) -> str:
    parts = path.parts
    return str(Path(*parts[parts.index("labs"):])) if "labs" in parts else str(path)


def load_agent(package: str = "service_desk_agent"):
    """Re-import ``package`` from disk (after %%writefile or an edit) and return its root_agent."""
    for name in [m for m in sys.modules if m == package or m.startswith(package + ".")]:
        del sys.modules[name]
    importlib.invalidate_caches()
    return importlib.import_module(f"{package}.agent").root_agent


def fresh_import(module: str):
    """Re-import ``module`` and the rest of its top-level package from disk, and return it.

    Use it after a ``%%writefile`` cell rewrites a file in the package, e.g.
    ``agent_m02 = fresh_import("service_desk_agent.agent_m02")``.
    """
    package = module.split(".")[0]
    for name in [m for m in sys.modules if m == package or m.startswith(package + ".")]:
        del sys.modules[name]
    importlib.invalidate_caches()
    return importlib.import_module(module)


def reload_module(name: str):
    """Re-import a top-level module such as ``harness`` after it was rewritten on disk."""
    sys.modules.pop(name, None)
    importlib.invalidate_caches()
    return importlib.import_module(name)


@contextlib.contextmanager
def quiet_adk_errors() -> Iterator[None]:
    """Silence ADK's duplicate traceback logs while the caller handles the exception itself."""
    loggers = [logging.getLogger(name) for name in ADK_ERROR_LOGGERS]
    levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.setLevel(logging.CRITICAL)
    try:
        yield
    finally:
        for logger, level in zip(loggers, levels):
            logger.setLevel(level)


def patch_file(path: Path | str, old: str, new: str) -> str:
    """Replace ``old`` with ``new`` exactly once in ``path``.

    Safe to rerun: when ``old`` is gone and ``new`` is present, the patch counts as applied.
    """
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 1:
        path.write_text(text.replace(old, new), encoding="utf-8")
        return f"{_short(path.resolve())}: patched"
    if count == 0 and new and new in text:
        return f"{_short(path.resolve())}: already up to date"
    raise ValueError(f"{path}: expected the old text exactly once, found it {count} times")


def expect(condition: bool, message: str) -> None:
    """A soft check for model behaviour: print ✅ or ⚠️ instead of raising.

    Code contracts use ``assert``. Model behaviour is non-deterministic, so a miss is
    something to look at in the trace, not a broken notebook.
    """
    print(("✅ " if condition else "⚠️  ") + message)
