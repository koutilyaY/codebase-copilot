"""Pydantic v2 request/response models for the public API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="An engineering question about the bundled corpus.",
        examples=["How does order idempotency work?"],
    )


class Citation(BaseModel):
    marker: str = Field(description="The raw citation marker, e.g. 'docs/order-service.md:12-18'.")
    path: str = Field(description="Corpus-relative file path.")
    start_line: int
    end_line: int


class NodeTrace(BaseModel):
    node: str
    duration_ms: float
    detail: str


class AskResponse(BaseModel):
    question: str
    answer: str = Field(description="The verified answer. Every citation in it passed verify_citations.")
    citations: list[Citation] = Field(description="Only citations that survived verification.")
    citations_dropped: int = Field(description="Count of citations the verifier dropped, any reason.")
    intent: str = Field(description="'docs', 'code', or 'both', as decided by classify_intent.")
    generator: str = Field(description="Which AnswerGenerator produced the raw answer.")
    refused: bool = Field(description="True if zero citations survived and refusal was returned.")
    trace: list[NodeTrace] = Field(description="Every graph node that fired, in order, with timing.")


class HealthResponse(BaseModel):
    status: str
    version: str
