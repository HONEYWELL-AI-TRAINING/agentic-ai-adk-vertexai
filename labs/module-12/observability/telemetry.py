"""Telemetry for the labs (guide section 2.2): one TracerProvider, a local span store, and Langfuse Cloud when keys exist.

``init_telemetry()`` is the only function a notebook calls. It always keeps every span in memory (so cost, latency and
the dashboards of Labs 02 and 03 work offline) and, when ``LANGFUSE_PUBLIC_KEY`` and ``LANGFUSE_SECRET_KEY`` are set,
also exports the same spans to Langfuse over OTLP/HTTP. Nothing here prints a key.

Three small pieces make the Langfuse dashboards useful. They are span processors and an exporter wrapper because ADK
emits plain OpenTelemetry spans and knows nothing about Langfuse:

* :class:`PropagateAttributes` copies trace-level attributes (user, tags, release, use case) from the OpenTelemetry
  context onto EVERY span, because Langfuse filters and aggregates reliably only when they are on every span.
* :class:`EnrichingExporter` adds the Langfuse fields ADK does not send: observation type, usage details and cost.
* :class:`RedactingExporter` is part of the enricher: personal data is masked before anything leaves the process.
"""

from __future__ import annotations

import base64
import json
import os
import re
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field

from opentelemetry import baggage, context, trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, Span, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import StatusCode

from .settings import price_for

# --- attribute names, in one place (guide 2.1: a semantic-convention rename is then a one-line fix) -----------------------
OP = "gen_ai.operation.name"
MODEL = "gen_ai.request.model"
TOK_IN = "gen_ai.usage.input_tokens"
TOK_OUT = "gen_ai.usage.output_tokens"
AGENT = "gen_ai.agent.name"
TOOL = "gen_ai.tool.name"
TOOL_TYPE = "gen_ai.tool.type"
CONVERSATION = "gen_ai.conversation.id"
LF = "langfuse."
TRACE_ATTRS = ("user.id", "session.id", "langfuse.environment", "langfuse.release", "langfuse.version")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\b0\d{2,3}[ -]?\d{3}[ -]?\d{4}\b")


def redact(text: str) -> str:
    """Mask e-mail addresses and phone numbers (Module 11 section 3.5 is the full treatment)."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def clip(text: str, limit: int = 1500) -> str:
    text = redact(text)
    return text if len(text) <= limit else text[:limit] + f"... [{len(text) - limit} more characters]"


# model-call content filed by plugin.TraceContentPlugin under ADK's event id: event id -> (input, output)
CONTENT: dict[str, tuple[str, str]] = {}


# --- 1. propagate trace-level attributes to every span ---------------------------------------------------------------------


class PropagateAttributes(SpanProcessor):
    """On every span start, copy the run's identity from OpenTelemetry baggage onto the span."""

    def on_start(self, span: Span, parent_context: context.Context | None = None) -> None:
        values = baggage.get_all(parent_context)
        for key in TRACE_ATTRS:
            if key in values:
                span.set_attribute(key, str(values[key]))
        if "tags" in values:
            span.set_attribute("langfuse.trace.tags", [t for t in str(values["tags"]).split(",") if t])
        for key, value in values.items():
            if str(key).startswith("meta."):
                span.set_attribute(f"langfuse.trace.metadata.{str(key)[5:]}", str(value))

    def on_end(self, span: ReadableSpan) -> None:
        return None

    def shutdown(self) -> None:
        return None

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True


def attach_run_identity(*, user: str, session: str, tags: Sequence[str], environment: str, release: str, version: str,
                        **metadata: str) -> object:
    """Put one run's identity in the context; pass the returned token to :func:`detach_run_identity`."""
    ctx = context.get_current()
    values = {"user.id": user, "session.id": session, "tags": ",".join(tags), "langfuse.environment": environment,
              "langfuse.release": release, "langfuse.version": version, **{f"meta.{k}": str(v) for k, v in metadata.items()}}
    for key, value in values.items():
        ctx = baggage.set_baggage(key, value, ctx)
    return context.attach(ctx)


