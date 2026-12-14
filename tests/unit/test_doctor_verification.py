from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from pse.domain.errors import ProviderAuthenticationError, ProviderRequestError
from pse.infrastructure import doctor as doctor_module
from pse.infrastructure.doctor import verify_provider
from pse.infrastructure.settings import Settings
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage


class StubProvider:
    provider_id = "stub"

    def __init__(self) -> None:
        self.calls: list[ChatRequest] = []
        self.closed = False

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del timeout_seconds
        self.calls.append(request)
        if request.model == "pse-invalid-model-probe":
            raise ProviderRequestError("unknown model", provider="stub", status_code=400)
        if len(self.calls) == 1:
            return ChatResponse(
                content="OK",
                provider="stub",
                model="beam-test",
                request_id="req-ping",
                usage=TokenUsage(total_tokens=4),
            )
        return ChatResponse(
            content='{"status":"ok","number":1}',
            provider="stub",
            model="beam-test",
            request_id="req-structured",
            usage=TokenUsage(total_tokens=12),
        )

    async def aclose(self) -> None:
        self.closed = True


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_provider="reflection",
        ai_api_key=SecretStr("sk-test-key"),
    )


@pytest.mark.asyncio
class RejectingProbe(StubProvider):
    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del request, timeout_seconds
        raise ProviderRequestError("unknown model", provider="stub", status_code=400)


@pytest.mark.asyncio
async def test_verify_provider_reports_real_measurements(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = StubProvider()
    monkeypatch.setattr("pse.bootstrap.create_provider", lambda settings: stub)

    class Registry:
        def create(self, config: ProviderConfig) -> StubProvider:
            assert config.model == "pse-invalid-model-probe"
            return RejectingProbe()

    monkeypatch.setattr(doctor_module, "default_registry", lambda: Registry())
    result = await verify_provider(_settings(tmp_path))
    assert result.status == "ok"
    assert stub.closed is True
    assert len(stub.calls) == 2
    joined = "\n".join(result.responses)
    assert "req-ping" in joined
    assert "req-structured" in joined
    assert "error esperado" in joined
    assert "sk-test-key" not in joined


@pytest.mark.asyncio
async def test_verify_provider_without_key_does_not_call_anything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_provider="reflection",
    )

    def fail(config: ProviderConfig) -> object:
        raise AssertionError(f"provider should not be created: {config}")

    monkeypatch.setattr("pse.bootstrap.create_provider", fail)
    result = await verify_provider(settings)
    assert result.status == "warning"
    assert "no hay credencial" in result.detail


@pytest.mark.asyncio
async def test_verify_provider_fake_is_informational(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")
    result = await verify_provider(settings)
    assert result.status == "info"
    assert "fake" in result.detail


class AuthFailureProvider(StubProvider):
    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del request, timeout_seconds
        raise ProviderAuthenticationError("bad key", provider="stub", status_code=401)


@pytest.mark.asyncio
async def test_verify_provider_maps_auth_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = AuthFailureProvider()
    monkeypatch.setattr("pse.bootstrap.create_provider", lambda settings: provider)
    result = await verify_provider(_settings(tmp_path))
    assert result.status == "error"
    assert "autenticación" in result.detail
    assert provider.closed is True


class InvalidStructuredProvider(StubProvider):
    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del request, timeout_seconds
        return ChatResponse(content="not json", provider="stub", model="beam-test")


@pytest.mark.asyncio
async def test_verify_provider_rejects_invalid_structured_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = InvalidStructuredProvider()
    monkeypatch.setattr("pse.bootstrap.create_provider", lambda settings: provider)
    result = await verify_provider(_settings(tmp_path))
    assert result.status == "error"
    assert "esquema" in result.detail


class LenientModelProvider(StubProvider):
    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        return await super().complete(request, timeout_seconds=timeout_seconds)


@pytest.mark.asyncio
async def test_verify_provider_notes_unmapped_invalid_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = LenientModelProvider()
    monkeypatch.setattr("pse.bootstrap.create_provider", lambda settings: provider)

    class Registry:
        def create(self, config: ProviderConfig) -> StubProvider:
            assert config.model == "pse-invalid-model-probe"
            return provider

    monkeypatch.setattr(doctor_module, "default_registry", lambda: Registry())
    result = await verify_provider(_settings(tmp_path))
    assert result.status == "ok"
    assert any("no se pudo comprobar" in item for item in result.responses)
