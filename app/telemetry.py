"""OpenTelemetry setup and the ``traced_node`` decorator for graph nodes.

Every LangGraph node is wrapped with ``traced_node``, which opens an
OpenTelemetry span for the node, times it, and appends a
``NodeTraceEntry`` to the state's ``trace`` list. The span tree this
produces mirrors the graph's own execution order (classify_intent, then
retrieve_docs/search_code, then synthesize_answer, verify_citations,
respond), so a trace viewer shows exactly what the orchestrator did.

By default spans are created but not exported anywhere (no processor is
attached), which keeps the default test suite and default runtime free of
any network dependency on a collector. Setting ``OTEL_CONSOLE_EXPORT=1``
attaches a console exporter for local debugging.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

from app.config import get_settings

_CONFIGURED = False


def configure_telemetry() -> None:
    """Idempotently install a process-wide ``TracerProvider``."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    provider = TracerProvider()
    settings = get_settings()
    if settings.otel_console_export:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    _CONFIGURED = True


configure_telemetry()
tracer = trace.get_tracer("codebase_copilot")

DetailFn = Callable[[dict[str, Any], dict[str, Any]], str]


def traced_node(name: str, detail_fn: DetailFn | None = None):
    """Decorator factory that wraps a LangGraph node function.

    The wrapped function still returns a plain state-update dict (what
    LangGraph expects); this decorator only adds a span and a trace entry
    around it, so node functions themselves stay simple and independently
    unit-testable without any graph or telemetry machinery involved.
    """

    def decorator(fn: Callable[[dict[str, Any]], dict[str, Any]]):
        def wrapped(state: dict[str, Any]) -> dict[str, Any]:
            start = time.perf_counter()
            with tracer.start_as_current_span(name):
                update = fn(state) or {}
            duration_ms = (time.perf_counter() - start) * 1000
            detail = detail_fn(state, update) if detail_fn else ""
            entry = {"node": name, "duration_ms": round(duration_ms, 3), "detail": detail}
            update["trace"] = [entry]
            return update

        wrapped.__name__ = getattr(fn, "__name__", name)
        return wrapped

    return decorator
