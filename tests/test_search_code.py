"""Tests for the AST-based code search (Node 3).

No ML involved: real ``ast`` parsing of the bundled ``corpus/src/`` tree,
plus keyword-overlap scoring. Assertions check the actual function/class
found, not just that *something* came back.
"""

from __future__ import annotations

from app.config import CORPUS_ROOT, SRC_ROOT
from app.generators.base import Passage
from app.graph.nodes.search_code import search_code
from app.retrieval.code_index import build_code_index, extract_all_entities


def test_ast_extraction_finds_compute_totals_with_correct_line_range():
    entities = extract_all_entities(SRC_ROOT, CORPUS_ROOT)
    compute_totals = next(e for e in entities if e.qualname == "compute_totals")

    assert compute_totals.rel_path == "src/orders/service.py"
    assert compute_totals.kind == "function"
    assert compute_totals.start_line == 21
    assert compute_totals.end_line == 32
    assert "cents" in compute_totals.docstring


def test_code_index_finds_compute_totals_for_totals_question():
    index = build_code_index(SRC_ROOT, CORPUS_ROOT)
    hits = index.search(
        "Which function computes the order totals including tax and shipping?", top_k=3
    )

    assert hits
    top = hits[0].entity
    assert top.qualname == "compute_totals"
    assert top.rel_path == "src/orders/service.py"


def test_code_index_finds_token_bucket_allow_method():
    index = build_code_index(SRC_ROOT, CORPUS_ROOT)
    hits = index.search("Where is the token bucket allow method that consumes a token?", top_k=3)

    assert hits
    top = hits[0].entity
    assert top.qualname == "TokenBucket.allow"
    assert top.rel_path == "src/common/rate_limiter.py"


def test_code_index_finds_payment_declined_error_class():
    index = build_code_index(SRC_ROOT, CORPUS_ROOT)
    hits = index.search("What class raises when a payment is declined?", top_k=3)

    assert hits
    top = hits[0].entity
    assert top.qualname == "PaymentDeclinedError"
    assert top.kind == "class"


def test_code_index_returns_no_hits_for_unrelated_query():
    index = build_code_index(SRC_ROOT, CORPUS_ROOT)
    hits = index.search("zzz_completely_unrelated_nonsense_query_xyz", top_k=3)
    assert hits == []


def test_search_code_node_returns_passage_objects():
    state = {
        "question": "Which function computes the order totals including tax and shipping?",
        "intent": {"needs_docs": False, "needs_code": True, "label": "code", "matched_signals": []},
    }
    update = search_code(state)

    passages = update["code_passages"]
    assert len(passages) > 0
    assert all(isinstance(p, Passage) for p in passages)
    assert passages[0].citation_marker == "[src/orders/service.py:21-32]"


def test_search_code_node_skips_when_intent_does_not_need_code():
    state = {
        "question": "What is the rate limiting policy?",
        "intent": {"needs_docs": True, "needs_code": False, "label": "docs", "matched_signals": []},
    }
    update = search_code(state)
    assert update["code_passages"] == []
