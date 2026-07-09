"""End-to-end tests for the FastAPI service, using the default (extractive,
offline) configuration against the real bundled corpus.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "version" in body


def test_metrics_endpoint_exposes_prometheus_text_format():
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "ask_requests_total" in response.text


def test_ask_returns_a_verified_citation_for_a_real_question():
    response = client.post("/ask", json={"question": "How does order idempotency work?"})
    assert response.status_code == 200

    body = response.json()
    assert body["refused"] is False
    assert body["generator"] == "extractive"
    assert body["intent"] in {"docs", "both"}

    assert len(body["citations"]) > 0
    citation = body["citations"][0]
    assert citation["marker"].startswith("[docs/")
    assert citation["start_line"] <= citation["end_line"]
    assert citation["marker"] in body["answer"]

    # Every node should have fired, in the expected order.
    node_names = [t["node"] for t in body["trace"]]
    assert node_names[0] == "classify_intent"
    assert "verify_citations" in node_names
    assert node_names[-1] == "respond"
    assert node_names.index("verify_citations") < node_names.index("respond")


def test_ask_code_question_returns_a_code_citation():
    response = client.post(
        "/ask", json={"question": "Where is the retry logic for payment authorization implemented?"}
    )
    assert response.status_code == 200
    body = response.json()

    assert body["intent"] == "code"
    assert len(body["citations"]) > 0
    assert body["citations"][0]["marker"].startswith("[src/")


def test_ask_rejects_too_short_question():
    response = client.post("/ask", json={"question": "hi"})
    assert response.status_code == 422


def test_ask_every_returned_citation_is_independently_verifiable():
    """Every citation the API returns must resolve to real content on disk.

    This re-derives the guarantee verify_citations already enforces, but
    checks it again from the outside, against the actual HTTP response,
    treating the service as a black box.
    """
    from app.config import CORPUS_ROOT

    response = client.post(
        "/ask", json={"question": "What scopes are required to create or refund an order?"}
    )
    body = response.json()

    for citation in body["citations"]:
        path = CORPUS_ROOT / citation["path"]
        assert path.is_file(), f"cited file does not exist: {citation['path']}"
        line_count = len(path.read_text().splitlines())
        assert 1 <= citation["start_line"] <= citation["end_line"] <= line_count
