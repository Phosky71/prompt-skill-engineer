"""Centralised application settings.

Precedence (highest first): explicit constructor values, environment variables,
``.env``, TOML configuration file, built-in defaults. The TOML file is selected
by ``PSE_CONFIG_FILE`` or defaults to ``./pse.toml`` when it exists.
"""

from __future__ import annotations

import logging
import os
import tomllib
from pathlib import Path

import platformdirs
from pydantic import (
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic.fields import FieldInfo
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    SettingsError,
    TomlConfigSettingsSource,
)

from pse.domain.errors import ConfigurationError
from pse.domain.i18n import normalize_language, t
from pse.domain.provider_url import (
    DEFAULT_REFLECTION_BASE_URL,
    DEFAULT_REFLECTION_MODEL,
    validate_base_url,
)
from pse.domain.redaction import mask_secret
from pse.infrastructure.permissions import restrict_directory
from pse.infrastructure.provider_profile import profile_settings_values

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
logger = logging.getLogger(__name__)


def default_data_dir() -> Path:
    """Return the per-user data directory for the current platform."""
    return Path(platformdirs.user_data_dir(appname="pse", appauthor="Operia"))


def _config_file_path() -> Path | None:
    raw = os.environ.get("PSE_CONFIG_FILE", "").strip()
    if raw:
        path = Path(raw).expanduser()
        if not path.is_file():
            raise ConfigurationError(f"PSE_CONFIG_FILE does not point to a readable file: {path}")
        return path.resolve()
    default = Path("pse.toml")
    return default.resolve() if default.is_file() else None


class _ProviderProfileSettingsSource(PydanticBaseSettingsSource):
    """Lowest-priority persisted non-secret provider profile."""

    def __init__(self, settings_cls: type[BaseSettings], data_dir: Path) -> None:
        super().__init__(settings_cls)
        self._data_dir = data_dir

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[object, str, bool]:
        del field, field_name
        return None, "", False

    def __call__(self) -> dict[str, object]:
        return profile_settings_values(self._data_dir)


def _profile_data_dir(
    init_settings: PydanticBaseSettingsSource,
    env_settings: PydanticBaseSettingsSource,
    dotenv_settings: PydanticBaseSettingsSource,
    toml_source: PydanticBaseSettingsSource | None,
) -> Path:
    sources: list[PydanticBaseSettingsSource] = [init_settings, env_settings, dotenv_settings]
    if toml_source is not None:
        sources.append(toml_source)
    for source in sources:
        try:
            values = source()
        except Exception as exc:
            logger.debug(
                "Could not inspect settings source for provider profile path: %s",
                type(exc).__name__,
            )
            continue
        raw = values.get("data_dir")
        if raw is None:
            continue
        if isinstance(raw, Path):
            candidate = raw
        elif isinstance(raw, str):
            if not raw.strip():
                continue
            candidate = Path(raw)
        else:
            continue
        return candidate.expanduser().resolve()
    return default_data_dir().resolve()


