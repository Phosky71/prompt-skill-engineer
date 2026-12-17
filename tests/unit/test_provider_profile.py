from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from pse.domain.errors import ConfigurationError
from pse.infrastructure import provider_profile as profile_module
from pse.infrastructure.provider_profile import (
    ProviderProfile,
    load_provider_profile,
    profile_settings_values,
    provider_profile_path,
    save_provider_profile,
)
from pse.infrastructure.settings import Settings, load_settings


def test_missing_profile_is_empty(tmp_path: Path) -> None:
    profile = load_provider_profile(tmp_path / "data")
    assert profile == ProviderProfile()
    assert profile.approved_hosts == []
    assert profile_settings_values(tmp_path / "data") == {}


def test_save_and_load_profile_never_stores_key(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    profile = ProviderProfile(
        provider="openai_compatible",
        base_url="https://api.example.test/v1",
        model="model-a",
    ).with_approved_host("API.EXAMPLE.TEST")
    assert profile.with_approved_host("api.example.test") == profile
    assert profile.with_approved_host("   ") == profile
    assert profile.is_host_approved("api.example.test") is True
    assert profile.is_host_approved("other.test") is False

    path = save_provider_profile(data_dir, profile)
    assert path == provider_profile_path(data_dir)
    raw = path.read_text(encoding="utf-8")
    parsed = json.loads(raw)
    assert parsed == {
        "version": 1,
        "provider": "openai_compatible",
        "base_url": "https://api.example.test/v1",
        "model": "model-a",
        "approved_hosts": ["api.example.test"],
    }
    assert "key" not in raw.casefold()
    loaded = load_provider_profile(data_dir)
    assert loaded == profile
    assert profile_settings_values(data_dir) == {
        "ai_provider": "openai_compatible",
        "ai_base_url": "https://api.example.test/v1",
        "ai_model": "model-a",
    }


def test_profile_with_only_provider_omits_other_values(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    save_provider_profile(data_dir, ProviderProfile(provider="fake"))
    assert profile_settings_values(data_dir) == {"ai_provider": "fake"}


@pytest.mark.parametrize(
    "payload",
    [
        "{not json",
        "[]",
        json.dumps({"provider": "fake", "api_key": "must-not-be-allowed"}),
        json.dumps({"provider": 12}),
    ],
)
def test_corrupt_or_unexpected_profile_is_rejected(tmp_path: Path, payload: str) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    provider_profile_path(data_dir).write_text(payload, encoding="utf-8")
    with pytest.raises(ConfigurationError, match="perfil|profile"):
        load_provider_profile(data_dir)


def test_profile_path_must_be_regular_file(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    target = provider_profile_path(data_dir)
    target.mkdir(parents=True)
    with pytest.raises(ConfigurationError):
        load_provider_profile(data_dir)
    with pytest.raises(ConfigurationError):
        save_provider_profile(data_dir, ProviderProfile(provider="fake"))


def test_profile_save_failure_cleans_temp_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    save_provider_profile(data_dir, ProviderProfile(provider="fake"))
    monkeypatch.setattr(
        profile_module.os, "replace", lambda *_: (_ for _ in ()).throw(OSError("boom"))
    )
    with pytest.raises(ConfigurationError, match="profile"):
        save_provider_profile(
            data_dir,
            ProviderProfile(provider="openai_compatible", base_url="https://x.test", model="m"),
        )
    assert not list(data_dir.glob(".provider-*.tmp"))
    assert (
        json.loads(provider_profile_path(data_dir).read_text(encoding="utf-8"))["provider"]
        == "fake"
    )


def test_profile_save_rejects_non_directory_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "file"
    data_dir.write_text("not a directory", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="profile"):
        save_provider_profile(data_dir, ProviderProfile(provider="fake"))


def test_settings_reads_profile_below_env_toml_and_init(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url="http://127.0.0.1:8765/v1",
            model="profile-model",
        ),
    )
    from_profile = Settings(_env_file=None, data_dir=data_dir)
    assert from_profile.ai_provider == "openai_compatible"
    assert from_profile.ai_base_url == "http://127.0.0.1:8765/v1"
    assert from_profile.ai_model == "profile-model"
    assert from_profile.ai_base_url_host == "127.0.0.1:8765"
    assert from_profile.ai_base_url_warning is not None

    monkeypatch.setenv("PSE_AI_MODEL", "env-model")
    from_env = Settings(_env_file=None, data_dir=data_dir)
    assert from_env.ai_model == "env-model"
    monkeypatch.delenv("PSE_AI_MODEL")

    toml_file = tmp_path / "pse.toml"
    toml_file.write_text('ai_model = "toml-model"\n', encoding="utf-8")
    monkeypatch.setenv("PSE_CONFIG_FILE", str(toml_file))
    from_toml = Settings(_env_file=None, data_dir=data_dir)
    assert from_toml.ai_model == "toml-model"

    from_init = Settings(_env_file=None, data_dir=data_dir, ai_model="init-model")
    assert from_init.ai_model == "init-model"


def test_settings_profile_data_dir_comes_from_dotenv_and_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dotenv_dir = tmp_path / "dotenv-data"
    save_provider_profile(dotenv_dir, ProviderProfile(provider="fake"))
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(f"PSE_DATA_DIR={dotenv_dir.as_posix()}\n", encoding="utf-8")
    settings = Settings(_env_file=tmp_path / ".env")
    assert settings.data_dir == dotenv_dir.resolve()
    assert settings.ai_provider == "fake"


def test_openai_compatible_requires_base_url_and_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ValidationError, match="ai_base_url"):
        Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="openai_compatible")
    with pytest.raises(ValidationError, match="ai_model"):
        Settings(
            _env_file=None,
            data_dir=tmp_path / "data",
            ai_provider="openai_compatible",
            ai_base_url="https://api.example.test/v1",
        )
    monkeypatch.setenv("PSE_AI_PROVIDER", "openai_compatible")
    monkeypatch.setenv("PSE_AI_BASE_URL", "https://api.example.test/v1")
    monkeypatch.setenv("PSE_AI_MODEL", "model-b")
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    assert settings.ai_provider == "openai_compatible"
    assert settings.ai_base_url == "https://api.example.test/v1"


def test_invalid_base_url_is_rejected_when_loading_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PSE_AI_BASE_URL", "http://api.example.test/v1")
    with pytest.raises(ConfigurationError, match="URL base|https"):
        load_settings(data_dir=tmp_path / "data")
    monkeypatch.setenv("PSE_AI_BASE_URL", "https://api.example.test/v1/chat/completions")
    with pytest.raises(ConfigurationError, match="endpoint"):
        load_settings(data_dir=tmp_path / "data")


def test_corrupt_profile_makes_settings_load_fail(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    provider_profile_path(data_dir).write_text("{broken", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_settings(data_dir=data_dir)
    assert Settings(_env_file=None, data_dir=tmp_path / "other").ai_provider == "fake"
