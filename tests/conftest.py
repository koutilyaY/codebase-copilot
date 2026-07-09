"""Shared pytest fixtures.

The whole default test suite must run fully offline with no network access
and no API keys. The autouse fixture below guarantees every test starts
from a clean, default configuration (``ANSWER_GENERATOR`` unset, no
``AZURE_OPENAI_*`` or ``REDIS_URL`` set) regardless of what a previous test
did, and clears the process-wide settings/cache singletons so environment
changes actually take effect.
"""

from __future__ import annotations

import pytest

from app.cache import reset_cache_for_testing
from app.config import get_settings

_ENV_KEYS = [
    "ANSWER_GENERATOR",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_DEPLOYMENT",
    "AZURE_OPENAI_API_VERSION",
    "REDIS_URL",
]


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    get_settings.cache_clear()
    reset_cache_for_testing()
    yield
    get_settings.cache_clear()
    reset_cache_for_testing()
