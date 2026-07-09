"""FastAPI application: POST /ask, GET /health, GET /metrics."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.responses import Response

from app import __version__
from app.graph.build import get_graph
from app.graph.nodes.verify_citations import REFUSAL_MESSAGE
from app.logging_config import configure_logging
from app.metrics import (
    ANSWERS_REFUSED_TOTAL,
    ASK_REQUEST_DURATION_SECONDS,
    ASK_REQUESTS_TOTAL,
    CITATIONS_DROPPED_TOTAL,
    CITATIONS_VERIFIED_TOTAL,
    render_metrics,
)
from app.schemas import AskRequest, AskResponse, Citation, HealthResponse, NodeTrace
from app.telemetry import configure_telemetry

configure_logging()
configure_telemetry()
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Codebase Copilot",
    description=(
        "Answers engineering questions over a bundled docs+code corpus with "
        "citations that are structurally verified before the answer ships."
    ),
    version=__version__,
)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@app.get("/metrics")
def metrics() -> Response:
    payload, content_type = render_metrics()
    return Response(content=payload, media_type=content_type)


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    ASK_REQUESTS_TOTAL.inc()
    graph = get_graph()

    with ASK_REQUEST_DURATION_SECONDS.time():
        result = graph.invoke({"question": request.question})

    citations = result.get("citations", [])
    verified = [c for c in citations if c["status"] == "verified"]
    dropped = [c for c in citations if c["status"] != "verified"]

    CITATIONS_VERIFIED_TOTAL.inc(len(verified))
    for citation in dropped:
        CITATIONS_DROPPED_TOTAL.labels(reason=citation["reason"]).inc()

    final_answer = result.get("final_answer", "")
    refused = final_answer == REFUSAL_MESSAGE
    if refused:
        ANSWERS_REFUSED_TOTAL.inc()

    return AskResponse(
        question=request.question,
        answer=final_answer,
        citations=[
            Citation(
                marker=c["marker"],
                path=c["rel_path"],
                start_line=c["start_line"],
                end_line=c["end_line"],
            )
            for c in verified
        ],
        citations_dropped=len(dropped),
        intent=result["intent"]["label"],
        generator=result.get("generator_name", "unknown"),
        refused=refused,
        trace=[
            NodeTrace(node=t["node"], duration_ms=t["duration_ms"], detail=t["detail"])
            for t in result.get("trace", [])
        ],
    )
