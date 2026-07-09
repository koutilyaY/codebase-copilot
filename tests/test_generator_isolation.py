"""Proves AzureOpenAIAnswerGenerator is never constructed or called by default.

This is the test that backs up the "zero API keys, zero network calls by
default" claim rather than just assuming it: it patches the Azure generator
class itself and asserts the constructor is never invoked, both when
calling the factory directly and when driving a full request through the
FastAPI app with ``ANSWER_GENERATOR`` left unset.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.generators import get_answer_generator


def test_factory_never_constructs_azure_generator_when_unset():
    with patch("app.generators.AzureOpenAIAnswerGenerator") as mock_ctor:
        generator = get_answer_generator(get_settings())

    mock_ctor.assert_not_called()
    assert generator.name == "extractive"


def test_full_ask_request_never_constructs_azure_generator(monkeypatch):
    monkeypatch.delenv("ANSWER_GENERATOR", raising=False)
    get_settings.cache_clear()

    mock_instance = MagicMock()
    mock_instance.name = "azure_openai"
    mock_instance.generate.return_value = "should never be called"

    patch_target = "app.generators.AzureOpenAIAnswerGenerator"
    with patch(patch_target, return_value=mock_instance) as mock_ctor:
        from app.main import app

        client = TestClient(app)
        response = client.post("/ask", json={"question": "How does order idempotency work?"})

    assert response.status_code == 200
    mock_ctor.assert_not_called()
    mock_instance.generate.assert_not_called()
    assert response.json()["generator"] == "extractive"


def test_azure_generator_is_constructed_only_when_explicitly_configured(monkeypatch):
    monkeypatch.setenv("ANSWER_GENERATOR", "azure_openai")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "test-deployment")
    get_settings.cache_clear()

    with patch("app.generators.AzureOpenAIAnswerGenerator") as mock_ctor:
        mock_ctor.return_value.name = "azure_openai"
        generator = get_answer_generator(get_settings())

    mock_ctor.assert_called_once()
    assert generator.name == "azure_openai"


def test_azure_generator_construction_fails_fast_without_credentials():
    from app.generators.azure_openai import AzureOpenAIAnswerGenerator

    try:
        AzureOpenAIAnswerGenerator(endpoint=None, api_key=None, deployment=None)
        raised = False
    except ValueError:
        raised = True

    assert raised, "AzureOpenAIAnswerGenerator must refuse to construct without credentials"