def detach_run_identity(token: object) -> None:
    context.detach(token)


# --- 2. enrich spans with what Langfuse needs ------------------------------------------------------------------------------


def cost_of(model: str, tokens_in: int, tokens_out: int) -> dict[str, float] | None:
    """Cost details for one model call in USD, or None when the model has no price."""
    price = price_for(model)
    if price is None:
        return None
    cin, cout = tokens_in * price[0] / 1e6, tokens_out * price[1] / 1e6
    return {"input": round(cin, 8), "output": round(cout, 8), "total": round(cin + cout, 8)}


def extra_attributes(span: ReadableSpan) -> dict:
    """The Langfuse attributes to add to one finished span (pure function: easy to test)."""
    a = span.attributes or {}
    op = a.get(OP)
    extra: dict = {}
    if op == "generate_content":
        model = str(a.get(MODEL, ""))
        tin, tout = int(a.get(TOK_IN, 0) or 0), int(a.get(TOK_OUT, 0) or 0)
        extra[LF + "observation.type"] = "generation"
        extra[LF + "observation.model.name"] = model
        extra[LF + "observation.usage_details"] = json.dumps({"input": tin, "output": tout, "total": tin + tout})
        cost = cost_of(model, tin, tout)
        if cost:
            extra[LF + "observation.cost_details"] = json.dumps(cost)
            extra["cost.usd"] = cost["total"]
    elif op == "execute_tool":
        is_agent = a.get(TOOL_TYPE) == "_SingleTurnAgentTool"
        extra[LF + "observation.type"] = "agent" if is_agent else "tool"
        extra["span.role"] = "handoff" if is_agent else "tool"
    elif op == "invoke_agent":
        extra[LF + "observation.type"] = "agent"
    elif op == "invoke_workflow":
        extra[LF + "observation.type"] = "chain"
    if span.status.status_code == StatusCode.ERROR:
        extra[LF + "observation.level"] = "ERROR"
        extra[LF + "observation.status_message"] = (span.status.description or "error")[:300]
    if op == "generate_content" and a.get("gcp.vertex.agent.event_id") in CONTENT:
        text_in, text_out = CONTENT[str(a["gcp.vertex.agent.event_id"])]
        extra[LF + "observation.input"], extra[LF + "observation.output"] = clip(text_in), clip(text_out)
    for key in (LF + "observation.input", LF + "observation.output"):
        if key in a:
            extra[key] = clip(str(a[key]))
    return extra


def _copy_with(span: ReadableSpan, extra: dict) -> ReadableSpan:
    attributes = {**(span.attributes or {}), **extra}
    return ReadableSpan(
        name=span.name, context=span.context, parent=span.parent, resource=span.resource, attributes=attributes,
        events=span.events, links=span.links, kind=span.kind, status=span.status, start_time=span.start_time,
        end_time=span.end_time, instrumentation_scope=span.instrumentation_scope)


class EnrichingExporter(SpanExporter):
    """Wraps an exporter: each span gets :func:`extra_attributes` (and masked content) before it is passed on."""

    def __init__(self, inner: SpanExporter) -> None:
        self.inner = inner

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        return self.inner.export([_copy_with(s, extra_attributes(s)) for s in spans])

    def shutdown(self) -> None:
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self.inner.force_flush(timeout_millis) if hasattr(self.inner, "force_flush") else True


# --- 3. the local span store ------------------------------------------------------------------------------------------------


class SpanStore(SpanExporter):
    """Keeps finished spans in memory, thread-safe; the data source of cost.py, opsmetrics.py and dashboard.py."""

    def __init__(self) -> None:
        self._spans: list[ReadableSpan] = []
        self._lock = threading.Lock()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            self._spans.extend(spans)
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None

    def spans(self, trace_id: str | None = None) -> list[ReadableSpan]:
        with self._lock:
            items = list(self._spans)
        return [s for s in items if trace_id is None or format(s.context.trace_id, "032x") == trace_id]

    def clear(self) -> None:
        with self._lock:
            self._spans.clear()


