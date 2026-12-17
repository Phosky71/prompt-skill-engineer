from __future__ import annotations

import io
import json
from pathlib import Path

import keyring.errors
import pytest

from pse.domain.errors import ConfigurationError, CredentialStoreError
from pse.infrastructure import credentials
from pse.infrastructure import logging as logging_module
from pse.infrastructure.credentials import BackendStatus, SystemCredentialStore
from pse.infrastructure.doctor import collect_report, format_report
from pse.infrastructure.provider_profile import (
    ProviderProfile,
    load_provider_profile,
    save_provider_profile,
)
from pse.infrastructure.settings import Settings
from pse.interface import app as app_module

MARKER = "sk-ui-secret-marker-456"
BASE_URL = "http://127.0.0.1:8765/v1"
USERNAME = "openai_compatible@127.0.0.1:8765"


class MemoryBackend:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}
        self.calls: list[tuple[str, str, str]] = []
        self.fail_set = False
        self.fail_delete = False

    def get_password(self, service: str, username: str) -> str | None:
        self.calls.append(("get", service, username))
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.calls.append(("set", service, username))
        if self.fail_set:
            raise RuntimeError(f"failed to store {password}")
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self.calls.append(("delete", service, username))
        if self.fail_delete:
            raise RuntimeError("delete failure")
        if (service, username) not in self.values:
            raise keyring.errors.PasswordDeleteError("missing")
        del self.values[(service, username)]


def _store(monkeypatch: pytest.MonkeyPatch) -> tuple[SystemCredentialStore, MemoryBackend]:
    backend = MemoryBackend()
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
    return store, backend


def _invoke(argv: list[str]) -> int:
    with pytest.raises(SystemExit) as raised:
        app_module.main(argv)
    return int(raised.value.code or 0)


def _answers(monkeypatch: pytest.MonkeyPatch, values: list[str]) -> list[str]:
    remaining = list(values)
    prompts: list[str] = []

    def fake_input(prompt: str) -> str:
        prompts.append(prompt)
        if not remaining:
            raise EOFError
        return remaining.pop(0)

    monkeypatch.setattr("builtins.input", fake_input)
    return prompts


def _hidden(monkeypatch: pytest.MonkeyPatch, value: str) -> list[str]:
    prompts: list[str] = []

    def fake_getpass(prompt: str) -> str:
        prompts.append(prompt)
        return value

    monkeypatch.setattr("getpass.getpass", fake_getpass)
    return prompts


