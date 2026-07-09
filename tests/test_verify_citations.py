"""Tests for the mandatory citation verifier (Node 5).

This is the single most important test file in the repo: it proves the
service's core claim -- that it structurally cannot ship a citation that
doesn't trace back to real, actually-retrieved corpus content -- by
exercising all four failure modes against the real bundled corpus:

  (a) a real, correctly-grounded citation passes verification
  (b) a citation to a real file, but a line range that does not correspond
      to any real chunk/definition boundary ("real file, different/
      unaligned content"), is caught and dropped
  (c) a citation to a file that does not exist in the corpus is caught
  (d) a citation to a real, valid span in the corpus that was never part
      of this request's retrieval set (simulating a bad generator that
      cites something true-but-irrelevant) is caught -- this is the
      specific anti-hallucination mechanism the service exists to enforce

All spans below are real line ranges in the actual bundled corpus, verified
against ``corpus/docs/order-service.md`` and ``corpus/docs/auth.md``.
"""

from __future__ import annotations

from app.generators.base import Passage
from app.graph.nodes.verify_citations import verify_citations

# A real, exact chunk boundary: corpus/docs/order-service.md, "Idempotency"
# section (verified against the file directly).
REAL_GROUNDED_MARKER = "[docs/order-service.md:28-35]"
REAL_GROUNDED_PASSAGE = Passage(
    citation_marker=REAL_GROUNDED_MARKER,
    rel_path="docs/order-service.md",
    start_line=28,
    end_line=35,
    label="Idempotency",
    text="idempotency key content",
    source_kind="doc",
)

# A real, exact chunk boundary that is NOT included in this request's
# retrieval set: corpus/docs/auth.md, "Token format" section.
REAL_BUT_UNRETRIEVED_MARKER = "[docs/auth.md:7-12]"

# A real code span: OrderService.create_order in corpus/src/orders/service.py.
REAL_CODE_MARKER = "[src/orders/service.py:47-97]"
REAL_CODE_PASSAGE = Passage(
    citation_marker=REAL_CODE_MARKER,
    rel_path="src/orders/service.py",
    start_line=47,
    end_line=97,
    label="function OrderService.create_order",
    text="create_order content",
    source_kind="code",
)


def _run(raw_answer: str, retrieved_passages: list[Passage]) -> dict:
    return verify_citations(
        {
            "question": "test question",
            "raw_answer": raw_answer,
            "retrieved_passages": retrieved_passages,
        }
    )


def test_case_a_real_correctly_grounded_citation_passes():
    raw_answer = f"Duplicate orders are prevented by an idempotency key check. {REAL_GROUNDED_MARKER}"
    result = _run(raw_answer, [REAL_GROUNDED_PASSAGE])

    assert len(result["citations"]) == 1
    citation = result["citations"][0]
    assert citation["status"] == "verified"
    assert citation["reason"] == "ok"
    assert citation["rel_path"] == "docs/order-service.md"
    assert citation["start_line"] == 28
    assert citation["end_line"] == 35

    assert REAL_GROUNDED_MARKER in result["final_answer"]


def test_case_b_real_file_but_line_range_not_a_real_chunk_boundary_is_caught():
    # 30-32 is a real, in-bounds line range inside order-service.md, but it
    # does not align with any real chunk boundary (the real chunk covering
    # those lines is 28-35) -- i.e. a plausible-looking but fabricated span.
    misaligned_marker = "[docs/order-service.md:30-32]"
    raw_answer = f"Some claim about idempotency. {misaligned_marker}"
    result = _run(raw_answer, [REAL_GROUNDED_PASSAGE])

    assert len(result["citations"]) == 1
    citation = result["citations"][0]
    assert citation["status"] == "dropped"
    assert citation["reason"] == "content_mismatch"
    assert result["final_answer"] != raw_answer
    assert misaligned_marker not in result["final_answer"]


def test_case_c_citation_to_nonexistent_file_is_caught():
    fake_marker = "[docs/does-not-exist.md:1-5]"
    raw_answer = f"A claim citing a file that was never in the corpus. {fake_marker}"
    result = _run(raw_answer, [])

    assert len(result["citations"]) == 1
    citation = result["citations"][0]
    assert citation["status"] == "dropped"
    assert citation["reason"] == "file_not_found"


