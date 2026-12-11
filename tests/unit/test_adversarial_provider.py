from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from pse.domain.errors import (
    ProviderRateLimitError,
    ProviderRequestError,
    ProviderResponseError,
)
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.reflection import ReflectionProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole

BASE_URL = "https://api.reflection.ai/openai/v1/"
KEY = "adversarial-key"


@pytest.fixture
def request_data() -> ChatRequest:
    return ChatRequest(messages=(ChatMessage(role=ChatRole.USER, content="ataque"),))


async def _make(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[ReflectionProvider, httpx.AsyncClient]:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url=BASE_URL,
    )
    config = ProviderConfig(
        name="reflection",
        base_url=BASE_URL,
        api_key=SecretStr(KEY),
        model="Beam-test",
    )
    return ReflectionProvider(config, client=client), client


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"model": "m", "choices": []},
        {"model": "m", "choices": [{"message": None}]},
        {"model": "m", "choices": [{"message": {"content": ["not", "text"]}}]},
        {"model": "m", "choices": [{"message": {"content": "x"}}], "usage": "bad"},
    ],
)
async def test_malformed_completion_payloads_are_rejected(
    payload: dict[str, object], request_data: ChatRequest
) -> None:
    provider, client = await _make(lambda request: httpx.Response(200, json=payload))
    try:
        with pytest.raises(ProviderResponseError):
            await provider.complete(request_data)
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_html_200_response_is_rejected(request_data: ChatRequest) -> None:
    provider, client = await _make(
        lambda request: httpx.Response(200, text="<html><body>gateway error</body></html>")
    )
    try:
        with pytest.raises(ProviderResponseError):
            await provider.complete(request_data)
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_unknown_client_error_is_mapped(request_data: ChatRequest) -> None:
    provider, client = await _make(
        lambda request: httpx.Response(418, json={"error": {"message": "teapot"}})
    )
    try:
        with pytest.raises(ProviderRequestError):
            await provider.complete(request_data)
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_retry_after_http_date_is_ignored(request_data: ChatRequest) -> None:
    provider, client = await _make(
        lambda request: httpx.Response(
            429,
            json={"error": {"message": "slow down", "code": "rate_limit_exceeded"}},
            headers={"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"},
        )
    )
    try:
        with pytest.raises(ProviderRateLimitError) as raised:
            await provider.complete(request_data)
        assert raised.value.retry_after_seconds is None
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_error_body_non_object_is_handled(request_data: ChatRequest) -> None:
    provider, client = await _make(
        lambda request: httpx.Response(500, json=["unexpected", "shape"])
    )
    try:
        with pytest.raises(ProviderResponseError):
            await provider.complete(request_data)
    finally:
        await provider.aclose()
        await client.aclose()


@pytest.mark.asyncio
async def test_huge_error_message_is_truncated_and_redacted(
    request_data: ChatRequest,
) -> None:
    provider, client = await _make(
        lambda request: httpx.Response(
            500,
            json={"error": {"message": f"{KEY} " + "x" * 100_000}},
        )
    )
    try:
        with pytest.raises(ProviderResponseError) as raised:
            await provider.complete(request_data)
        assert KEY not in str(raised.value)
        assert len(str(raised.value)) < 1_000
    finally:
        await provider.aclose()
        await client.aclose()