def _all_files(root: Path) -> str:
    parts: list[str] = []
    if not root.exists():
        return ""
    for path in root.rglob("*"):
        if path.is_file():
            try:
                parts.append(path.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
    return "\n".join(parts)


def test_parser_rejects_key_as_argument_and_accepts_key_stdin(
    capsys: pytest.CaptureFixture[str],
) -> None:
    for forbidden in (
        "--key",
        "--api-key",
        "--token",
        "--key-stdin=" + MARKER,
    ):
        with pytest.raises(SystemExit) as raised:
            app_module.main(
                [
                    "provider",
                    "set",
                    "--provider",
                    "openai_compatible",
                    "--base-url",
                    BASE_URL,
                    "--model",
                    "m",
                    forbidden,
                    *([] if "=" in forbidden else [MARKER]),
                ]
            )
        assert raised.value.code == 2
        captured = capsys.readouterr()
        assert MARKER not in captured.out
        assert MARKER not in captured.err
    parser = app_module._build_parser()  # noqa: SLF001
    assert parser.parse_args(["provider", "set", "--key-stdin"]).key_stdin is True
    with pytest.raises(SystemExit) as positional:
        app_module.main(["provider", "set", MARKER])
    assert positional.value.code == 2
    captured = capsys.readouterr()
    assert MARKER not in captured.out
    assert MARKER not in captured.err
    assert "no se acepta como argumento" in captured.err
    assert "unrecognized arguments" in captured.err


def test_provider_set_reflection_defaults_hidden_key_and_show(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    prompts = _answers(monkeypatch, ["reflection", "", ""])
    hidden = _hidden(monkeypatch, MARKER)

    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 0
    assert len(prompts) == 3
    assert len(hidden) == 1
    assert "entrada oculta" in hidden[0]
    assert ("set", "pse", "reflection@api.reflection.ai") in backend.calls
    assert store.get_password("reflection", "https://api.reflection.ai/openai/v1") == MARKER
    assert MARKER not in captured.out
    assert MARKER not in captured.err
    profile = load_provider_profile(data_dir)
    assert profile.provider == "reflection"
    assert profile.base_url == "https://api.reflection.ai/openai/v1"
    assert profile.model == "Beam-1.0-501B-A23B"
    assert MARKER not in _all_files(data_dir)
    assert MARKER not in json.dumps(profile.model_dump(mode="json"))
    assert "Proveedor configurado: reflection" in captured.out
    assert "Origen de la clave: almacén de credenciales del sistema" in captured.out

    prompts = _answers(monkeypatch, [])
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert prompts == []
    assert "Proveedor: reflection" in captured.out
    assert "Host de destino: api.reflection.ai" in captured.out
    assert "Modelo: Beam-1.0-501B-A23B" in captured.out
    assert "Origen de la clave: almacén de credenciales del sistema" in captured.out
    assert "Backend de credenciales: Memoria de prueba (tests.MemoryBackend)" in captured.out
    assert "servicio pse, usuario reflection@api.reflection.ai" in captured.out
    assert MARKER not in captured.out
    assert MARKER not in captured.err


def test_provider_set_new_host_requires_explicit_confirmation_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    secret_prompts = _hidden(monkeypatch, MARKER)

    prompts = _answers(
        monkeypatch,
        ["openai_compatible", BASE_URL + "/", "generic-model", "no autorizo"],
    )
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 2
    assert secret_prompts == []
    assert "127.0.0.1:8765" in captured.out
    assert "contenido aprobado" in captured.out
    assert "se enviará" in captured.out
    assert "Escribe CONFIRMAR" in prompts[-1]
    assert "Configuración cancelada: host no autorizado." in captured.err
    assert backend.values == {}
    assert not (data_dir / "provider.json").exists()
    assert MARKER not in captured.out + captured.err

    _answers(
        monkeypatch,
        ["openai_compatible", BASE_URL + "/", "generic-model", "confirmar"],
    )
    _hidden(monkeypatch, MARKER)
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 0
    assert "URL base: http://127.0.0.1:8765/v1" in captured.out
    assert "Host de destino: 127.0.0.1:8765" in captured.out
    assert "Modelo: generic-model" in captured.out
    assert "AVISO: La URL base usa HTTP sin TLS sobre loopback" in captured.err
    assert store.get_password("openai_compatible", BASE_URL) == MARKER
    assert ("pse", USERNAME) in backend.values
    profile = load_provider_profile(data_dir)
    assert profile.approved_hosts == ["127.0.0.1:8765"]
    assert profile.base_url == "http://127.0.0.1:8765/v1"
    assert MARKER not in captured.out + captured.err
    assert MARKER not in _all_files(data_dir)

    _answers(monkeypatch, ["openai_compatible", BASE_URL, "generic-model"])
    _hidden(monkeypatch, "sk-second-secret")
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Escribe CONFIRMAR" not in captured.out
    assert "sk-second-secret" not in captured.out + captured.err
    assert load_provider_profile(data_dir).approved_hosts == ["127.0.0.1:8765"]
    assert store.get_password("openai_compatible", BASE_URL) == "sk-second-secret"


def test_provider_set_key_stdin_with_flags_and_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    _answers(monkeypatch, ["confirmar"])
    monkeypatch.setattr("sys.stdin", io.StringIO(MARKER + "\r\n"))
    code = _invoke(
        [
            "--data-dir",
            str(data_dir),
            "provider",
            "set",
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1/",
            "--model",
            "stdin-model",
            "--key-stdin",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert ("set", "pse", "openai_compatible@api.example.test") in backend.calls
    assert store.get_password("openai_compatible", "https://api.example.test/v1") == MARKER
    assert "Host de destino: api.example.test" in captured.out
    assert MARKER not in captured.out + captured.err
    assert MARKER not in _all_files(data_dir)
    assert not (tmp_path / ".env").exists()
    assert load_provider_profile(data_dir).approved_hosts == ["api.example.test"]

    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    _answers(monkeypatch, ["confirmar"])
    code = _invoke(
        [
            "--data-dir",
            str(tmp_path / "empty-key"),
            "provider",
            "set",
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1",
            "--model",
            "m",
            "--key-stdin",
        ]
    )
    assert code == 2
    assert "clave de API es obligatoria" in capsys.readouterr().err


def test_provider_set_cancellation_validation_and_fake(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    _hidden(monkeypatch, MARKER)

    _answers(monkeypatch, ["no-existe"])
    code = _invoke(["--data-dir", str(tmp_path / "d1"), "provider", "set"])
    assert code == 2
    assert "Proveedor desconocido" in capsys.readouterr().err

    _answers(monkeypatch, [])
    monkeypatch.setattr("builtins.input", lambda prompt: (_ for _ in ()).throw(EOFError))
    code = _invoke(["--data-dir", str(tmp_path / "d2"), "provider", "set"])
    assert code == 2
    assert "Configuración cancelada." in capsys.readouterr().err

    for argv in (
        [
            "--provider",
            "openai_compatible",
            "--base-url",
            "http://api.example.test/v1",
            "--model",
            "m",
        ],
        [
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1/chat/completions",
            "--model",
            "m",
        ],
        ["--provider", "openai_compatible", "--base-url", "", "--model", "m"],
        [
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1",
            "--model",
            " ",
        ],
        [
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1",
            "--model",
            "x" * 201,
        ],
    ):
        code = _invoke(["--data-dir", str(tmp_path / "invalid"), "provider", "set", *argv])
        assert code == 2
        assert "Error:" in capsys.readouterr().err
    assert backend.values == {}

    _answers(monkeypatch, [])
    code = _invoke(["--data-dir", str(tmp_path / "fake"), "provider", "set", "--provider", "fake"])
    captured = capsys.readouterr()
    assert code == 0
    assert "fake" in captured.out
    profile = load_provider_profile(tmp_path / "fake")
    assert profile.provider == "fake"
    assert profile.base_url is None and profile.model is None
    assert backend.calls == []


def test_provider_set_backend_unavailable_failure_and_rollback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    _answers(monkeypatch, ["openai_compatible", "https://api.example.test/v1", "m", "CONFIRMAR"])
    _hidden(monkeypatch, MARKER)

    def unavailable() -> SystemCredentialStore:
        raise CredentialStoreError(
            "insecure",
            user_message="No hay un almacén de credenciales seguro disponible: keyrings.alt.",
        )

    monkeypatch.setattr(credentials, "open_credential_store", unavailable)
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 1
    assert "No hay un almacén de credenciales seguro disponible" in captured.err
    assert "PSE_AI_API_KEY" in captured.err
    assert MARKER not in captured.out + captured.err
    assert not (data_dir / "provider.json").exists()

    store, backend = _store(monkeypatch)
    backend.fail_set = True
    _answers(monkeypatch, ["openai_compatible", "https://api.example.test/v1", "m", "CONFIRMAR"])
    _hidden(monkeypatch, MARKER)
    code = _invoke(["--data-dir", str(tmp_path / "fail-set"), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 1
    assert "No se pudo guardar la clave" in captured.err
    assert MARKER not in captured.err
    assert not (tmp_path / "fail-set" / "provider.json").exists()

    backend.fail_set = False
    monkeypatch.setattr(
        "pse.interface.cli_provider.save_provider_profile",
        lambda *args, **kwargs: (_ for _ in ()).throw(ConfigurationError("save failed")),
    )
    _answers(monkeypatch, ["openai_compatible", "https://api.example.test/v1", "m", "CONFIRMAR"])
    _hidden(monkeypatch, MARKER)
    code = _invoke(["--data-dir", str(tmp_path / "fail-profile"), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 1
    assert "Error:" in captured.err
    assert MARKER not in captured.err
    assert ("delete", "pse", "openai_compatible@api.example.test") in backend.calls
    assert store.get_password("openai_compatible", "https://api.example.test/v1") is None

    monkeypatch.setattr(
        "pse.interface.cli_provider.load_provider_profile",
        lambda *_: (_ for _ in ()).throw(ConfigurationError("bad profile")),
    )
    _answers(monkeypatch, ["openai_compatible", "https://api.example.test/v1", "m", "CONFIRMAR"])
    code = _invoke(["--data-dir", str(tmp_path / "bad-profile"), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Error:" in captured.err
    assert MARKER not in captured.err


def test_provider_show_origins_http_warning_and_no_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url="https://api.example.test/v1",
            model="model-a",
        ),
    )
    store.set_password("openai_compatible", "https://api.example.test/v1", "stored-secret")
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Proveedor: openai_compatible" in captured.out
    assert "Host de destino: api.example.test" in captured.out
    assert "Modelo: model-a" in captured.out
    assert "Origen de la clave: almacén de credenciales del sistema" in captured.out
    assert "Backend de credenciales: Memoria de prueba" in captured.out
    assert "usuario openai_compatible@api.example.test" in captured.out
    assert "stored-secret" not in captured.out + captured.err

    backend.calls.clear()
    monkeypatch.setenv("PSE_AI_API_KEY", MARKER)
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Origen de la clave: PSE_AI_API_KEY (entorno/configuración)" in captured.out
    assert MARKER not in captured.out + captured.err
    assert "stored-secret" not in captured.out + captured.err
    assert backend.calls == []

    monkeypatch.delenv("PSE_AI_API_KEY")
    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url=BASE_URL,
            model="model-b",
        ),
    )
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Host de destino: 127.0.0.1:8765" in captured.out
    assert "AVISO: La URL base usa HTTP sin TLS sobre loopback" in captured.err
    assert MARKER not in captured.out + captured.err

    default_data = tmp_path / "fake-data"
    before_fake = len(backend.calls)
    code = _invoke(["--data-dir", str(default_data), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Proveedor: fake" in captured.out
    assert "Host de destino: no aplica" in captured.out
    assert "Origen de la clave: no aplica (proveedor fake)" in captured.out
    assert len(backend.calls) == before_fake


def test_provider_show_reports_unavailable_backend_without_crashing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url="https://api.example.test/v1",
            model="m",
        ),
    )
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Origen de la clave: ninguna" in captured.out
    assert "Backend de credenciales: no disponible" in captured.out
    assert "almacén de credenciales deshabilitado" in captured.out

    monkeypatch.setenv("PSE_AI_API_KEY", MARKER)
    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Origen de la clave: PSE_AI_API_KEY (entorno/configuración)" in captured.out
    assert MARKER not in captured.out


def test_provider_clear_confirmation_deletion_and_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    base = "https://api.example.test/v1"
    save_provider_profile(
        data_dir,
        ProviderProfile(provider="openai_compatible", base_url=base, model="m"),
    )
    store.set_password("openai_compatible", base, MARKER)

    _answers(monkeypatch, ["no"])
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Borrado cancelado." in captured.err
    assert store.get_password("openai_compatible", base) == MARKER
    assert MARKER not in captured.out + captured.err

    monkeypatch.setattr("builtins.input", lambda prompt: (_ for _ in ()).throw(EOFError))
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear"])
    assert code == 2
    assert "Borrado cancelado." in capsys.readouterr().err

    _answers(monkeypatch, ["BORRAR"])
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Clave eliminada del almacén de credenciales" in captured.out
    assert "api.example.test" in captured.out
    assert MARKER not in captured.out + captured.err
    assert store.get_password("openai_compatible", base) is None

    code = _invoke(["--data-dir", str(data_dir), "provider", "clear", "--yes"])
    captured = capsys.readouterr()
    assert code == 0
    assert "No hay clave guardada" in captured.out
    assert MARKER not in captured.out

    store.set_password("openai_compatible", base, MARKER)
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear", "--yes"])
    assert code == 0
    assert store.get_password("openai_compatible", base) is None

    code = _invoke(["--data-dir", str(tmp_path / "fake-data"), "provider", "clear", "--yes"])
    captured = capsys.readouterr()
    assert code == 0
    assert "El proveedor fake no usa clave." in captured.out

    def unavailable() -> SystemCredentialStore:
        raise CredentialStoreError("insecure", user_message="almacén no seguro rechazado")

    monkeypatch.setattr(credentials, "open_credential_store", unavailable)
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear", "--yes"])
    captured = capsys.readouterr()
    assert code == 1
    assert "almacén no seguro rechazado" in captured.err

    monkeypatch.setattr(credentials, "open_credential_store", lambda: store)
    backend.fail_delete = True
    code = _invoke(["--data-dir", str(data_dir), "provider", "clear", "--yes"])
    captured = capsys.readouterr()
    assert code == 1
    assert "No se pudo borrar la clave" in captured.err


def test_provider_show_and_doctor_never_show_key_from_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, _backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    base = "https://api.example.test/v1"
    save_provider_profile(
        data_dir,
        ProviderProfile(provider="openai_compatible", base_url=base, model="m"),
    )
    store.set_password("openai_compatible", base, MARKER)
    monkeypatch.setattr("getpass.getpass", lambda prompt: MARKER)

    code = _invoke(["--data-dir", str(data_dir), "provider", "show"])
    captured = capsys.readouterr()
    assert code == 0
    assert MARKER not in captured.out + captured.err

    import asyncio

    settings = Settings(_env_file=None, data_dir=data_dir)
    report = asyncio.run(collect_report(settings))
    rendered = format_report(report)
    assert report.credentials_present is True
    assert report.credential_origin == "almacén de credenciales del sistema"
    assert "Host de destino: api.example.test" in rendered
    assert "Origen de la clave: almacén de credenciales del sistema" in rendered
    assert MARKER not in rendered
    assert MARKER not in repr(report)


def test_logging_redacts_key_obtained_from_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, _backend = _store(monkeypatch)
    data_dir = tmp_path / "data"
    base = "https://api.example.test/v1"
    settings = Settings(
        _env_file=None,
        data_dir=data_dir,
        ai_provider="openai_compatible",
        ai_base_url=base,
        ai_model="m",
    )
    store.set_password("openai_compatible", base, MARKER)
    log_path = logging_module.configure_logging(settings)
    import logging

    logging.getLogger("pse.test").error("leaked value=%s", MARKER)
    logging_module.reset_logging()
    content = log_path.read_text(encoding="utf-8")
    assert MARKER not in content
    assert "***" in content
    assert MARKER not in repr(settings)
    assert MARKER not in repr(store)


def test_logging_tolerates_credential_resolution_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_resolution(*args: object, **kwargs: object) -> object:
        raise RuntimeError("resolution failed")

    monkeypatch.setattr(logging_module, "resolve_provider_credential", fail_resolution)
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_provider="reflection",
    )
    log_path = logging_module.configure_logging(settings)
    logging_module.reset_logging()
    assert log_path.exists()


def test_provider_set_edge_cancellations_and_rollback_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    store, backend = _store(monkeypatch)
    data_dir = tmp_path / "data"

    _answers(
        monkeypatch,
        ["openai_compatible", "https://api.example.test/v1", "m"],
    )
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 2
    assert "host no autorizado" in captured.err
    assert store.get_password("openai_compatible", "https://api.example.test/v1") is None

    _answers(monkeypatch, ["reflection", "", ""])
    monkeypatch.setattr("getpass.getpass", lambda prompt: (_ for _ in ()).throw(EOFError()))
    code = _invoke(["--data-dir", str(data_dir), "provider", "set"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Configuración cancelada." in captured.err

    class BrokenStdin:
        def readline(self) -> str:
            raise OSError("stdin failed")

    monkeypatch.setattr("sys.stdin", BrokenStdin())
    _answers(monkeypatch, ["confirmar"])
    code = _invoke(
        [
            "--data-dir",
            str(data_dir),
            "provider",
            "set",
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1",
            "--model",
            "m",
            "--key-stdin",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "clave de API es obligatoria" in captured.err

    monkeypatch.setattr(
        "pse.interface.cli_provider.save_provider_profile",
        lambda *args, **kwargs: (_ for _ in ()).throw(ConfigurationError("save failed")),
    )
    backend.fail_delete = True
    _answers(monkeypatch, ["confirmar"])
    monkeypatch.setattr("sys.stdin", io.StringIO(MARKER + "\n"))
    code = _invoke(
        [
            "--data-dir",
            str(tmp_path / "rollback-fail"),
            "provider",
            "set",
            "--provider",
            "openai_compatible",
            "--base-url",
            "https://api.example.test/v1",
            "--model",
            "m",
            "--key-stdin",
        ]
    )
    captured = capsys.readouterr()
    assert code == 1
    assert "Error:" in captured.err
    assert MARKER not in captured.out + captured.err