def test_case_d_real_span_never_retrieved_for_this_request_is_caught():
    # docs/auth.md:7-12 ("Token format") is a real, valid chunk in the
    # corpus -- but this request only retrieved order-service.md:28-35.
    # A generator citing it anyway is exactly the hallucinated-citation
    # failure mode this service exists to prevent.
    raw_answer = (
        f"Duplicate orders are prevented by an idempotency key check. {REAL_GROUNDED_MARKER}\n\n"
        f"Tokens are signed JWTs using HS256. {REAL_BUT_UNRETRIEVED_MARKER}"
    )
    result = _run(raw_answer, [REAL_GROUNDED_PASSAGE])  # note: auth.md NOT in retrieved set

    assert len(result["citations"]) == 2
    by_marker = {c["marker"]: c for c in result["citations"]}

    assert by_marker[REAL_GROUNDED_MARKER]["status"] == "verified"
    assert by_marker[REAL_BUT_UNRETRIEVED_MARKER]["status"] == "dropped"
    assert by_marker[REAL_BUT_UNRETRIEVED_MARKER]["reason"] == "not_retrieved_for_request"

    # The surviving answer only contains the verified citation.
    assert REAL_GROUNDED_MARKER in result["final_answer"]
    assert REAL_BUT_UNRETRIEVED_MARKER not in result["final_answer"]


def test_invalid_line_range_out_of_file_bounds_is_caught():
    out_of_bounds_marker = "[docs/order-service.md:9000-9005]"
    raw_answer = f"A claim citing lines that don't exist in the file. {out_of_bounds_marker}"
    result = _run(raw_answer, [])

    citation = result["citations"][0]
    assert citation["status"] == "dropped"
    assert citation["reason"] == "invalid_line_range"


def test_code_span_verification_works_the_same_as_doc_spans():
    raw_answer = f"Order creation is coordinated here. {REAL_CODE_MARKER}"
    result = _run(raw_answer, [REAL_CODE_PASSAGE])

    citation = result["citations"][0]
    assert citation["status"] == "verified"
    assert citation["rel_path"] == "src/orders/service.py"


def test_all_citations_failing_triggers_safe_refusal():
    raw_answer = (
        f"First fabricated claim. [docs/does-not-exist.md:1-5]\n\n"
        f"Second fabricated claim. {REAL_BUT_UNRETRIEVED_MARKER}"
    )
    result = _run(raw_answer, [REAL_GROUNDED_PASSAGE])  # neither citation is in retrieved set

    assert all(c["status"] == "dropped" for c in result["citations"])
    assert "sufficient grounded information" in result["final_answer"].lower()
    assert "does-not-exist" not in result["final_answer"]


def test_answer_with_zero_citations_at_all_triggers_safe_refusal():
    result = _run("This answer has no citation markers at all.", [REAL_GROUNDED_PASSAGE])

    assert result["citations"] == []
    assert "sufficient grounded information" in result["final_answer"].lower()


def test_mixed_valid_and_invalid_citations_keeps_only_the_valid_ones():
    raw_answer = (
        f"A grounded claim. {REAL_GROUNDED_MARKER}\n\n"
        f"A fabricated claim. [docs/nope.md:1-2]\n\n"
        f"Another grounded claim about creating orders. {REAL_CODE_MARKER}"
    )
    result = _run(raw_answer, [REAL_GROUNDED_PASSAGE, REAL_CODE_PASSAGE])

    statuses = {c["marker"]: c["status"] for c in result["citations"]}
    assert statuses[REAL_GROUNDED_MARKER] == "verified"
    assert statuses[REAL_CODE_MARKER] == "verified"
    assert statuses["[docs/nope.md:1-2]"] == "dropped"

    assert REAL_GROUNDED_MARKER in result["final_answer"]
    assert REAL_CODE_MARKER in result["final_answer"]
    assert "nope.md" not in result["final_answer"]
