"""Node 6: final assembly. Returns the verified answer, citations, and trace."""

from __future__ import annotations

from app.graph.state import GraphState
from app.telemetry import traced_node


def respond(state: GraphState) -> dict:
    citations = state.get("citations", [])
    verified_citations = [c for c in citations if c["status"] == "verified"]
    return {
        "final_answer": state.get("final_answer", ""),
        "verified_citations": verified_citations,
    }


respond_node = traced_node(
    "respond",
    detail_fn=lambda state, update: f"verified_citations={len(update['verified_citations'])}",
)(respond)
