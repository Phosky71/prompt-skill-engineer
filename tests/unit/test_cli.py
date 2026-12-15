from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

import pytest

from pse.domain.errors import ConfigurationError
from pse.infrastructure.database import Database, apply_migrations
from pse.interface import app as app_module


def test_main_reports_invalid_configuration_with_exit_code_two(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_settings() -> object:
        raise ConfigurationError("invalid test configuration")

    monkeypatch.setattr(app_module, "load_settings", fail_settings)
    with pytest.raises(SystemExit) as raised:
        app_module.main([])
    assert raised.value.code == 2


def test_cli_version_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--version"])
    assert raised.value.code == 0
    assert "pse" in capsys.readouterr().out


def _prepare_database(data_dir: Path) -> None:
    async def prepare() -> None:
        settings = app_module.load_settings(data_dir=data_dir)
        settings.ensure_directories()
        assert settings.database_path is not None
        database = await Database.connect(settings.database_path)
        try:
            await apply_migrations(database)
            await database.execute(
                "INSERT INTO projects (id, name, description, created_at, updated_at) "
                "VALUES (?, ?, '', '2026-01-01', '2026-01-01')",
                (str(uuid4()), "CLI"),
            )
        finally:
            await database.close()

    asyncio.run(prepare())


def test_doctor_empty_installation_is_read_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "doctor"])
    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert "PSE doctor" in output
    assert "todavía no existe" in output
    assert data_dir.exists() is False


def test_doctor_masks_api_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "sk-cli-secret-value"
    monkeypatch.setenv("PSE_AI_API_KEY", secret)
    monkeypatch.setenv("PSE_AI_PROVIDER", "reflection")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor"])
    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert secret not in output
    assert "credencial presente" in output


def test_backup_without_database_reports_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "backup"])
    assert raised.value.code == 1
    assert "No se pudo crear" in capsys.readouterr().err


def test_backup_and_restore_commands_round_trip(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _prepare_database(data_dir)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "backup"])
    assert raised.value.code == 0
    assert "Copia de seguridad completa creada" in capsys.readouterr().out
    backups = sorted((data_dir / "backups").glob("pse-*.zip"))
    assert len(backups) == 1
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "restore", str(backups[0]), "--yes"])
    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert "Datos restaurados" in output
    assert "Respaldo completo" in output
    assert "Copia de seguridad previa" in output


def test_restore_requires_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _prepare_database(data_dir)
    with pytest.raises(SystemExit):
        app_module.main(["--data-dir", str(data_dir), "backup"])
    capsys.readouterr()
    backup = sorted((data_dir / "backups").glob("pse-*.zip"))[0]
    monkeypatch.setattr("builtins.input", lambda _: "no")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "restore", str(backup)])
    assert raised.value.code == 2
    assert "cancelada" in capsys.readouterr().err


def test_doctor_repair_requires_explicit_confirmation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    async def fake_repair(settings: object) -> str:
        del settings
        return "reparado por prueba"

    monkeypatch.setattr(app_module, "repair_artifacts", fake_repair)
    monkeypatch.setattr("builtins.input", lambda _: "reparar")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--repair"])
    assert raised.value.code == 0
    assert "reparado por prueba" in capsys.readouterr().out

    monkeypatch.setattr("builtins.input", lambda _: "no")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--repair"])
    assert raised.value.code == 2


def test_doctor_verify_provider_fake_is_informational(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    assert raised.value.code == 0
    assert "proveedor fake" in capsys.readouterr().out


def test_doctor_repair_error_is_reported_without_traceback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from pse.domain.errors import PersistenceError

    async def fail_repair(settings: object) -> str:
        del settings
        raise PersistenceError("simulated repair failure")

    monkeypatch.setattr(app_module, "repair_artifacts", fail_repair)
    monkeypatch.setattr("builtins.input", lambda _: "reparar")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--repair"])
    assert raised.value.code == 1
    assert "No se pudo reparar" in capsys.readouterr().err


def test_doctor_provider_verification_error_is_reported(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from pse.domain.errors import PersistenceError

    async def fail_verify(settings: object) -> object:
        del settings
        raise PersistenceError("simulated provider failure")

    monkeypatch.setattr(app_module, "verify_provider", fail_verify)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(tmp_path / "data"), "doctor", "--verify-provider"])
    assert raised.value.code == 1
    assert "No se pudo verificar" in capsys.readouterr().err


def test_backup_db_only_command_is_explicitly_partial(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _prepare_database(data_dir)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "backup", "--db-only"])
    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert "Copia PARCIAL" in output
    assert "sin artefactos" in output
    assert sorted((data_dir / "backups").glob("pse-*.sqlite3"))

    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "doctor"])
    assert raised.value.code == 0
    report = capsys.readouterr().out
    assert "solo base de datos" in report
    assert "no incluye artefactos" in report


def test_restore_legacy_backup_warns_about_artifacts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _prepare_database(data_dir)
    with pytest.raises(SystemExit):
        app_module.main(["--data-dir", str(data_dir), "backup", "--db-only"])
    capsys.readouterr()
    backup = sorted((data_dir / "backups").glob("pse-*.sqlite3"))[0]
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "restore", str(backup), "--yes"])
    assert raised.value.code == 0
    captured = capsys.readouterr()
    assert "Respaldo antiguo solo base de datos" in captured.out
    assert "AVISO" in captured.err
    assert "pse doctor" in captured.err


def test_restore_confirmation_eof_is_cancelled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _prepare_database(data_dir)
    with pytest.raises(SystemExit):
        app_module.main(["--data-dir", str(data_dir), "backup"])
    capsys.readouterr()
    backup = sorted((data_dir / "backups").glob("pse-*.zip"))[0]

    def eof(_: object) -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "restore", str(backup)])
    assert raised.value.code == 2
    assert "cancelada" in capsys.readouterr().err


def test_doctor_corrupt_database_returns_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "pse.sqlite3").write_bytes(b"this is not a database")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "doctor"])
    assert raised.value.code == 1
    output = capsys.readouterr().out
    assert "ERROR" in output
    assert "corrupt" in output.lower() or "base de datos" in output.lower()
