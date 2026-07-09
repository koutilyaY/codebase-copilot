"""Node 1: deterministic keyword/heuristic intent classification.

No ML and no LLM call: a fixed set of question tokens maps to "needs docs",
"needs code", or both. This makes the classifier's behavior on any given
question fully predictable and cheap to unit test against a fixed question
set (see ``tests/test_classify_intent.py``).
"""

from __future__ import annotations

import re

from app.graph.state import GraphState, IntentResult
from app.telemetry import traced_node

_TOKEN_RE = re.compile(r"[a-z]+")

# Words that suggest the answer lives in the source code itself: function
# and class names, "where is X implemented", parameter/signature questions.
CODE_SIGNALS = {
    "implement",
    "implemented",
    "implementation",
    "function",
    "functions",
    "method",
    "methods",
    "class",
    "classes",
    "def",
    "source",
    "code",
    "codebase",
    "file",
    "files",
    "signature",
    "parameter",
    "parameters",
    "defined",
    "where",
    "raises",
    "raise",
}

# Words that suggest the answer lives in prose documentation: policy,
# behavior, and "why"/"how"/"what" questions about system behavior.
DOC_SIGNALS = {
    "policy",
    "guide",
    "overview",
    "why",
    "architecture",
    "deployment",
    "incident",
    "schema",
    "documentation",
    "docs",
    "explain",
    "describe",
    "what",
    "how",
    "when",
    "rollback",
    "postmortem",
    "sev-1",
    "escalate",
    "escalation",
}


def _tokens(question: str) -> set[str]:
    return set(_TOKEN_RE.findall(question.lower()))


def classify_intent(state: GraphState) -> dict:
    """Classify ``state["question"]`` into needs_docs / needs_code / both.

    If neither a code signal nor a doc signal is present, both flags are
    set to True: for an unrecognized question shape, searching both indices
    is safer than silently searching neither.
    """
    question = state["question"]
    tokens = _tokens(question)

    matched_code = tokens & CODE_SIGNALS
    matched_docs = tokens & DOC_SIGNALS

    needs_code = bool(matched_code)
    needs_docs = bool(matched_docs)

    if not needs_code and not needs_docs:
        needs_code = True
        needs_docs = True

    if needs_code and needs_docs:
        label = "both"
    elif needs_code:
        label = "code"
    else:
        label = "docs"

    intent: IntentResult = {
        "needs_docs": needs_docs,
        "needs_code": needs_code,
        "label": label,
        "matched_signals": sorted(matched_code | matched_docs),
    }
    return {"intent": intent}


classify_intent_node = traced_node(
    "classify_intent",
    detail_fn=lambda state, update: f"label={update['intent']['label']}",
)(classify_intent)
