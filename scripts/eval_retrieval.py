#!/usr/bin/env python
"""Retrieval quality benchmark for ``retrieve_docs`` (TF-IDF + FAISS).

Runs a small, fixed set of hand-written questions
(``data/eval_questions.json``), each labeled with the chunk that genuinely
answers it, and measures hit-rate@1 and hit-rate@3 against the real
bundled corpus. The eval questions were written by reading the corpus docs
directly, independent of what the retriever actually returns, so this
number is not tuned to be perfect -- it is whatever the retriever actually
does on natural questions about the corpus.

Usage:
    python scripts/eval_retrieval.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from app.config import CORPUS_ROOT, DOCS_ROOT  # noqa: E402
from app.retrieval.doc_index import build_doc_index  # noqa: E402

EVAL_QUESTIONS_PATH = REPO_ROOT / "data" / "eval_questions.json"
RESULTS_PATH = REPO_ROOT / "data" / "retrieval_eval.json"
TOP_K = 3


def load_questions() -> list[dict]:
    return json.loads(EVAL_QUESTIONS_PATH.read_text(encoding="utf-8"))


def run_eval() -> dict:
    questions = load_questions()
    index = build_doc_index(DOCS_ROOT, CORPUS_ROOT)

    per_question = []
    hits_at_1 = 0
    hits_at_3 = 0

    for item in questions:
        expected = (item["expected_path"], item["expected_start"], item["expected_end"])
        results = index.search(item["question"], top_k=TOP_K)
        retrieved = [
            {
                "path": r.chunk.rel_path,
                "start": r.chunk.start_line,
                "end": r.chunk.end_line,
                "heading": r.chunk.heading,
                "score": round(r.score, 4),
            }
            for r in results
        ]
        retrieved_keys = [(r.chunk.rel_path, r.chunk.start_line, r.chunk.end_line) for r in results]

        hit_at_1 = len(retrieved_keys) > 0 and retrieved_keys[0] == expected
        hit_at_3 = expected in retrieved_keys

        if hit_at_1:
            hits_at_1 += 1
        if hit_at_3:
            hits_at_3 += 1

        per_question.append(
            {
                "question": item["question"],
                "expected": {
                    "path": expected[0],
                    "start": expected[1],
                    "end": expected[2],
                },
                "retrieved": retrieved,
                "hit_at_1": hit_at_1,
                "hit_at_3": hit_at_3,
            }
        )

    n = len(questions)
    summary = {
        "num_questions": n,
        "hit_rate_at_1": round(hits_at_1 / n, 4) if n else 0.0,
        "hit_rate_at_3": round(hits_at_3 / n, 4) if n else 0.0,
        "hits_at_1": hits_at_1,
        "hits_at_3": hits_at_3,
        "top_k": TOP_K,
    }
    return {"summary": summary, "questions": per_question}


def main() -> None:
    result = run_eval()
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    summary = result["summary"]
    print(f"Evaluated {summary['num_questions']} fixed questions against the bundled doc corpus.")
    print(
        f"hit-rate@1 = {summary['hit_rate_at_1']:.2%} "
        f"({summary['hits_at_1']}/{summary['num_questions']})"
    )
    print(
        f"hit-rate@3 = {summary['hit_rate_at_3']:.2%} "
        f"({summary['hits_at_3']}/{summary['num_questions']})"
    )
    print(f"Wrote {RESULTS_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
