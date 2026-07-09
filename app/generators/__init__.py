"""Pluggable answer generation.

``get_answer_generator`` is the single factory function the graph uses to
obtain an ``AnswerGenerator``. It defaults to the fully offline
``ExtractiveAnswerGenerator`` and only ever constructs
``AzureOpenAIAnswerGenerator`` when ``ANSWER_GENERATOR=azure_openai`` is
explicitly set -- which is what lets the default test suite and default
runtime configuration both run with zero API keys and zero network access.
"""

from __future__ import annotations

from app.config import Settings
from app.generators.azure_openai import AzureOpenAIAnswerGenerator
from app.generators.base import AnswerGenerator, Passage
from app.generators.extractive import ExtractiveAnswerGenerator

__all__ = [
    "AnswerGenerator",
    "Passage",
    "ExtractiveAnswerGenerator",
    "AzureOpenAIAnswerGenerator",
    "get_answer_generator",
]


def get_answer_generator(settings: Settings) -> AnswerGenerator:
    """Return the configured ``AnswerGenerator`` for this process.

    Only returns an ``AzureOpenAIAnswerGenerator`` when
    ``settings.answer_generator == "azure_openai"``; every other value
    (including the default, ``"extractive"``) returns the offline
    extractive generator and never imports or touches Azure credentials.
    """
    if settings.answer_generator == "azure_openai":
        return AzureOpenAIAnswerGenerator(
            endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            deployment=settings.azure_openai_deployment,
            api_version=settings.azure_openai_api_version,
        )
    return ExtractiveAnswerGenerator()
