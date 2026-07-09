"""The default answer generator: extractive, deterministic, fully offline.

No external API calls are made anywhere in this module. Each retrieved
passage becomes exactly one statement in the answer, immediately followed
by its own citation marker -- one passage, one statement, one citation.
This 1:1 structure is what lets ``verify_citations`` split the answer back
into (statement, citation) pairs unambiguously.
"""

from __future__ import annotations

import re

from app.generators.base import Passage

MAX_STATEMENT_CHARS = 320


def _summarize(text: str) -> str:
    """Collapse whitespace and truncate long passages at a word boundary."""
    collapsed = re.sub(r"\s+", " ", text).strip()
    if len(collapsed) <= MAX_STATEMENT_CHARS:
        return collapsed
    truncated = collapsed[:MAX_STATEMENT_CHARS].rsplit(" ", 1)[0]
    return f"{truncated}..."


class ExtractiveAnswerGenerator:
    """Stitches retrieved passages into an answer without calling any model."""

    name = "extractive"

    def generate(self, question: str, passages: list[Passage]) -> str:
        if not passages:
            return ""
        statements = [f"{p.label}: {_summarize(p.text)} {p.citation_marker}" for p in passages]
        return "\n\n".join(statements)
