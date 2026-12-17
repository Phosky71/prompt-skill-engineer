from __future__ import annotations

import builtins
import sys
from typing import Any

import keyring.errors
import pytest
from pydantic import SecretStr

from pse.domain.errors import CredentialStoreError
from pse.infrastructure import credentials
from pse.infrastructure.credentials import (
    BackendStatus,
    ResolvedCredential,
    SystemCredentialStore,
    classify_backend,
    current_backend,
    open_credential_store,
    resolve_provider_credential,
)

BASE_URL = "https://api.example.test/v1"


class MemoryBackend:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}
        self.calls: list[tuple[str, str, str]] = []
        self.fail_get = False
        self.fail_set = False
        self.fail_delete = False

    def get_password(self, service: str, username: str) -> str | None:
        self.calls.append(("get", service, username))
        if self.fail_get:
            raise RuntimeError("backend read failure containing secret-value")
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.calls.append(("set", service, username))
        if self.fail_set:
            raise RuntimeError("backend write failure containing secret-value")
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self.calls.append(("delete", service, username))
        if self.fail_delete:
            raise RuntimeError("backend delete failure containing secret-value")
        if (service, username) not in self.values:
            raise keyring.errors.PasswordDeleteError("missing")
        del self.values[(service, username)]


def _stores(monkeypatch: pytest.MonkeyPatch, backend: MemoryBackend) -> SystemCredentialStore:
    store = SystemCredentialStore(
        backend,
        BackendStatus(
            usable=True,
            label="Memoria de prueba",
            backend_id="tests.MemoryBackend",
            reason=None,
        ),
    )
    monkeypatch.setattr(credentials, "open_credential_store", lambda: store)
    return store


def _fake_backend(module: str, name: str, **attrs: object) -> object:
    return type(name, (), {"__module__": module, **attrs})()


@pytest.mark.parametrize(
    ("module", "name", "label"),
    [
        ("keyring.backends.Windows", "WinVaultKeyring", "Windows Credential Manager"),
        ("keyring.backends.macOS", "Keyring", "macOS Keychain"),
        ("keyring.backends.SecretService", "Keyring", "Secret Service (libsecret)"),
        ("keyring.backends.libsecret", "Keyring", "libsecret"),
        ("keyring.backends.kwallet", "DBusKeyring", "KWallet"),
        ("keyring.backends.kwallet", "DBusKeyringKWallet4", "KWallet 4"),
    ],
)
def test_secure_system_backends_are_accepted(module: str, name: str, label: str) -> None:
    status = classify_backend(_fake_backend(module, name))
    assert status.usable is True
    assert status.label == label
    assert status.backend_id == f"{module}.{name}"
    assert label in status.describe()
    assert status.reason is None


@pytest.mark.parametrize(
    ("module", "name", "fragment"),
    [
        ("keyrings.alt.file", "PlaintextKeyring", "keyrings.alt"),
        ("keyrings.alt", "Keyring", "keyrings.alt"),
        ("keyring.backends.fail", "Keyring", "no hay backend"),
        ("keyring.backends.null", "Keyring", "nulo"),
        ("some.vendor", "CustomKeyring", "solo se admiten"),
    ],
)
def test_insecure_fallback_null_and_unknown_backends_are_rejected(
    module: str, name: str, fragment: str
) -> None:
    status = classify_backend(_fake_backend(module, name))
    assert status.usable is False
    assert status.reason is not None and fragment in status.reason
    assert "no disponible" in status.describe()


def test_chainer_backend_requires_only_secure_children() -> None:
    secure = _fake_backend("keyring.backends.Windows", "WinVaultKeyring")
    safe_chain = _fake_backend("keyring.backends.chainer", "ChainerBackend", backends=[secure])
    status = classify_backend(safe_chain)
    assert status.usable is True
    assert "Windows Credential Manager" in status.label

    insecure = _fake_backend("keyrings.alt.file", "PlaintextKeyring")
    unsafe_chain = _fake_backend(
        "keyring.backends.chainer", "ChainerBackend", backends=[secure, insecure]
    )
    rejected = classify_backend(unsafe_chain)
    assert rejected.usable is False
    assert rejected.reason is not None and "no seguros" in rejected.reason

    empty_chain = _fake_backend("keyring.backends.chainer", "ChainerBackend", backends=[])
    empty_status = classify_backend(empty_chain)
    assert empty_status.usable is False
    assert empty_status.reason is not None and "no hay backends" in empty_status.reason

    class ChainerBackend:
        __module__ = "keyring.backends.chainer"

        @property
        def backends(self) -> list[object]:
            raise RuntimeError("broken chain")

    broken = classify_backend(ChainerBackend())
    assert broken.usable is False
    assert broken.reason is not None and "no se pudo inspeccionar" in broken.reason


