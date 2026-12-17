"""Secure system credential store integration through ``keyring``.

Only recommended system backends are accepted (Windows Credential Manager,
macOS Keychain, Secret Service/libsecret and KWallet). Plain-text, fallback,
null and unknown backends are rejected fail-closed. Reads always use an
explicit service/username pair with ``get_password``; values are never logged,
formatted into errors or returned in reports.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol, cast

from pydantic import SecretStr

from pse.domain.errors import CredentialStoreError
from pse.domain.i18n import t
from pse.domain.provider_url import validate_base_url

SERVICE_NAME = "pse"
CredentialOrigin = Literal["environment", "credential_store", "none"]


class CredentialBackend(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...

    def set_password(self, service: str, username: str, password: str) -> None: ...

    def delete_password(self, service: str, username: str) -> None: ...


@dataclass(frozen=True, slots=True)
class BackendStatus:
    usable: bool
    label: str
    backend_id: str
    reason: str | None = None

    def describe(self) -> str:
        if self.usable:
            return f"{self.label} ({self.backend_id})"
        detail = f": {self.reason}" if self.reason else ""
        return t("extra5.infrastructure.credentials.BackendStatus.describe.001", p1=detail)


_SECURE_BACKENDS: dict[tuple[str, str], str] = {
    ("keyring.backends.Windows", "WinVaultKeyring"): "Windows Credential Manager",
    ("keyring.backends.macOS", "Keyring"): "macOS Keychain",
    ("keyring.backends.SecretService", "Keyring"): "Secret Service (libsecret)",
    ("keyring.backends.libsecret", "Keyring"): "libsecret",
    ("keyring.backends.kwallet", "DBusKeyring"): "KWallet",
    ("keyring.backends.kwallet", "DBusKeyringKWallet4"): "KWallet 4",
}


def classify_backend(backend: object) -> BackendStatus:
    """Classify a keyring backend fail-closed against the secure allowlist."""
    backend_type = type(backend)
    module = backend_type.__module__
    name = backend_type.__name__

    if module == "keyring.backends.chainer" and name == "ChainerBackend":
        try:
            children = list(cast(list[object], getattr(backend, "backends", ())))
        except Exception as exc:
            return BackendStatus(
                usable=False,
                label=t("extra3.infrastructure.credentials.classify_backend.001"),
                backend_id=f"{module}.{name}",
                reason=t(
                    "extra.infrastructure.credentials.classify_backend.001", p1=type(exc).__name__
                ),
            )
        if not children:
            return BackendStatus(
                usable=False,
                label=t("extra3.infrastructure.credentials.classify_backend.002"),
                backend_id=f"{module}.{name}",
                reason=t("extra.infrastructure.credentials.classify_backend.002"),
            )
        statuses = [classify_backend(child) for child in children]
        rejected = [status for status in statuses if not status.usable]
        if rejected:
            fallback_reason = t("extra4.infrastructure.credentials.classify_backend.001")
            reasons = "; ".join(
                f"{status.label}: {status.reason or fallback_reason}" for status in rejected
            )
            return BackendStatus(
                usable=False,
                label=t("extra3.infrastructure.credentials.classify_backend.003"),
                backend_id=f"{module}.{name}",
                reason=t("extra5.infrastructure.credentials.classify_backend.001", p1=reasons),
            )
        labels = ", ".join(dict.fromkeys(status.label for status in statuses))
        return BackendStatus(
            usable=True,
            label=t("extra3.infrastructure.credentials.classify_backend.004", p1=labels),
            backend_id=f"{module}.{name}",
            reason=None,
        )

    label = _SECURE_BACKENDS.get((module, name))
    if label is not None:
        return BackendStatus(
            usable=True,
            label=label,
            backend_id=f"{module}.{name}",
            reason=None,
        )

    if module.startswith("keyrings.alt"):
        return BackendStatus(
            usable=False,
            label="keyrings.alt",
            backend_id=f"{module}.{name}",
            reason=t("extra3.infrastructure.credentials.classify_backend.005"),
        )
    if module == "keyring.backends.fail":
        return BackendStatus(
            usable=False,
            label="keyring fail",
            backend_id=f"{module}.{name}",
            reason=t("infrastructure.credentials.classify_backend.001"),
        )
    if module == "keyring.backends.null":
        return BackendStatus(
            usable=False,
            label="keyring null",
            backend_id=f"{module}.{name}",
            reason=t("extra4.infrastructure.credentials.classify_backend.002"),
        )
    return BackendStatus(
        usable=False,
        label=t("extra4.infrastructure.credentials.classify_backend.003"),
        backend_id=f"{module}.{name}",
        reason=t("extra.infrastructure.credentials.classify_backend.003"),
    )


def current_backend() -> tuple[object | None, BackendStatus]:
    """Return the active keyring backend and its validation status."""
    try:
        import keyring
    except Exception as exc:
        return None, BackendStatus(
            usable=False,
            label="keyring",
            backend_id="keyring",
            reason=t("extra.infrastructure.credentials.current_backend.001", p1=type(exc).__name__),
        )
    try:
        backend = keyring.get_keyring()
    except Exception as exc:
        return None, BackendStatus(
            usable=False,
            label="keyring",
            backend_id="keyring",
            reason=t("extra.infrastructure.credentials.current_backend.002", p1=type(exc).__name__),
        )
    return backend, classify_backend(backend)


def system_backend_status() -> BackendStatus:
    """Describe the active system backend without reading any credential."""
    _, status = current_backend()
    return status


class SystemCredentialStore:
    """Thin explicit-service credential operations over a secure backend."""

    def __init__(self, backend: CredentialBackend, status: BackendStatus) -> None:
        self._backend = backend
        self._status = status

    @property
    def status(self) -> BackendStatus:
        return self._status

    @staticmethod
    def username(provider: str, base_url: str) -> str:
        """Return the stable profile username for a provider and destination host."""
        normalised_provider = provider.strip().lower()
        if not normalised_provider:
            raise ValueError(t("infrastructure.credentials.SystemCredentialStore.username.001"))
        validated = validate_base_url(base_url)
        return f"{normalised_provider}@{validated.host}"

    def get_password(self, provider: str, base_url: str) -> str | None:
        username = self.username(provider, base_url)
        try:
            value = self._backend.get_password(SERVICE_NAME, username)
        except Exception as exc:
            raise CredentialStoreError(
                f"Could not read credential from keyring: {type(exc).__name__}",
                user_message=(
                    t("infrastructure.credentials.SystemCredentialStore.get_password.001")
                ),
            ) from exc
        if value is None or not value.strip():
            return None
        return value

    def set_password(self, provider: str, base_url: str, secret: str) -> None:
        username = self.username(provider, base_url)
        if not secret:
            raise ValueError(t("infrastructure.credentials.SystemCredentialStore.set_password.001"))
        try:
            self._backend.set_password(SERVICE_NAME, username, secret)
        except Exception as exc:
            raise CredentialStoreError(
                f"Could not store credential in keyring: {type(exc).__name__}",
                user_message=(
                    t("infrastructure.credentials.SystemCredentialStore.set_password.002")
                ),
            ) from exc

    def delete_password(self, provider: str, base_url: str) -> bool:
        username = self.username(provider, base_url)
        try:
            self._backend.delete_password(SERVICE_NAME, username)
        except Exception as exc:
            try:
                import keyring.errors
            except Exception:
                password_delete_error: type[BaseException] = KeyError
            else:
                password_delete_error = keyring.errors.PasswordDeleteError
            if isinstance(exc, password_delete_error):
                return False
            raise CredentialStoreError(
                f"Could not delete credential from keyring: {type(exc).__name__}",
                user_message=(
                    t("infrastructure.credentials.SystemCredentialStore.delete_password.001")
                ),
            ) from exc
        return True


def open_credential_store() -> SystemCredentialStore:
    """Open the active system credential store, rejecting unsafe backends."""
    backend, status = current_backend()
    if not status.usable or backend is None:
        detail = status.reason or t("extra4.infrastructure.credentials.open_credential_store.001")
        raise CredentialStoreError(
            f"Unsafe or unavailable keyring backend: {status.backend_id}",
            user_message=t("infrastructure.credentials.open_credential_store.001", p1=detail),
        )
    return SystemCredentialStore(cast(CredentialBackend, backend), status)


@dataclass(frozen=True, slots=True)
class ResolvedCredential:
    """A resolved secret with safe provenance metadata (never exposes the value)."""

    value: SecretStr | None
    origin: CredentialOrigin
    backend: BackendStatus | None = None

    @property
    def origin_label(self) -> str:
        if self.origin == "environment":
            return t("infrastructure.credentials.ResolvedCredential.origin_label.001")
        if self.origin == "credential_store":
            return t("infrastructure.credentials.ResolvedCredential.origin_label.002")
        return "ninguna"

    @property
    def has_value(self) -> bool:
        return self.value is not None and bool(self.value.get_secret_value())


def resolve_provider_credential(
    provider: str,
    base_url: str,
    configured_key: str | None,
    *,
    store_loader: Callable[[], SystemCredentialStore] | None = None,
) -> ResolvedCredential:
    """Resolve a provider key: configured/environment value > system store > none."""
    normalised = provider.strip().lower()
    if normalised == "fake":
        if configured_key is not None and configured_key != "":
            return ResolvedCredential(value=SecretStr(configured_key), origin="environment")
        return ResolvedCredential(value=None, origin="none", backend=None)
    if configured_key is not None and configured_key != "":
        return ResolvedCredential(value=SecretStr(configured_key), origin="environment")

    loader = open_credential_store if store_loader is None else store_loader
    try:
        store = loader()
    except CredentialStoreError as exc:
        return ResolvedCredential(
            value=None,
            origin="none",
            backend=BackendStatus(
                usable=False,
                label=t("infrastructure.credentials.resolve_provider_credential.001"),
                backend_id=t("extra4.infrastructure.credentials.resolve_provider_credential.001"),
                reason=exc.user_message,
            ),
        )
    try:
        stored = store.get_password(normalised, base_url)
    except CredentialStoreError as exc:
        return ResolvedCredential(
            value=None,
            origin="none",
            backend=BackendStatus(
                usable=False,
                label=store.status.label,
                backend_id=store.status.backend_id,
                reason=exc.user_message,
            ),
        )
    if stored is not None:
        return ResolvedCredential(
            value=SecretStr(stored), origin="credential_store", backend=store.status
        )
    return ResolvedCredential(value=None, origin="none", backend=store.status)


__all__ = [
    "SERVICE_NAME",
    "BackendStatus",
    "CredentialBackend",
    "ResolvedCredential",
    "SystemCredentialStore",
    "classify_backend",
    "current_backend",
    "open_credential_store",
    "resolve_provider_credential",
    "system_backend_status",
]