# --- the entry point --------------------------------------------------------------------------------------------------------


@dataclass
class Telemetry:
    """What :func:`init_telemetry` returns."""

    provider: TracerProvider
    store: SpanStore
    langfuse: bool
    host: str = ""
    environment: str = "lab"
    _bps: list = field(default_factory=list)

    @property
    def tracer(self) -> trace.Tracer:
        return self.provider.get_tracer("m12.lab")

    def flush(self) -> None:
        """Send everything still queued. Call it before a script or notebook ends, or the last traces never arrive."""
        for bp in self._bps:
            bp.force_flush(30000)

    def describe(self) -> str:
        if self.langfuse:
            return f"spans kept locally and sent to Langfuse Cloud ({self.host}), environment={self.environment!r}"
        return "spans kept locally only (set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to also send them to Langfuse)"


def langfuse_endpoint() -> tuple[str, dict[str, str]] | None:
    """The OTLP endpoint and headers for Langfuse Cloud, or None when keys are missing. Never log the headers."""
    public, secret = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip(), os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    if not (public and secret):
        return None
    host = (os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com").rstrip("/")
    token = base64.b64encode(f"{public}:{secret}".encode()).decode()
    return host, {"Authorization": f"Basic {token}", "x-langfuse-ingestion-version": "4"}


_ACTIVE: Telemetry | None = None


def init_telemetry(*, service_name: str = "service-desk-agents", environment: str | None = None,
                   langfuse: bool | None = None) -> Telemetry:
    """Install the global TracerProvider (once per process) and return the :class:`Telemetry` handle.

    ``langfuse=None`` means "when keys exist"; ``False`` forces local-only (the offline path used by the starter notebooks).
    Calling it again returns the same handle: OpenTelemetry allows one global provider per process.
    """
    global _ACTIVE
    if _ACTIVE is not None:
        return _ACTIVE
    environment = environment or os.getenv("LANGFUSE_TRACING_ENVIRONMENT") or "lab"
    resource = Resource.create({"service.name": service_name, "deployment.environment": environment})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(PropagateAttributes())
    store = SpanStore()
    provider.add_span_processor(SimpleSpanProcessor(EnrichingExporter(store)))
    target = langfuse_endpoint() if langfuse is not False else None
    batch = []
    host = ""
    if target:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        host, headers = target
        exporter = OTLPSpanExporter(endpoint=f"{host}/api/public/otel/v1/traces", headers=headers, timeout=20)
        bp = BatchSpanProcessor(EnrichingExporter(exporter), schedule_delay_millis=1000, max_export_batch_size=256)
        provider.add_span_processor(bp)
        batch.append(bp)
    trace.set_tracer_provider(provider)
    _ACTIVE = Telemetry(provider=provider, store=store, langfuse=bool(target), host=host, environment=environment, _bps=batch)
    return _ACTIVE


def check_langfuse(timeout: float = 10.0) -> tuple[bool, str]:
    """Is Langfuse reachable and do the keys work? Calls ``GET /api/public/projects`` with the key pair; prints no secret."""
    import httpx

    target = langfuse_endpoint()
    if not target:
        return False, "No Langfuse keys in the environment: running on the local span store only."
    host, headers = target
    try:
        reply = httpx.get(f"{host}/api/public/projects", headers={"Authorization": headers["Authorization"]}, timeout=timeout)
    except httpx.HTTPError as exc:
        return False, f"Could not reach {host} ({exc.__class__.__name__}). Check LANGFUSE_BASE_URL and your network."
    if reply.status_code == 200:
        return True, f"Langfuse reachable at {host}; the key pair was accepted."
    if reply.status_code in (401, 403):
        return False, f"{host} rejected the keys (HTTP {reply.status_code}). Public and secret key must belong to the same project and region."
    return False, f"{host} answered HTTP {reply.status_code}; traces may still arrive, check the Traces page."
