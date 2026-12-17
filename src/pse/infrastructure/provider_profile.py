"""Non-secret provider profile persisted under the PSE data directory.

The file stores only the selected provider, base URL, model and previously
approved destination hosts. API keys are never accepted by this model and are
never written here; they live only in the environment or the secure system
credential store.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pse.domain.errors import ConfigurationError
from pse.infrastructure.permissions import restrict_directory, restrict_file

PROFILE_FILENAME = "provider.json"
PROFILE_VERSION = 1


class ProviderProfile(BaseModel):
    """Persistent non-secret provider settings and host approvals."""

    model_config = ConfigDict(extra="forbid")

    version: int = PROFILE_VERSION
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    approved_hosts: list[str] = Field(default_factory=list)

    def is_host_approved(self, host: str) -> bool:
        normalised = host.strip().casefold()
        return any(item.strip().casefold() == normalised for item in self.approved_hosts)

    def with_approved_host(self, host: str) -> ProviderProfile:
        normalised = host.strip().casefold()
        if not normalised or self.is_host_approved(host):
            return self
        return self.model_copy(update={"approved_hosts": [*self.approved_hosts, normalised]})


def provider_profile_path(data_dir: Path) -> Path:
    return data_dir / PROFILE_FILENAME


def load_provider_profile(data_dir: Path) -> ProviderProfile:
    path = provider_profile_path(data_dir)
    if not path.exists():
        return ProviderProfile()
    if path.is_symlink() or not path.is_file():
        raise ConfigurationError(
            f"Provider profile is not a regular file: {path}",
            user_message="El perfil de proveedor no es un archivo regular válido.",
        )
    try:
        raw = path.read_text(encoding="utf-8")
        payload = json.loads(raw)
        return ProviderProfile.model_validate(payload)
    except (OSError, ValueError, ValidationError) as exc:
        raise ConfigurationError(
            f"Could not load provider profile {path}: {type(exc).__name__}",
            user_message="No se pudo leer el perfil de proveedor guardado.",
        ) from exc


def save_provider_profile(data_dir: Path, profile: ProviderProfile) -> Path:
    path = provider_profile_path(data_dir)
    if path.exists() and (path.is_symlink() or not path.is_file()):
        raise ConfigurationError(
            f"Provider profile target is not a regular file: {path}",
            user_message="La ruta del perfil de proveedor no es un archivo regular válido.",
        )
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ConfigurationError(
            f"Cannot create provider profile directory {data_dir}: {exc}",
            user_message="No se pudo crear el directorio de datos para el perfil de proveedor.",
        ) from exc
    restrict_directory(data_dir)
    serialised = json.dumps(profile.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
    temp_path: Path | None = None
    try:
        descriptor, temp_name = tempfile.mkstemp(
            prefix=".provider-", suffix=".tmp", dir=str(data_dir)
        )
        temp_path = Path(temp_name)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(serialised)
            handle.flush()
            os.fsync(handle.fileno())
        restrict_file(temp_path)
        os.replace(temp_path, path)
        temp_path = None
        restrict_file(path)
    except OSError as exc:
        raise ConfigurationError(
            f"Could not save provider profile {path}: {exc}",
            user_message="No se pudo guardar el perfil de proveedor.",
        ) from exc
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
    return path


def profile_settings_values(data_dir: Path) -> dict[str, object]:
    """Return Settings-compatible overrides from the persisted profile."""
    profile = load_provider_profile(data_dir)
    values: dict[str, object] = {}
    if profile.provider is not None:
        values["ai_provider"] = profile.provider
    if profile.base_url is not None:
        values["ai_base_url"] = profile.base_url
    if profile.model is not None:
        values["ai_model"] = profile.model
    return values
