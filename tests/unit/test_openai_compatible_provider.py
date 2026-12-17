from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from pse.domain.errors import (
    ProviderAuthenticationError,
    ProviderCapabilityUnavailableError,
    ProviderConfigurationError,
    ProviderNetworkError,
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from pse.intelligence.providers import default_registry
from pse.intelligence.providers import openai_compatible as provider_module
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.openai_compatible import OpenAICompatibleProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole, ReasoningEffort

BASE_URL = "https://api.example.test/v1/"
KEY = "sk-generic-test-key-123"
MODEL = "generic-model"
COMPLETION: dict[str, object] = {
    "id": "chatcmpl-1",
    "object": "chat.completion",
    "model": MODEL,
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "Hola"},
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


def _config(**overrides: object) -> ProviderConfig:
    values: dict[str, object] = {
        "name": "openai_compatible",
        "base_url": BASE_URL,
        "api_key": SecretStr(KEY),
        "model": MODEL,
        "timeout_seconds": 5.0,
    }
    values.update(overrides)
    return ProviderConfig.model_validate(values)


def _request(**overrides: object) -> ChatRequest:
    values: dict[str, object] = {
        "messages": (
            ChatMessage(role=ChatRole.SYSTEM, content="Eres útil."),
            ChatMessage(role=ChatRole.USER, content="Hola"),
        )
    }
    values.update(overrides)
    return ChatRequest.model_validate(values)


async def _provider(
    handler: Callable[[httpx.Request], httpx.Response],
    config: ProviderConfig | None = None,
) -> tuple[OpenAICompatibleProvider, httpx.AsyncClient]:
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OpenAICompatibleProvider(config or _config(), client=client), client


def test_registry_contains_generic_provider() -> None:
    assert "openai_compatible" in default_registry().available()


@pytest.mark.asyncio
async def test_successful_chat_completion_is_normalised_and_bounded() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["host"] = request.url.host
        seen["authorization"] = request.headers["authorization"]
        seen["accept"] = request.headers["accept"]
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=COMPLETION, headers={"x-request-id": "req-1"})

    provider, client = await _provider(handler)
    try:
        request = _request(
            model="override-model",
            temperature=0.2,
            max_completion_tokens=32,
            reasoning_effort=ReasoningEffort.LOW,
        )
        response = await provider.complete(request)
    finally:
        await provider.aclose()
        await client.aclose()

    payload = seen["payload"]
    assert isinstance(payload, dict)
    assert seen["method"] == "POST"
    assert seen["url"] == "https://api.example.test/v1/chat/completions"
    assert seen["host"] == "api.example.test"
    assert seen["authorization"] == f"Bearer {KEY}"
    assert seen["accept"] == "application/json"
    assert payload["model"] == "override-model"
    assert payload["temperature"] == 0.2
    assert payload["max_completion_tokens"] == 32
    assert payload["reasoning_effort"] == "low"
    assert "stream" not in payload
    assert payload["messages"] == [
        {"role": "system", "content": "Eres útil."},
        {"role": "user", "content": "Hola"},
    ]
    assert response.provider == "openai_compatible"
    assert response.content == "Hola"
    assert response.model == MODEL
    assert response.request_id == "req-1"
    assert response.finish_reason == "stop"
    assert response.usage is not None
    assert response.usage.total_tokens == 5
    assert response.usage.reasoning_tokens == 1
    assert provider.base_url == "https://api.example.test/v1"
    assert provider.base_url_info.warning is None


@pytest.mark.asyncio
async def test_default_model_max_tokens_and_assistant_reasoning_not_forwarded() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["payload"] = json.loads(request.content)
        payload = {
            "id": "chatcmpl-2",
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
        }
        return httpx.Response(200, json=payload)

    provider, client = await _provider(handler, _config(model=MODEL, max_completion_tokens=64))
    try:
        request = ChatRequest(
            messages=(
                ChatMessage(
                    role=ChatRole.ASSISTANT,
                    content="previa",
                    reasoning_content="razonamiento que no es estándar",
                ),
                ChatMessage(role=ChatRole.USER, content="sigue"),
            )
        )
        response = await provider.complete(request)
    finally:
        await provider.aclose()
        await client.aclose()

    payload = seen["payload"]
    assert isinstance(payload, dict)
    assert payload["model"] == MODEL
    assert payload["max_completion_tokens"] == 64
    assert "reasoning_content" not in payload["messages"][0]
    assert response.model == MODEL
    assert response.request_id == "chatcmpl-2"


