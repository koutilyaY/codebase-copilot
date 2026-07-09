"""Node 3: AST-based search over corpus/src/ (function/class defs + keywords)."""

from __future__ import annotations

from app.config import CORPUS_ROOT, SRC_ROOT, get_settings
from app.generators.base import Passage
from app.graph.state import GraphState
from app.retrieval.code_index import CodeHit, build_code_index
from app.telemetry import traced_node


def _passage_from_hit(hit: CodeHit) -> Passage:
    entity = hit.entity
    text = entity.docstring.strip() or entity.source
    return Passage(
        citation_marker=entity.citation_marker(),
        rel_path=entity.rel_path,
        start_line=entity.start_line,
        end_line=entity.end_line,
        label=f"{entity.kind} {entity.qualname}",
        text=text,
        source_kind="code",
    )


def search_code(state: GraphState) -> dict:
    """Search the AST-derived code index for the question, skipping if not needed."""
    intent = state.get("intent")
    if intent is not None and not intent["needs_code"]:
        return {"code_passages": []}

    settings = get_settings()
    question = state["question"]
    index = build_code_index(SRC_ROOT, CORPUS_ROOT)
    hits = index.search(question, top_k=settings.code_search_top_k)
    passages = [_passage_from_hit(h) for h in hits]
    return {"code_passages": passages}


search_code_node = traced_node(
    "search_code",
    detail_fn=lambda state, update: (
        f"hits={len(update.get('code_passages', []))} "
        f"paths={[p.citation_marker for p in update.get('code_passages', [])]}"
    ),
)(search_code)