def test_current_backend_handles_detection_and_import_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import keyring

    fake_secure = _fake_backend("keyring.backends.Windows", "WinVaultKeyring")
    monkeypatch.setattr(keyring, "get_keyring", lambda: fake_secure)
    backend, status = current_backend()
    assert backend is fake_secure
    assert status.usable is True

    def fail_get() -> object:
        raise RuntimeError("no backend")

    monkeypatch.setattr(keyring, "get_keyring", fail_get)
    backend, status = current_backend()
    assert backend is None
    assert status.usable is False
    assert status.reason is not None and "no se pudo inicializar" in status.reason

    real_import = builtins.__import__

    def fail_import(name: str, *args: Any, **kwargs: Any) -> object:
        if name == "keyring":
            raise ImportError("simulated missing keyring")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "keyring", raising=False)
    monkeypatch.setattr(builtins, "__import__", fail_import)
    backend, status = current_backend()
    assert backend is None
    assert status.usable is False
    assert status.reason is not None and "no se pudo importar" in status.reason


def test_open_credential_store_rejects_unavailable_and_insecure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    status = BackendStatus(
        usable=False,
        label="keyring fail",
        backend_id="keyring.backends.fail.Keyring",
        reason="no hay backend de credenciales del sistema disponible",
    )
    monkeypatch.setattr(credentials, "current_backend", lambda: (None, status))
    with pytest.raises(CredentialStoreError) as raised:
        open_credential_store()
    assert "no hay backend" in raised.value.user_message


def test_open_credential_store_wraps_a_secure_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = MemoryBackend()
    status = BackendStatus(
        usable=True,
        label="Windows Credential Manager",
        backend_id="keyring.backends.Windows.WinVaultKeyring",
        reason=None,
    )
    monkeypatch.setattr(credentials, "current_backend", lambda: (backend, status))
    store = open_credential_store()
    assert store.status == status
    assert credentials.system_backend_status() == status


def test_store_uses_service_pse_explicit_password_api_and_never_exposes_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = MemoryBackend()
    store = _stores(monkeypatch, backend)
    assert store.status.label == "Memoria de prueba"
    assert SystemCredentialStore.username("OpenAI_Compatible", BASE_URL + "/") == (
        "openai_compatible@api.example.test"
    )
    with pytest.raises(ValueError):
        SystemCredentialStore.username("   ", BASE_URL)
    with pytest.raises(ValueError):
        SystemCredentialStore.username("openai_compatible", "not-a-url")

    marker = "sk-credential-marker-123"
    store.set_password("openai_compatible", BASE_URL, marker)
    assert backend.calls[-1] == ("set", "pse", "openai_compatible@api.example.test")
    assert store.get_password("openai_compatible", BASE_URL) == marker
    assert backend.calls[-1] == ("get", "pse", "openai_compatible@api.example.test")
    assert store.delete_password("openai_compatible", BASE_URL) is True
    assert store.get_password("openai_compatible", BASE_URL) is None
    assert store.delete_password("openai_compatible", BASE_URL) is False

    backend.values[("pse", "openai_compatible@api.example.test")] = "   "
    assert store.get_password("openai_compatible", BASE_URL) is None
    with pytest.raises(ValueError, match="vacía"):
        store.set_password("openai_compatible", BASE_URL, "")

    backend.fail_set = True
    with pytest.raises(CredentialStoreError) as set_failed:
        store.set_password("openai_compatible", BASE_URL, marker)
    assert marker not in str(set_failed.value)
    assert marker not in set_failed.value.user_message
    assert "PSE_AI_API_KEY" in set_failed.value.user_message
    backend.fail_set = False

    backend.fail_get = True
    with pytest.raises(CredentialStoreError) as get_failed:
        store.get_password("openai_compatible", BASE_URL)
    assert marker not in str(get_failed.value)
    assert marker not in get_failed.value.user_message
    backend.fail_get = False

    backend.fail_delete = True
    with pytest.raises(CredentialStoreError) as delete_failed:
        store.delete_password("openai_compatible", BASE_URL)
    assert marker not in str(delete_failed.value)
    assert marker not in delete_failed.value.user_message


