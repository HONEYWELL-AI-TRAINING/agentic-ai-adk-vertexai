"""Vertex AI endpoint clients for the shared Gemma chat and EmbeddingGemma endpoints.

The request format of a self-deployed endpoint is defined by its serving container, so it is NOT hard-coded.
You copy the sample request from the Vertex AI console into .env (EMBED_INSTANCE_JSON / CHAT_INSTANCE_JSON).
Responses are parsed structurally: the first numeric array is the vector, the first string is the text.
"""
from __future__ import annotations

import json
import time
from typing import Any

from .config import Settings


class ContractError(RuntimeError):
    """The endpoint answered, but not in a shape this client can use."""


class DimensionMismatch(ContractError):
    """The embedding length differs from EMBED_DIM / the database column. See INC-301."""


# ---------- pure helpers (unit-tested offline) ----------

def fill(template: Any, **values: Any) -> Any:
    """Replace "{name}" placeholders in a JSON-like template. An exact-string match keeps the value's type."""
    if isinstance(template, str):
        for key, value in values.items():
            token = "{" + key + "}"
            if template == token:
                return value
            if token in template:
                template = template.replace(token, str(value))
        return template
    if isinstance(template, list):
        return [fill(t, **values) for t in template]
    if isinstance(template, dict):
        return {k: fill(v, **values) for k, v in template.items()}
    return template


def _is_vector(seq: Any) -> bool:
    return (
        isinstance(seq, list)
        and len(seq) >= 8
        and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in seq)
    )


def find_vectors(obj: Any) -> list[list[float]]:
    """Return every numeric array (length >= 8) found in a nested response, in order."""
    if _is_vector(obj):
        return [[float(x) for x in obj]]
    found: list[list[float]] = []
    if isinstance(obj, dict):
        for v in obj.values():
            found.extend(find_vectors(v))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(find_vectors(v))
    return found


def extract_text(obj: Any) -> str:
    """Pull the generated text out of the common serving-container response shapes."""
    if isinstance(obj, str):
        text = obj
        if "\nOutput:\n" in text:  # some containers echo the prompt
            text = text.split("\nOutput:\n", 1)[1]
        return text.strip()
    if isinstance(obj, list) and obj:
        return extract_text(obj[0])
    if isinstance(obj, dict):
        if "choices" in obj and obj["choices"]:
            choice = obj["choices"][0]
            if isinstance(choice, dict):
                msg = choice.get("message")
                if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                    return msg["content"].strip()
                if isinstance(choice.get("text"), str):
                    return choice["text"].strip()
        for key in ("predictions", "generated_text", "text", "output", "content", "response"):
            if key in obj:
                return extract_text(obj[key])
    raise ContractError(f"Could not find generated text in response: {json.dumps(obj)[:300]}")


def format_document(text: str, title: str | None, use_prefix: bool) -> str:
    return f"title: {title or 'none'} | text: {text}" if use_prefix else text


def format_query(text: str, use_prefix: bool) -> str:
    return f"task: search result | query: {text}" if use_prefix else text


# ---------- clients ----------

_RETRYABLE = {"ServiceUnavailable", "ResourceExhausted", "DeadlineExceeded", "InternalServerError", "TooManyRequests"}


def _retry(fn, attempts: int = 3):
    for i in range(attempts):
        try:
            return fn()
        except ContractError:
            raise
        except Exception as exc:  # noqa: BLE001 - re-raised below unless clearly transient
            if type(exc).__name__ in _RETRYABLE and i < attempts - 1:
                time.sleep(2**i)
                continue
            raise


class VertexClient:
    def __init__(self, cfg: Settings):
        cfg.require_cloud()
        from google.cloud import aiplatform  # imported lazily so offline tests do not need the SDK

        aiplatform.init(project=cfg.project, location=cfg.region)
        self.cfg = cfg
        self._chat = aiplatform.Endpoint(cfg.chat_endpoint)
        self._embed = aiplatform.Endpoint(cfg.embed_endpoint)

    # --- low level ---
    def _predict(self, endpoint, mode: str, template: dict, per_item: list[dict]) -> list[Any]:
        if mode == "predict":
            instances = [fill(template, **v) for v in per_item]
            resp = _retry(lambda: endpoint.predict(instances=instances))
            return list(resp.predictions)
        out: list[Any] = []
        for v in per_item:
            body = json.dumps(fill(template, **v)).encode()
            resp = _retry(lambda b=body: endpoint.raw_predict(body=b, headers={"Content-Type": "application/json"}))
            out.append(resp.json())
        return out

    # --- embeddings ---
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed already-formatted input strings. Returns one vector per input, each validated against EMBED_DIM."""
        vectors: list[list[float]] = []
        step = max(1, self.cfg.embed_batch)
        for i in range(0, len(texts), step):
            batch = texts[i : i + step]
            preds = self._predict(self._embed, self.cfg.embed_mode, self.cfg.embed_instance, [{"text": t} for t in batch])
            if len(preds) != len(batch):
                raise ContractError(f"Embedding endpoint returned {len(preds)} predictions for {len(batch)} inputs")
            for p in preds:
                found = find_vectors(p)
                if not found:
                    raise ContractError(f"No numeric array in embedding response: {json.dumps(p)[:300]}")
                vectors.append(found[0])
        self.check_dimension(vectors)
        return vectors

    def check_dimension(self, vectors: list[list[float]]) -> None:
        expected = self.cfg.embed_dim
        for v in vectors:
            if expected and len(v) != expected:
                raise DimensionMismatch(
                    f"Endpoint returned {len(v)} dimensions but EMBED_DIM is {expected}. "
                    "Update EMBED_DIM and the database column together, then re-embed every chunk."
                )

    def embed_documents(self, items: list[tuple[str, str | None]]) -> list[list[float]]:
        return self.embed([format_document(t, title, self.cfg.use_task_prefix) for t, title in items])

    def embed_query(self, question: str) -> list[float]:
        return self.embed([format_query(question, self.cfg.use_task_prefix)])[0]

    # --- chat ---
    def chat(self, prompt: str) -> str:
        preds = self._predict(
            self._chat,
            self.cfg.chat_mode,
            self.cfg.chat_instance,
            [{"prompt": prompt, "max_tokens": self.cfg.chat_max_tokens, "temperature": self.cfg.chat_temperature}],
        )
        return extract_text(preds[0])
