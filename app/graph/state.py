"""The shared state object threaded through every LangGraph node.

Using a single, explicit, typed state object (rather than passing ad-hoc
arguments between hand-written functions) is one of the concrete benefits
of building this as a LangGraph ``StateGraph``: every node reads and writes
a well-known set of keys, new nodes can be inserted without touching the
signature of any existing node, and the ``trace`` list below falls out for
free as a transparent record of what happened during a request.
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from app.generators.base import Passage


class IntentResult(TypedDict):
    needs_docs: bool
    needs_code: bool
    label: str  # "docs" | "code" | "both"
    matched_signals: list[str]


class NodeTraceEntry(TypedDict):
    node: str
    duration_ms: float
    detail: str


class CitationResult(TypedDict):
    marker: str
    rel_path: str
    start_line: int
    end_line: int
    status: str  # "verified" | "dropped"
    reason: str


class GraphState(TypedDict, total=False):
    question: str
    intent: IntentResult

    doc_passages: list[Passage]
    code_passages: list[Passage]
    retrieved_passages: list[Passage]

    generator_name: str
    raw_answer: str

    citations: list[CitationResult]
    final_answer: str
    verified_citations: list[CitationResult]

    # Written by many nodes in the same superstep during fan-out, so it
    # needs a reducer (list concatenation) rather than last-write-wins.
    trace: Annotated[list[NodeTraceEntry], operator.add]
