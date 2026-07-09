"""Node 5: the mandatory citation verifier. This is the point of the service.

Every ``[path:start-end]`` citation in the synthesized answer is checked
against four increasingly specific conditions before it is allowed to ship:

  1. ``file_not_found``      -- the path does not exist under the corpus root.
  2. ``invalid_line_range``  -- the path exists, but the line range is out
                                 of bounds or empty (start < 1, end < start,
                                 or end past the end of the file).
  3. ``content_mismatch``    -- the path and line range both exist, but that
                                 exact span does not correspond to any real,
                                 coherent citable unit in the corpus (a doc
                                 chunk boundary or a function/class
                                 definition) -- i.e. the range is real but
                                 was not derived from real content the way
                                 every legitimate citation must be.
  4. ``not_retrieved_for_request`` -- the span *is* a real, valid citable
                                 unit somewhere in the corpus, but it was
                                 never part of *this request's* retrieval
                                 set (``doc_passages`` + ``code_passages``).
                                 This is the actual "hallucinated citation"
                                 failure mode: a generator citing something
                                 true and real elsewhere in the corpus as if
                                 it were evidence for a claim it never
                                 actually retrieved.

Only a citation that clears all four checks is marked ``verified`` and kept.
Every other citation is dropped and logged. If zero citations survive, the
entire answer is replaced with a safe refusal rather than being returned
unverified -- this node has no code path that returns an answer containing
an unverified citation.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from app.config import CORPUS_ROOT, DOCS_ROOT, SRC_ROOT
from app.graph.state import CitationResult, GraphState
from app.retrieval.chunking import chunk_all_docs
from app.retrieval.code_index import extract_all_entities
from app.telemetry import traced_node

logger = logging.getLogger(__name__)

CITATION_RE = re.compile(r"\[([\w./-]+):(\d+)-(\d+)\]")

REFUSAL_MESSAGE = (
    "I do not have sufficient grounded information in the indexed corpus to "
    "answer this question. None of the generated citations could be "
    "verified against the source corpus, so no answer is returned rather "
    "than risking an unverifiable claim."
)


class GlobalCitableIndex:
    """Every real, coherent citable span in the whole corpus.

    Built once from the *entire* corpus, independent of any single
    request's retrieval set. This is what lets the verifier distinguish a
    citation that is real-but-not-retrieved (case 4 above) from one that is
    simply fabricated (case 3): a span only reaches case 4 if it is found
    in this index.
    """

    def __init__(self, docs_root: Path, src_root: Path, corpus_root: Path) -> None:
        self._spans: set[tuple[str, int, int]] = set()
        for chunk in chunk_all_docs(docs_root, corpus_root):
            self._spans.add(chunk.citation_key)
        for entity in extract_all_entities(src_root, corpus_root):
            self._spans.add(entity.citation_key)

    def is_real_span(self, rel_path: str, start: int, end: int) -> bool:
        return (rel_path, start, end) in self._spans


_GLOBAL_INDEX: GlobalCitableIndex | None = None


def get_global_citable_index() -> GlobalCitableIndex:
    global _GLOBAL_INDEX
    if _GLOBAL_INDEX is None:
        _GLOBAL_INDEX = GlobalCitableIndex(DOCS_ROOT, SRC_ROOT, CORPUS_ROOT)
    return _GLOBAL_INDEX


def _reset_global_index_for_testing() -> None:
    """Force the global citable index to be rebuilt on next access.

    Used by tests that write temporary corpus fixtures.
    """
    global _GLOBAL_INDEX
    _GLOBAL_INDEX = None


def _file_line_count(rel_path: str) -> int | None:
    path = (CORPUS_ROOT / rel_path).resolve()
    try:
        path.relative_to(CORPUS_ROOT.resolve())
    except ValueError:
        return None  # path traversal outside the corpus root: reject
    if not path.is_file():
        return None
    return len(path.read_text(encoding="utf-8").splitlines())


def _split_into_statements(raw_answer: str) -> list[tuple[str, str, int, int, str]]:
    """Split ``raw_answer`` into (preceding_text, path, start, end, marker) tuples.

    Text that trails the final citation marker (if any) is intentionally
    not returned: an uncited trailing statement has no citation to verify
    and must never be allowed into the final, verified answer.
    """
    statements: list[tuple[str, str, int, int, str]] = []
    last_end = 0
    for match in CITATION_RE.finditer(raw_answer):
        preceding_text = raw_answer[last_end : match.start()].strip()
        rel_path, start_s, end_s = match.group(1), match.group(2), match.group(3)
        statements.append((preceding_text, rel_path, int(start_s), int(end_s), match.group(0)))
        last_end = match.end()
    return statements


def verify_citations(state: GraphState) -> dict:
    raw_answer = state.get("raw_answer", "")
    retrieved_passages = state.get("retrieved_passages", [])
    retrieved_keys = {p.citation_key for p in retrieved_passages}

    global_index = get_global_citable_index()
    statements = _split_into_statements(raw_answer)

    results: list[CitationResult] = []
    surviving_statements: list[str] = []

    for text, rel_path, start, end, marker in statements:
        line_count = _file_line_count(rel_path)

        if line_count is None:
            status, reason = "dropped", "file_not_found"
        elif start < 1 or end < start or end > line_count:
            status, reason = "dropped", "invalid_line_range"
        elif not global_index.is_real_span(rel_path, start, end):
            status, reason = "dropped", "content_mismatch"
        elif (rel_path, start, end) not in retrieved_keys:
            status, reason = "dropped", "not_retrieved_for_request"
        else:
            status, reason = "verified", "ok"

        result: CitationResult = {
            "marker": marker,
            "rel_path": rel_path,
            "start_line": start,
            "end_line": end,
            "status": status,
            "reason": reason,
        }
        results.append(result)

        if status == "verified":
            surviving_statements.append(f"{text} {marker}".strip())
        else:
            logger.warning(
                "dropped unverified citation",
                extra={
                    "citation_marker": marker,
                    "reason": reason,
                    "question": state.get("question"),
                },
            )

    final_answer = "\n\n".join(surviving_statements) if surviving_statements else REFUSAL_MESSAGE

    return {"citations": results, "final_answer": final_answer}


verify_citations_node = traced_node(
    "verify_citations",
    detail_fn=lambda state, update: (
        f"verified={sum(1 for c in update['citations'] if c['status'] == 'verified')} "
        f"dropped={sum(1 for c in update['citations'] if c['status'] == 'dropped')}"
    ),
)(verify_citations)
