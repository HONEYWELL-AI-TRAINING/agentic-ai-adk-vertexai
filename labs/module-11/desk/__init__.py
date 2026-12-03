"""Module 11 support code: a small service-desk agent, the guardrail layer around it and a red-team harness.

Importing the package registers the offline stand-in model (``desk/standin.py``), used when ``DESK_MODEL`` is unset.
"""

from . import standin  # noqa: F401  (registers the stand-in with ADK's model registry)