def test_delete_without_keyring_errors_module_still_returns_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class MissingDeleteBackend(MemoryBackend):
        def delete_password(self, service: str, username: str) -> None:
            self.calls.append(("delete", service, username))
            raise KeyError("missing")

    backend = MissingDeleteBackend()
    store = SystemCredentialStore(
        backend,
        BackendStatus(usable=True, label="Memoria", backend_id="tests.Memory", reason=None),
    )

    real_import = builtins.__import__

    def fail_keyring_errors(name: str, *args: Any, **kwargs: Any) -> object:
        if name == "keyring.errors":
            raise ImportError("no keyring errors")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fail_keyring_errors)
    assert store.delete_password("openai_compatible", BASE_URL) is False


def test_resolve_precedence_and_safe_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    marker = "sk-resolved-marker-987"
    backend = MemoryBackend()
    backend.values[("pse", "openai_compatible@api.example.test")] = "stored-key"
    _stores(monkeypatch, backend)

    fake = resolve_provider_credential("fake", BASE_URL, None)
    assert fake.origin == "none" and fake.value is None and fake.backend is None
    fake_with_key = resolve_provider_credential("fake", BASE_URL, marker)
    assert fake_with_key.origin == "environment"
    assert fake_with_key.value is not None and fake_with_key.has_value
    assert marker not in repr(fake_with_key)
    assert fake_with_key.backend is None

    from_env = resolve_provider_credential("openai_compatible", BASE_URL, marker)
    assert from_env.origin == "environment"
    assert from_env.value is not None
    assert from_env.value.get_secret_value() == marker
    assert "entorno" in from_env.origin_label
    assert marker not in repr(from_env)
    assert backend.calls == []

    from_store = resolve_provider_credential("openai_compatible", BASE_URL, None)
    assert from_store.origin == "credential_store"
    assert from_store.value is not None
    assert from_store.value.get_secret_value() == "stored-key"
    assert "almacén" in from_store.origin_label
    assert from_store.backend is not None and from_store.backend.usable
    assert "stored-key" not in repr(from_store)

    backend.values.clear()
    missing = resolve_provider_credential("openai_compatible", BASE_URL, None)
    assert missing.origin == "none"
    assert missing.value is None
    assert missing.has_value is False
    assert missing.origin_label == "ninguna"
    assert missing.backend is not None and missing.backend.usable


def test_resolve_reports_unavailable_and_failing_store_without_raising(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable() -> SystemCredentialStore:
        raise CredentialStoreError(
            "insecure backend",
            user_message="No hay un almacén de credenciales seguro disponible: prueba.",
        )

    resolved = resolve_provider_credential(
        "openai_compatible", BASE_URL, None, store_loader=unavailable
    )
    assert resolved.origin == "none"
    assert resolved.value is None
    assert resolved.backend is not None and resolved.backend.usable is False
    assert resolved.backend.reason is not None and "No hay" in resolved.backend.reason

    backend = MemoryBackend()
    backend.fail_get = True
    store = SystemCredentialStore(
        backend,
        BackendStatus(usable=True, label="Memoria", backend_id="tests.Memory", reason=None),
    )
    failed = resolve_provider_credential(
        "openai_compatible", BASE_URL, None, store_loader=lambda: store
    )
    assert failed.origin == "none"
    assert failed.backend is not None and failed.backend.usable is False
    assert failed.backend.reason is not None and "No se pudo leer" in failed.backend.reason


def test_resolved_credential_has_value_checks_secret() -> None:
    assert ResolvedCredential(SecretStr("x"), "credential_store").has_value is True
    assert ResolvedCredential(SecretStr(""), "credential_store").has_value is False
    assert ResolvedCredential(None, "none").has_value is False
