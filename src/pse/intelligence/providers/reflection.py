"""Reflection Beam adapter over its OpenAI-compatible Chat Completions API.

Verified against the official documentation at developers.reflection.ai:
base URL ``https://api.reflection.ai/openai/v1``, ``POST /chat/completions``,
Bearer authentication, model ``Beam-1.0-501B-A23B`` and an OpenAI-shaped
response with an additional ``reasoning_content`` field.

Streaming, tools and multi-turn reasoning replay are documented by the provider
but intentionally not implemented in Phase 1. See docs/REFLECTION_BEAM.md.
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

from pse.domain.errors import (
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderError,
    ProviderNetworkError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from pse.domain.redaction import redact_text
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.reflection.ai/openai/v1"
DEFAULT_MODEL = "Beam-1.0-501B-A23B"


class _UsageDetails(BaseModel):
    reasoning_tokens: int | None = None


class _Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    completion_tokens_details: _UsageDetails | None = None


class _Message(BaseModel):
    content: str | None = None
    reasoning_content: str | None = None
    refusal: str | None = None


class _Choice(BaseModel):
    index: int = 0
    message: _Message
    finish_reason: str | None = None


class _Completion(BaseModel):
    id: str | None = None
    model: str
    choices: list[_Choice]
    usage: _Usage | None = None


class ReflectionProvider:
    """Adapter for Reflection's Beam model."""

    def __init__(
        self,
        config: ProviderConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if config.api_key is None:
            raise ProviderConfigurationError(
                "Reflection requires PSE_AI_API_KEY to be set",
                provider="reflection",
            )
        api_key = config.api_key.get_secret_value().strip()
        if not api_key:
            raise ProviderConfigurationError(
                "Reflection API key is empty",
                provider="reflection",
            )
        base_url = (config.base_url or DEFAULT_BASE_URL).strip().rstrip("/")
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ProviderConfigurationError(
                "Reflection base URL must be an absolute http(s) URL",
                provider="reflection",
            )

        self._config = config
        self._api_key = SecretStr(api_key)
        self._model = config.model or DEFAULT_MODEL
        self._base_url = base_url
        self._timeout_seconds = config.timeout_seconds
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=f"{base_url}/",
            timeout=httpx.Timeout(config.timeout_seconds),
            headers={"Accept": "application/json"},
        )

    @property
    def provider_id(self) -> str:
        return "reflection"

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        effective_timeout = self._timeout_seconds if timeout_seconds is None else timeout_seconds
        if effective_timeout <= 0:
            raise ProviderRequestError(
                "Timeout must be greater than zero",
                provider=self.provider_id,
            )
        payload = self._build_payload(request)
        try:
            response = await self._client.post(
                "chat/completions",
                json=payload,
                headers=self._request_headers(),
                timeout=httpx.Timeout(effective_timeout),
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Reflection request timed out after {effective_timeout:g}s",
                provider=self.provider_id,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderNetworkError(
                f"Reflection request failed: {type(exc).__name__}",
                provider=self.provider_id,
            ) from exc

        if response.status_code >= 400:
            raise self._http_error(response)
        return self._parse_response(response, request)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _build_payload(self, request: ChatRequest) -> dict[str, object]:
        messages: list[dict[str, str]] = []
        for message in request.messages:
            item: dict[str, str] = {
                "role": message.role.value,
                "content": message.content,
            }
            if message.reasoning_content is not None:
                item["reasoning_content"] = message.reasoning_content
            messages.append(item)

        payload: dict[str, object] = {
            "model": request.model or self._model,
            "messages": messages,
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        max_tokens = request.max_completion_tokens or self._config.max_completion_tokens
        if max_tokens is not None:
            payload["max_completion_tokens"] = max_tokens
        if request.reasoning_effort is not None:
            payload["reasoning_effort"] = request.reasoning_effort.value
        return payload

    def _request_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key.get_secret_value()}",
            "Accept": "application/json",
        }

    def _parse_response(self, response: httpx.Response, request: ChatRequest) -> ChatResponse:
        try:
            payload = response.json()
            completion = _Completion.model_validate(payload)
        except (ValueError, ValidationError) as exc:
            raise ProviderResponseError(
                "Reflection returned an unreadable chat completion",
                provider=self.provider_id,
                request_id=response.headers.get("x-request-id"),
                status_code=response.status_code,
            ) from exc

        if not completion.choices:
            raise ProviderResponseError(
                "Reflection returned no choices",
                provider=self.provider_id,
                request_id=response.headers.get("x-request-id"),
                status_code=response.status_code,
            )
        choice = completion.choices[0]
        usage = None
        if completion.usage is not None:
            details = completion.usage.completion_tokens_details
            usage = TokenUsage(
                prompt_tokens=completion.usage.prompt_tokens,
                completion_tokens=completion.usage.completion_tokens,
                total_tokens=completion.usage.total_tokens,
                reasoning_tokens=details.reasoning_tokens if details else None,
            )
        request_id = response.headers.get("x-request-id") or completion.id
        response_model = completion.model or request.model or self._model
        logger.debug(
            "Reflection response request_id=%s model=%s total_tokens=%s",
            request_id,
            response_model,
            usage.total_tokens if usage is not None else "unknown",
        )
        return ChatResponse(
            content=choice.message.content or "",
            provider=self.provider_id,
            model=response_model,
            request_id=request_id,
            finish_reason=choice.finish_reason,
            reasoning_content=choice.message.reasoning_content,
            usage=usage,
        )

    def _http_error(self, response: httpx.Response) -> ProviderError:
        request_id = response.headers.get("x-request-id")
        code, error_type, param, message = self._error_fields(response)
        detail = f"HTTP {response.status_code}"
        if code:
            detail += f", code={code}"
        if error_type:
            detail += f", type={error_type}"
        if param:
            detail += f", param={param}"
        safe_message = redact_text(
            message[:500],
            secrets=(self._api_key.get_secret_value(),),
        )
        if safe_message:
            detail += f": {safe_message}"
        logger.warning(
            "Reflection API error status=%s code=%s request_id=%s",
            response.status_code,
            code or "unknown",
            request_id or "unknown",
        )

        if response.status_code in {401, 403}:
            return ProviderAuthenticationError(
                detail,
                provider=self.provider_id,
                request_id=request_id,
                status_code=response.status_code,
            )
        if response.status_code == 429:
            return ProviderRateLimitError(
                detail,
                provider=self.provider_id,
                request_id=request_id,
                status_code=response.status_code,
                retry_after_seconds=self._retry_after(response),
            )
        if response.status_code < 500:
            return ProviderRequestError(
                detail,
                provider=self.provider_id,
                request_id=request_id,
                status_code=response.status_code,
            )
        return ProviderResponseError(
            detail,
            provider=self.provider_id,
            request_id=request_id,
            status_code=response.status_code,
        )

    @staticmethod
    def _error_fields(
        response: httpx.Response,
    ) -> tuple[str | None, str | None, str | None, str]:
        try:
            payload = response.json()
        except ValueError:
            return None, None, None, ""
        if not isinstance(payload, dict):
            return None, None, None, ""
        error = payload.get("error")
        if not isinstance(error, dict):
            return None, None, None, ""
        return (
            _optional_text(error.get("code")),
            _optional_text(error.get("type")),
            _optional_text(error.get("param")),
            _optional_text(error.get("message")) or "",
        )

    @staticmethod
    def _retry_after(response: httpx.Response) -> float | None:
        raw = response.headers.get("retry-after")
        if raw is None:
            return None
        try:
            value = float(raw)
        except ValueError:
            return None
        return value if value >= 0 else None


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def create_reflection_provider(config: ProviderConfig) -> ReflectionProvider:
    return ReflectionProvider(config)
