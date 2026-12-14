from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import SecretStr

from pse.application.artifacts import ArtifactStore
from pse.domain.errors import MigrationError, PersistenceError
from pse.domain.models import ArtifactKind, Project
from pse.infrastructure import backups as backups_module
from pse.infrastructure.backups import (
    create_backup,
    list_backups,
    pre_migration_backup,
    restore_backup,
    rotate_backups,
    verify_backup,
)
from pse.infrastructure.database import LATEST_SCHEMA_VERSION, Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.doctor import collect_report, format_report, repair_artifacts
from pse.infrastructure.settings import Settings


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")


async def _database_at_version(settings: Settings, version: int) -> Database:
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


async def _seed_project(database: Database, name: str) -> str:
    project_id = str(uuid4())
    await database.execute(
        "INSERT INTO projects (id, name, description, created_at, updated_at) "
        "VALUES (?, ?, '', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00')",
        (project_id, name),
    )
    return project_id


@pytest.mark.asyncio
async def test_backup_and_restore_round_trip(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    try:
        await apply_migrations(database)
        await _seed_project(database, "Antes del backup")
    finally:
        await database.close()

    backup = await asyncio.to_thread(create_backup, settings)
    verify_backup(backup)
    assert list_backups(settings)[0].path == backup

    database = await Database.connect(settings.database_path)
    try:
        await _seed_project(database, "Después del backup")
    finally:
        await database.close()

    restored, safety = await asyncio.to_thread(restore_backup, settings, backup)
    assert restored == settings.database_path
    assert safety is not None and safety.is_file()
    database = await Database.connect(settings.database_path)
    try:
        rows = await database.fetch_all("SELECT name FROM projects ORDER BY name")
        names = [str(row["name"]) for row in rows]
        assert names == ["Antes del backup"]
        check = await database.fetch_one("PRAGMA integrity_check")
        assert check is not None and str(check[0]) == "ok"
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_backup_rotation_keeps_configured_number(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path).model_copy(update={"backup_keep": 2})
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await _seed_project(database, "Rotación")
    await database.close()

    counter = {"value": 0}

    def timestamp() -> str:
        counter["value"] += 1
        return f"20260101T00000{counter['value']}Z"

    monkeypatch.setattr(backups_module, "_timestamp", timestamp)
    for _ in range(3):
        create_backup(settings)
    remaining = list_backups(settings)
    assert len(remaining) == 2
    assert remaining[-1].path.name.startswith("pse-20260101T000003")


@pytest.mark.asyncio
async def test_pre_migration_backup_requires_existing_older_schema(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    database = await _database_at_version(settings, 7)
    await _seed_project(database, "Fase 7")
    await database.close()

    assert pre_migration_backup(settings, 7, 8) is not None
    assert pre_migration_backup(settings, 8, 8) is None
    assert pre_migration_backup(settings, 0, 8) is None


@pytest.mark.asyncio
async def test_failed_migration_keeps_data_and_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await _seed_project(database, "Datos intactos")
    backup = pre_migration_backup(settings, LATEST_SCHEMA_VERSION, LATEST_SCHEMA_VERSION + 1)
    assert backup is not None

    broken = migrations_module.MIGRATIONS + (
        migrations_module.Migration(
            version=LATEST_SCHEMA_VERSION + 1,
            description="broken",
            statements=("CREATE TABLE should_not_survive (id TEXT PRIMARY KEY)", "NOT SQL"),
        ),
    )
    monkeypatch.setattr(migrations_module, "MIGRATIONS", broken)
    monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", LATEST_SCHEMA_VERSION + 1)
    with pytest.raises(MigrationError):
        await migrations_module.apply_migrations(database)
    try:
        row = await database.fetch_one("SELECT name FROM projects")
        assert row is not None and row["name"] == "Datos intactos"
        leftover = await database.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("should_not_survive",),
        )
        assert leftover is None
        assert await migrations_module.current_schema_version(database) == LATEST_SCHEMA_VERSION
    finally:
        await database.close()

    verify_backup(backup)
    restored, _ = restore_backup(settings, backup)
    assert restored.exists()


@pytest.mark.asyncio
async def test_corrupt_database_is_reported_without_modification(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    settings.database_path.write_bytes(b"this is not a sqlite database")
    before = settings.database_path.read_bytes()
    with pytest.raises(PersistenceError, match="corrupted|not a database|integrity"):
        await Database.connect(settings.database_path)
    assert settings.database_path.read_bytes() == before
    report = await collect_report(settings)
    assert report.ok is False
    assert any(check.name == "Base de datos" and check.status == "error" for check in report.checks)


@pytest.mark.asyncio
async def test_doctor_populated_installation_checks_artifacts_and_masks_secrets(
    settings: Settings, database: Database, repositories, artifact_store: ArtifactStore
) -> None:
    project = Project(name="Doctor")
    await repositories.projects.add(project)
    await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="Diagnóstico",
        relative_path="prompts/doctor.md",
        content="contenido verificable",
    )
    secret = "sk-doctor-should-never-appear"
    with_secret = settings.model_copy(update={"ai_api_key": SecretStr(secret)})
    before = {path for path in settings.data_dir.rglob("*")}
    report = await collect_report(with_secret)
    after = {path for path in settings.data_dir.rglob("*")}
    assert before == after
    rendered = format_report(report)
    assert report.ok is True
    assert any(check.name == "Artefactos" and check.status == "ok" for check in report.checks)
    assert "1 verificados" in rendered
    assert secret not in rendered
    assert report.credentials_present is True

    assert settings.artifacts_dir is not None
    target = settings.artifacts_dir / "prompts" / "doctor.md"
    target.write_text("manipulado", encoding="utf-8")
    report = await collect_report(with_secret)
    assert report.ok is False
    assert any(check.name == "Artefactos" and check.status == "error" for check in report.checks)


@pytest.mark.asyncio
async def test_doctor_reports_pending_journals_and_empty_installation(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    report = await collect_report(settings)
    assert report.ok is True
    assert report.schema_version == 0
    assert settings.data_dir.exists() is False

    assert settings.artifacts_dir is not None
    pending = settings.artifacts_dir / ".pse" / "pending"
    pending.mkdir(parents=True)
    (pending / "orphan.json").write_text("{}", encoding="utf-8")
    report = await collect_report(settings)
    assert any(
        check.name == "Reconciliación pendiente" and check.status == "warning"
        for check in report.checks
    )


@pytest.mark.asyncio
async def test_doctor_repair_runs_reconciliation_and_is_explicit(
    settings: Settings, database: Database, repositories, artifact_store: ArtifactStore
) -> None:
    assert settings.artifacts_dir is not None
    pending = settings.artifacts_dir / ".pse" / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    (pending / "bad.json").write_text("{not json", encoding="utf-8")
    message = await repair_artifacts(settings)
    assert "reconciliación completada" in message
    assert not (pending / "bad.json").exists()


def test_verify_backup_rejects_missing_and_garbage(tmp_path: Path) -> None:
    with pytest.raises(PersistenceError):
        verify_backup(tmp_path / "missing.sqlite3")
    garbage = tmp_path / "garbage.sqlite3"
    garbage.write_bytes(b"garbage")
    with pytest.raises(PersistenceError):
        verify_backup(garbage)


def test_sqlite_backup_api_is_available() -> None:
    """The backup strategy depends on the stdlib API, not on shell tools."""
    connection = sqlite3.connect(":memory:")
    try:
        assert hasattr(connection, "backup")
    finally:
        connection.close()


@pytest.mark.asyncio
async def test_knowledge_operations_do_not_log_content_or_secrets(tmp_path: Path) -> None:
    from pse.bootstrap import startup
    from pse.domain.knowledge import KnowledgeEntryState, KnowledgeMetadata, KnowledgeOrigin

    settings = _settings(tmp_path)
    context = await startup(settings)
    marker = "contenido-marcador-que-no-debe-ir-al-log"
    secret = "sk-log-secret-value-123456"
    try:
        project = await context.knowledge_service.create_project(name="Logs")
        await context.knowledge_service.create_entry(
            project.project.id,
            stable_key="log-secret",
            metadata=KnowledgeMetadata(
                type_key="constraint",
                title="Restricción sensible",
                state=KnowledgeEntryState.CONFIRMED,
                origin=KnowledgeOrigin.USER,
            ),
            content=f"{marker} password={secret}",
            confirm_state=True,
        )
    finally:
        await context.close()
    log_path = settings.logs_dir / "pse.log"
    assert log_path.is_file()
    contents = log_path.read_text(encoding="utf-8")
    assert marker not in contents
    assert secret not in contents


@pytest.mark.asyncio
async def test_doctor_rejects_newer_schema(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await database.execute(
        "INSERT INTO schema_migrations (version, description, applied_at) "
        "VALUES (?, 'future', '2026-01-01')",
        (LATEST_SCHEMA_VERSION + 1,),
    )
    await database.close()
    report = await collect_report(settings)
    assert report.ok is False
    assert any(check.status == "error" for check in report.checks)


@pytest.mark.asyncio
async def test_database_connection_guards(tmp_path: Path) -> None:
    directory = tmp_path / "as-directory"
    directory.mkdir()
    with pytest.raises(PersistenceError, match="directory"):
        await Database.connect(directory)
    with pytest.raises(PersistenceError, match="does not exist"):
        await Database.connect_read_only(tmp_path / "missing.sqlite3")


@pytest.mark.asyncio
async def test_backup_rotation_failure_is_logged_not_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path).model_copy(update={"backup_keep": 3})
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await database.close()
    create_backup(settings)
    create_backup(settings)
    assert len(list_backups(settings)) == 2

    def fail_unlink(self: Path, missing_ok: bool = False) -> None:
        raise OSError("locked by antivirus")

    monkeypatch.setattr(Path, "unlink", fail_unlink)
    limited = settings.model_copy(update={"backup_keep": 1})
    assert rotate_backups(limited) == 0


def test_restore_command_rejects_invalid_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from pse.interface import app as app_module

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    garbage = tmp_path / "garbage.sqlite3"
    garbage.write_bytes(b"not a database")
    with pytest.raises(SystemExit) as raised:
        app_module.main(["--data-dir", str(data_dir), "restore", str(garbage), "--yes"])
    assert raised.value.code == 1
    assert "No se pudo restaurar" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_startup_backs_up_an_older_database_before_migrating(tmp_path: Path) -> None:
    from pse.bootstrap import startup

    settings = _settings(tmp_path)
    database = await _database_at_version(settings, 7)
    await _seed_project(database, "Fase 7 con datos")
    await database.close()

    context = await startup(settings)
    try:
        assert context.schema_version == LATEST_SCHEMA_VERSION
        backups = list_backups(settings)
        assert len(backups) == 1
        assert "pre-migration-v7" in backups[0].path.name
        verify_backup(backups[0].path)
    finally:
        await context.close()


@pytest.mark.asyncio
async def test_doctor_reports_missing_and_escaping_artifact_paths(
    settings: Settings, database: Database
) -> None:
    project = await database.fetch_one("SELECT COUNT(*) AS total FROM projects")
    assert project is not None
    await database.execute(
        "INSERT INTO projects (id, name, description, created_at, updated_at) "
        "VALUES ('doctor-artifacts', 'Doctor', '', '2026-01-01', '2026-01-01')"
    )
    for artifact_id, relative in (
        ("missing-file", "prompts/missing.md"),
        ("escaping", "../outside.md"),
    ):
        await database.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES (?, 'doctor-artifacts', NULL, 'prompt', 'X', ?, 1, '2026-01-01', '2026-01-01')",
            (artifact_id, relative),
        )
        await database.execute(
            "INSERT INTO artifact_versions (id, artifact_id, version_number, relative_path, "
            "content_hash, size_bytes, author, origin, note, created_at) "
            "VALUES (?, ?, 1, ?, ?, 0, 'user', 'user', '', '2026-01-01')",
            (f"version-{artifact_id}", artifact_id, relative, "a" * 64),
        )
    report = await collect_report(settings)
    artifact_check = next(check for check in report.checks if check.name == "Artefactos")
    assert artifact_check.status == "error"
    assert "fuera del directorio" in artifact_check.detail
    assert "archivo actual ausente" in artifact_check.detail


@pytest.mark.asyncio
async def test_backup_rotation_removes_the_oldest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path).model_copy(update={"backup_keep": 2})
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await database.close()
    counter = {"value": 0}

    def timestamp() -> str:
        counter["value"] += 1
        return f"20260101T00000{counter['value']}Z"

    monkeypatch.setattr(backups_module, "_timestamp", timestamp)
    first = create_backup(settings)
    create_backup(settings)
    create_backup(settings)
    names = [item.path.name for item in list_backups(settings)]
    assert first.name not in names
    assert len(names) == 2


