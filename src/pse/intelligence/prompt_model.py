"""Adapter from the AI provider port to the prompt generation model port."""

from __future__ import annotations

from pse.application.prompt_generation.ports import (
    PromptModelRequest,
    PromptModelResponse,
)
from pse.intelligence.providers.base import AIProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole


class ProviderPromptModel:
    """Send only the system/user prompts supplied by the prompt service."""

    def __init__(
        self,
        provider: AIProvider,
        *,
        model: str | None = None,
        max_completion_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> None:
        self._provider = provider
        self._model = model
        self._max_completion_tokens = max_completion_tokens
        self._temperature = temperature

    @property
    def provider_id(self) -> str:
        return self._provider.provider_id

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        response = await self._provider.complete(
            ChatRequest(
                messages=(
                    ChatMessage(role=ChatRole.SYSTEM, content=request.system_prompt),
                    ChatMessage(role=ChatRole.USER, content=request.user_prompt),
                ),
                model=self._model,
                temperature=self._temperature,
                max_completion_tokens=self._max_completion_tokens,
            ),
            timeout_seconds=request.timeout_seconds,
        )
        usage = response.usage
        return PromptModelResponse(
            content=response.content,
            provider=response.provider,
            model=response.model,
            request_id=response.request_id,
            prompt_tokens=usage.prompt_tokens if usage is not None else None,
            completion_tokens=usage.completion_tokens if usage is not None else None,
            total_tokens=usage.total_tokens if usage is not None else None,
        )

    async def aclose(self) -> None:
        await self._provider.aclose()
