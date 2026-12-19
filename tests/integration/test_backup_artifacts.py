from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import time
import zipfile
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

import pytest

from pse import __version__
from pse.application.artifacts import ArtifactStore
from pse.bootstrap import startup
from pse.domain.errors import PersistenceError
from pse.domain.knowledge import (
    KnowledgeEntryState,
    KnowledgeMetadata,
    KnowledgeOrigin,
)
from pse.domain.models import ArtifactKind, Project, Session
from pse.domain.suite import SuiteDefinition, SuiteMember
from pse.infrastructure import backups as backups_module
from pse.infrastructure.backups import (
    ARCHIVE_SUFFIX,
    DATABASE_ARCHIVE_PATH,
    MANIFEST_NAME,
    RESTORE_JOURNAL_FORMAT,
    RESTORE_JOURNAL_NAME,
    RESTORE_JOURNAL_VERSION,
    create_backup,
    list_backups,
    recover_interrupted_restore,
    restore_backup_async,
    rotate_backups,
    verify_backup,
)
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings

BUDGET_SECONDS = 30.0
# Enough artifacts to exercise the volume path (two files and manifest entries per
# artifact) while keeping the round-trip comfortably below the budget on slow runners.
VOLUME_ARTIFACTS = 250


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _snapshot_state(settings: Settings) -> dict[str, object]:
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    connection = sqlite3.connect(f"{settings.database_path.as_uri()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        existing = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        tables: dict[str, list[tuple[object, ...]]] = {}
        for table in (
            "projects",
            "sessions",
            "artifacts",
            "artifact_versions",
            "session_specifications",
            "skill_suites",
            "knowledge_profiles",
            "knowledge_entries",
            "knowledge_entry_versions",
            "knowledge_context_packages",
        ):
            if table not in existing:
                continue
            rows = connection.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()  # noqa: S608
            tables[table] = [tuple(row) for row in rows]
    finally:
        connection.close()
    files: dict[str, str] = {}
    if settings.artifacts_dir.is_dir():
        for path in sorted(settings.artifacts_dir.rglob("*")):
            if path.is_file():
                files[path.relative_to(settings.artifacts_dir).as_posix()] = _sha(path.read_bytes())
    return {"tables": tables, "files": files}


async def _seed_full_data(settings: Settings) -> str:
    context = await startup(settings)
    try:
        project = Project(name="Backup project")
        await context.repositories.projects.add(project)
        session = Session(project_id=project.id, title="Backup session")
        await context.repositories.sessions.add(session)
        prompt = await context.artifact_store.create_artifact(
            project_id=project.id,
            session_id=session.id,
            kind=ArtifactKind.PROMPT,
            title="Prompt",
            relative_path="prompts/backup-prompt.md",
            content="versión uno",
        )
        await context.artifact_store.save_version(prompt.artifact.id, "versión dos")
        skill = await context.artifact_store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.SKILL,
            title="Skill",
            relative_path="skills/backup-skill/SKILL.md",
            content="# Skill\n\nContenido.\n",
        )
        suite = SuiteDefinition(
            name="Backup suite",
            members=(
                SuiteMember(
                    generation_id=uuid4(),
                    artifact_id=skill.artifact.id,
                    skill_id="backup-skill",
                ),
            ),
        )
        await context.suite_repositories.suites.add(suite)
        knowledge_project = await context.knowledge_service.create_project(name="Knowledge")
        entry = await context.knowledge_service.create_entry(
            knowledge_project.project.id,
            stable_key="backup-rule",
            metadata=KnowledgeMetadata(
                type_key="constraint",
                title="Regla de respaldo",
                state=KnowledgeEntryState.CONFIRMED,
                origin=KnowledgeOrigin.USER,
            ),
            content="Todo respaldo debe verificarse antes de usarse.",
            confirm_state=True,
        )
        package = await context.knowledge_service.create_package(
            knowledge_project.project.id, task="revisar", entry_ids=(entry.id,)
        )
        await context.knowledge_service.approve_package(package.id)
        return str(prompt.artifact.id)
    finally:
        await context.close()


