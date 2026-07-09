"""Assembles the LangGraph ``StateGraph`` for a single /ask request.

    START -> classify_intent -> [retrieve_docs?, search_code?] -> synthesize_answer
          -> verify_citations -> respond -> END

``retrieve_docs`` and ``search_code`` are reached via a conditional edge
that fans out to whichever of them (or both) ``classify_intent`` decided
the question needs; both converge back on ``synthesize_answer``, which
LangGraph runs once, after every branch that fired in this request has
completed. ``verify_citations`` is wired unconditionally after
``synthesize_answer`` -- there is no path through this graph that reaches
``respond`` without going through the verifier first.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.graph.nodes.classify_intent import classify_intent_node
from app.graph.nodes.respond import respond_node
from app.graph.nodes.retrieve_docs import retrieve_docs_node
from app.graph.nodes.search_code import search_code_node
from app.graph.nodes.synthesize_answer import synthesize_answer_node
from app.graph.nodes.verify_citations import verify_citations_node
from app.graph.state import GraphState

RETRIEVAL_NODES = ("retrieve_docs", "search_code")


def _route_after_classify(state: GraphState) -> list[str]:
    """Fan out to retrieve_docs and/or search_code per the classified intent."""
    intent = state["intent"]
    targets = []
    if intent["needs_docs"]:
        targets.append("retrieve_docs")
    if intent["needs_code"]:
        targets.append("search_code")
    return targets or list(RETRIEVAL_NODES)


def build_graph():
    """Build and compile the Codebase Copilot LangGraph pipeline."""
    graph = StateGraph(GraphState)

    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("retrieve_docs", retrieve_docs_node)
    graph.add_node("search_code", search_code_node)
    graph.add_node("synthesize_answer", synthesize_answer_node)
    graph.add_node("verify_citations", verify_citations_node)
    graph.add_node("respond", respond_node)

    graph.add_edge(START, "classify_intent")
    graph.add_conditional_edges("classify_intent", _route_after_classify, list(RETRIEVAL_NODES))
    graph.add_edge("retrieve_docs", "synthesize_answer")
    graph.add_edge("search_code", "synthesize_answer")
    graph.add_edge("synthesize_answer", "verify_citations")
    graph.add_edge("verify_citations", "respond")
    graph.add_edge("respond", END)

    return graph.compile()


_COMPILED_GRAPH = None


def get_graph():
    """Return the process-wide compiled graph, building it on first use."""
    global _COMPILED_GRAPH
    if _COMPILED_GRAPH is None:
        _COMPILED_GRAPH = build_graph()
    return _COMPILED_GRAPH
