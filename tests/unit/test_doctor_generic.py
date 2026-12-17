from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from pse.bootstrap import provider_config_from_settings, startup
from pse.domain.errors import ConfigurationError
from pse.infrastructure import credentials
from pse.infrastructure import doctor as doctor_module
from pse.infrastructure.credentials import BackendStatus, SystemCredentialStore
from pse.infrastructure.provider_profile import ProviderProfile, save_provider_profile
from pse.infrastructure.settings import Settings, load_settings
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.openai_compatible import OpenAICompatibleProvider
from pse.interface import app as app_module

KEY = "sk-doctor-generic-secret-789"
BASE_URL = "https://api.example.test/v1"
MODEL = "model-a"
BODY_MARKER = "DOCTOR-BODY-SECRET"
HEADER_MARKER = "DOCTOR-HEADER-SECRET"


class MemoryBackend:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        del self.values[(service, username)]


def _store(
    monkeypatch: pytest.MonkeyPatch, key: str | None = KEY
) -> tuple[SystemCredentialStore, MemoryBackend]:
    backend = MemoryBackend()
    if key is not None:
        backend.values[("pse", "openai_compatible@api.example.test")] = key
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


def _completion(content: str, model: str = MODEL, request_id: str | None = None) -> httpx.Response:
    body = {
        "id": request_id or "chatcmpl-default",
        "model": model,
        "choices": [
            {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
    }
    headers = {"x-request-id": request_id} if request_id else {}
    return httpx.Response(200, json=body, headers=headers)


def _handler(
    calls: list[tuple[str, str]],
    *,
    models_status: int = 200,
    models: tuple[str, ...] = (MODEL,),
    fail_chat_status: int | None = None,
    timeout_chat: bool = False,
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET" and request.url.path.endswith("/models"):
            if models_status != 200:
                return httpx.Response(
                    models_status,
                    json={"error": {"message": f"{BODY_MARKER} {KEY}"}},
                    headers={"x-request-id": HEADER_MARKER, "x-secret": HEADER_MARKER},
                )
            return httpx.Response(
                200,
                json={"object": "list", "data": [{"id": item} for item in models]},
                headers={"x-request-id": "models-req"},
            )
        if timeout_chat:
            raise httpx.ReadTimeout("simulated timeout", request=request)
        payload = json.loads(request.content)
        if fail_chat_status is not None:
            return httpx.Response(
                fail_chat_status,
                json={"error": {"message": f"{BODY_MARKER} {KEY}"}},
                headers={"x-request-id": HEADER_MARKER, "retry-after": "9"},
            )
        if payload.get("model") == "pse-invalid-model-probe":
            return httpx.Response(
                404,
                json={"error": {"message": f"{BODY_MARKER} {KEY}"}},
                headers={"x-request-id": HEADER_MARKER},
            )
        system = payload["messages"][0]["content"]
        if "exclusivamente" in system:
            return _completion('{"status":"ok","number":1}', request_id="req-structured")
        return _completion("OK", request_id="req-ping")

    return handler


def _wire_provider(
    monkeypatch: pytest.MonkeyPatch,
    handler: Callable[[httpx.Request], httpx.Response],
) -> None:
    def factory(settings: Settings) -> OpenAICompatibleProvider:
        return OpenAICompatibleProvider(
            provider_config_from_settings(settings),
            client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )

    monkeypatch.setattr("pse.bootstrap.create_provider", factory)

    class Registry:
        def available(self) -> tuple[str, ...]:
            return ("fake", "openai_compatible", "reflection")

        def create(self, config: ProviderConfig) -> OpenAICompatibleProvider:
            return OpenAICompatibleProvider(
                config, client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
            )

    monkeypatch.setattr(doctor_module, "default_registry", lambda: Registry())


def _configure_env(monkeypatch: pytest.MonkeyPatch, *, key_from_env: str | None = None) -> None:
    monkeypatch.setenv("PSE_AI_PROVIDER", "openai_compatible")
    monkeypatch.setenv("PSE_AI_BASE_URL", BASE_URL)
    monkeypatch.setenv("PSE_AI_MODEL", MODEL)
    if key_from_env is not None:
        monkeypatch.setenv("PSE_AI_API_KEY", key_from_env)


def test_doctor_verify_provider_generic_success_models_and_three_chat_requests(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch)
    _configure_env(monkeypatch)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls))
    data_dir = tmp_path / "data"
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert calls == [
        ("GET", "/v1/models"),
        ("POST", "/v1/chat/completions"),
        ("POST", "/v1/chat/completions"),
        ("POST", "/v1/chat/completions"),
    ]
    assert "Host de destino: api.example.test (https://api.example.test/v1)" in captured.out
    assert "Modelo: model-a" in captured.out
    assert "Origen de la clave: almacén de credenciales del sistema" in captured.out
    assert "Backend de credenciales: Memoria de prueba" in captured.out
    assert (
        "catálogo de modelos: 1 disponibles; modelo configurado presente (GET /models)"
        in captured.out
    )
    assert "conectividad: modelo=model-a" in captured.out
    assert "request_id=req-ping" in captured.out
    assert "estructurado: status=ok, number=1" in captured.out
    assert "error esperado con modelo inválido" in captured.out
    assert "404" in captured.out
    assert KEY not in captured.out + captured.err
    assert BODY_MARKER not in captured.out + captured.err
    assert HEADER_MARKER not in captured.out + captured.err
    log = data_dir / "logs" / "pse.log"
    if log.exists():
        log_text = log.read_text(encoding="utf-8")
        assert KEY not in log_text
        assert BODY_MARKER not in log_text
        assert HEADER_MARKER not in log_text


def test_doctor_verify_provider_generic_degrades_when_models_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch)
    _configure_env(monkeypatch)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls, models_status=404))
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "El servidor no expone GET /models (HTTP 404)" in captured.out
    assert "conectividad: modelo=model-a" in captured.out
    assert calls.count(("POST", "/v1/chat/completions")) == 3


