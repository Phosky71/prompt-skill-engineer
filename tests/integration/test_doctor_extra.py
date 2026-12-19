from __future__ import annotations

import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import SecretStr

from pse.application.artifacts import ArtifactStore
from pse.domain.errors import ProviderRequestError, PSEError
from pse.domain.models import ArtifactKind, Project
from pse.infrastructure import doctor as doctor_module
from pse.infrastructure.backups import create_backup
from pse.infrastructure.database import Database
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.doctor import (
    DoctorReport,
    ProviderVerification,
    _count_files,
    _directory_size,
    _extract_json,
    _fts5_available,
    _summarise_errors,
    collect_report,
    format_report,
    verify_provider,
)
from pse.infrastructure.settings import Settings
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")


async def _database_at(settings: Settings, version: int) -> Database:
    settings.ensure_directories()
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        migrations_module.MIGRATIONS = original_migrations[:version]
        migrations_module.LATEST_SCHEMA_VERSION = version
        await migrations_module.apply_migrations(database)
    finally:
        migrations_module.MIGRATIONS = original_migrations
        migrations_module.LATEST_SCHEMA_VERSION = original_latest
    return database


@pytest.mark.asyncio
async def test_doctor_handles_schema_gaps_and_older_schemas(tmp_path: Path) -> None:
    settings = _settings(tmp_path / "gap")
    database = await _database_at(settings, 9)
    await database.execute("DELETE FROM schema_migrations WHERE version = 9")
    await database.execute(
        "INSERT INTO schema_migrations (version, description, applied_at) "
        "VALUES (10, 'future gap', '2026-01-01')"
    )
    await database.close()
    report = await collect_report(settings)
    assert report.ok is False
    assert any(
        check.name == "Esquema SQLite" and check.status == "error" for check in report.checks
    )

    older = _settings(tmp_path / "older")
    database = await _database_at(older, 7)
    await database.close()
    report = await collect_report(older)
    assert report.ok is True
    assert report.schema_version == 7
    assert any(detail[0] == "Contenido" and "0 entradas" in detail[1] for detail in report.extra)


@pytest.mark.asyncio
async def test_doctor_reports_hash_mismatch_logs_journal_and_rotation(
    settings: Settings, repositories, database: Database, tmp_path: Path
) -> None:
    project = Project(name="Doctor extra")
    await repositories.projects.add(project)
    assert settings.artifacts_dir is not None
    store = ArtifactStore(repositories, database, settings.artifacts_dir)
    await store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/hash.md",
        content="abcd",
    )
    (settings.artifacts_dir / "prompts" / "hash.md").write_text("wxyz", encoding="utf-8")
    assert settings.logs_dir is not None
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    (settings.logs_dir / "pse.log").write_text("log line\n", encoding="utf-8")
    report = await collect_report(settings)
    assert any(
        check.name == "Artefactos" and check.status == "error" and "hash distinto" in check.detail
        for check in report.checks
    )
    assert any(check.name == "Log" and check.status == "ok" for check in report.checks)

    journal = settings.data_dir / ".restore-journal.json"
    journal.write_text("{}", encoding="utf-8")
    report = await collect_report(settings)
    assert any(check.name == "Restauración interrumpida" for check in report.checks)
    journal.unlink()

    (settings.artifacts_dir / "prompts" / "hash.md").write_text("abcd", encoding="utf-8")
    assert settings.database_path is not None
    for _ in range(2):
        create_backup(settings)
    limited = settings.model_copy(update={"backup_keep": 1})
    report = await collect_report(limited)
    backup_check = next(check for check in report.checks if check.name == "Backups")
    assert backup_check.status == "warning"
    assert "fuera de la política de rotación" in backup_check.detail


@pytest.mark.asyncio
async def test_doctor_reports_unknown_backups_and_sql_inspection_failure(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    database = await _database_at(settings, 8)
    await database.close()
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    backups_dir = settings.data_dir / "backups"
    backups_dir.mkdir()
    (backups_dir / "pse-29990101T000000000000Z-bad.zip").write_bytes(b"broken")
    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("DROP TABLE artifact_versions")
        connection.commit()
    finally:
        connection.close()
    report = await collect_report(settings)
    backup_check = next(check for check in report.checks if check.name == "Backups")
    assert backup_check.status == "warning"
    assert "formato desconocido" in backup_check.detail
    assert any(
        check.name == "Inspección SQLite" and check.status == "error" for check in report.checks
    )


def test_doctor_helper_error_branches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _summarise_errors([]) == ""
    assert "y 2 más" in _summarise_errors(["a", "b", "c", "d", "e"])
    assert _extract_json('```json\n{"status":"ok","number":1}\n```') == '{"status":"ok","number":1}'

    def fail_scandir(path: object) -> object:
        raise OSError("scan failed")

    monkeypatch.setattr(doctor_module.os, "scandir", fail_scandir)
    assert _directory_size(tmp_path) == 0
    monkeypatch.undo()

    def fail_glob(self: Path, pattern: str) -> object:
        raise OSError("glob failed")

    monkeypatch.setattr(Path, "glob", fail_glob)
    assert _count_files(tmp_path, "*.json") == 0
    monkeypatch.undo()

    def fail_connect(*args: object, **kwargs: object) -> object:
        raise sqlite3.Error("no fts")

    monkeypatch.setattr(doctor_module.sqlite3, "connect", fail_connect)
    assert _fts5_available() is False


def test_format_report_includes_provider_responses(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    report = DoctorReport(
        app_version="0.8.1",
        python_version="3.14.0",
        schema_version=0,
        latest_schema_version=9,
        data_dir=settings.data_dir,
        database_path=settings.data_dir / "pse.sqlite3",
        artifacts_dir=settings.data_dir / "artifacts",
        logs_dir=settings.data_dir / "logs",
        checks=(),
        provider="fake",
        model="m",
        credentials_present=False,
        data_bytes=0,
        backups=(),
        verification=ProviderVerification(status="ok", detail="ok", responses=("ping 1 ms",)),
    )
    rendered = format_report(report)
    assert "  - ping 1 ms" in rendered
    assert format_report(replace(report, verification=None)).endswith(
        "Para reparar reconciliaciones pendientes: pse doctor --repair"
    )


class _StructuredFailureProvider:
    provider_id = "stub"

    def __init__(self) -> None:
        self.calls = 0
        self.closed = False

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del request, timeout_seconds
        self.calls += 1
        if self.calls == 1:
            return ChatResponse(
                content="OK",
                provider="stub",
                model="m",
                usage=TokenUsage(total_tokens=1),
            )
        raise ProviderRequestError("bad structured request", provider="stub")

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_verify_provider_maps_structured_generation_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        ai_provider="reflection",
        ai_api_key=SecretStr("sk-test-structured"),
    )
    provider = _StructuredFailureProvider()
    monkeypatch.setattr("pse.bootstrap.create_provider", lambda settings: provider)
    result = await verify_provider(settings)
    assert result.status == "error"
    assert "generación estructurada falló" in result.detail
    assert provider.closed is True


@pytest.mark.asyncio
async def test_doctor_reports_provider_construction_failure_as_check(
    settings: Settings, database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail_schema(database: Database) -> int:
        del database
        raise PSEError("schema read failed")

    monkeypatch.setattr(doctor_module, "current_schema_version", fail_schema)
    report = await collect_report(settings)
    assert any(
        check.name == "Esquema SQLite" and check.status == "error" for check in report.checks
    )
