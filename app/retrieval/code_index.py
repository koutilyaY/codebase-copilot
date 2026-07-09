"""AST-based search over the bundled sample source tree.

No ML is involved here on purpose: function and class definitions are
extracted with Python's own ``ast`` module (real names, real docstrings,
real line numbers), and matched against the question with simple keyword
overlap scoring. This is a deliberately different retrieval mechanism from
``doc_index.py`` because source code and prose need different treatment --
identifiers matter far more than natural-language phrasing here.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# Common English words that would otherwise dominate keyword-overlap scoring
# without adding any real signal about which function or class is relevant.
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "in", "into", "is", "it", "of", "on", "or", "that",
    "the", "this", "to", "was", "were", "what", "when", "where", "which",
    "who", "why", "will", "with", "work", "works",
}


@dataclass(frozen=True)
class CodeEntity:
    """One function or class definition found in the source tree."""

    rel_path: str
    qualname: str
    kind: str  # "function" | "async function" | "class"
    docstring: str
    start_line: int
    end_line: int
    source: str

    def citation_marker(self) -> str:
        return f"[{self.rel_path}:{self.start_line}-{self.end_line}]"

    @property
    def citation_key(self) -> tuple[str, int, int]:
        return (self.rel_path, self.start_line, self.end_line)


@dataclass(frozen=True)
class CodeHit:
    """A single matched code entity with its keyword-overlap score."""

    entity: CodeEntity
    score: float
    matched_terms: frozenset[str]


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in _TOKEN_RE.findall(text)} - _STOPWORDS


def _split_camel_and_snake(name: str) -> set[str]:
    """Split ``PaymentGatewayClient`` / ``compute_totals`` into word parts."""
    snake_parts = name.replace("-", "_").split("_")
    parts: set[str] = set()
    for part in snake_parts:
        parts.add(part.lower())
        # split CamelCase within a snake-case-free part
        camel_words = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", part)
        parts.update(w.lower() for w in camel_words)
    return {p for p in parts if p}


_DefNode = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


def _extract_entities(path: Path, rel_path: str) -> list[CodeEntity]:
    source_text = path.read_text(encoding="utf-8")
    tree = ast.parse(source_text, filename=str(path))
    lines = source_text.split("\n")
    entities: list[CodeEntity] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._stack: list[str] = []

        def _record(self, node: _DefNode, kind: str) -> None:
            qualname = ".".join([*self._stack, node.name])
            docstring = ast.get_docstring(node) or ""
            start = node.lineno
            end = getattr(node, "end_lineno", node.lineno)
            snippet = "\n".join(lines[start - 1 : end])
            entities.append(
                CodeEntity(
                    rel_path=rel_path,
                    qualname=qualname,
                    kind=kind,
                    docstring=docstring,
                    start_line=start,
                    end_line=end,
                    source=snippet,
                )
            )

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._record(node, "function")
            self._stack.append(node.name)
            self.generic_visit(node)
            self._stack.pop()

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._record(node, "async function")
            self._stack.append(node.name)
            self.generic_visit(node)
            self._stack.pop()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            self._record(node, "class")
            self._stack.append(node.name)
            self.generic_visit(node)
            self._stack.pop()

    Visitor().visit(tree)
    return entities


def extract_all_entities(src_root: Path, corpus_root: Path) -> list[CodeEntity]:
    """Extract every function/class definition under ``src_root``."""
    entities: list[CodeEntity] = []
    for path in sorted(src_root.rglob("*.py")):
        rel_path = str(path.relative_to(corpus_root)).replace("\\", "/")
        entities.extend(_extract_entities(path, rel_path))
    return entities


class CodeIndex:
    """In-memory keyword index over ``CodeEntity`` objects."""

    def __init__(self, entities: list[CodeEntity]) -> None:
        self.entities = entities
        self._term_sets: list[set[str]] = []
        self._name_term_sets: list[set[str]] = []
        for entity in entities:
            name_terms = _split_camel_and_snake(entity.qualname) - _STOPWORDS
            terms = set(name_terms)
            terms |= _tokenize(entity.docstring)
            terms |= _tokenize(entity.kind)
            self._term_sets.append(terms)
            self._name_term_sets.append(name_terms)

    def search(self, query: str, top_k: int = 3) -> list[CodeHit]:
        """Return up to ``top_k`` entities ranked by keyword overlap with query.

        Score is the count of shared terms, with a bonus weight for terms
        that match the entity's own name (a query mentioning the function
        name directly should win over one that only matches its docstring).
        """
        raw_tokens = _TOKEN_RE.findall(query.lower())
        query_terms = set(raw_tokens) - _STOPWORDS
        for token in raw_tokens:
            query_terms |= _split_camel_and_snake(token) - _STOPWORDS

        hits: list[CodeHit] = []
        for entity, terms, name_terms in zip(
            self.entities, self._term_sets, self._name_term_sets, strict=True
        ):
            overlap = query_terms & terms
            if not overlap:
                continue
            score = len(overlap) + 2 * len(query_terms & name_terms)
            hits.append(
                CodeHit(entity=entity, score=float(score), matched_terms=frozenset(overlap))
            )

        hits.sort(key=lambda h: (-h.score, h.entity.rel_path, h.entity.start_line))
        return hits[:top_k]


_INDEX_CACHE: dict[Path, CodeIndex] = {}


def build_code_index(src_root: Path, corpus_root: Path) -> CodeIndex:
    """Build (and process-cache) a ``CodeIndex`` for ``src_root``."""
    cached = _INDEX_CACHE.get(src_root)
    if cached is not None:
        return cached
    entities = extract_all_entities(src_root, corpus_root)
    index = CodeIndex(entities)
    _INDEX_CACHE[src_root] = index
    return index