def test_doctor_verify_provider_generic_reports_model_absent_from_catalogue(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch)
    _configure_env(monkeypatch)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls, models=("other-model",)))
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "modelo configurado ausente" in captured.out


@pytest.mark.parametrize(
    ("status", "fragment"),
    [
        (401, "autenticación"),
        (403, "autenticación"),
        (404, "URL base"),
        (429, "limitado"),
        (500, "error interno"),
        (503, "error interno"),
    ],
)
def test_doctor_verify_provider_generic_translates_errors_without_leaking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    status: int,
    fragment: str,
) -> None:
    _store(monkeypatch)
    _configure_env(monkeypatch)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls, fail_chat_status=status))
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 1
    assert str(status) in captured.out
    assert fragment in captured.out
    assert KEY not in captured.out + captured.err
    assert BODY_MARKER not in captured.out + captured.err
    assert HEADER_MARKER not in captured.out + captured.err
    assert "Host de destino: api.example.test" in captured.out
    assert "Modelo: model-a" in captured.out


def test_doctor_verify_provider_generic_timeout_is_readable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch)
    _configure_env(monkeypatch)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls, timeout_chat=True))
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 1
    assert "tardó demasiado" in captured.out
    assert "Host de destino: api.example.test" in captured.out
    assert KEY not in captured.out + captured.err


def test_doctor_verify_provider_generic_without_key_is_warning_and_exit_zero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch, key=None)
    _configure_env(monkeypatch)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "no hay credencial" in captured.out
    assert "host=api.example.test" in captured.out
    assert "modelo=model-a" in captured.out
    assert "origen de la clave=ninguna" in captured.out
    assert "Backend de credenciales: Memoria de prueba (tests.MemoryBackend)" in captured.out
    assert (
        "[OK] Proveedor: openai_compatible (registrado; credencial ausente; origen: ninguna)"
        in captured.out
    )
    assert "Proveedor: openai_compatible / model-a (credencial ausente)" in captured.out