@pytest.mark.asyncio
async def test_http_warning_is_logged_without_key(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger="pse.intelligence.providers.openai_compatible")

    provider, client = await _provider(
        lambda request: httpx.Response(200, json=COMPLETION),
        _config(base_url="http://127.0.0.1:8765/v1"),
    )
    try:
        assert provider.base_url_info.warning is not None
    finally:
        await provider.aclose()
        await client.aclose()
    assert "HTTP sin TLS" in caplog.text
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    ("overrides", "fragment"),
    [
        ({"base_url": ""}, "URL base"),
        ({"base_url": "http://api.example.test/v1"}, "https"),
        ({"base_url": "https://api.example.test/v1/chat/completions"}, "endpoint"),
        ({"base_url": "https://user:pass@api.example.test/v1"}, "credenciales"),
        ({"api_key": None}, "clave"),
        ({"api_key": SecretStr("   ")}, "clave"),
        ({"model": ""}, "modelo"),
        ({"model": "   "}, "modelo"),
    ],
)
def test_configuration_validation(overrides: dict[str, object], fragment: str) -> None:
    values = {**_config_values(), **overrides}
    with pytest.raises(ProviderConfigurationError) as raised:
        OpenAICompatibleProvider(ProviderConfig.model_construct(**values))  # type: ignore[arg-type]
    assert fragment in raised.value.user_message
    assert KEY not in str(raised.value)


def _config_values() -> dict[str, object]:
    return {
        "name": "openai_compatible",
        "base_url": BASE_URL,
        "api_key": SecretStr(KEY),
        "model": MODEL,
        "timeout_seconds": 5.0,
        "max_completion_tokens": None,
    }


def test_no_option_to_disable_tls_verification() -> None:
    with pytest.raises(ValidationError):
        ProviderConfig.model_validate(
            {"name": "openai_compatible", "model": MODEL, "verify": False}
        )


@pytest.mark.asyncio
async def test_owned_client_enforces_https_verification_and_no_redirects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    original_client = httpx.AsyncClient

    def factory(*args: object, **kwargs: object) -> httpx.AsyncClient:
        captured.update(kwargs)
        captured["args"] = args
        return original_client(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(provider_module.httpx, "AsyncClient", factory)
    provider = OpenAICompatibleProvider(_config())
    try:
        assert captured["verify"] is True
        assert captured["follow_redirects"] is False
        assert provider._client.follow_redirects is False  # noqa: SLF001
    finally:
        await provider.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_type", "fragments"),
    [
        (401, ProviderAuthenticationError, ("401", "autenticación")),
        (403, ProviderAuthenticationError, ("403", "autenticación")),
        (404, ProviderRequestError, ("404", "URL base", "modelo")),
        (400, ProviderRequestError, ("400",)),
        (413, ProviderRequestError, ("413",)),
        (418, ProviderRequestError, ("418",)),
        (429, ProviderRateLimitError, ("429", "limitado")),
        (500, ProviderResponseError, ("500", "error interno")),
        (503, ProviderResponseError, ("503", "error interno")),
    ],
)
async def test_http_errors_are_translated_without_body_or_headers(
    status: int,
    error_type: type[Exception],
    fragments: tuple[str, ...],
) -> None:
    body_marker = "BODY-SECRET-MARKER"
    header_marker = "HEADER-SECRET-MARKER"

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status,
            json={"error": {"message": f"{body_marker} {KEY} {request.url}"}},
            headers={
                "x-request-id": header_marker,
                "x-custom-secret": header_marker,
                "retry-after": "7",
            },
        )

    provider, client = await _provider(handler)
    try:
        with pytest.raises(error_type) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()

    error = raised.value
    rendered = f"{error!s} {error!r} {getattr(error, 'user_message', '')}"
    assert all(fragment in getattr(error, "user_message", "") for fragment in fragments)
    assert body_marker not in rendered
    assert header_marker not in rendered
    assert KEY not in rendered
    assert getattr(error, "status_code", None) == status
    if status == 429:
        assert isinstance(error, ProviderRateLimitError)
        assert error.retry_after_seconds == 7


@pytest.mark.asyncio
@pytest.mark.parametrize("retry_after", ["-1", "not-a-number", "Wed, 21 Oct 2026 07:28:00 GMT"])
async def test_invalid_retry_after_is_none(retry_after: str) -> None:
    provider, client = await _provider(
        lambda request: httpx.Response(
            429, json={"error": {"message": "slow"}}, headers={"retry-after": retry_after}
        )
    )
    try:
        with pytest.raises(ProviderRateLimitError) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()
    assert raised.value.retry_after_seconds is None
    assert retry_after not in raised.value.user_message