@pytest.mark.asyncio
async def test_doctor_reports_size_mismatch_and_unreadable_artifacts(
    settings: Settings, database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    await database.execute(
        "INSERT INTO projects (id, name, description, created_at, updated_at) "
        "VALUES ('doctor-size', 'Doctor', '', '2026-01-01', '2026-01-01')"
    )
    assert settings.artifacts_dir is not None
    root = settings.artifacts_dir / "prompts"
    root.mkdir(parents=True, exist_ok=True)
    (root / "short.md").write_text("x", encoding="utf-8")
    (root / "unreadable.md").write_text("y", encoding="utf-8")
    for artifact_id, relative, size in (
        ("short", "prompts/short.md", 99),
        ("unreadable", "prompts/unreadable.md", 1),
    ):
        await database.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES (?, 'doctor-size', NULL, 'prompt', 'X', ?, 1, '2026-01-01', '2026-01-01')",
            (artifact_id, relative),
        )
        await database.execute(
            "INSERT INTO artifact_versions (id, artifact_id, version_number, relative_path, "
            "content_hash, size_bytes, author, origin, note, created_at) "
            "VALUES (?, ?, 1, ?, ?, ?, 'user', 'user', '', '2026-01-01')",
            (f"version-{artifact_id}", artifact_id, relative, "a" * 64, size),
        )
    original = Path.read_bytes

    def read_bytes(self: Path) -> bytes:
        if self.name == "unreadable.md":
            raise OSError("locked")
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    report = await collect_report(settings)
    check = next(item for item in report.checks if item.name == "Artefactos")
    assert check.status == "error"
    assert "tamaño" in check.detail
    assert "no se pudo leer" in check.detail


@pytest.mark.asyncio
async def test_doctor_does_not_create_sqlite_sidecars(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    database = await _database_at_version(settings, LATEST_SCHEMA_VERSION)
    await database.close()
    assert settings.database_path is not None
    for suffix in ("-wal", "-shm"):
        settings.database_path.with_name(settings.database_path.name + suffix).unlink(
            missing_ok=True
        )
    before = {path.name for path in settings.data_dir.rglob("*")}
    report = await collect_report(settings)
    after = {path.name for path in settings.data_dir.rglob("*")}
    assert report.ok is True
    assert before == after
