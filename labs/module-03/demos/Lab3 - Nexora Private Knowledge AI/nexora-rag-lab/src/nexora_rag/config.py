"""Settings are read from the environment (.env). No credentials live in source code."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


class ConfigError(RuntimeError):
    """A required setting is missing or invalid. The message says which one."""


def _get(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    return value if value not in (None, "") else default


def _int(name: str, default: int | None = None) -> int | None:
    raw = _get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc


def _float(name: str, default: float) -> float:
    raw = _get(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from exc


def _json(name: str, default: dict) -> dict:
    raw = _get(name)
    if raw is None:
        return default
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{name} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be a JSON object")
    return value


@dataclass(frozen=True)
class Settings:
    project: str | None
    region: str | None
    chat_endpoint: str | None
    embed_endpoint: str | None
    embed_instance: dict
    chat_instance: dict
    embed_mode: str
    chat_mode: str
    embed_batch: int
    use_task_prefix: bool
    embed_dim: int | None
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str | None
    chunk_size: int
    chunk_overlap: int
    top_k: int
    abstain_distance: float
    chat_max_tokens: int
    chat_temperature: float

    def require_cloud(self) -> None:
        missing = [
            n
            for n, v in (
                ("GCP_PROJECT_ID", self.project),
                ("GCP_REGION", self.region),
                ("CHAT_ENDPOINT_ID", self.chat_endpoint),
                ("EMBED_ENDPOINT_ID", self.embed_endpoint),
            )
            if not v
        ]
        if missing:
            raise ConfigError("Missing in .env: " + ", ".join(missing))

    def require_dim(self) -> int:
        if not self.embed_dim:
            raise ConfigError(
                "EMBED_DIM is empty. Run scripts/01_probe_endpoints.py (Phase 2) and copy the value it prints into .env."
            )
        return self.embed_dim


def load() -> Settings:
    s = Settings(
        project=_get("GCP_PROJECT_ID"),
        region=_get("GCP_REGION"),
        chat_endpoint=_get("CHAT_ENDPOINT_ID"),
        embed_endpoint=_get("EMBED_ENDPOINT_ID"),
        embed_instance=_json("EMBED_INSTANCE_JSON", {"content": "{text}"}),
        chat_instance=_json(
            "CHAT_INSTANCE_JSON",
            {"prompt": "{prompt}", "max_tokens": "{max_tokens}", "temperature": "{temperature}"},
        ),
        embed_mode=_get("EMBED_CALL_MODE", "predict"),
        chat_mode=_get("CHAT_CALL_MODE", "predict"),
        embed_batch=_int("EMBED_BATCH_SIZE", 8),
        use_task_prefix=_get("EMBED_USE_TASK_PREFIX", "true").lower() == "true",
        embed_dim=_int("EMBED_DIM"),
        db_host=_get("DB_HOST", "localhost"),
        db_port=_int("DB_PORT", 5432),
        db_name=_get("DB_NAME", "nexora_rag"),
        db_user=_get("DB_USER", "postgres"),
        db_password=_get("DB_PASSWORD"),
        chunk_size=_int("CHUNK_SIZE", 900),
        chunk_overlap=_int("CHUNK_OVERLAP", 150),
        top_k=_int("TOP_K", 5),
        abstain_distance=_float("ABSTAIN_DISTANCE", 0.60),
        chat_max_tokens=_int("CHAT_MAX_TOKENS", 400),
        chat_temperature=_float("CHAT_TEMPERATURE", 0.1),
    )
    for mode_name, mode in (("EMBED_CALL_MODE", s.embed_mode), ("CHAT_CALL_MODE", s.chat_mode)):
        if mode not in ("predict", "raw"):
            raise ConfigError(f"{mode_name} must be 'predict' or 'raw', got {mode!r}")
    if s.chunk_overlap >= s.chunk_size:
        raise ConfigError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
    return s
