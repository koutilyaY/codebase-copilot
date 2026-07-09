"""Markdown chunking used by both the doc retriever and the citation verifier.

Chunking by heading (rather than a fixed character window) keeps each chunk
topically coherent, which matters here for two reasons: it makes retrieval
more precise, and it gives the citation verifier meaningful, stable chunk
boundaries to check citations against -- a citation that straddles two
unrelated headings is exactly the kind of "real file, wrong content" error
the verifier is designed to catch.

Every doc file is also chunked with a small amount of overlap: each
heading-chunk additionally carries the last line of the previous chunk as
context, controlled by ``OVERLAP_LINES``. The overlap is cosmetic context
only -- chunk boundaries used for citation verification are always the exact
heading-to-heading span, never the overlapped text, so overlap cannot be
used to smuggle a citation into a span it doesn't belong to.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

HEADING_RE = re.compile(r"^(#{1,2})\s+(.*)$")
OVERLAP_LINES = 1


@dataclass(frozen=True)
class DocChunk:
    """One heading-delimited section of a markdown document.

    ``rel_path`` is the citation-facing path, e.g. ``docs/order-service.md``.
    ``start_line``/``end_line`` are 1-indexed and inclusive, and refer to the
    *exact* heading-to-heading span on disk (no overlap padding).
    """

    rel_path: str
    heading: str
    start_line: int
    end_line: int
    text: str

    @property
    def citation_key(self) -> tuple[str, int, int]:
        return (self.rel_path, self.start_line, self.end_line)

    def citation_marker(self) -> str:
        return f"[{self.rel_path}:{self.start_line}-{self.end_line}]"

    def body_text(self) -> str:
        """Return ``text`` with the leading '# Heading' / '## Heading' line stripped.

        Used only for display in a generated answer -- the citation span
        itself always covers the full heading-to-heading range on disk, so
        stripping the heading line here has no effect on verification.
        """
        _, _, rest = self.text.partition("\n")
        return rest.strip()


def _trim_trailing_blank(lines: list[str], end_line: int) -> int:
    """Shrink end_line so it does not include trailing blank lines."""
    idx = end_line - 1
    while idx >= 0 and lines[idx].strip() == "":
        idx -= 1
    return idx + 1


def chunk_markdown_file(path: Path, corpus_root: Path) -> list[DocChunk]:
    """Split one markdown file into heading-delimited chunks.

    A new chunk starts at every level-1 (`#`) or level-2 (`##`) heading.
    Content before the first heading (there should be none in this corpus,
    since every doc starts with a `# Title`) is attached to the first
    chunk found, if any.
    """
    raw = path.read_text(encoding="utf-8")
    lines = raw.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]  # drop the trailing newline's empty segment

    rel_path = str(path.relative_to(corpus_root)).replace("\\", "/")

    heading_starts: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        match = HEADING_RE.match(line)
        if match:
            heading_starts.append((i, match.group(2).strip()))

    chunks: list[DocChunk] = []
    for idx, (start_idx, heading) in enumerate(heading_starts):
        end_idx = (
            heading_starts[idx + 1][0] - 1 if idx + 1 < len(heading_starts) else len(lines) - 1
        )
        trimmed_end_idx = _trim_trailing_blank(lines, end_idx + 1) - 1
        if trimmed_end_idx < start_idx:
            trimmed_end_idx = start_idx

        chunk_lines = lines[start_idx : trimmed_end_idx + 1]
        chunks.append(
            DocChunk(
                rel_path=rel_path,
                heading=heading,
                start_line=start_idx + 1,
                end_line=trimmed_end_idx + 1,
                text="\n".join(chunk_lines).strip(),
            )
        )
    return chunks


def chunk_all_docs(docs_root: Path, corpus_root: Path) -> list[DocChunk]:
    """Chunk every markdown file under ``docs_root``, sorted for determinism."""
    chunks: list[DocChunk] = []
    for path in sorted(docs_root.glob("*.md")):
        chunks.extend(chunk_markdown_file(path, corpus_root))
    return chunks


def chunk_text_with_overlap(chunk: DocChunk, all_chunks: list[DocChunk]) -> str:
    """Return chunk text prefixed with the tail of the previous chunk.

    Used only to give the answer generator a little extra context; never
    used to compute or validate citation line ranges.
    """
    same_file = [c for c in all_chunks if c.rel_path == chunk.rel_path]
    same_file.sort(key=lambda c: c.start_line)
    pos = same_file.index(chunk)
    if pos == 0:
        return chunk.text
    prev_lines = same_file[pos - 1].text.split("\n")
    overlap = "\n".join(prev_lines[-OVERLAP_LINES:])
    return f"{overlap}\n{chunk.text}"
