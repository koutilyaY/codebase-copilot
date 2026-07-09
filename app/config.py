"""Application settings, read once from the environment at startup.

Every setting has a default that lets the service run fully offline with no
external dependencies and no API keys, which is what makes the default
test suite able to run with zero network access.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_corpus_root() -> Path:
    """Locate the ``corpus/`` directory regardless of how the package was installed.

    An editable install (``pip install -e .``, used in local development and
    in the test suite) keeps ``app/config.py`` at its real location in the
    repo, so ``corpus/`` is a sibling of ``app/``. A non-editable install
    (used in the Docker image, where the build stage runs a normal
    ``pip install .``) copies ``app`` into site-packages, so that same
    computation would land inside the virtual environment instead of next
    to the ``corpus/`` directory that was separately ``COPY``'d into the
    image. Checking the process's current working directory as a fallback
    covers that case, since the Docker image's ``WORKDIR`` is the directory
    containing both ``app/`` and ``corpus/`` -- exactly like local dev.
    An explicit ``CORPUS_ROOT`` environment variable always wins.
    """
    override = os.environ.get("CORPUS_ROOT")
    if override:
        return Path(override).resolve()

    candidates = [
        Path(__file__).resolve().parent.parent / "corpus",
        Path.cwd() / "corpus",
    ]
    for candidate in candidates:
        if (candidate / "docs").is_dir() and (candidate / "src").is_dir():
            return candidate
    return candidates[0]


APP_ROOT = Path(__file__).resolve().parent.parent
CORPUS_ROOT = _resolve_corpus_root()
DOCS_ROOT = CORPUS_ROOT / "docs"
SRC_ROOT = CORPUS_ROOT / "src"


class Settings(BaseSettings):
    """Runtime configuration, overridable via environment variables."""

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    # --- Answer generator selection -----------------------------------
    # "extractive" (default, offline, zero-API-key) or "azure_openai"
    # (requires the AZURE_OPENAI_* variables below to also be set).
    answer_generator: str = "extractive"
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_deployment: str | None = None
    azure_openai_api_version: str = "2024-06-01"

    # --- Retrieval -------------------------------------------------------
    doc_chunk_top_k: int = 3
    code_search_top_k: int = 3

    # --- Cache -------------------------------------------------------------
    redis_url: str | None = None
    cache_ttl_seconds: int = 300

    # --- Observability -------------------------------------------------------
    otel_console_export: bool = False
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide cached Settings instance."""
    return Settings()
