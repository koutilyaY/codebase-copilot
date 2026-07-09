"""Tests for the TF-IDF + FAISS doc retriever (Node 2).

Assertions are against actual retrieved content (path, heading, and line
range), not just "returns something" -- these numbers come from the real
bundled corpus in ``corpus/docs/``.
"""

from __future__ import annotations

from app.config import CORPUS_ROOT, DOCS_ROOT
from app.generators.base import Passage
from app.graph.nodes.retrieve_docs import retrieve_docs
from app.retrieval.chunking import chunk_all_docs, chunk_markdown_file
from app.retrieval.doc_index import build_doc_index


def test_chunking_produces_heading_aligned_spans():
    chunks = chunk_markdown_file(DOCS_ROOT / "order-service.md", CORPUS_ROOT)
    headings = [c.heading for c in chunks]

    assert headings == [
        "Order Service",
        "Responsibilities",
        "Order states",
        "Idempotency",
        "Error handling",
        "Related source",
    ]
    idempotency_chunk = next(c for c in chunks if c.heading == "Idempotency")
    assert idempotency_chunk.rel_path == "docs/order-service.md"
    assert idempotency_chunk.start_line == 28
    assert idempotency_chunk.end_line == 35
    assert "idempotency_key" in idempotency_chunk.text


def test_doc_index_returns_correct_chunk_for_idempotency_question():
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    hits = index.search("How does the order service prevent double-charging on retry?", top_k=3)

    assert hits, "expected at least one retrieval hit"
    top = hits[0].chunk
    assert top.rel_path == "docs/order-service.md"
    assert top.heading == "Idempotency"
    assert top.start_line == 28
    assert top.end_line == 35


def test_doc_index_returns_correct_chunk_for_webhook_signature_question():
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    hits = index.search("How are incoming payment webhooks verified with a signature?", top_k=3)

    top_paths = [(h.chunk.rel_path, h.chunk.heading) for h in hits]
    assert ("docs/payment-gateway.md", "Webhooks") in top_paths


def test_doc_index_returns_correct_chunk_for_rate_limit_bucket_question():
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    hits = index.search(
        "What is the default bucket size and refill rate in tokens per second?", top_k=3
    )

    assert hits
    top = hits[0].chunk
    assert top.rel_path == "docs/rate-limiting.md"
    assert top.heading == "Bucket parameters"


def test_doc_index_scores_are_descending_and_positive():
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    hits = index.search("payment gateway retry backoff", top_k=5)

    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(s > 0 for s in scores)


def test_doc_index_all_chunks_are_indexed():
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)
    all_chunks = chunk_all_docs(DOCS_ROOT, CORPUS_ROOT)
    assert len(index.chunks) == len(all_chunks)
    assert len(index.chunks) >= 40  # 8 docs x ~5-6 sections each


def test_retrieve_docs_node_returns_passage_objects():
    state = {
        "question": "How does the order service prevent double-charging on retry?",
        "intent": {"needs_docs": True, "needs_code": False, "label": "docs", "matched_signals": []},
    }
    update = retrieve_docs(state)

    assert "doc_passages" in update
    passages = update["doc_passages"]
    assert len(passages) > 0
    assert all(isinstance(p, Passage) for p in passages)
    assert passages[0].rel_path == "docs/order-service.md"
    assert passages[0].citation_marker == "[docs/order-service.md:28-35]"


def test_retrieve_docs_node_skips_when_intent_does_not_need_docs():
    state = {
        "question": "Where is the retry logic implemented?",
        "intent": {"needs_docs": False, "needs_code": True, "label": "code", "matched_signals": []},
    }
    update = retrieve_docs(state)
    assert update["doc_passages"] == []
