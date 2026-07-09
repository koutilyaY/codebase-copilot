"""The pluggable interface every answer generator implements.

Keeping this interface tiny and Protocol-based (rather than baking a
specific LLM SDK into ``synthesize_answer``) is what makes it possible to
swap in ``AzureOpenAIAnswerGenerator`` without touching the graph, the
retrieval nodes, or the verifier at all -- the generator's only contract is
"turn a question and a list of retrieved passages into text containing
`[path:start-end]` citation markers"; everything downstream (in particular
``verify_citations``) treats every generator identically and does not trust
any of them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Passage:
    """One retrieved unit of context, normalized across docs and code.

    ``source_kind`` is ``"doc"`` for a markdown chunk or ``"code"`` for a
    function/class definition. ``label`` is a short human-readable name for
    the passage (the doc heading, or the code entity's qualified name).
    """

    citation_marker: str
    rel_path: str
    start_line: int
    end_line: int
    label: str
    text: str
    source_kind: str

    @property
    def citation_key(self) -> tuple[str, int, int]:
        return (self.rel_path, self.start_line, self.end_line)


class AnswerGenerator(Protocol):
    """Turns a question and retrieved passages into an answer with citations."""

    name: str

    def generate(self, question: str, passages: list[Passage]) -> str:
        """Return answer text containing zero or more `[path:start-end]` markers.

        Implementations must only cite passages they were actually given in
        ``passages`` -- but ``verify_citations`` does not trust this
        contract and checks it independently, which is the entire point of
        this service.
        """
        ...
