"""Node 4: build a raw, not-yet-verified answer from the retrieved passages.

Delegates to whichever ``AnswerGenerator`` is configured (extractive by
default; Azure OpenAI only if explicitly enabled). The output of this node
is never trusted as-is -- ``verify_citations`` always runs next and
independently checks every citation it contains.
"""

from __future__ import annotations

from app.config import get_settings
from app.generators import get_answer_generator
from app.graph.state import GraphState
from app.telemetry import traced_node


def synthesize_answer(state: GraphState) -> dict:
    settings = get_settings()
    generator = get_answer_generator(settings)

    passages = [*state.get("doc_passages", []), *state.get("code_passages", [])]
    raw_answer = generator.generate(state["question"], passages)

    return {
        "raw_answer": raw_answer,
        "retrieved_passages": passages,
        "generator_name": generator.name,
    }


synthesize_answer_node = traced_node(
    "synthesize_answer",
    detail_fn=lambda state, update: (
        f"generator={update.get('generator_name')} "
        f"passages={len(update.get('retrieved_passages', []))}"
    ),
)(synthesize_answer)