@pytest.mark.asyncio
async def test_redirect_is_not_followed_and_location_is_not_echoed() -> None:
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(
            302,
            headers={"location": "https://evil.example/steal"},
            json={"message": "redirect"},
        )

    provider, client = await _provider(handler)
    try:
        with pytest.raises(ProviderResponseError) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()
    assert urls == ["https://api.example.test/v1/chat/completions"]
    assert "redirección" in raised.value.user_message
    assert "evil.example" not in raised.value.user_message
    assert "evil.example" not in str(raised.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, text="<html>gateway error</html>"),
        httpx.Response(200, json=["not", "an", "object"]),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, json={"choices": [{"message": None}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": ["x"]}}]}),
    ],
)
async def test_malformed_success_responses_are_rejected(response: httpx.Response) -> None:
    provider, client = await _provider(lambda request: response)
    try:
        with pytest.raises(ProviderResponseError) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()
    assert KEY not in str(raised.value)
    assert KEY not in raised.value.user_message


@pytest.mark.asyncio
async def test_timeout_network_cancellation_and_invalid_timeout() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    provider, client = await _provider(timeout_handler)
    try:
        with pytest.raises(ProviderTimeoutError) as raised:
            await provider.complete(_request(), timeout_seconds=2.0)
        assert "2" in raised.value.user_message
        with pytest.raises(ProviderRequestError, match="Timeout"):
            await provider.complete(_request(), timeout_seconds=0)
    finally:
        await provider.aclose()
        await client.aclose()

    def network_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    provider, client = await _provider(network_handler)
    try:
        with pytest.raises(ProviderNetworkError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()

    def cancel_handler(request: httpx.Request) -> httpx.Response:
        del request
        raise asyncio.CancelledError

    provider, client = await _provider(cancel_handler)
    try:
        with pytest.raises(asyncio.CancelledError):
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_response_size_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(provider_module, "MAX_RESPONSE_BYTES", 32)
    big = json.dumps({"choices": [{"message": {"content": "x" * 200}}]})
    provider, client = await _provider(lambda request: httpx.Response(200, text=big))
    try:
        with pytest.raises(ProviderResponseError) as raised:
            await provider.complete(_request())
    finally:
        await provider.aclose()
        await client.aclose()
    assert "tamaño máximo" in raised.value.user_message
    assert KEY not in str(raised.value)


@pytest.mark.asyncio
async def test_list_models_success_and_malformed_payloads() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["authorization"] = request.headers["authorization"]
        return httpx.Response(
            200,
            json={"object": "list", "data": [{"id": "model-a"}, {"id": "model-b "}]},
        )

    provider, client = await _provider(handler)
    try:
        models = await provider.list_models(timeout_seconds=4.0)
    finally:
        await provider.aclose()
        await client.aclose()
    assert models == ("model-a", "model-b")
    assert seen == {
        "method": "GET",
        "url": "https://api.example.test/v1/models",
        "authorization": f"Bearer {KEY}",
    }

    for payload in (
        {"object": "list"},
        {"data": "not-a-list"},
        {"data": ["not-an-object"]},
        {"data": [{"id": ""}]},
        {"data": [{"id": 3}]},
    ):
        provider, client = await _provider(
            lambda request, body=payload: httpx.Response(200, json=body)
        )
        try:
            with pytest.raises(ProviderResponseError) as raised:
                await provider.list_models()
        finally:
            await provider.aclose()
            await client.aclose()
        assert "modelos" in raised.value.user_message


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [404, 405, 501])
async def test_missing_models_capability_degrades_clearly(status: int) -> None:
    provider, client = await _provider(
        lambda request: httpx.Response(status, text="<html>body-secret</html>")
    )
    try:
        with pytest.raises(ProviderCapabilityUnavailableError) as raised:
            await provider.list_models()
    finally:
        await provider.aclose()
        await client.aclose()
    assert raised.value.status_code == status
    assert "GET /models" in raised.value.user_message
    assert str(status) in raised.value.user_message
    assert "body-secret" not in raised.value.user_message


@pytest.mark.asyncio
async def test_models_auth_error_is_not_a_missing_capability() -> None:
    provider, client = await _provider(
        lambda request: httpx.Response(401, json={"error": {"message": "nope"}})
    )
    try:
        with pytest.raises(ProviderAuthenticationError):
            await provider.list_models()
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_factory_returns_provider_and_unexpected_status_is_readable() -> None:
    provider = provider_module.create_openai_compatible_provider(_config())
    try:
        error = provider._http_error(  # noqa: SLF001
            199,
            endpoint="chat/completions",
            optional_capability=False,
            retry_after_seconds=None,
        )
    finally:
        await provider.aclose()
    assert "199" in error.user_message


@pytest.mark.asyncio
async def test_injected_client_is_not_closed_and_owned_client_closes() -> None:
    provider, client = await _provider(lambda request: httpx.Response(200, json=COMPLETION))
    await provider.aclose()
    assert client.is_closed is False
    await client.aclose()
    owned = OpenAICompatibleProvider(_config())
    await owned.aclose()
    assert owned._client.is_closed is True  # noqa: SLF001