def test_doctor_verify_provider_generic_without_secure_backend_mentions_env_alternative(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _configure_env(monkeypatch)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "no hay credencial" in captured.out
    assert "almacén de credenciales deshabilitado en la suite de tests" in captured.out


def test_doctor_verify_provider_generic_env_key_precedence_shown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _store(monkeypatch)
    env_key = "sk-env-overrides-store"
    _configure_env(monkeypatch, key_from_env=env_key)
    calls: list[tuple[str, str]] = []
    _wire_provider(monkeypatch, _handler(calls))
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "Origen de la clave: PSE_AI_API_KEY (entorno/configuración)" in captured.out
    assert env_key not in captured.out + captured.err
    assert KEY not in captured.out + captured.err


def test_doctor_profile_openai_compatible_with_http_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    data_dir = tmp_path / "data"
    save_provider_profile(
        data_dir,
        ProviderProfile(
            provider="openai_compatible",
            base_url="http://127.0.0.1:8765/v1",
            model="model-a",
        ),
    )
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "doctor"])
    captured = capsys.readouterr()
    assert raised.value.code == 0
    assert "Host de destino: 127.0.0.1:8765 (http://127.0.0.1:8765/v1)" in captured.out
    assert "[AVISO] URL base:" in captured.out
    assert "HTTP sin TLS" in captured.out


@pytest.mark.asyncio
async def test_generic_provider_startup_keeps_key_out_of_sqlite_logs_and_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _store(monkeypatch)
    data_dir = tmp_path / "data"
    settings = Settings(
        _env_file=None,
        data_dir=data_dir,
        ai_provider="openai_compatible",
        ai_base_url=BASE_URL,
        ai_model=MODEL,
    )
    context = await startup(settings)
    try:
        assert context.interview_model_error is None
        assert context.prompt_model_error is None
        assert context.interview_model is not None
        assert context.interview_model.provider_id == "openai_compatible"
    finally:
        await context.close()
    assert settings.database_path is not None and settings.database_path.is_file()
    assert settings.logs_dir is not None
    assert (settings.logs_dir / "pse.log").is_file()
    for path in data_dir.rglob("*"):
        if path.is_file():
            blob = path.read_bytes()
            assert KEY.encode() not in blob, f"key leaked in {path.name}"
            assert BODY_MARKER.encode() not in blob
    assert not (tmp_path / ".env").exists()
    profile_text = (
        (data_dir / "provider.json").read_text(encoding="utf-8")
        if (data_dir / "provider.json").exists()
        else ""
    )
    assert KEY not in profile_text


def test_provider_config_fake_never_reads_store_and_reflection_keeps_defaults(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_store() -> SystemCredentialStore:
        raise AssertionError("fake provider must not touch the credential store")

    monkeypatch.setattr(credentials, "open_credential_store", fail_store)
    fake_settings = Settings(_env_file=None, data_dir=tmp_path / "fake-data", ai_provider="fake")
    fake_config = provider_config_from_settings(fake_settings)
    assert fake_config.api_key is None
    assert fake_config.base_url == "https://api.reflection.ai/openai/v1"

    reflection_key = "sk-reflection-env-key"
    reflection_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "reflection-data",
        ai_provider="reflection",
        ai_api_key=SecretStr(reflection_key),
    )
    reflection_config = provider_config_from_settings(reflection_settings)
    assert reflection_config.base_url == "https://api.reflection.ai/openai/v1"
    assert reflection_config.model == "Beam-1.0-501B-A23B"
    assert reflection_config.api_key is not None
    assert reflection_config.api_key.get_secret_value() == reflection_key


def test_doctor_verify_provider_generic_uses_store_key_from_settings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _store(monkeypatch)
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_provider="openai_compatible",
        ai_base_url=BASE_URL,
        ai_model=MODEL,
        ai_timeout_seconds=5.0,
    )
    config = provider_config_from_settings(settings)
    assert config.api_key is not None and config.api_key.get_secret_value() == KEY

    bad_dir = tmp_path / "bad"
    save_provider_profile(
        bad_dir,
        ProviderProfile(
            provider="openai_compatible", base_url="http://public.example/v1", model=MODEL
        ),
    )
    with pytest.raises(ConfigurationError, match="https"):
        load_settings(data_dir=bad_dir)