class Settings(BaseSettings):
    """Validated settings for a PSE process."""

    model_config = SettingsConfigDict(
        env_prefix="PSE_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    data_dir: Path = Field(default_factory=default_data_dir)
    database_path: Path | None = None
    artifacts_dir: Path | None = None
    logs_dir: Path | None = None

    log_level: str = "INFO"
    log_console: bool = False
    language: str = "en"

    ai_provider: str = Field(
        default="fake",
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9_-]*$",
    )
    ai_base_url: str = DEFAULT_REFLECTION_BASE_URL
    ai_api_key: SecretStr | None = None
    ai_model: str = Field(default=DEFAULT_REFLECTION_MODEL, min_length=1, max_length=200)
    ai_timeout_seconds: float = Field(default=60.0, ge=1.0, le=600.0)
    ai_max_completion_tokens: int | None = Field(default=None, gt=0)

    interview_language: str = Field(default="es", pattern=r"^[a-z]{2}(-[A-Z]{2})?$")
    interview_history_limit: int = Field(default=8, ge=2, le=50)
    interview_max_repair_attempts: int = Field(default=1, ge=0, le=3)
    interview_max_critical_pending: int = Field(default=0, ge=0, le=20)
    prompt_max_chars: int = Field(default=60_000, ge=1_000, le=200_000)
    prompt_max_section_chars: int = Field(default=8_000, ge=200, le=50_000)
    prompt_max_repair_attempts: int = Field(default=1, ge=0, le=3)
    prompt_max_optimization_iterations: int = Field(default=5, ge=1, le=20)
    skill_max_chars: int = Field(default=80_000, ge=1_000, le=300_000)
    skill_max_section_chars: int = Field(default=10_000, ge=200, le=60_000)
    skill_max_description_chars: int = Field(default=1_024, ge=20, le=4_000)
    skill_max_repair_attempts: int = Field(default=1, ge=0, le=3)
    skill_max_optimization_iterations: int = Field(default=5, ge=1, le=20)
    skill_import_max_files: int = Field(default=100, ge=1, le=1_000)
    skill_import_max_file_bytes: int = Field(default=200_000, ge=1_000, le=2_000_000)
    skill_import_max_total_bytes: int = Field(default=2_000_000, ge=1_000, le=20_000_000)
    skill_import_max_depth: int = Field(default=6, ge=1, le=12)
    skill_redundancy_threshold: float = Field(default=0.9, ge=0.5, le=1.0)
    skill_analysis_max_context_chars: int = Field(default=60_000, ge=1_000, le=200_000)
    suite_max_members: int = Field(default=200, ge=1, le=2_000)
    suite_max_dependencies: int = Field(default=1_000, ge=1, le=10_000)
    suite_high_in_degree: int = Field(default=4, ge=1, le=100)
    suite_responsibility_threshold: float = Field(default=0.82, ge=0.5, le=1.0)
    suite_analysis_max_context_chars: int = Field(default=60_000, ge=1_000, le=200_000)
    knowledge_max_entries: int = Field(default=5_000, ge=1, le=50_000)
    knowledge_entry_max_chars: int = Field(default=200_000, ge=1_000, le=1_000_000)
    knowledge_import_max_files: int = Field(default=50, ge=1, le=1_000)
    knowledge_import_max_file_bytes: int = Field(default=1_000_000, ge=1_000, le=20_000_000)
    knowledge_import_max_total_bytes: int = Field(default=10_000_000, ge=1_000, le=100_000_000)
    knowledge_import_max_depth: int = Field(default=4, ge=1, le=12)
    knowledge_context_max_chars: int = Field(default=12_000, ge=500, le=200_000)
    knowledge_context_max_tokens: int = Field(default=3_000, ge=100, le=50_000)
    knowledge_context_max_entries: int = Field(default=50, ge=1, le=500)
    knowledge_context_item_max_chars: int = Field(default=4_000, ge=200, le=100_000)
    knowledge_search_max_candidates: int = Field(default=5_000, ge=100, le=20_000)
    knowledge_duplicate_similarity: float = Field(default=0.9, ge=0.5, le=1.0)
    knowledge_use_fts: bool = True
    backup_before_migration: bool = True
    backup_keep: int = Field(default=5, ge=1, le=100)

    @field_validator("data_dir", "database_path", "artifacts_dir", "logs_dir", mode="before")
    @classmethod
    def _expand_user_paths(cls, value: object) -> object:
        if value is None or isinstance(value, Path):
            return value
        if isinstance(value, str):
            if not value.strip():
                return None
            return Path(value).expanduser()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalise_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("ai_provider", mode="before")
    @classmethod
    def _normalise_provider(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("language", mode="before")
    @classmethod
    def _validate_language(cls, value: object) -> object:
        return normalize_language(value)

    @field_validator("ai_base_url", mode="before")
    @classmethod
    def _validate_base_url(cls, value: object) -> object:
        if isinstance(value, str):
            return validate_base_url(value).url
        return value

    @field_validator("ai_model", mode="before")
    @classmethod
    def _strip_model(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def _validate_provider_requirements(self) -> Settings:
        if self.ai_provider == "openai_compatible":
            if "ai_base_url" not in self.model_fields_set:
                raise ValueError(
                    "ai_base_url (PSE_AI_BASE_URL) is required when "
                    "ai_provider is openai_compatible"
                )
            if "ai_model" not in self.model_fields_set:
                raise ValueError(
                    "ai_model (PSE_AI_MODEL) is required when ai_provider is openai_compatible"
                )
        return self

    @model_validator(mode="after")
    def _derive_and_resolve_paths(self) -> Settings:
        if self.log_level.upper() not in LOG_LEVELS:
            raise ValueError(f"log_level must be one of {', '.join(LOG_LEVELS)}")
        self.data_dir = self.data_dir.expanduser().resolve()
        self.database_path = (
            self.database_path.expanduser().resolve()
            if self.database_path is not None
            else self.data_dir / "pse.sqlite3"
        )
        self.artifacts_dir = (
            self.artifacts_dir.expanduser().resolve()
            if self.artifacts_dir is not None
            else self.data_dir / "artifacts"
        )
        self.logs_dir = (
            self.logs_dir.expanduser().resolve()
            if self.logs_dir is not None
            else self.data_dir / "logs"
        )
        return self

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        sources: list[PydanticBaseSettingsSource] = [
            init_settings,
            env_settings,
            dotenv_settings,
        ]
        config_file = _config_file_path()
        toml_source: PydanticBaseSettingsSource | None = None
        if config_file is not None:
            toml_source = TomlConfigSettingsSource(settings_cls, toml_file=config_file)
            sources.append(toml_source)
        profile_dir = _profile_data_dir(init_settings, env_settings, dotenv_settings, toml_source)
        sources.append(_ProviderProfileSettingsSource(settings_cls, profile_dir))
        sources.append(file_secret_settings)
        return tuple(sources)

    @property
    def loaded_config_file(self) -> Path | None:
        """Return the configuration file actually selected for this process."""
        try:
            return _config_file_path()
        except ConfigurationError:
            return None

    @property
    def log_level_name(self) -> str:
        return self.log_level.upper()

    @property
    def ai_base_url_host(self) -> str:
        return validate_base_url(self.ai_base_url).host

    @property
    def ai_base_url_warning(self) -> str | None:
        return validate_base_url(self.ai_base_url).warning

    @property
    def ai_api_key_value(self) -> str | None:
        if self.ai_api_key is None:
            return None
        value = self.ai_api_key.get_secret_value()
        return value if value else None

    def ensure_directories(self) -> None:
        """Create local directories and validate that the database path is usable."""
        assert self.database_path is not None
        assert self.artifacts_dir is not None
        assert self.logs_dir is not None
        for directory in (self.data_dir, self.artifacts_dir, self.logs_dir):
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise ConfigurationError(
                    f"Cannot create data directory {directory}: {exc}"
                ) from exc
            if not directory.is_dir():
                raise ConfigurationError(f"Configured path is not a directory: {directory}")
            restrict_directory(directory)
        try:
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ConfigurationError(
                f"Cannot create database directory {self.database_path.parent}: {exc}"
            ) from exc
        restrict_directory(self.database_path.parent)
        if self.database_path.exists() and self.database_path.is_dir():
            raise ConfigurationError(
                f"The database path points to a directory: {self.database_path}"
            )

    def public_summary(self) -> tuple[tuple[str, str], ...]:
        """Return displayable settings with all credentials masked."""
        assert self.database_path is not None
        assert self.artifacts_dir is not None
        assert self.logs_dir is not None
        config_file = self.loaded_config_file
        return (
            (t("settings.summary.001"), str(self.data_dir)),
            (t("settings.summary.002"), str(self.database_path)),
            (t("settings.summary.003"), str(self.artifacts_dir)),
            (t("settings.summary.004"), str(self.logs_dir)),
            (t("settings.summary.005"), self.log_level_name),
            (t("settings.summary.006"), t("common.yes") if self.log_console else t("common.no")),
            (t("settings.summary.007"), self.language),
            (t("settings.summary.008"), self.ai_provider),
            (t("settings.summary.009"), str(self.ai_base_url)),
            (t("settings.summary.010"), self.ai_base_url_host),
            (t("settings.summary.011"), self.ai_model),
            (t("settings.summary.012"), f"{self.ai_timeout_seconds:g}"),
            (t("settings.summary.013"), mask_secret(self.ai_api_key_value)),
            (t("settings.summary.014"), self.interview_language),
            (t("settings.summary.015"), str(self.interview_history_limit)),
            (t("settings.summary.016"), str(self.interview_max_repair_attempts)),
            (t("settings.summary.017"), str(self.prompt_max_chars)),
            (t("settings.summary.018"), str(self.prompt_max_section_chars)),
            (t("settings.summary.019"), str(self.prompt_max_repair_attempts)),
            (t("settings.summary.020"), str(self.prompt_max_optimization_iterations)),
            (t("settings.summary.021"), str(self.skill_max_chars)),
            (t("settings.summary.022"), str(self.skill_max_section_chars)),
            (t("settings.summary.023"), str(self.skill_max_description_chars)),
            (t("settings.summary.024"), str(self.skill_max_repair_attempts)),
            (t("settings.summary.025"), str(self.skill_max_optimization_iterations)),
            (t("settings.summary.026"), str(self.skill_import_max_files)),
            (t("settings.summary.027"), str(self.skill_import_max_file_bytes)),
            (t("settings.summary.028"), str(self.skill_import_max_total_bytes)),
            (t("settings.summary.029"), str(self.skill_import_max_depth)),
            (t("settings.summary.030"), f"{self.skill_redundancy_threshold:g}"),
            (t("settings.summary.031"), str(self.skill_analysis_max_context_chars)),
            (t("settings.summary.032"), str(self.suite_max_members)),
            (t("settings.summary.033"), str(self.suite_max_dependencies)),
            (t("settings.summary.034"), str(self.suite_high_in_degree)),
            (t("settings.summary.035"), f"{self.suite_responsibility_threshold:g}"),
            (t("settings.summary.036"), str(self.suite_analysis_max_context_chars)),
            (t("settings.summary.037"), str(self.knowledge_max_entries)),
            (t("settings.summary.038"), str(self.knowledge_context_max_chars)),
            (t("settings.summary.039"), str(self.knowledge_context_max_tokens)),
            (t("settings.summary.040"), str(self.knowledge_import_max_files)),
            (
                t("settings.summary.041"),
                t("common.yes") if self.knowledge_use_fts else t("common.no"),
            ),
            (
                t("settings.summary.042"),
                t("common.yes") if self.backup_before_migration else t("common.no"),
            ),
            (t("settings.summary.043"), str(self.backup_keep)),
            (
                t("settings.summary.044"),
                str(config_file) if config_file is not None else t("settings.not_found"),
            ),
        )


def load_settings(*, data_dir: Path | None = None) -> Settings:
    """Build settings, translating pydantic errors into the PSE hierarchy."""
    try:
        if data_dir is not None:
            return Settings(data_dir=data_dir)
        return Settings()
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors(include_url=False)
        )
        raise ConfigurationError(f"Invalid PSE configuration: {details}") from exc
    except SettingsError as exc:
        raise ConfigurationError(f"Could not load PSE configuration: {exc}") from exc
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise ConfigurationError(f"Could not read the PSE configuration file: {exc}") from exc
