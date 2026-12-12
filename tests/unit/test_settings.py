from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from pse.domain.errors import ConfigurationError
from pse.infrastructure.settings import Settings, load_settings


def test_defaults_are_local_and_safe(tmp_path: Path) -> None:
    settings = Settings(_env_file=None)
    assert settings.data_dir.is_absolute()
    assert settings.data_dir.name == "pse"
    assert settings.database_path == settings.data_dir / "pse.sqlite3"
    assert settings.artifacts_dir == settings.data_dir / "artifacts"
    assert settings.logs_dir == settings.data_dir / "logs"
    assert settings.log_level_name == "INFO"
    assert settings.log_console is False
    assert settings.ai_provider == "fake"
    assert settings.ai_api_key_value is None


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    data = tmp_path / "env-data"
    monkeypatch.setenv("PSE_DATA_DIR", str(data))
    monkeypatch.setenv("PSE_LOG_LEVEL", "debug")
    monkeypatch.setenv("PSE_LOG_CONSOLE", "true")
    monkeypatch.setenv("PSE_AI_PROVIDER", "REFLECTION")
    monkeypatch.setenv("PSE_AI_API_KEY", "sk-test-secret-value")
    monkeypatch.setenv("PSE_AI_BASE_URL", "https://example.test/openai/v1")
    monkeypatch.setenv("PSE_AI_MODEL", "custom-model")
    monkeypatch.setenv("PSE_AI_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("PSE_AI_MAX_COMPLETION_TOKENS", "128")

    settings = Settings(_env_file=None)

    assert settings.data_dir == data.resolve()
    assert settings.log_level_name == "DEBUG"
    assert settings.log_console is True
    assert settings.ai_provider == "reflection"
    assert settings.ai_api_key_value == "sk-test-secret-value"
    assert str(settings.ai_base_url).startswith("https://example.test/openai/v1")
    assert settings.ai_model == "custom-model"
    assert settings.ai_timeout_seconds == 12
    assert settings.ai_max_completion_tokens == 128


def test_empty_environment_values_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PSE_AI_API_KEY", "")
    settings = Settings(_env_file=None)
    assert settings.ai_api_key is None


def test_whitespace_model_is_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PSE_AI_MODEL", "   ")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_toml_file_and_precedence(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    toml_data = tmp_path / "toml-data"
    config = tmp_path / "pse-test.toml"
    config.write_text(
        f'data_dir = "{toml_data.as_posix()}"\nlog_level = "DEBUG"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("PSE_CONFIG_FILE", str(config))

    from_file = Settings(_env_file=None)
    assert from_file.data_dir == toml_data.resolve()
    assert from_file.log_level_name == "DEBUG"
    assert from_file.loaded_config_file == config.resolve()

    monkeypatch.setenv("PSE_LOG_LEVEL", "ERROR")
    env_wins = Settings(_env_file=None)
    assert env_wins.log_level_name == "ERROR"

    init_wins = Settings(_env_file=None, log_level="CRITICAL")
    assert init_wins.log_level_name == "CRITICAL"


def test_dotenv_is_loaded_but_real_environment_wins(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("PSE_LOG_LEVEL=WARNING\nPSE_AI_PROVIDER=fake\n", encoding="utf-8")
    monkeypatch.setenv("PSE_LOG_LEVEL", "ERROR")
    settings = Settings(_env_file=dotenv)
    assert settings.log_level_name == "ERROR"


def test_missing_explicit_config_file_is_an_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PSE_CONFIG_FILE", str(tmp_path / "missing.toml"))
    with pytest.raises(ConfigurationError, match="PSE_CONFIG_FILE"):
        Settings(_env_file=None)


def test_invalid_toml_is_wrapped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    config = tmp_path / "broken.toml"
    config.write_text("this is not = valid [ toml", encoding="utf-8")
    monkeypatch.setenv("PSE_CONFIG_FILE", str(config))
    with pytest.raises(ConfigurationError):
        load_settings()


def test_invalid_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, log_level="TRACE")
    monkeypatch.setenv("PSE_LOG_LEVEL", "TRACE")
    with pytest.raises(ConfigurationError, match="log_level"):
        load_settings()


def test_ensure_directories_creates_paths(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "runtime")
    settings.ensure_directories()
    assert settings.data_dir.is_dir()
    assert settings.artifacts_dir is not None and settings.artifacts_dir.is_dir()
    assert settings.logs_dir is not None and settings.logs_dir.is_dir()
    assert settings.database_path is not None
    assert settings.database_path.parent.is_dir()


def test_ensure_directories_rejects_database_directory(tmp_path: Path) -> None:
    db_dir = tmp_path / "not-a-db"
    db_dir.mkdir()
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", database_path=db_dir)
    with pytest.raises(ConfigurationError, match="directory"):
        settings.ensure_directories()


def test_summary_masks_secret(tmp_path: Path) -> None:
    secret = "sk-super-secret-value"
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_api_key=SecretStr(secret),
    )
    summary = dict(settings.public_summary())
    assert summary["Clave de API"] == "***"
    assert secret not in str(summary)
    assert summary["Proveedor de IA"] == "fake"


def test_path_overrides(tmp_path: Path) -> None:
    database = tmp_path / "state" / "custom.sqlite3"
    artifacts = tmp_path / "files"
    logs = tmp_path / "logging"
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        database_path=database,
        artifacts_dir=artifacts,
        logs_dir=logs,
    )
    assert settings.database_path == database.resolve()
    assert settings.artifacts_dir == artifacts.resolve()
    assert settings.logs_dir == logs.resolve()


def test_interview_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PSE_INTERVIEW_LANGUAGE", "en")
    monkeypatch.setenv("PSE_INTERVIEW_HISTORY_LIMIT", "5")
    monkeypatch.setenv("PSE_INTERVIEW_MAX_REPAIR_ATTEMPTS", "2")
    settings = Settings(_env_file=None)
    assert settings.interview_language == "en"
    assert settings.interview_history_limit == 5
    assert settings.interview_max_repair_attempts == 2
    summary = dict(settings.public_summary())
    assert summary["Idioma de entrevista"] == "en"
    assert summary["Historial de entrevista"] == "5"


def test_invalid_interview_settings_fail_closed() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, interview_language="espanol")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, interview_history_limit=1)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, interview_max_repair_attempts=4)


def test_prompt_settings_environment_and_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PSE_PROMPT_MAX_CHARS", "12000")
    monkeypatch.setenv("PSE_PROMPT_MAX_SECTION_CHARS", "3000")
    monkeypatch.setenv("PSE_PROMPT_MAX_REPAIR_ATTEMPTS", "2")
    monkeypatch.setenv("PSE_PROMPT_MAX_OPTIMIZATION_ITERATIONS", "7")
    settings = Settings(_env_file=None)
    assert settings.prompt_max_chars == 12000
    assert settings.prompt_max_section_chars == 3000
    assert settings.prompt_max_repair_attempts == 2
    assert settings.prompt_max_optimization_iterations == 7
    summary = dict(settings.public_summary())
    assert summary["Máximo de prompt (caracteres)"] == "12000"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, prompt_max_chars=999)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, prompt_max_section_chars=100)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, prompt_max_optimization_iterations=0)
