"""Node 2: RAG retrieval over corpus/docs/ (TF-IDF vectors, FAISS search)."""

from __future__ import annotations

from app.cache import get_cache
from app.config import CORPUS_ROOT, DOCS_ROOT, get_settings
from app.generators.base import Passage
from app.graph.state import GraphState
from app.retrieval.doc_index import DocHit, build_doc_index
from app.telemetry import traced_node


def _passage_from_hit(hit: DocHit) -> Passage:
    chunk = hit.chunk
    return Passage(
        citation_marker=chunk.citation_marker(),
        rel_path=chunk.rel_path,
        start_line=chunk.start_line,
        end_line=chunk.end_line,
        label=chunk.heading,
        text=chunk.body_text() or chunk.text,
        source_kind="doc",
    )


def retrieve_docs(state: GraphState) -> dict:
    """Retrieve the top-k doc chunks for the question, skipping if not needed.

    Results are cached (in-memory by default, Redis if configured) keyed on
    the exact question text, since TF-IDF + FAISS retrieval is deterministic
    for a given fitted index.
    """
    intent = state.get("intent")
    if intent is not None and not intent["needs_docs"]:
        return {"doc_passages": []}

    settings = get_settings()
    question = state["question"]
    cache = get_cache(settings)
    cache_key = f"docs:{settings.doc_chunk_top_k}:{question}"

    cached = cache.get(cache_key)
    if cached is not None:
        return {"doc_passages": cached}

    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    hits = index.search(question, top_k=settings.doc_chunk_top_k)
    passages = [_passage_from_hit(h) for h in hits]
    cache.set(cache_key, passages, ttl_seconds=settings.cache_ttl_seconds)
    return {"doc_passages": passages}


retrieve_docs_node = traced_node(
    "retrieve_docs",
    detail_fn=lambda state, update: (
        f"hits={len(update.get('doc_passages', []))} "
        f"paths={[p.citation_marker for p in update.get('doc_passages', [])]}"
    ),
)(retrieve_docs)
