from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from pse.domain.errors import (
    ProviderAuthenticationError,
    ProviderConfigurationError,
    ProviderNetworkError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.reflection import ReflectionProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole, ReasoningEffort

BASE_URL = "https://api.reflection.ai/openai/v1/"
KEY = "test-reflection-key"


def _config(**overrides: object) -> ProviderConfig:
    values: dict[str, object] = {
        "name": "reflection",
        "base_url": BASE_URL,
        "api_key": SecretStr(KEY),
        "model": "Beam-test",
        "timeout_seconds": 5.0,
    }
    values.update(overrides)
    return ProviderConfig.model_validate(values)


def _request() -> ChatRequest:
    return ChatRequest(
        messages=(
            ChatMessage(role=ChatRole.SYSTEM, content="Eres un asistente."),
            ChatMessage(role=ChatRole.USER, content="Hola"),
        ),
        temperature=0.1,
        max_completion_tokens=64,
        reasoning_effort=ReasoningEffort.HIGH,
    )


def _completion(
    *, content: str = "Hola", reasoning: str | None = "Pensamiento"
) -> dict[str, object]:
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "Beam-1.0-501B-A23B",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content,
                    "reasoning_content": reasoning,
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 3,
            "completion_tokens": 2,
            "total_tokens": 5,
            "completion_tokens_details": {"reasoning_tokens": 1},
        },
    }


async def _provider(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[ReflectionProvider, httpx.AsyncClient]:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url=BASE_URL)
    return ReflectionProvider(_config(), client=client), client


@pytest.mark.asyncio
async def test_successful_request_and_response_are_normalised() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["authorization"] = request.headers["authorization"]
        seen["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json=_completion(),
            headers={"x-request-id": "req-123"},
        )

    provider, client = await _provider(handler)
    try:
        response = await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()

    payload = seen["payload"]
    assert isinstance(payload, dict)
    assert seen["authorization"] == f"Bearer {KEY}"
    assert str(seen["url"]).endswith("/openai/v1/chat/completions")
    assert payload["model"] == "Beam-test"
    assert payload["temperature"] == 0.1
    assert payload["max_completion_tokens"] == 64
    assert payload["reasoning_effort"] == "high"
    assert "stream" not in payload
    assert response.content == "Hola"
    assert response.reasoning_content == "Pensamiento"
    assert response.provider == "reflection"
    assert response.request_id == "req-123"
    assert response.finish_reason == "stop"
    assert response.usage is not None
    assert response.usage.total_tokens == 5
    assert response.usage.reasoning_tokens == 1


@pytest.mark.asyncio
async def test_assistant_reasoning_is_forwarded_and_request_override_wins() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=_completion())

    provider, client = await _provider(handler)
    try:
        request = ChatRequest(
            messages=(
                ChatMessage(
                    role=ChatRole.ASSISTANT,
                    content="Respuesta previa",
                    reasoning_content="Razonamiento previo",
                ),
                ChatMessage(role=ChatRole.USER, content="Continúa"),
            ),
            model="override-model",
        )
        await provider.complete(request)
    finally:
        await provider.aclose()
        await client.aclose()

    payload = seen["payload"]
    assert isinstance(payload, dict)
    assert payload["model"] == "override-model"
    assert payload["messages"][0]["reasoning_content"] == "Razonamiento previo"


@pytest.mark.asyncio
async def test_response_id_falls_back_to_body() -> None:
    provider, client = await _provider(lambda request: httpx.Response(200, json=_completion()))
    try:
        response = await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()
    assert response.request_id == "chatcmpl-1"


def test_missing_or_empty_key_is_rejected() -> None:
    with pytest.raises(ProviderConfigurationError, match="PSE_AI_API_KEY"):
        ReflectionProvider(_config(api_key=None))
    with pytest.raises(ProviderConfigurationError, match="empty"):
        ReflectionProvider(_config(api_key=SecretStr("  ")))


def test_invalid_base_url_is_rejected() -> None:
    with pytest.raises(ProviderConfigurationError, match="absolute"):
        ReflectionProvider(_config(base_url="not-a-url"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_type"),
    [
        (400, ProviderRequestError),
        (401, ProviderAuthenticationError),
        (403, ProviderAuthenticationError),
        (429, ProviderRateLimitError),
        (500, ProviderResponseError),
        (503, ProviderResponseError),
    ],
)
async def test_http_errors_are_mapped(status: int, error_type: type[Exception]) -> None:
    error_body = {
        "error": {
            "message": f"The API key {KEY} was rejected",
            "type": "invalid_request_error",
            "param": "messages",
            "code": "invalid_value",
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status,
            json=error_body,
            headers={"x-request-id": "req-error", "retry-after": "7"},
        )

    provider, client = await _provider(handler)
    try:
        with pytest.raises(error_type) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()

    error = raised.value
    assert KEY not in str(error)
    assert KEY not in error.user_message
    assert getattr(error, "request_id", None) == "req-error"
    assert getattr(error, "status_code", None) == status
    if status == 429:
        assert isinstance(error, ProviderRateLimitError)
        assert error.retry_after_seconds == 7


@pytest.mark.asyncio
async def test_malformed_json_is_a_provider_response_error() -> None:
    provider, client = await _provider(lambda request: httpx.Response(200, text="this is not json"))
    try:
        with pytest.raises(ProviderResponseError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_empty_choices_are_rejected() -> None:
    provider, client = await _provider(
        lambda request: httpx.Response(200, json={"id": "x", "model": "m", "choices": []})
    )
    try:
        with pytest.raises(ProviderResponseError, match="no choices"):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_timeout_is_mapped() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    provider, client = await _provider(handler)
    try:
        with pytest.raises(ProviderTimeoutError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_network_error_is_mapped() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    provider, client = await _provider(handler)
    try:
        with pytest.raises(ProviderNetworkError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_cancellation_is_not_wrapped() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise asyncio.CancelledError

    provider, client = await _provider(handler)
    try:
        with pytest.raises(asyncio.CancelledError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_invalid_timeout_override_is_rejected() -> None:
    provider, client = await _provider(lambda request: httpx.Response(200, json=_completion()))
    try:
        with pytest.raises(ProviderRequestError, match="Timeout"):
            await provider.complete(_request(), timeout_seconds=0)
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_injected_client_is_not_owned() -> None:
    provider, client = await _provider(lambda request: httpx.Response(200, json=_completion()))
    await provider.aclose()
    assert client.is_closed is False
    await client.aclose()


@pytest.mark.asyncio
async def test_owned_client_can_be_closed() -> None:
    provider = ReflectionProvider(_config())
    await provider.aclose()
