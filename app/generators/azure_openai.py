"""A real Azure OpenAI-backed answer generator.

This is a genuine, complete adapter using the ``openai`` SDK's Azure
client, not a stub -- but it is never imported by, constructed by, or
invoked from the default test suite or the default runtime configuration.
It is only ever returned by ``app.generators.get_answer_generator`` when
``ANSWER_GENERATOR=azure_openai`` is explicitly set, at which point
``AZURE_OPENAI_ENDPOINT``, ``AZURE_OPENAI_API_KEY``, and
``AZURE_OPENAI_DEPLOYMENT`` are also required.
"""

from __future__ import annotations

from openai import AzureOpenAI

from app.generators.base import Passage

SYSTEM_PROMPT = (
    "You are an engineering assistant answering questions about a codebase "
    "using only the retrieved passages you are given. For every factual "
    "claim, include an inline citation in the exact format "
    "[path:start-end], copied verbatim from the passage it is drawn from. "
    "Never invent a citation to a file or line range that was not included "
    "in the retrieved passages, and never cite a passage for a claim it "
    "does not support. If the retrieved passages do not contain enough "
    "information to answer the question, say so plainly instead of "
    "guessing."
)


class AzureOpenAIAnswerGenerator:
    """Calls an Azure OpenAI chat completion deployment to draft an answer.

    The resulting text is still passed through ``verify_citations`` like
    any other generator's output -- this class is trusted to *try* to cite
    correctly via the system prompt above, but the service does not rely on
    that trust; every citation it produces is independently checked against
    the corpus and the request's actual retrieval set before anything is
    returned to the caller.
    """

    name = "azure_openai"

    def __init__(
        self,
        endpoint: str | None,
        api_key: str | None,
        deployment: str | None,
        api_version: str = "2024-06-01",
    ) -> None:
        if not endpoint or not api_key or not deployment:
            raise ValueError(
                "AzureOpenAIAnswerGenerator requires AZURE_OPENAI_ENDPOINT, "
                "AZURE_OPENAI_API_KEY, and AZURE_OPENAI_DEPLOYMENT to be set"
            )
        self._deployment = deployment
        self._client = AzureOpenAI(
            azure_endpoint=endpoint,
            api_key=api_key,
            api_version=api_version,
        )

    def generate(self, question: str, passages: list[Passage]) -> str:
        if not passages:
            return ""
        context = "\n\n".join(
            f"{p.citation_marker} ({p.source_kind}: {p.label})\n{p.text}" for p in passages
        )
        response = self._client.chat.completions.create(
            model=self._deployment,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Question: {question}\n\nRetrieved passages:\n{context}",
                },
            ],
        )
        return response.choices[0].message.content or ""
