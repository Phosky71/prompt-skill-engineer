from __future__ import annotations

import json

import pytest
from pydantic import SecretStr, ValidationError

from pse.application.interview.schemas import InterviewModelOutput
from pse.domain.errors import ProviderConfigurationError
from pse.intelligence.providers import (
    FakeProvider,
    ProviderConfig,
    ProviderRegistry,
    default_registry,
)
from pse.intelligence.providers.base import AIProvider
from pse.intelligence.types import ChatMessage, ChatRequest, ChatRole, ReasoningEffort


def _fake_config(**overrides: object) -> ProviderConfig:
    values: dict[str, object] = {"name": "fake", "model": "fake-model"}
    values.update(overrides)
    return ProviderConfig.model_validate(values)


def test_default_registry_contains_builtin_providers() -> None:
    registry = default_registry()
    assert registry.available() == ("fake", "openai_compatible", "reflection")


def test_registry_creates_fake_provider() -> None:
    registry = default_registry()
    provider = registry.create(_fake_config())
    assert isinstance(provider, FakeProvider)
    assert isinstance(provider, AIProvider)
    assert provider.provider_id == "fake"


def test_registry_rejects_unknown_provider() -> None:
    registry = default_registry()
    with pytest.raises(ProviderConfigurationError, match="Unknown AI provider"):
        registry.create(_fake_config(name="does-not-exist"))


def test_registry_rejects_duplicate_registration() -> None:
    registry = ProviderRegistry()
    registry.register("one", lambda config: FakeProvider(config))
    with pytest.raises(ValueError, match="already registered"):
        registry.register("one", lambda config: FakeProvider(config))
    with pytest.raises(ValueError, match="must not be empty"):
        registry.register("   ", lambda config: FakeProvider(config))


def test_provider_config_repr_does_not_expose_key() -> None:
    config = ProviderConfig(name="reflection", api_key=SecretStr("super-secret-key"))
    assert "super-secret-key" not in repr(config)


def test_chat_request_requires_messages() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(messages=())
    with pytest.raises(ValidationError):
        ChatMessage(role=ChatRole.USER, content="")


@pytest.mark.asyncio
async def test_fake_provider_is_deterministic() -> None:
    provider = FakeProvider(_fake_config())
    request = ChatRequest(
        messages=(ChatMessage(role=ChatRole.USER, content="Hola mundo"),),
        temperature=0.2,
        reasoning_effort=ReasoningEffort.MEDIUM,
    )
    first = await provider.complete(request)
    second = await provider.complete(request)
    assert first == second
    assert first.provider == "fake"
    assert first.content == "[fake] Hola mundo"
    assert first.request_id is not None and first.request_id.startswith("fake-")
    assert first.usage is not None
    assert first.usage.total_tokens > 0
    await provider.aclose()


@pytest.mark.asyncio
async def test_fake_provider_scripted_interview() -> None:
    script = (
        '{"analysis":"primera","updates":[],"contradictions":[],"questions":[],'
        '"sufficiency_suggested":false}',
        '{"analysis":"segunda","updates":[],"contradictions":[],"questions":[],'
        '"sufficiency_suggested":true}',
    )
    provider = FakeProvider(_fake_config(), script=script)
    request = ChatRequest(
        messages=(
            ChatMessage(role=ChatRole.SYSTEM, content="PSE_INTERVIEW"),
            ChatMessage(role=ChatRole.USER, content="Hola"),
        )
    )
    first = await provider.complete(request)
    second = await provider.complete(request)
    assert json.loads(first.content)["analysis"] == "primera"
    assert json.loads(second.content)["analysis"] == "segunda"


@pytest.mark.asyncio
async def test_fake_provider_default_interview_is_valid_json() -> None:
    provider = FakeProvider(_fake_config())
    request = ChatRequest(
        messages=(
            ChatMessage(role=ChatRole.SYSTEM, content="PSE_INTERVIEW"),
            ChatMessage(role=ChatRole.USER, content="Hola"),
        )
    )
    response = await provider.complete(request)
    output = InterviewModelOutput.model_validate_json(response.content)
    assert output.questions


@pytest.mark.asyncio
async def test_fake_provider_changes_with_request() -> None:
    provider = FakeProvider(_fake_config())
    first = await provider.complete(
        ChatRequest(messages=(ChatMessage(role=ChatRole.USER, content="Uno"),))
    )
    second = await provider.complete(
        ChatRequest(messages=(ChatMessage(role=ChatRole.USER, content="Dos"),))
    )
    assert first.request_id != second.request_id
    assert first.content != second.content
