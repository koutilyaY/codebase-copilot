"""Tests for the deterministic keyword classifier (Node 1).

Each question below is chosen to exercise a specific rule: a clear code
signal only, a clear doc signal only, both at once, and a question with no
recognized signal word at all (which should fall back to searching both).
"""

from __future__ import annotations

import pytest

from app.graph.nodes.classify_intent import classify_intent

FIXED_QUESTIONS = [
    (
        "Where is the retry logic for payment authorization implemented?",
        {"needs_docs": False, "needs_code": True, "label": "code"},
    ),
    (
        "Which function validates the webhook signature?",
        {"needs_docs": False, "needs_code": True, "label": "code"},
    ),
    (
        "What is the rate limiting policy for the order creation endpoint?",
        {"needs_docs": True, "needs_code": False, "label": "docs"},
    ),
    (
        "Explain the deployment guide's rollback process.",
        {"needs_docs": True, "needs_code": False, "label": "docs"},
    ),
    (
        "How does order idempotency work and where is it implemented?",
        {"needs_docs": True, "needs_code": True, "label": "both"},
    ),
    (
        "Describe the incident postmortem process and the function that raises PaymentDeclinedError.",
        {"needs_docs": True, "needs_code": True, "label": "both"},
    ),
    (
        "token bucket refill",
        {"needs_docs": True, "needs_code": True, "label": "both"},
    ),
]


@pytest.mark.parametrize("question,expected", FIXED_QUESTIONS)
def test_classify_intent_fixed_question_set(question, expected):
    result = classify_intent({"question": question})
    intent = result["intent"]

    assert intent["needs_docs"] == expected["needs_docs"]
    assert intent["needs_code"] == expected["needs_code"]
    assert intent["label"] == expected["label"]


def test_classify_intent_returns_matched_signals():
    result = classify_intent({"question": "Where is the class ClassifyIntent implemented?"})
    intent = result["intent"]

    assert intent["label"] == "code"
    assert "implemented" in intent["matched_signals"]
    assert "where" in intent["matched_signals"]
    assert "class" in intent["matched_signals"]


def test_classify_intent_no_signal_words_defaults_to_both():
    # "token bucket refill" has no recognized code/doc signal word, so the
    # classifier must not silently pick one side over the other.
    result = classify_intent({"question": "token bucket refill"})
    intent = result["intent"]

    assert intent["needs_docs"] is True
    assert intent["needs_code"] is True
    assert intent["matched_signals"] == []
