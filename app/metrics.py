"""Prometheus metrics exposed at ``GET /metrics``."""

from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

ASK_REQUESTS_TOTAL = Counter(
    "ask_requests_total",
    "Total number of /ask requests received.",
)

ASK_REQUEST_DURATION_SECONDS = Histogram(
    "ask_request_duration_seconds",
    "End-to-end latency of /ask requests, in seconds.",
)

CITATIONS_VERIFIED_TOTAL = Counter(
    "citations_verified_total",
    "Total number of citations that passed verification.",
)

CITATIONS_DROPPED_TOTAL = Counter(
    "citations_dropped_total",
    "Total number of citations dropped by the verifier, by reason.",
    ["reason"],
)

ANSWERS_REFUSED_TOTAL = Counter(
    "answers_refused_total",
    "Total number of requests where zero citations survived verification "
    "and a safe refusal was returned instead of an answer.",
)


def render_metrics() -> tuple[bytes, str]:
    """Return the current metrics payload and its content type."""
    return generate_latest(), CONTENT_TYPE_LATEST
