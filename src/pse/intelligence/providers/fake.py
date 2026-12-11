"""Deterministic fake provider for tests and offline development."""

from __future__ import annotations

import hashlib
import json

from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

FAKE_MODEL = "fake-deterministic"


class FakeProvider:
    """Return predictable text without network access.

    The response is a pure function of the request plus the configured model,
    so tests can assert exact output. It never reads the API key.
    """

    def __init__(self, config: ProviderConfig) -> None:
        self._model = config.model or FAKE_MODEL

    @property
    def provider_id(self) -> str:
        return "fake"

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del timeout_seconds  # The fake provider never blocks.
        last_message = request.messages[-1]
        fingerprint = hashlib.sha256(
            json.dumps(
                request.model_dump(mode="json"),
                sort_keys=True,
                ensure_ascii=True,
            ).encode("utf-8")
        ).hexdigest()[:24]
        content = f"[fake] {last_message.content}"
        prompt_tokens = sum(len(message.content.split()) for message in request.messages)
        completion_tokens = max(1, len(content.split()))
        return ChatResponse(
            content=content,
            provider="fake",
            model=request.model or self._model,
            request_id=f"fake-{fingerprint}",
            finish_reason="stop",
            reasoning_content="Respuesta determinista del proveedor fake.",
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                reasoning_tokens=0,
            ),
        )

    async def aclose(self) -> None:
        return None


def create_fake_provider(config: ProviderConfig) -> FakeProvider:
    return FakeProvider(config)
