from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import SecretStr

from pse.bootstrap import (
    create_provider,
    provider_config_from_settings,
    startup,
)
from pse.domain.errors import ConfigurationError, ProviderConfigurationError
from pse.infrastructure.settings import Settings
from pse.intelligence.providers import FakeProvider

SettingsFactory = Callable[..., Settings]


@pytest.mark.asyncio
async def test_startup_initialises_logging_database_and_repositories(
    settings: Settings,
) -> None:
    context = await startup(settings)
    try:
        assert context.schema_version == 9
        assert context.log_path.exists()
        assert context.database.is_closed is False
        assert context.repositories.projects is not None
        assert context.interview_repositories.sessions is not None
        assert context.artifact_store is not None
        assert context.session_service is not None
        assert context.interview_service is not None
        assert context.interview_model is not None
        assert context.interview_model_error is None
        assert context.prompt_repositories.generations is not None
        assert context.prompt_service is not None
        assert context.prompt_model is not None
        assert context.prompt_model_error is None
        assert context.skill_repositories.generations is not None
        assert context.skill_service is not None
        assert context.skill_model is not None
        assert context.skill_model_error is None
        assert context.skill_interview_service is not None
        assert context.skill_interview_model is not None
        assert context.skill_interview_model_error is None
        assert context.optimizer_repositories.imports is not None
        assert context.optimizer_service is not None
        assert context.optimizer_service.ai_available is True
        assert context.suite_repositories.suites is not None
        assert context.suite_service is not None
        assert context.reconcile_report.removed_pending == 0
        assert settings.data_dir.is_dir()
    finally:
        await context.close()
    assert context.database.is_closed is True


@pytest.mark.asyncio
async def test_startup_rejects_database_directory(settings_factory: SettingsFactory) -> None:
    settings = settings_factory()
    assert settings.database_path is not None
    settings.database_path.mkdir(parents=True, exist_ok=True)
    with pytest.raises(ConfigurationError, match="directory"):
        await startup(settings)


def test_provider_configuration_maps_settings(settings_factory: SettingsFactory) -> None:
    settings = settings_factory(
        ai_provider="fake",
        ai_api_key=SecretStr("secret"),
        ai_timeout_seconds=9,
        ai_max_completion_tokens=42,
    )
    config = provider_config_from_settings(settings)
    assert config.name == "fake"
    assert config.timeout_seconds == 9
    assert config.max_completion_tokens == 42
    assert config.api_key is not None
    assert config.api_key.get_secret_value() == "secret"


def test_create_provider_returns_configured_provider(settings_factory: SettingsFactory) -> None:
    settings = settings_factory()
    provider = create_provider(settings)
    assert isinstance(provider, FakeProvider)


def test_create_interview_model_returns_fake_adapter(
    settings_factory: SettingsFactory,
) -> None:
    from pse.bootstrap import create_interview_model

    settings = settings_factory()
    model = create_interview_model(settings)
    assert model.provider_id == "fake"


def test_create_interview_model_rejects_missing_reflection_key(
    settings_factory: SettingsFactory,
) -> None:
    from pse.bootstrap import create_interview_model

    settings = settings_factory(ai_provider="reflection")
    with pytest.raises(ProviderConfigurationError, match="PSE_AI_API_KEY"):
        create_interview_model(settings)


def test_create_reflection_provider_requires_key(settings_factory: SettingsFactory) -> None:
    settings = settings_factory(ai_provider="reflection")
    with pytest.raises(ProviderConfigurationError, match="PSE_AI_API_KEY"):
        create_provider(settings)


def test_create_prompt_model_returns_fake_adapter(settings_factory: SettingsFactory) -> None:
    from pse.bootstrap import create_prompt_model

    model = create_prompt_model(settings_factory())
    assert model.provider_id == "fake"


def test_create_prompt_model_rejects_missing_reflection_key(
    settings_factory: SettingsFactory,
) -> None:
    from pse.bootstrap import create_prompt_model

    with pytest.raises(ProviderConfigurationError, match="PSE_AI_API_KEY"):
        create_prompt_model(settings_factory(ai_provider="reflection"))
