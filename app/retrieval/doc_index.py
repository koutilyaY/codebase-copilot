"""TF-IDF + FAISS vector search over the chunked markdown corpus.

The embedding here is deliberately a classic sparse TF-IDF vector rather
than a neural embedding: it requires no model download, is fully
deterministic, and needs no GPU or network access, which matters for a
service whose default configuration must run and be tested completely
offline. FAISS is a legitimate choice of vector index regardless of what
produced the vectors -- it indexes and searches dense float arrays, and
does not care whether they came from TF-IDF or a transformer encoder. See
the README for the tradeoffs and the upgrade path to a neural embedding
model, which would only require swapping the vectorizer, not the FAISS
index code below.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from app.retrieval.chunking import DocChunk, chunk_all_docs


@dataclass(frozen=True)
class DocHit:
    """A single retrieved chunk with its similarity score."""

    chunk: DocChunk
    score: float


class DocIndex:
    """Fitted TF-IDF vectorizer plus a FAISS inner-product index over chunks.

    Vectors are L2-normalized before being added to an ``IndexFlatIP``, so
    inner product search is equivalent to cosine similarity search.
    """

    def __init__(self, chunks: list[DocChunk]) -> None:
        if not chunks:
            raise ValueError("DocIndex requires at least one chunk")
        self.chunks = chunks
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            stop_words="english",
            ngram_range=(1, 2),
            min_df=1,
        )
        matrix = self.vectorizer.fit_transform([c.text for c in chunks]).toarray()
        matrix = matrix.astype(np.float32)
        self._normalize_in_place(matrix)
        self.dimension = matrix.shape[1]
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(matrix)

    @staticmethod
    def _normalize_in_place(matrix: np.ndarray) -> None:
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        matrix /= norms

    def search(self, query: str, top_k: int = 3) -> list[DocHit]:
        """Return up to ``top_k`` chunks most similar to ``query``.

        Chunks with a non-positive cosine similarity (i.e. no vocabulary
        overlap with the query at all) are excluded, since a "top match"
        with zero real overlap is not a meaningful retrieval result.
        """
        query_vec = self.vectorizer.transform([query]).toarray().astype(np.float32)
        self._normalize_in_place(query_vec)
        k = min(top_k, len(self.chunks))
        scores, indices = self.index.search(query_vec, k)
        hits: list[DocHit] = []
        for score, idx in zip(scores[0], indices[0], strict=True):
            if idx < 0 or score <= 1e-9:
                continue
            hits.append(DocHit(chunk=self.chunks[idx], score=float(score)))
        return hits


_INDEX_CACHE: dict[Path, DocIndex] = {}


def build_doc_index(docs_root: Path, corpus_root: Path) -> DocIndex:
    """Build (and process-cache) a ``DocIndex`` for ``docs_root``."""
    cached = _INDEX_CACHE.get(docs_root)
    if cached is not None:
        return cached
    chunks = chunk_all_docs(docs_root, corpus_root)
    index = DocIndex(chunks)
    _INDEX_CACHE[docs_root] = index
    return index
