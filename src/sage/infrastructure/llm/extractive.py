"""LLM-free provider used for CI and as the last link of a fallback chain.

It never invents text. Callers that need generated wording must treat this
provider's output as a signal to compose answers deterministically from
already-resolved evidence (see the extractive composer in the answering layer).
The response text is a stable, empty JSON object so that structured callers
get a parseable, content-free result and fall back to their own composer.
"""

from __future__ import annotations

from .base import Capabilities, LLMRequest, LLMResponse, make_response

EXTRACTIVE_MODEL = "extractive-fallback"


class ExtractiveProvider:
    @property
    def name(self) -> str:
        return "extractive"

    @property
    def model(self) -> str:
        return EXTRACTIVE_MODEL

    @property
    def capabilities(self) -> Capabilities:
        return Capabilities(json_schema=False, seed=True, max_context=1_000_000)

    def generate(self, request: LLMRequest) -> LLMResponse:
        return make_response(
            "{}",
            parsed={},
            provider=self.name,
            model=self.model,
            finish_reason="extractive",
        )
