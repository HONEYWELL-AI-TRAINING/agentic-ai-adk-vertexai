"""Scores: the numbers that turn a trace into a dashboard row (answer quality, resolved, guardrail, cost, feedback).

A score belongs to a trace (or a session). Every score is kept locally; when Langfuse keys exist it is also sent through
Langfuse's public REST API (``POST /api/public/scores``), authenticated like the OTLP endpoint with the key pair.
"""

from __future__ import annotations

import base64
import os
from dataclasses import dataclass, field

import httpx

from .telemetry import langfuse_endpoint


@dataclass
class ScoreBook:
    """Collects scores for one session of the lab. ``rows`` feeds the local dashboard."""

    send_to_langfuse: bool = True
    rows: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def add(self, trace_id: str, name: str, value: float | bool | str, *, comment: str = "", session_id: str = "") -> dict:
        if isinstance(value, bool):
            data_type, number = "BOOLEAN", 1.0 if value else 0.0
        elif isinstance(value, str):
            data_type, number = "CATEGORICAL", value
        else:
            data_type, number = "NUMERIC", float(value)
        row = {"trace_id": trace_id, "name": name, "value": number, "data_type": data_type, "comment": comment, "session_id": session_id}
        self.rows.append(row)
        return row

    def push(self) -> int:
        """Send the scores that were not sent yet. Returns how many Langfuse accepted; failures are listed in ``errors``."""
        target = langfuse_endpoint() if self.send_to_langfuse else None
        if not target:
            return 0
        host, headers = target
        auth = {"Authorization": headers["Authorization"], "Content-Type": "application/json"}
        sent = 0
        with httpx.Client(timeout=20) as client:
            for row in self.rows:
                if row.get("sent"):
                    continue
                body = {"traceId": row["trace_id"], "name": row["name"], "value": row["value"], "dataType": row["data_type"]}
                if row["comment"]:
                    body["comment"] = row["comment"]
                try:
                    reply = client.post(f"{host}/api/public/scores", headers=auth, json=body)
                    if reply.status_code < 300:
                        row["sent"] = True
                        sent += 1
                    else:
                        self.errors.append(f"{row['name']}: HTTP {reply.status_code}")
                except httpx.HTTPError as exc:
                    self.errors.append(f"{row['name']}: {exc.__class__.__name__}")
        return sent

    def by_name(self, name: str) -> list[dict]:
        return [r for r in self.rows if r["name"] == name]
