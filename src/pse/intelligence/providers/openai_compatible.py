"""Generic OpenAI-compatible Chat Completions provider.

Only non-streaming Chat Completions and the optional ``GET /models`` capability
are implemented. TLS verification is always enabled, redirects are never
followed, response bodies are bounded and error texts never echo response
bodies or headers.
"""

from __future__ import annotations

import json
import logging

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

from pse.domain.errors import (
    ProviderAuthenticationError,
    ProviderCapabilityUnavailableError,
    ProviderConfigurationError,
    ProviderError,
    ProviderNetworkError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from pse.domain.i18n import t
from pse.domain.provider_url import ValidatedBaseUrl, validate_base_url
from pse.domain.redaction import redact_text
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

logger = logging.getLogger(__name__)

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
PROVIDER_ID = "openai_compatible"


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
    model: str | None = None
    choices: list[_Choice]
    usage: _Usage | None = None


class OpenAICompatibleProvider:
    """Adapter for any server exposing OpenAI Chat Completions over HTTPS."""

    def __init__(
        self,
        config: ProviderConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        try:
            validated = validate_base_url(config.base_url or "")
        except ValueError as exc:
            raise ProviderConfigurationError(
                f"Invalid openai_compatible base URL: {exc}",
                provider=PROVIDER_ID,
                user_message=str(exc),
            ) from exc
        raw_key = ""
        if config.api_key is not None:
            raw_key = config.api_key.get_secret_value().strip()
        if not raw_key:
            raise ProviderConfigurationError(
                "openai_compatible requires PSE_AI_API_KEY or a stored credential",
                provider=PROVIDER_ID,
                user_message=(
                    t(
                        "extra3.intelligence.providers.openai_compatible.OpenAICompatibleProvider.__init__.001"
                    )
                ),
            )
        model = (config.model or "").strip()
        if not model:
            raise ProviderConfigurationError(
                "openai_compatible requires a configured model",
                provider=PROVIDER_ID,
                user_message=(
                    t(
                        "extra3.intelligence.providers.openai_compatible.OpenAICompatibleProvider.__init__.002"
                    )
                ),
            )

        self._config = config
        self._base_url_info: ValidatedBaseUrl = validated
        self._base_url = validated.url
        self._api_key = SecretStr(raw_key)
        self._model = model
        self._timeout_seconds = config.timeout_seconds
        if validated.warning is not None:
            logger.warning("openai_compatible URL warning: %s", validated.warning)
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            base_url=f"{validated.url}/",
            timeout=httpx.Timeout(config.timeout_seconds),
            follow_redirects=False,
            verify=True,
            headers={"Accept": "application/json"},
        )

    @property
    def provider_id(self) -> str:
        return PROVIDER_ID

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def base_url_info(self) -> ValidatedBaseUrl:
        return self._base_url_info

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        payload = self._build_payload(request)
        response_payload, headers = await self._request_json(
            "POST",
            "chat/completions",
            payload=payload,
            timeout_seconds=timeout_seconds,
        )
        return self._parse_response(response_payload, request, headers)

    async def list_models(self, *, timeout_seconds: float | None = None) -> tuple[str, ...]:
        """Verify model availability through the optional ``GET /models`` endpoint."""
        payload, _headers = await self._request_json(
            "GET",
            "models",
            timeout_seconds=timeout_seconds,
            optional_capability=True,
        )
        data = payload.get("data")
        if not isinstance(data, list):
            raise ProviderResponseError(
                "openai_compatible models response missing data list",
                provider=self.provider_id,
                user_message=t(
                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider.list_models.001"
                ),
            )
        models: list[str] = []
        for item in data:
            if not isinstance(item, dict):
                raise ProviderResponseError(
                    "openai_compatible models response contains a non-object item",
                    provider=self.provider_id,
                    user_message=t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider.list_models.002"
                    ),
                )
            identifier = item.get("id")
            if not isinstance(identifier, str) or not identifier.strip():
                raise ProviderResponseError(
                    "openai_compatible models response contains an invalid id",
                    provider=self.provider_id,
                    user_message=t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider.list_models.003"
                    ),
                )
            models.append(identifier.strip())
        return tuple(models)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def _build_payload(self, request: ChatRequest) -> dict[str, object]:
        messages: list[dict[str, str]] = [
            {"role": message.role.value, "content": message.content} for message in request.messages
        ]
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

    async def _request_json(
        self,
        method: str,
        endpoint: str,
        *,
        payload: dict[str, object] | None = None,
        timeout_seconds: float | None = None,
        optional_capability: bool = False,
    ) -> tuple[dict[str, object], httpx.Headers]:
        effective_timeout = self._timeout_seconds if timeout_seconds is None else timeout_seconds
        if effective_timeout <= 0:
            raise ProviderRequestError(
                "Timeout must be greater than zero",
                provider=self.provider_id,
                user_message=t(
                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.001"
                ),
            )
        url = f"{self._base_url}/{endpoint}"
        try:
            async with self._client.stream(
                method,
                url,
                json=payload,
                headers=self._request_headers(),
                timeout=httpx.Timeout(effective_timeout),
                follow_redirects=False,
            ) as response:
                status = response.status_code
                if status < 200 or status >= 300:
                    raise self._http_error(
                        status,
                        endpoint=endpoint,
                        optional_capability=optional_capability,
                        retry_after_seconds=_parse_retry_after(response.headers.get("retry-after")),
                    )
                raw = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(raw) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise ProviderResponseError(
                            "openai_compatible response exceeded the maximum size",
                            provider=self.provider_id,
                            status_code=status,
                            user_message=(
                                t(
                                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.002"
                                )
                            ),
                        )
                    raw.extend(chunk)
                try:
                    parsed = json.loads(bytes(raw).decode("utf-8"))
                except (UnicodeDecodeError, ValueError) as exc:
                    raise ProviderResponseError(
                        "openai_compatible returned invalid JSON",
                        provider=self.provider_id,
                        status_code=status,
                        user_message=t(
                            "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.003"
                        ),
                    ) from exc
                if not isinstance(parsed, dict):
                    raise ProviderResponseError(
                        "openai_compatible returned a non-object JSON payload",
                        provider=self.provider_id,
                        status_code=status,
                        user_message=t(
                            "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.004"
                        ),
                    )
                return parsed, response.headers
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Request timed out after {effective_timeout:g}s",
                provider=self.provider_id,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.005",
                        p1=effective_timeout,
                    )
                ),
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderNetworkError(
                f"Request failed: {type(exc).__name__}",
                provider=self.provider_id,
                user_message=t(
                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider._request_json.006"
                ),
            ) from exc

    def _parse_response(
        self,
        payload: dict[str, object],
        request: ChatRequest,
        headers: httpx.Headers,
    ) -> ChatResponse:
        try:
            completion = _Completion.model_validate(payload)
        except ValidationError as exc:
            raise ProviderResponseError(
                "openai_compatible returned an unreadable chat completion",
                provider=self.provider_id,
                user_message=t(
                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider._parse_response.001"
                ),
            ) from exc
        if not completion.choices:
            raise ProviderResponseError(
                "openai_compatible returned no choices",
                provider=self.provider_id,
                user_message=t(
                    "intelligence.providers.openai_compatible.OpenAICompatibleProvider._parse_response.002"
                ),
            )
        choice = completion.choices[0]
        usage: TokenUsage | None = None
        if completion.usage is not None:
            details = completion.usage.completion_tokens_details
            usage = TokenUsage(
                prompt_tokens=completion.usage.prompt_tokens,
                completion_tokens=completion.usage.completion_tokens,
                total_tokens=completion.usage.total_tokens,
                reasoning_tokens=details.reasoning_tokens if details else None,
            )
        request_id = headers.get("x-request-id") or completion.id
        response_model = completion.model or request.model or self._model
        secret = self._api_key.get_secret_value()
        safe_model = redact_text(response_model, secrets=(secret,))
        safe_request_id = redact_text(request_id or "", secrets=(secret,)) or None
        logger.debug(
            "openai_compatible response request_id=%s model=%s total_tokens=%s",
            safe_request_id or "unknown",
            safe_model,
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

    def _http_error(
        self,
        status: int,
        *,
        endpoint: str,
        optional_capability: bool,
        retry_after_seconds: float | None,
    ) -> ProviderError:
        logger.warning("openai_compatible API error status=%s endpoint=%s", status, endpoint)
        if optional_capability and status in {404, 405, 501}:
            return ProviderCapabilityUnavailableError(
                f"Optional endpoint {endpoint} unavailable (HTTP {status})",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.001",
                        p1=status,
                    )
                ),
            )
        if status in {401, 403}:
            return ProviderAuthenticationError(
                f"Authentication rejected (HTTP {status})",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.002",
                        p1=status,
                    )
                ),
            )
        if status == 429:
            return ProviderRateLimitError(
                "Rate limited (HTTP 429)",
                provider=self.provider_id,
                status_code=status,
                retry_after_seconds=retry_after_seconds,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.003"
                    )
                ),
            )
        if status == 404:
            return ProviderRequestError(
                "Resource not found (HTTP 404)",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.004"
                    )
                ),
            )
        if 300 <= status < 400:
            return ProviderResponseError(
                f"Redirect not followed (HTTP {status})",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.005",
                        p1=status,
                    )
                ),
            )
        if 400 <= status < 500:
            return ProviderRequestError(
                f"Request rejected (HTTP {status})",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.006",
                        p1=status,
                    )
                ),
            )
        if status >= 500:
            return ProviderResponseError(
                f"Provider server error (HTTP {status})",
                provider=self.provider_id,
                status_code=status,
                user_message=(
                    t(
                        "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.007",
                        p1=status,
                    )
                ),
            )
        return ProviderResponseError(
            f"Unexpected HTTP status {status}",
            provider=self.provider_id,
            status_code=status,
            user_message=t(
                "intelligence.providers.openai_compatible.OpenAICompatibleProvider._http_error.008",
                p1=status,
            ),
        )


def _parse_retry_after(raw: str | None) -> float | None:
    if raw is None:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value >= 0 else None


def create_openai_compatible_provider(config: ProviderConfig) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(config)
