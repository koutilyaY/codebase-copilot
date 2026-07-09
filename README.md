# Codebase Copilot

**An engineering Q&A service that cannot ship a citation it can't prove.**

Every answer comes back with `[path:start-end]` citations, and every one of
those citations is independently re-verified against the actual corpus
files — file exists, line range is valid, and the span was genuinely part
of *this request's* retrieval — before the answer leaves the service. If a
citation fails, it's dropped and logged. If every citation fails, you get a
safe refusal instead of an unverifiable answer.

[![CI](https://github.com/koutilyaY/codebase-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/koutilyaY/codebase-copilot/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-1c1c1c)
![Tests](https://img.shields.io/badge/tests-43%20passing-brightgreen)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## Why this exists

Copilot-style assistants over internal codebases and docs are genuinely
useful, but they share a well-known failure mode: a confident answer citing
a source that doesn't actually exist, or exists but doesn't say what the
answer claims. Most RAG systems trust whatever the generator produces. This
one doesn't — a dedicated, non-optional graph node re-derives whether each
citation is real *and* whether it was actually retrieved for the question
being asked, structurally closing off the "plausible-looking but invented
citation" failure mode rather than hoping a good prompt prevents it.

## At a glance

| | |
|---|---|
| Orchestration | [LangGraph](https://github.com/langchain-ai/langgraph) `StateGraph`, 6 nodes, conditional fan-out/fan-in |
| Doc retrieval | TF-IDF vectors (`scikit-learn`) indexed in FAISS (`IndexFlatIP`), heading-chunked markdown |
| Code search | AST-based (`ast` module) function/class extraction + keyword-overlap scoring, no ML |
| Default answer generator | `ExtractiveAnswerGenerator` — deterministic, offline, zero API keys |
| Optional answer generator | `AzureOpenAIAnswerGenerator` — real adapter, only active if `ANSWER_GENERATOR=azure_openai` |
| Citation guarantee | Every citation is checked against the corpus **and** against this request's actual retrieval set before shipping |
| What's tested offline | Everything — intent classifier, doc retrieval, code search, all 4 citation-verifier failure modes, and a full `/ask` round trip, with zero network calls |

## How it works

```mermaid
flowchart TD
    START([question]) --> CI[classify_intent]
    CI -->|needs_docs| RD[retrieve_docs<br/>TF-IDF + FAISS]
    CI -->|needs_code| SC[search_code<br/>AST + keywords]
    RD --> SA[synthesize_answer<br/>AnswerGenerator]
    SC --> SA
    SA --> VC[verify_citations<br/>mandatory, cannot be skipped]
    VC --> RS[respond]
    RS --> END([answer + citations + trace])

    style VC fill:#7c2d12,stroke:#f97316,color:#fff
```

`classify_intent` decides whether a question needs doc retrieval, code
search, or both, and the graph fans out into whichever nodes are needed —
both converge back on `synthesize_answer` before continuing. There is no
path through this graph from `synthesize_answer` to the response that skips
`verify_citations`.

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI /ask
    participant Graph as LangGraph
    participant Retr as retrieve_docs / search_code
    participant Gen as AnswerGenerator
    participant Ver as verify_citations

    Client->>API: POST /ask {"question": "..."}
    API->>Graph: invoke({question})
    Graph->>Graph: classify_intent
    Graph->>Retr: retrieve top-k passages
    Retr-->>Graph: doc/code passages (with real path:line spans)
    Graph->>Gen: generate(question, passages)
    Gen-->>Graph: raw answer with [path:line] citations
    Graph->>Ver: verify every citation
    Ver->>Ver: file exists? line range valid?<br/>span real? span in this request's retrieval set?
    Ver-->>Graph: verified citations + safe-refusal fallback if none survive
    Graph-->>API: final_answer, citations, node trace
    API-->>Client: 200 {answer, citations, trace}
```

## Quickstart (60 seconds)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

In another terminal:

```bash
curl -s -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How does order idempotency work?"}' | python3 -m json.tool
```

```json
{
  "question": "How does order idempotency work?",
  "answer": "Authorization flow: To authorize a charge, the client sends the order total, currency, and a client-supplied idempotency key to Meridian's `/v1/charges` endpoint... [docs/payment-gateway.md:7-14]\n\nIdempotency: Creating an order twice with the same client-supplied `idempotency_key` must return the original order rather than creating a duplicate... [docs/order-service.md:28-35]\n\nError handling: If the payment gateway declines a charge, the order service raises a `PaymentDeclinedError`... [docs/order-service.md:37-44]",
  "citations": [
    {"marker": "[docs/payment-gateway.md:7-14]", "path": "docs/payment-gateway.md", "start_line": 7, "end_line": 14},
    {"marker": "[docs/order-service.md:28-35]", "path": "docs/order-service.md", "start_line": 28, "end_line": 35},
    {"marker": "[docs/order-service.md:37-44]", "path": "docs/order-service.md", "start_line": 37, "end_line": 44}
  ],
  "citations_dropped": 0,
  "intent": "docs",
  "generator": "extractive",
  "refused": false,
  "trace": [
    {"node": "classify_intent", "duration_ms": 0.18, "detail": "label=docs"},
    {"node": "retrieve_docs", "duration_ms": 18.2, "detail": "hits=3 ..."},
    {"node": "synthesize_answer", "duration_ms": 0.2, "detail": "generator=extractive passages=3"},
    {"node": "verify_citations", "duration_ms": 10.9, "detail": "verified=3 dropped=0"},
    {"node": "respond", "duration_ms": 0.07, "detail": "verified_citations=3"}
  ]
}
```

Every citation in that response is a real `docs/*.md:start-end` span you
can open in `corpus/` and read yourself — that's the point.

Other endpoints: `GET /health`, `GET /metrics` (Prometheus), interactive
docs at `/docs` (OpenAPI, generated from the Pydantic schemas).

## Benchmarks

`scripts/eval_retrieval.py` runs 20 hand-written questions (`data/eval_questions.json`)
against `retrieve_docs`, each labeled with the doc section that genuinely
answers it — written by reading the corpus, not by probing what the
retriever returns — and measures hit-rate@1 / hit-rate@3.

| Metric | Result |
|---|---|
| hit-rate@1 | **80.0%** (16/20) |
| hit-rate@3 | **80.0%** (16/20) |

This is measured on the small bundled eval set in this repo, not a
production benchmark. The 4 misses are genuine TF-IDF limitations — e.g. a
question about payment retry "backoff" scored higher against an unrelated
"Error handling" section than against the actual "Retry policy" section,
because plain bag-of-words TF-IDF has no notion of synonymy or semantic
proximity. That equal @1/@3 rate means the misses aren't near-misses either
— the correct chunk isn't even in the top 3. See the embeddings tradeoff
discussion below for the direct fix. Reproduce with:

```bash
python scripts/eval_retrieval.py   # writes data/retrieval_eval.json
```

<details>
<summary><strong>TF-IDF + FAISS vs. neural embeddings: the tradeoff and the upgrade path</strong></summary>

<br>

The embedding here is a classic sparse TF-IDF vector, not a neural
embedding. That's a deliberate tradeoff, not an oversight:

- **No model download, no GPU, no network access at index time.** The
  vectorizer is fit on the bundled corpus in-process at startup in
  milliseconds. This is what makes the default test suite and default
  runtime fully offline.
- **Fully deterministic.** The same corpus always produces the same
  vectors and the same retrieval order, which matters for a test suite that
  asserts on exact retrieved chunks.
- **The cost:** TF-IDF is bag-of-words. It has no notion that "retry" and
  "backoff" are related concepts to "exponential backoff policy" beyond
  literal token overlap, so it misses paraphrased or synonym-heavy
  questions — which is exactly what the benchmark above shows.

FAISS itself is a legitimate, production-grade choice of vector index here
regardless of what produced the vectors — `IndexFlatIP` does exact nearest-
neighbor search over dense float arrays, and doesn't care whether those
arrays came from `TfidfVectorizer.transform()` or a transformer encoder.
The upgrade path is: swap the vectorizer for a neural sentence embedding
model (e.g. a local `sentence-transformers` model to keep things offline,
or a hosted embedding API), keep the same `IndexFlatIP` build/search calls
in `app/retrieval/doc_index.py`, and everything above it in the graph
(`retrieve_docs`, `synthesize_answer`, `verify_citations`) is unaffected,
because none of those nodes know or care what kind of vector was used —
they only see `DocChunk` objects and `(path, start, end)` citation keys.

</details>

<details>
<summary><strong>Why citation verification is a separate mandatory graph node instead of trusting the generator</strong></summary>

<br>

Prompting a generator to "only cite real sources" reduces hallucinated
citations; it does not eliminate them, and there's no way to verify from
the outside whether it worked on any given response. `verify_citations` is
a structural guarantee instead of a behavioral hope: it doesn't matter how
disciplined `synthesize_answer`'s prompt is, or which `AnswerGenerator`
implementation produced the raw text — every citation is independently
re-derived from the corpus and from this request's actual retrieval set
before anything ships. The node has no code path that returns an answer
containing an unverified citation; the worst case is a citation gets
dropped, or (if nothing survives) the whole answer is replaced with a
refusal. `tests/test_verify_citations.py` is written to prove this, not
just describe it — including a case that simulates a hypothetical
mis-behaving generator citing a real-but-unretrieved span, independent of
which generator is configured.

</details>

<details>
<summary><strong>Why the default generator is extractive, not an LLM</strong></summary>

<br>

- **Zero API keys to run.** Anyone cloning this repo can `pip install` and
  `curl /ask` immediately. No Azure/OpenAI account, no billing, no waiting
  on a key.
- **Determinism.** The extractive generator's output is a pure function of
  which passages were retrieved — same question, same corpus, same answer,
  every time. That's what makes `tests/test_api.py`'s end-to-end assertions
  possible without mocking an LLM.
- **Cost and latency.** No per-request inference cost or network round
  trip; `synthesize_answer` runs in under a millisecond in practice.

`AzureOpenAIAnswerGenerator` is real, complete adapter code (not a stub) —
see `app/generators/azure_openai.py` — for when fluent, synthesized prose
matters more than these properties. It's opt-in via
`ANSWER_GENERATOR=azure_openai`, and `tests/test_generator_isolation.py`
proves it is never constructed when that variable is unset.

</details>

## Production readiness / non-goals

This is a demonstration of one specific idea (structural citation
verification), not a production RAG system. Explicitly out of scope as
shipped:

- **Real neural embeddings.** TF-IDF is honestly benchmarked above and has
  the limitations described; see the upgrade path.
- **A corpus re-indexing pipeline.** The doc and code indexes are built
  once, in-process, from a static bundled corpus at startup. A real,
  growing codebase needs incremental re-indexing (file watching, git-hook-
  triggered rebuilds, or a scheduled job), not a cold rebuild on every
  process start.
- **AuthN/Z.** `/ask` is unauthenticated. A real internal deployment needs
  at minimum an auth middleware in front of it (the bundled `corpus/`
  sample app's own `AuthMiddleware` is example material, not something this
  service uses on itself).
- **Rate limiting and cost controls on the Azure OpenAI path.** If
  `ANSWER_GENERATOR=azure_openai` is enabled in a real deployment, nothing
  here caps request volume or spend — that needs to be added at the API
  gateway or within `AzureOpenAIAnswerGenerator` itself.
- **PII/secret scrubbing before indexing.** The bundled corpus is
  synthetic and secret-free by construction; a real internal codebase needs
  a scrubbing pass before anything in it is indexed and made retrievable
  through a Q&A interface.
- **A real vector database at scale.** `IndexFlatIP` does exact search and
  is rebuilt in-process; that's fine for the few dozen chunks in this
  corpus and would not scale to a large codebase without moving to an
  approximate index (FAISS IVF/HNSW) or a managed vector database.

## Design FAQ

**How does the verifier distinguish "real span, not actually retrieved for
this request" from "real span that was retrieved"?**
`app/graph/nodes/verify_citations.py` builds two separate things. First, a
`GlobalCitableIndex`, built once from the *entire* corpus (every doc chunk
boundary, every function/class definition), independent of any single
request — this defines the universe of spans that could ever legitimately
be cited. Second, on every request, `retrieved_keys`: the exact
`(path, start, end)` tuples of the passages `retrieve_docs`/`search_code`
actually returned this time, carried through the graph state as
`retrieved_passages`. A citation only passes if its span is in *both* sets:
present in the global index (so it's not a fabricated line range) **and**
present in `retrieved_keys` (so it's not a real-but-irrelevant span smuggled
in from elsewhere in the corpus). That second check is the actual anti-
hallucination mechanism — it's the difference between "this fact exists
somewhere in the codebase" and "this fact is what we actually showed the
generator when it made this specific claim."

**What happens when zero citations survive verification?**
`verify_citations` never returns an answer with an unverified citation in
it — if every citation in the raw answer fails (or the raw answer had no
citations at all), the entire `final_answer` is replaced with a fixed safe-
refusal message stating that there isn't enough grounded information to
answer confidently, and the API response sets `"refused": true`. There is
no partial-credit path where an ungrounded claim ships alongside a
disclaimer; it's citations-that-passed-or-nothing.

**Why LangGraph over a hand-rolled pipeline?**
A `StateGraph` makes the state explicit and typed (`app/graph/state.py`)
instead of threading arguments through a chain of function calls, which is
what makes it cheap to insert a node like `verify_citations` — it just
reads `raw_answer` and `retrieved_passages` off the shared state and adds
`citations`/`final_answer` back onto it, with no changes needed to any
other node's signature. It also gives the node trace in every response for
free: each node is wrapped once, centrally, in `app/telemetry.py`'s
`traced_node`, so timing and a one-line summary of what fired shows up in
`/ask` responses without every node needing its own instrumentation code.

**How would you swap in real embeddings without changing the graph shape?**
Nothing outside `app/retrieval/doc_index.py` knows how a `DocChunk` got its
vector. `retrieve_docs` calls `index.search(question, top_k)` and gets back
`DocHit` objects; `DocIndex.__init__` is the only place that calls
`TfidfVectorizer` and builds the FAISS index. Replacing the vectorizer with
a neural embedding model (and re-fitting `.search()`'s query encoding to
match) is a change entirely contained inside that one file — the graph
node, the `Passage` objects it produces, and `verify_citations`'s
span-membership check are all defined in terms of `(path, start, end)`
citation keys and never touch the vector representation at all.

## Project layout

```
app/                   FastAPI service, LangGraph nodes, retrieval, generators
corpus/                bundled ground-truth docs + sample source (the thing being asked about)
tests/                 offline pytest suite (see below)
scripts/eval_retrieval.py   retrieval quality benchmark -> data/retrieval_eval.json
infra/terraform/       Azure Container Apps + ACR (+ optional Azure OpenAI), IaC only
.github/workflows/ci.yml   lint, test, docker build, terraform validate
```

## Running the tests

```bash
pytest -v
```

43 tests, fully offline: the intent classifier against a fixed question
set, doc retrieval and code search asserted by actual retrieved content
(not just "returns something"), all four citation-verifier failure modes
plus a mixed-citation and zero-citation refusal case, a full `/ask`
round trip via FastAPI's `TestClient`, and an explicit proof that
`AzureOpenAIAnswerGenerator` is never constructed unless
`ANSWER_GENERATOR=azure_openai` is set.

## License

MIT — see [LICENSE](LICENSE). © 2026 Koutilya Yenumula.