def _zip_entries(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _write_zip(path: Path, entries: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


def _rewrite_manifest(path: Path, mutate: Callable[[dict[str, object]], None]) -> Path:
    entries = _zip_entries(path)
    manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
    mutate(manifest)
    entries[MANIFEST_NAME] = json.dumps(manifest).encode("utf-8")
    target = path.with_name(path.stem + "-tampered.zip")
    _write_zip(target, entries)
    return target


@pytest.mark.asyncio
async def test_full_backup_restore_round_trip_all_phases(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    expected = _snapshot_state(settings)

    backup = create_backup(settings)
    assert backup.suffix == ARCHIVE_SUFFIX
    verify_backup(backup)
    info = list_backups(settings)[-1]
    assert (info.kind, info.legacy, info.app_version, info.schema_version) == (
        "full",
        False,
        __version__,
        9,
    )
    entries = _zip_entries(backup)
    manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
    assert manifest["format"] == "pse-backup"
    assert manifest["format_version"] == 1
    assert manifest["app_version"] == __version__
    assert manifest["schema_version"] == 9
    assert manifest["kind"] == "full"
    assert manifest["database"]["path"] == DATABASE_ARCHIVE_PATH
    assert manifest["artifacts"]
    assert all(not name.endswith("-wal") for name in entries)
    assert not any(".pse/pending" in name or ".pse/tmp" in name for name in entries)

    context = await startup(settings)
    try:
        prompt_id = next(
            item.id
            for item in (await context.repositories.artifacts.list(limit=200)).items
            if item.kind is ArtifactKind.PROMPT
        )
        await context.artifact_store.save_version(prompt_id, "versión tres")
        extra = context.settings.artifacts_dir / "unregistered.txt"
        assert extra is not None
        Path(extra).write_text("archivo no registrado", encoding="utf-8")
        knowledge_projects, _ = await context.knowledge_service.list_projects()
        await context.knowledge_service.delete_project(
            knowledge_projects[0].project.id, confirm=True
        )
    finally:
        await context.close()
    mutated = _snapshot_state(settings)
    assert mutated != expected

    result = await restore_backup_async(settings, backup)
    assert result.kind == "full"
    assert result.migrated_from is None
    assert result.warnings == ()
    assert result.safety_backup is not None and result.safety_backup.is_file()
    assert result.safety_backup.suffix == ARCHIVE_SUFFIX
    assert _snapshot_state(settings) == expected
    assert (settings.artifacts_dir / "unregistered.txt").exists() is False


@pytest.mark.asyncio
async def test_legacy_db_only_restore_warns_and_keeps_artifacts(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    assert settings.artifacts_dir is not None
    files_before = _snapshot_state(settings)["files"]
    backup = create_backup(settings, include_artifacts=False)
    assert backup.suffix == ".sqlite3"
    assert list_backups(settings)[-1].kind == "db-only"
    assert list_backups(settings)[-1].legacy is True

    context = await startup(settings)
    try:
        project = Project(name="After backup")
        await context.repositories.projects.add(project)
    finally:
        await context.close()
    result = await restore_backup_async(settings, backup)
    assert result.kind == "legacy-db-only"
    assert result.warnings
    assert "solo contiene la base de datos" in result.warnings[0]
    assert result.safety_backup is not None
    assert result.safety_backup.suffix == ARCHIVE_SUFFIX
    state = _snapshot_state(settings)
    assert {tuple(row)[1] for row in state["tables"]["projects"]} == {
        "Backup project",
        "Knowledge",
    }
    assert state["files"] == files_before


@pytest.mark.asyncio
async def test_db_only_zip_manifest_is_partial_and_warns(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    backup = create_backup(settings)
    entries = _zip_entries(backup)

    def make_partial(manifest: dict[str, object]) -> None:
        manifest["kind"] = "db-only"
        manifest["artifacts"] = []

    manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
    make_partial(manifest)
    entries = {
        DATABASE_ARCHIVE_PATH: entries[DATABASE_ARCHIVE_PATH],
        MANIFEST_NAME: json.dumps(manifest).encode(),
    }
    partial = backup.with_name(backup.stem + "-partial.zip")
    _write_zip(partial, entries)
    verify_backup(partial)
    result = await restore_backup_async(settings, partial)
    assert result.kind == "db-only"
    assert any("parcial" in warning for warning in result.warnings)


@pytest.mark.asyncio
async def test_pre_migration_backup_remains_db_only(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        migrations_module.MIGRATIONS = original_migrations[:7]
        migrations_module.LATEST_SCHEMA_VERSION = 7
        await apply_migrations(database)
        project = Project(name="Older schema")
        repositories = build_sqlite_repositories(database)
        await repositories.projects.add(project)
        store = ArtifactStore(repositories, database, settings.artifacts_dir)  # type: ignore[arg-type]
        await store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.PROMPT,
            title="Prompt",
            relative_path="prompts/old.md",
            content="contenido estable",
        )
    finally:
        migrations_module.MIGRATIONS = original_migrations
        migrations_module.LATEST_SCHEMA_VERSION = original_latest
        await database.close()
    before = _snapshot_state(settings)["files"]
    context = await startup(settings)
    try:
        assert context.schema_version == 9
    finally:
        await context.close()
    backups = list_backups(settings)
    assert len(backups) == 1
    assert backups[0].kind == "db-only"
    assert backups[0].legacy is True
    assert _snapshot_state(settings)["files"] == before


@pytest.mark.asyncio
async def test_restore_older_schema_archive_migrates_with_backup(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        migrations_module.MIGRATIONS = original_migrations[:7]
        migrations_module.LATEST_SCHEMA_VERSION = 7
        await apply_migrations(database)
        project = Project(name="Schema seven")
        repositories = build_sqlite_repositories(database)
        await repositories.projects.add(project)
        store = ArtifactStore(repositories, database, settings.artifacts_dir)  # type: ignore[arg-type]
        artifact = await store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.PROMPT,
            title="Prompt",
            relative_path="prompts/seven.md",
            content="v1",
        )
    finally:
        migrations_module.MIGRATIONS = original_migrations
        migrations_module.LATEST_SCHEMA_VERSION = original_latest
        await database.close()
    backup = create_backup(settings)
    assert list_backups(settings)[-1].schema_version == 7

    context = await startup(settings)
    try:
        await context.artifact_store.save_version(artifact.artifact.id, "v2")
    finally:
        await context.close()
    result = await restore_backup_async(settings, backup)
    assert result.migrated_from == 7
    assert result.kind == "full"
    assert any(
        item.kind == "db-only" and "pre-migration-v7" in item.path.name
        for item in list_backups(settings)
    )
    context = await startup(settings)
    try:
        assert context.schema_version == 9
        current = await context.artifact_store.get_current(artifact.artifact.id)
        assert current.content == "v1"
    finally:
        await context.close()


@pytest.mark.asyncio
async def test_adversarial_tampered_manifests_hashes_and_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    stored = create_backup(settings)
    backup = tmp_path / "valid.zip"
    shutil.copyfile(stored, backup)
    expected = _snapshot_state(settings)
    entries = _zip_entries(backup)
    artifact_name = next(name for name in entries if name.startswith("artifacts/"))

    # 1. Artifact bytes changed without updating the manifest.
    changed = dict(entries)
    changed[artifact_name] = changed[artifact_name] + b"x"
    bad_bytes = backup.with_name("bad-bytes.zip")
    _write_zip(bad_bytes, changed)
    with pytest.raises(PersistenceError, match="larger|size|hash"):
        verify_backup(bad_bytes)

    # 2. Manifest artifact hash changed without changing bytes.
    def fake_hash(payload: dict[str, object]) -> None:
        artifacts = payload["artifacts"]
        assert isinstance(artifacts, list)
        first = artifacts[0]
        assert isinstance(first, dict)
        first["sha256"] = "0" * 64
        first["registered_hash"] = "0" * 64

    bad_manifest = _rewrite_manifest(backup, fake_hash)
    with pytest.raises(PersistenceError, match="hash"):
        verify_backup(bad_manifest)

    # 3. Invalid JSON, format version and missing database entry.
    invalid_json = dict(entries)
    invalid_json[MANIFEST_NAME] = b"{not json"
    path = backup.with_name("invalid-json.zip")
    _write_zip(path, invalid_json)
    with pytest.raises(PersistenceError, match="JSON"):
        verify_backup(path)
    future_format = _rewrite_manifest(backup, lambda p: p.__setitem__("format_version", 99))
    with pytest.raises(PersistenceError, match="format version"):
        verify_backup(future_format)
    missing_db = dict(entries)
    del missing_db[DATABASE_ARCHIVE_PATH]
    path = backup.with_name("missing-db.zip")
    _write_zip(path, missing_db)
    with pytest.raises(PersistenceError, match="manifest|missing"):
        verify_backup(path)

    # 4. Truncated and garbage archives.
    truncated = backup.with_name("truncated.zip")
    truncated.write_bytes(backup.read_bytes()[: backup.stat().st_size // 2])
    with pytest.raises(PersistenceError):
        verify_backup(truncated)
    garbage = backup.with_name("garbage.zip")
    garbage.write_bytes(b"not a zip")
    with pytest.raises(PersistenceError, match="ZIP"):
        verify_backup(garbage)

    # 5. Missing expected artifact and extra artifact entry.
    missing = dict(entries)
    del missing[artifact_name]
    path = backup.with_name("missing-artifact.zip")
    _write_zip(path, missing)
    with pytest.raises(PersistenceError, match="manifest|missing"):
        verify_backup(path)
    extra = dict(entries)
    extra["artifacts/extra.txt"] = b"extra"
    path = backup.with_name("extra.zip")
    _write_zip(path, extra)
    with pytest.raises(PersistenceError, match="manifest|unexpected"):
        verify_backup(path)

    # 6. Manifest lists an extra artifact that the database does not know.
    def add_extra(payload: dict[str, object]) -> None:
        artifacts = payload["artifacts"]
        assert isinstance(artifacts, list)
        artifacts.append(
            {
                "path": "artifacts/extra.txt",
                "size_bytes": 5,
                "sha256": _sha(b"extra"),
                "registered_hash": _sha(b"extra"),
                "role": "current",
                "artifact_id": "unknown",
                "version_number": 1,
            }
        )

    extra_manifest = _rewrite_manifest(backup, add_extra)
    extra_entries = _zip_entries(extra_manifest)
    extra_entries["artifacts/extra.txt"] = b"extra"
    path = backup.with_name("extra-in-manifest.zip")
    _write_zip(path, extra_entries)
    with pytest.raises(PersistenceError, match="database|extra"):
        verify_backup(path)

    for candidate in (bad_bytes, bad_manifest, truncated, garbage, extra_manifest):
        with pytest.raises(PersistenceError):
            await restore_backup_async(settings, candidate)
    assert _snapshot_state(settings) == expected
    assert len(list_backups(settings)) == 1
    monkeypatch.setattr(backups_module, "MAX_ARCHIVE_ENTRIES", 2)
    with pytest.raises(PersistenceError, match="too many"):
        verify_backup(backup)


@pytest.mark.asyncio
async def test_zip_slip_symlinks_reserved_names_and_bombs_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    backup = create_backup(settings)
    expected = _snapshot_state(settings)
    entries = _zip_entries(backup)

    unsafe_names = (
        "../evil.txt",
        "artifacts/../../evil.txt",
        "C:/evil.txt",
        "artifacts\\evil.txt",
        "artifacts/CON",
        "/absolute.txt",
    )
    for index, name in enumerate(unsafe_names):
        unsafe = dict(entries)
        unsafe[name] = b"evil"
        path = tmp_path / f"unsafe-{index}.zip"
        _write_zip(path, unsafe)
        with pytest.raises(PersistenceError):
            verify_backup(path)
        assert (tmp_path / "evil.txt").exists() is False

    symlink = tmp_path / "symlink.zip"
    with zipfile.ZipFile(symlink, "w") as archive:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name)
            if name == next(n for n in entries if n.startswith("artifacts/")):
                info.external_attr = 0o120777 << 16
            archive.writestr(info, data)
    with pytest.raises(PersistenceError, match="Symlink"):
        verify_backup(symlink)

    duplicate = tmp_path / "duplicate.zip"
    with zipfile.ZipFile(duplicate, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.writestr(MANIFEST_NAME, entries[MANIFEST_NAME])
    with pytest.raises(PersistenceError, match="Duplicate"):
        verify_backup(duplicate)

    original_entries = backups_module.MAX_ARCHIVE_ENTRIES
    original_bytes = backups_module.MAX_ARCHIVE_BYTES
    original_manifest = backups_module.MAX_MANIFEST_BYTES
    try:
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_ENTRIES", 1)
        with pytest.raises(PersistenceError, match="too many"):
            verify_backup(backup)
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_ENTRIES", original_entries)
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_BYTES", 10)
        with pytest.raises(PersistenceError, match="size limit"):
            verify_backup(backup)
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_BYTES", original_bytes)
        monkeypatch.setattr(backups_module, "MAX_MANIFEST_BYTES", 1)
        with pytest.raises(PersistenceError, match="manifest is too large"):
            verify_backup(backup)
    finally:
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_ENTRIES", original_entries)
        monkeypatch.setattr(backups_module, "MAX_ARCHIVE_BYTES", original_bytes)
        monkeypatch.setattr(backups_module, "MAX_MANIFEST_BYTES", original_manifest)

    for candidate in (symlink, duplicate):
        with pytest.raises(PersistenceError):
            await restore_backup_async(settings, candidate)
    assert _snapshot_state(settings) == expected
    assert len(list_backups(settings)) == 1


@pytest.mark.asyncio
async def test_future_schema_archive_is_rejected_without_touching_state(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    backup = create_backup(settings)
    expected = _snapshot_state(settings)
    entries = _zip_entries(backup)
    db_path = tmp_path / "future.sqlite3"
    db_path.write_bytes(entries[DATABASE_ARCHIVE_PATH])
    connection = sqlite3.connect(str(db_path))
    try:
        connection.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) "
            "VALUES (10, 'future', '2026-01-01T00:00:00+00:00')"
        )
        connection.commit()
    finally:
        connection.close()
    future_db = db_path.read_bytes()
    entries[DATABASE_ARCHIVE_PATH] = future_db
    manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
    manifest["schema_version"] = 10
    manifest["database"]["schema_version"] = 10
    manifest["database"]["size_bytes"] = len(future_db)
    manifest["database"]["sha256"] = _sha(future_db)
    entries[MANIFEST_NAME] = json.dumps(manifest).encode("utf-8")
    future = tmp_path / "future.zip"
    _write_zip(future, entries)
    with pytest.raises(PersistenceError, match="más nuevo"):
        verify_backup(future)
    with pytest.raises(PersistenceError, match="más nuevo"):
        await restore_backup_async(settings, future)
    assert _snapshot_state(settings) == expected
    assert len(list_backups(settings)) == 1


@pytest.mark.asyncio
async def test_concurrent_artifact_write_is_detected_and_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    assert settings.database_path is not None
    original_snapshot = backups_module._database_snapshot
    calls = {"count": 0}

    def mutate_source_database() -> None:
        connection = sqlite3.connect(str(settings.database_path))
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute(
                "SELECT id, relative_path, current_version FROM artifacts "
                "WHERE relative_path = 'prompts/backup-prompt.md'"
            ).fetchone()
            assert row is not None
            artifact_id = str(row["id"])
            relative = str(row["relative_path"])
            version = int(row["current_version"]) + 1
            content = "escrito durante el respaldo"
            data = content.encode("utf-8")
            version_id = uuid4()
            suffix = Path(relative).suffix
            snapshot_relative = f".pse/history/{artifact_id}/v{version:06d}-{version_id}{suffix}"
            assert settings.artifacts_dir is not None
            snapshot_path = settings.artifacts_dir / snapshot_relative
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot_path.write_bytes(data)
            (settings.artifacts_dir / relative).write_bytes(data)
            connection.execute(
                "INSERT INTO artifact_versions "
                "(id, artifact_id, version_number, relative_path, content_hash, size_bytes, "
                "author, origin, note, created_at) VALUES (?, ?, ?, ?, ?, ?, 'user', 'user', "
                "'', '2026-01-01T00:00:00+00:00')",
                (str(version_id), artifact_id, version, snapshot_relative, _sha(data), len(data)),
            )
            connection.execute(
                "UPDATE artifacts SET current_version = ? WHERE id = ?",
                (version, artifact_id),
            )
            connection.commit()
        finally:
            connection.close()

    def snapshot_hook(target_settings: Settings, snapshot_dir: Path) -> Path:
        result = original_snapshot(target_settings, snapshot_dir)
        calls["count"] += 1
        if calls["count"] == 1:
            mutate_source_database()
        return result

    monkeypatch.setattr(backups_module, "_database_snapshot", snapshot_hook)
    backup = create_backup(settings)
    assert calls["count"] == 2
    assert list_backups(settings)[-1].kind == "full"
    verify_backup(backup)
    result = await restore_backup_async(settings, backup)
    assert result.kind == "full"
    context = await startup(settings)
    try:
        artifacts = (await context.repositories.artifacts.list(limit=200)).items
        prompt = next(
            item for item in artifacts if item.relative_path == "prompts/backup-prompt.md"
        )
        current = await context.artifact_store.get_current(prompt.id)
        assert current.content == "escrito durante el respaldo"
        assert prompt.current_version == 3
    finally:
        await context.close()


@pytest.mark.asyncio
async def test_persistent_inconsistency_refuses_to_create_backup(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    assert settings.artifacts_dir is not None
    target = settings.artifacts_dir / "prompts" / "backup-prompt.md"
    target.write_text("contenido manipulado", encoding="utf-8")
    before = _snapshot_state(settings)
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings)
    assert _snapshot_state(settings) == before
    assert list_backups(settings) == ()


@pytest.mark.asyncio
async def test_interrupted_restore_recovers_previous_state_on_startup(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    await _seed_full_data(settings)
    expected = _snapshot_state(settings)
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    token = uuid4().hex
    old_db = settings.data_dir / f".restore-old-db-{token}"
    old_artifacts = settings.data_dir / f".restore-old-artifacts-{token}"
    stage_dir = settings.data_dir / f".restore-stage-{token}"
    settings.database_path.replace(old_db)
    settings.artifacts_dir.replace(old_artifacts)
    settings.database_path.write_bytes(b"new partial database")
    settings.artifacts_dir.mkdir()
    (settings.artifacts_dir / "partial.txt").write_text("new", encoding="utf-8")
    stage_dir.mkdir()
    journal = settings.data_dir / RESTORE_JOURNAL_NAME
    journal.write_text(
        json.dumps(
            {
                "format": RESTORE_JOURNAL_FORMAT,
                "version": RESTORE_JOURNAL_VERSION,
                "token": token,
                "had_database": True,
                "had_artifacts": True,
                "swapped_artifacts": True,
                "swapped_database": True,
            }
        ),
        encoding="utf-8",
    )
    context = await startup(settings)
    try:
        assert context.schema_version == 9
    finally:
        await context.close()
    assert journal.exists() is False
    assert _snapshot_state(settings) == expected
    assert recover_interrupted_restore(settings) is False


@pytest.mark.asyncio
async def test_rotation_mixes_full_and_db_only_and_restricts_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path).model_copy(update={"backup_keep": 2})
    await _seed_full_data(settings)
    counter = {"value": 0}

    def timestamp() -> str:
        counter["value"] += 1
        return f"20260101T00000{counter['value']}Z"

    monkeypatch.setattr(backups_module, "_timestamp", timestamp)
    restricted: list[Path] = []
    original_restrict = backups_module.restrict_file

    def spy(path: Path) -> None:
        restricted.append(path)
        original_restrict(path)

    monkeypatch.setattr(backups_module, "restrict_file", spy)
    full = create_backup(settings)
    legacy = create_backup(settings, include_artifacts=False)
    newest = create_backup(settings)
    assert full.exists() is False
    remaining = list_backups(settings)
    assert [item.path for item in remaining] == [legacy, newest]
    assert [item.kind for item in remaining] == ["db-only", "full"]
    assert newest in restricted
    assert rotate_backups(settings) == 0


@pytest.mark.asyncio
async def test_backup_volume_budget(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    database = await Database.connect(settings.database_path)
    try:
        await apply_migrations(database)
        project = str(uuid4())
        now = "2026-01-01T00:00:00+00:00"
        await database.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES (?, 'Volume artifacts', '', ?, ?)",
            (project, now, now),
        )
        artifacts_rows: list[tuple[object, ...]] = []
        version_rows: list[tuple[object, ...]] = []
        count = VOLUME_ARTIFACTS
        for index in range(count):
            artifact_id = f"00000000-0000-0000-0001-{index:012d}"
            version_id = f"00000000-0000-0000-0002-{index:012d}"
            relative = f"prompts/volume-{index}.md"
            snapshot = f".pse/history/{artifact_id}/v000001-{version_id}.md"
            data = f"contenido de volumen {index}\n".encode()
            current_path = settings.artifacts_dir / relative
            current_path.parent.mkdir(parents=True, exist_ok=True)
            current_path.write_bytes(data)
            snapshot_path = settings.artifacts_dir / snapshot
            snapshot_path.parent.mkdir(parents=True, exist_ok=True)
            snapshot_path.write_bytes(data)
            artifacts_rows.append(
                (
                    artifact_id,
                    project,
                    None,
                    "prompt",
                    f"P{index}",
                    relative,
                    1,
                    "2026-01-01T00:00:00+00:00",
                    "2026-01-01T00:00:00+00:00",
                )
            )
            version_rows.append(
                (
                    version_id,
                    artifact_id,
                    1,
                    snapshot,
                    _sha(data),
                    len(data),
                    "user",
                    "user",
                    "",
                    "2026-01-01T00:00:00+00:00",
                )
            )
        async with database.transaction():
            await database.execute_many(
                "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
                "current_version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                artifacts_rows,
            )
            await database.execute_many(
                "INSERT INTO artifact_versions (id, artifact_id, version_number, relative_path, "
                "content_hash, size_bytes, author, origin, note, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                version_rows,
            )
    finally:
        await database.close()
    started = time.perf_counter()
    backup = create_backup(settings)
    elapsed = time.perf_counter() - started
    assert backup.is_file()
    assert elapsed < BUDGET_SECONDS, f"backup of {count} artifacts took {elapsed:.2f}s"
    verify_backup(backup)
    manifest = json.loads(_zip_entries(backup)[MANIFEST_NAME].decode("utf-8"))
    assert len(manifest["artifacts"]) == count * 2
    result = await restore_backup_async(settings, backup)
    assert result.kind == "full"
    connection = sqlite3.connect(str(settings.database_path))
    try:
        total = connection.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
    finally:
        connection.close()
    assert total == count
    assert elapsed < BUDGET_SECONDS
