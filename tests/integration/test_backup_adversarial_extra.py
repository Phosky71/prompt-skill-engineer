from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import stat
import zipfile
from pathlib import Path

import pytest

from pse.bootstrap import startup
from pse.domain.errors import PersistenceError
from pse.domain.models import ArtifactKind, Project
from pse.infrastructure import backups as backups_module
from pse.infrastructure.backups import (
    MANIFEST_NAME,
    RESTORE_JOURNAL_FORMAT,
    RESTORE_JOURNAL_NAME,
    RESTORE_JOURNAL_VERSION,
    _artifact_expectations,
    _artifact_path,
    _create_database_backup_file,
    _move_database_with_sidecars,
    _read_zip_member,
    _remove_artifacts_tree,
    _safe_destination,
    _validate_archive_name,
    create_backup,
    list_backups,
    pre_migration_backup,
    recover_interrupted_restore,
    restore_backup_async,
    verify_backup,
)
from pse.infrastructure.database import LATEST_SCHEMA_VERSION, Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.settings import Settings

_SETTINGS_DATA = "data"


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / _SETTINGS_DATA, ai_provider="fake")


def _seed(settings: Settings) -> None:
    import asyncio

    async def run() -> None:
        context = await startup(settings)
        try:
            project = Project(name="Extra backup")
            await context.repositories.projects.add(project)
            await context.artifact_store.create_artifact(
                project_id=project.id,
                kind=ArtifactKind.PROMPT,
                title="Prompt",
                relative_path="prompts/extra.md",
                content="versión uno",
            )
        finally:
            await context.close()

    asyncio.run(run())


def _entries(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _write_zip(path: Path, entries: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)


def _manifest_archive(tmp_path: Path, base: Path, mutate: object, name: str) -> Path:
    entries = _entries(base)
    manifest = json.loads(entries[MANIFEST_NAME].decode("utf-8"))
    assert callable(mutate)
    mutate(manifest)
    entries[MANIFEST_NAME] = json.dumps(manifest).encode("utf-8")
    target = tmp_path / name
    _write_zip(target, entries)
    return target


def test_manifest_field_validation_rejects_malformed_values(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _seed(settings)
    stored = create_backup(settings)
    base = tmp_path / "valid.zip"
    base.write_bytes(stored.read_bytes())

    def set_db_sha(manifest: dict[str, object]) -> None:
        database = manifest["database"]
        assert isinstance(database, dict)
        database["sha256"] = "not-a-sha"

    def set_db_path(manifest: dict[str, object]) -> None:
        database = manifest["database"]
        assert isinstance(database, dict)
        database["path"] = "other.sqlite3"

    def schema_mismatch(manifest: dict[str, object]) -> None:
        manifest["schema_version"] = 7

    def bad_date(manifest: dict[str, object]) -> None:
        manifest["created_at"] = "yesterday"

    def partial_with_artifacts(manifest: dict[str, object]) -> None:
        manifest["kind"] = "db-only"

    def duplicate_artifact(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts.append(dict(artifacts[0]))

    def wrong_artifact_prefix(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts[0]["path"] = "other/file.txt"

    def mismatched_registered_hash(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts[0]["registered_hash"] = "f" * 64

    def wrong_format(manifest: dict[str, object]) -> None:
        manifest["format"] = "other"

    def missing_database(manifest: dict[str, object]) -> None:
        del manifest["database"]

    cases = [
        ("sha.zip", set_db_sha, "SHA-256"),
        ("path.zip", set_db_path, "database path"),
        ("schema.zip", schema_mismatch, "schema versions"),
        ("date.zip", bad_date, "creation date"),
        ("partial.zip", partial_with_artifacts, "db-only"),
        ("duplicate.zip", duplicate_artifact, "Duplicate"),
        ("prefix.zip", wrong_artifact_prefix, "Unexpected artifact path"),
        ("registered.zip", mismatched_registered_hash, "registered hash"),
        ("format.zip", wrong_format, "Invalid backup manifest"),
        ("invalid.zip", missing_database, "Invalid backup manifest"),
    ]
    for name, mutate, message in cases:
        archive = _manifest_archive(tmp_path, base, mutate, name)
        with pytest.raises(PersistenceError, match=message):
            verify_backup(archive)


def test_archive_structure_validation_errors(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _seed(settings)
    stored = create_backup(settings)
    entries = _entries(stored)
    artifact_name = next(name for name in entries if name.startswith("artifacts/"))

    empty = tmp_path / "empty.zip"
    with zipfile.ZipFile(empty, "w"):
        pass
    with pytest.raises(PersistenceError, match="empty"):
        verify_backup(empty)

    no_manifest = dict(entries)
    del no_manifest[MANIFEST_NAME]
    path = tmp_path / "no-manifest.zip"
    _write_zip(path, no_manifest)
    with pytest.raises(PersistenceError, match="manifest"):
        verify_backup(path)

    directory = tmp_path / "directory.zip"
    with zipfile.ZipFile(directory, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        info = zipfile.ZipInfo("artifacts/")
        archive.writestr(info, b"")
    with pytest.raises(PersistenceError, match="Directory"):
        verify_backup(directory)

    fifo = tmp_path / "fifo.zip"
    with zipfile.ZipFile(fifo, "w") as archive:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name)
            if name == artifact_name:
                info.external_attr = stat.S_IFIFO << 16
            archive.writestr(info, data)
    with pytest.raises(PersistenceError, match="Unsupported entry"):
        verify_backup(fifo)


def test_database_and_artifact_size_hash_mismatches(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _seed(settings)
    stored = create_backup(settings)
    base = tmp_path / "valid.zip"
    base.write_bytes(stored.read_bytes())

    def db_size(manifest: dict[str, object]) -> None:
        database = manifest["database"]
        assert isinstance(database, dict)
        database["size_bytes"] = int(database["size_bytes"]) + 1

    def db_hash(manifest: dict[str, object]) -> None:
        database = manifest["database"]
        assert isinstance(database, dict)
        database["sha256"] = "0" * 64

    def artifact_smaller(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts[0]["size_bytes"] = int(artifacts[0]["size_bytes"]) - 1

    def artifact_larger(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts[0]["size_bytes"] = int(artifacts[0]["size_bytes"]) + 5

    for name, mutate, message in (
        ("db-size.zip", db_size, "database size"),
        ("db-hash.zip", db_hash, "database hash"),
        ("art-small.zip", artifact_smaller, "larger than declared"),
        ("art-large.zip", artifact_larger, "Artifact size mismatch"),
    ):
        archive = _manifest_archive(tmp_path, base, mutate, name)
        with pytest.raises(PersistenceError, match=message):
            verify_backup(archive)


@pytest.mark.parametrize(
    "name",
    [
        "artifacts\\file.txt",
        "/absolute.txt",
        "C:/drive.txt",
        "../escape.txt",
        "artifacts/trailing ",
        "artifacts/stream:name",
        "artifacts/CON",
        "artifacts/LPT1.txt",
        "",
        ".",
    ],
)
def test_unsafe_archive_names_are_rejected(name: str) -> None:
    with pytest.raises(PersistenceError):
        _validate_archive_name(name)


def test_sqlite_verification_error_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    garbage = tmp_path / "garbage.sqlite3"
    garbage.write_bytes(b"not sqlite")
    with pytest.raises(PersistenceError):
        verify_backup(garbage)

    monkeypatch.setattr(
        backups_module,
        "_connect",
        lambda *args, **kwargs: (_ for _ in ()).throw(sqlite3.OperationalError("open error")),
    )
    valid = tmp_path / "valid.sqlite3"
    valid.write_bytes(b"anything")
    with pytest.raises(PersistenceError, match="cannot be opened"):
        backups_module._verify_sqlite_file(valid)
    monkeypatch.undo()

    settings = _settings(tmp_path / "schema0")
    settings.ensure_directories()
    assert settings.database_path is not None
    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="no PSE schema"):
        verify_backup(settings.database_path)

    settings_fk = _settings(tmp_path / "foreign")
    settings_fk.ensure_directories()
    assert settings_fk.database_path is not None
    db = sqlite3.connect(str(settings_fk.database_path))
    try:
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, "
            "description TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        from pse.infrastructure.database.migrations import MIGRATIONS

        with db:
            for migration in MIGRATIONS:
                for statement in migration.statements:
                    db.execute(statement)
                db.execute(
                    "INSERT INTO schema_migrations (version, description, applied_at) "
                    "VALUES (?, ?, '2026-01-01')",
                    (migration.version, migration.description),
                )
            db.execute(
                "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
                "current_version, created_at, updated_at) "
                "VALUES ('a', 'missing-project', NULL, 'prompt', 'T', 'a.md', 1, "
                "'2026-01-01', '2026-01-01')"
            )
    finally:
        db.close()
    with pytest.raises(PersistenceError, match="foreign key"):
        verify_backup(settings_fk.database_path)

    settings_bad_integrity = _settings(tmp_path / "integrity")
    _seed(settings_bad_integrity)
    assert settings_bad_integrity.database_path is not None
    monkeypatch.setattr(backups_module, "_integrity", lambda connection: "corrupted pages")
    with pytest.raises(PersistenceError, match="integrity check"):
        verify_backup(settings_bad_integrity.database_path)


def test_artifact_expectation_database_errors(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None

    async def prepare() -> None:
        database = await Database.connect(settings.database_path)  # type: ignore[arg-type]
        try:
            await apply_migrations(database)
        finally:
            await database.close()

    import asyncio

    asyncio.run(prepare())
    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('p', 'P', '', '2026-01-01', '2026-01-01')"
        )
        connection.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES ('a', 'p', NULL, 'prompt', 'T', 'prompts/dup.md', 1, '2026-01-01', "
            "'2026-01-01')"
        )
        connection.execute(
            "INSERT INTO artifact_versions (id, artifact_id, version_number, relative_path, "
            "content_hash, size_bytes, author, origin, note, created_at) "
            "VALUES ('v', 'a', 1, 'prompts/dup.md', ?, 1, 'user', 'user', '', '2026-01-01')",
            ("a" * 64,),
        )
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="Duplicate artifact path"):
        _artifact_expectations(settings.database_path)

    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("UPDATE artifact_versions SET relative_path = '../escape.md'")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="Unsafe artifact path|Path traversal"):
        _artifact_expectations(settings.database_path)

    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("UPDATE artifact_versions SET relative_path = '.pse/pending/x.md'")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="Transient artifact path"):
        _artifact_expectations(settings.database_path)

    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("UPDATE artifact_versions SET relative_path = 'a\\b.md'")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="Unsafe artifact path"):
        _artifact_expectations(settings.database_path)

    connection = sqlite3.connect(str(settings.database_path))
    try:
        connection.execute("DELETE FROM artifact_versions")
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="missing current version"):
        _artifact_expectations(settings.database_path)

    garbage = tmp_path / "not-a-db.sqlite3"
    garbage.write_bytes(b"garbage")
    with pytest.raises(PersistenceError):
        _artifact_expectations(garbage)


def test_list_backups_handles_corrupt_and_unstatable_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    _seed(settings)
    stored = create_backup(settings)
    broken = stored.parent / "pse-29990101T000000000000Z-broken.zip"
    broken.write_bytes(b"not a zip")
    large = stored.parent / "pse-29990102T000000000000Z-large.zip"
    entries = _entries(stored)
    manifest = entries[MANIFEST_NAME]
    entries[MANIFEST_NAME] = b" " * 64
    _write_zip(large, entries)
    monkeypatch.setattr(backups_module, "MAX_MANIFEST_BYTES", 16)
    infos = list_backups(settings)
    assert any(item.path == broken and item.kind == "unknown" for item in infos)
    assert any(item.path == large and item.kind == "unknown" for item in infos)

    original_stat = Path.stat

    def selective_stat(self: Path, *args: object, **kwargs: object) -> os.stat_result:
        if self == broken:
            raise OSError("stat failed")
        return original_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", selective_stat)
    assert all(item.path != broken for item in list_backups(settings))

    monkeypatch.setattr(Path, "glob", lambda *args, **kwargs: (_ for _ in ()).throw(OSError()))
    assert list_backups(settings) == ()
    assert manifest


def test_backup_creation_error_branches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty = _settings(tmp_path / "empty")
    empty.ensure_directories()
    with pytest.raises(PersistenceError, match="no database"):
        create_backup(empty)

    settings = _settings(tmp_path / "normal")
    _seed(settings)
    original_mkdir = Path.mkdir

    def fail_mkdir(self: Path, *args: object, **kwargs: object) -> None:
        if self.name == "backups":
            raise OSError("mkdir failed")
        original_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", fail_mkdir)
    with pytest.raises(PersistenceError, match="backup directory"):
        create_backup(settings)
    monkeypatch.undo()

    monkeypatch.setattr(
        backups_module,
        "_connect",
        lambda *args, **kwargs: (_ for _ in ()).throw(sqlite3.OperationalError("connect failed")),
    )
    with pytest.raises(PersistenceError, match="database backup"):
        create_backup(settings)
    monkeypatch.undo()

    original_replace = backups_module.os.replace

    def fail_publish(src: object, dst: object) -> None:
        if str(dst).endswith(".zip"):
            raise OSError("publish failed")
        original_replace(src, dst)

    monkeypatch.setattr(backups_module.os, "replace", fail_publish)
    with pytest.raises(PersistenceError, match="publish backup"):
        create_backup(settings)
    monkeypatch.setattr(backups_module.os, "replace", original_replace)

    monkeypatch.setattr(
        backups_module,
        "_artifact_expectations",
        lambda path: (_ for _ in ()).throw(PersistenceError("inspection failed")),
    )
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings)
    monkeypatch.undo()

    monkeypatch.setattr(
        backups_module,
        "_build_full_archive",
        lambda *args, **kwargs: (_ for _ in ()).throw(PersistenceError("snapshot failed")),
    )
    with pytest.raises(PersistenceError, match="snapshot failed"):
        create_backup(settings)
    monkeypatch.undo()

    assert (
        pre_migration_backup(settings.model_copy(update={"backup_before_migration": False}), 7, 8)
        is None
    )
    missing_db = _settings(tmp_path / "missing-db")
    missing_db.ensure_directories()
    assert pre_migration_backup(missing_db, 7, 8) is None

    file_target = tmp_path / "plain-file"
    file_target.write_text("x", encoding="utf-8")
    _remove_artifacts_tree(file_target)
    assert file_target.exists() is False


def test_restore_validation_and_swap_failure_preserve_current_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    _seed(settings)
    backup = create_backup(settings)
    assert settings.database_path is not None
    expected_db = settings.database_path.read_bytes()
    expected_files = (
        {
            path.relative_to(settings.artifacts_dir).as_posix(): path.read_bytes()
            for path in settings.artifacts_dir.rglob("*")
            if path.is_file()
        }
        if settings.artifacts_dir is not None
        else {}
    )

    with pytest.raises(PersistenceError, match="does not exist"):
        import asyncio

        asyncio.run(restore_backup_async(settings, tmp_path / "missing.zip"))
    unsupported = tmp_path / "backup.txt"
    unsupported.write_text("x", encoding="utf-8")
    with pytest.raises(PersistenceError, match="Unsupported backup file type"):
        asyncio.run(restore_backup_async(settings, unsupported))

    # Legacy future schema is rejected before touching current data.
    legacy_future = tmp_path / "future.sqlite3"
    source_db = sqlite3.connect(str(settings.database_path))
    target_db = sqlite3.connect(str(legacy_future))
    try:
        source_db.backup(target_db)
        target_db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) "
            "VALUES (10, 'future', '2026-01-01')"
        )
        target_db.commit()
    finally:
        target_db.close()
        source_db.close()
    with pytest.raises(PersistenceError, match="más nuevo"):
        verify_backup(legacy_future)
    with pytest.raises(PersistenceError, match="más nuevo"):
        asyncio.run(restore_backup_async(settings, legacy_future))
    assert settings.database_path.read_bytes() == expected_db

    # Simulate failure after artifacts were swapped and the old DB was moved.
    original_replace = backups_module.os.replace
    database_path = settings.database_path

    def fail_database_swap(src: object, dst: object) -> None:
        if Path(dst) == database_path and "restore-stage" in str(src):
            raise OSError("disk full")
        original_replace(src, dst)

    if settings.artifacts_dir is None:
        raise AssertionError("artifacts dir missing")
    settings.database_path.with_name(settings.database_path.name + "-wal").write_bytes(b"wal")
    settings.database_path.with_name(settings.database_path.name + "-shm").write_bytes(b"shm")
    monkeypatch.setattr(backups_module.os, "replace", fail_database_swap)
    with pytest.raises(PersistenceError, match="replace current data"):
        asyncio.run(restore_backup_async(settings, backup))
    monkeypatch.setattr(backups_module.os, "replace", original_replace)
    assert settings.database_path.read_bytes() == expected_db
    assert not (settings.data_dir / RESTORE_JOURNAL_NAME).exists()
    current_files = {
        path.relative_to(settings.artifacts_dir).as_posix(): path.read_bytes()
        for path in settings.artifacts_dir.rglob("*")
        if path.is_file()
    }
    assert current_files == expected_files


def test_restore_into_empty_installation_has_no_safety_backup(tmp_path: Path) -> None:
    import asyncio

    source_settings = _settings(tmp_path / "source")
    _seed(source_settings)
    backup = create_backup(source_settings)
    clean_settings = _settings(tmp_path / "clean")
    result = asyncio.run(restore_backup_async(clean_settings, backup))
    assert result.safety_backup is None
    assert result.kind == "full"
    assert clean_settings.database_path is not None and clean_settings.database_path.is_file()


def test_missing_artifacts_and_legacy_restore_oserror(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio

    settings = _settings(tmp_path)
    _seed(settings)
    assert settings.artifacts_dir is not None
    (settings.artifacts_dir / "prompts" / "extra.md").unlink()
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings)

    legacy = create_backup(settings, include_artifacts=False)
    original_copy = backups_module.shutil.copyfile

    def fail_copy(src: object, dst: object) -> None:
        raise OSError("copy failed")

    monkeypatch.setattr(backups_module.shutil, "copyfile", fail_copy)
    with pytest.raises(PersistenceError, match="Could not restore"):
        asyncio.run(restore_backup_async(settings, legacy))
    monkeypatch.setattr(backups_module.shutil, "copyfile", original_copy)


def test_restore_recovery_error_and_empty_state_branches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    data_dir = settings.data_dir
    journal = data_dir / RESTORE_JOURNAL_NAME
    journal.write_text("{bad json", encoding="utf-8")
    with pytest.raises(PersistenceError, match="recover"):
        recover_interrupted_restore(settings)
    journal.unlink()

    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    token = "a" * 32
    journal.write_text(
        json.dumps(
            {
                "format": RESTORE_JOURNAL_FORMAT,
                "version": RESTORE_JOURNAL_VERSION,
                "token": token,
                "had_database": False,
                "had_artifacts": False,
                "swapped_database": True,
                "swapped_artifacts": True,
            }
        ),
        encoding="utf-8",
    )
    settings.database_path.write_bytes(b"new")
    settings.artifacts_dir.mkdir(exist_ok=True)
    (settings.artifacts_dir / "new.txt").write_text("new", encoding="utf-8")
    assert recover_interrupted_restore(settings) is True
    assert settings.database_path.exists() is False
    assert settings.artifacts_dir.exists() is False
    assert journal.exists() is False

    # Recovery failure wraps OSError.
    token2 = "b" * 32
    old_artifacts = data_dir / f".restore-old-artifacts-{token2}"
    old_artifacts.mkdir()
    journal.write_text(
        json.dumps(
            {
                "format": RESTORE_JOURNAL_FORMAT,
                "version": RESTORE_JOURNAL_VERSION,
                "token": token2,
                "had_database": False,
                "had_artifacts": True,
                "swapped_database": False,
                "swapped_artifacts": True,
            }
        ),
        encoding="utf-8",
    )

    def fail_replace(src: object, dst: object) -> None:
        raise OSError("replace failed")

    monkeypatch.setattr(backups_module.os, "replace", fail_replace)
    with pytest.raises(PersistenceError, match="recover"):
        recover_interrupted_restore(settings)
    monkeypatch.undo()
    journal.unlink(missing_ok=True)
    _remove_artifacts_tree(old_artifacts)
    assert backups_module._has_current_state(settings) is False
    assert LATEST_SCHEMA_VERSION == 9
    assert settings.database_path is not None


@pytest.mark.asyncio
async def test_archive_encrypted_schema_mismatch_and_metadata_mismatch(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    await asyncio.to_thread(_seed, settings)
    stored = create_backup(settings)
    base = tmp_path / "valid.zip"
    base.write_bytes(stored.read_bytes())

    data = bytearray(base.read_bytes())
    index = 0
    while True:
        index = data.find(b"PK\x01\x02", index)
        if index < 0:
            break
        data[index + 8] |= 0x1
        index += 4
    encrypted = tmp_path / "encrypted.zip"
    encrypted.write_bytes(bytes(data))
    with pytest.raises(PersistenceError, match="Encrypted"):
        verify_backup(encrypted)

    def schema_mismatch(manifest: dict[str, object]) -> None:
        manifest["schema_version"] = 7
        database = manifest["database"]
        assert isinstance(database, dict)
        database["schema_version"] = 7

    archive = _manifest_archive(tmp_path, base, schema_mismatch, "schema-mismatch.zip")
    with pytest.raises(PersistenceError, match="schema 9 does not match manifest 7"):
        verify_backup(archive)

    def role_mismatch(manifest: dict[str, object]) -> None:
        artifacts = manifest["artifacts"]
        assert isinstance(artifacts, list)
        artifacts[0]["role"] = "current" if artifacts[0]["role"] == "version" else "version"

    archive = _manifest_archive(tmp_path, base, role_mismatch, "role-mismatch.zip")
    with pytest.raises(PersistenceError, match="metadata does not match"):
        verify_backup(archive)


@pytest.mark.asyncio
async def test_backup_private_guards_and_reserved_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await asyncio.to_thread(_seed, settings)
    stored = create_backup(settings)
    with zipfile.ZipFile(stored) as archive:
        manifest_info = archive.getinfo(MANIFEST_NAME)
        original_limit = backups_module.MAX_ARCHIVE_BYTES
        try:
            monkeypatch.setattr(backups_module, "MAX_ARCHIVE_BYTES", 1)
            with pytest.raises(PersistenceError, match="size limit"):
                _read_zip_member(archive, manifest_info)
        finally:
            monkeypatch.setattr(backups_module, "MAX_ARCHIVE_BYTES", original_limit)
            monkeypatch.undo()

        class BrokenArchive:
            def open(self, info: object, mode: object = "r") -> object:
                raise zipfile.BadZipFile("bad entry")

        with pytest.raises(PersistenceError, match="Corrupt backup entry"):
            _read_zip_member(BrokenArchive(), manifest_info)  # type: ignore[arg-type]

        class ShortHandle:
            def __enter__(self) -> ShortHandle:
                return self

            def __exit__(self, *args: object) -> bool:
                return False

            def read(self, size: int = -1) -> bytes:
                return b"" if self.done else self._first()

            done = False

            def _first(self) -> bytes:
                self.done = True
                return b"x"

        class ShortArchive:
            def open(self, info: object, mode: object = "r") -> ShortHandle:
                return ShortHandle()

        declared = zipfile.ZipInfo("x")
        declared.file_size = 5
        with pytest.raises(PersistenceError, match="size mismatch"):
            _read_zip_member(ShortArchive(), declared)  # type: ignore[arg-type]

    backups_dir = stored.parent
    (backups_dir / "pse-dir.zip").mkdir()
    (backups_dir / "pse-ignore.txt").write_text("x", encoding="utf-8")
    infos = list_backups(settings)
    assert all(item.path.name not in {"pse-dir.zip", "pse-ignore.txt"} for item in infos)

    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    original_resolve = Path.resolve

    def escaping_resolve(self: Path, strict: bool = False) -> Path:
        if self.name in {"link.txt", "escape.md"}:
            return outside / self.name
        return original_resolve(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", escaping_resolve)
    with pytest.raises(PersistenceError, match="escapes the restore directory"):
        _safe_destination(root, "artifacts/link.txt")
    with pytest.raises(backups_module._InconsistentSnapshot):
        _artifact_path(root, "escape.md")
    monkeypatch.undo()

    source = tmp_path / "source.sqlite3"
    source.write_bytes(b"db")
    target = tmp_path / "target.sqlite3"
    source.with_name(source.name + "-wal").write_bytes(b"wal")
    _move_database_with_sidecars(source, target)
    assert target.read_bytes() == b"db"
    assert target.with_name(target.name + "-wal").read_bytes() == b"wal"
    _move_database_with_sidecars(tmp_path / "missing.sqlite3", tmp_path / "other.sqlite3")


def test_backup_database_creation_and_schema_gap_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    with pytest.raises(PersistenceError, match="no database"):
        _create_database_backup_file(settings, tmp_path / "temp.sqlite3")

    assert settings.database_path is not None
    import asyncio

    async def prepare() -> None:
        database = await Database.connect(settings.database_path)  # type: ignore[arg-type]
        try:
            await apply_migrations(database)
            await database.execute("DELETE FROM schema_migrations WHERE version = 9")
            await database.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) "
                "VALUES (10, 'gap', '2026-01-01')"
            )
        finally:
            await database.close()

    asyncio.run(prepare())
    with pytest.raises(PersistenceError, match="gaps"):
        verify_backup(settings.database_path)

    settings2 = _settings(tmp_path / "no-schema")
    _seed(settings2)
    settings3 = _settings(tmp_path / "unreadable")
    _seed(settings3)
    monkeypatch.setattr(
        backups_module, "_sha256_file", lambda path: (_ for _ in ()).throw(OSError("denied"))
    )
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings3)
    monkeypatch.undo()

    original_validate = backups_module._validate_archive
    monkeypatch.setattr(
        backups_module,
        "_validate_archive",
        lambda *args, **kwargs: (_ for _ in ()).throw(PersistenceError("verify failed")),
    )
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings2)
    monkeypatch.setattr(backups_module, "_validate_archive", original_validate)


@pytest.mark.asyncio
async def test_recovery_invalid_journal_fields_and_empty_rollback(tmp_path: Path) -> None:
    import asyncio

    settings = _settings(tmp_path)
    settings.ensure_directories()
    journal = settings.data_dir / RESTORE_JOURNAL_NAME
    journal.write_text(
        json.dumps({"format": "wrong", "version": 1, "token": "a" * 32}), encoding="utf-8"
    )
    with pytest.raises(PersistenceError, match="invalid restore journal"):
        recover_interrupted_restore(settings)
    journal.write_text(
        json.dumps(
            {
                "format": RESTORE_JOURNAL_FORMAT,
                "version": RESTORE_JOURNAL_VERSION,
                "token": "zz",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(PersistenceError, match="invalid restore token"):
        recover_interrupted_restore(settings)
    journal.unlink()

    source_settings = _settings(tmp_path / "source")
    await asyncio.to_thread(_seed, source_settings)
    backup = create_backup(source_settings)
    fresh = _settings(tmp_path / "fresh")
    original_replace = backups_module.os.replace

    def fail_database_swap(src: object, dst: object) -> None:
        if Path(dst) == fresh.database_path and "restore-stage" in str(src):
            raise OSError("no space")
        original_replace(src, dst)

    backups_module.os.replace = fail_database_swap  # type: ignore[assignment]
    try:
        with pytest.raises(PersistenceError, match="replace current data"):
            await restore_backup_async(fresh, backup)
    finally:
        backups_module.os.replace = original_replace  # type: ignore[assignment]
    assert fresh.database_path is not None and fresh.database_path.exists() is False
    assert fresh.artifacts_dir is not None and fresh.artifacts_dir.exists() is False
    assert not (fresh.data_dir / RESTORE_JOURNAL_NAME).exists()


@pytest.mark.asyncio
async def test_artifact_expectations_integrity_and_foreign_key_guards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await asyncio.to_thread(_seed, settings)
    assert settings.database_path is not None
    original_integrity = backups_module._integrity
    monkeypatch.setattr(backups_module, "_integrity", lambda connection: "bad pages")
    with pytest.raises(PersistenceError, match="integrity_check"):
        _artifact_expectations(settings.database_path)
    monkeypatch.setattr(backups_module, "_integrity", original_integrity)

    fk_settings = _settings(tmp_path / "fk")
    fk_settings.ensure_directories()
    assert fk_settings.database_path is not None
    connection = sqlite3.connect(str(fk_settings.database_path))
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, "
            "description TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        for migration in migrations_module.MIGRATIONS:
            for statement in migration.statements:
                connection.execute(statement)
            connection.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) "
                "VALUES (?, ?, '2026-01-01')",
                (migration.version, migration.description),
            )
        connection.execute(
            "INSERT INTO artifacts (id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES ('a', 'missing-project', NULL, 'prompt', 'T', 'a.md', 1, "
            "'2026-01-01', '2026-01-01')"
        )
        connection.commit()
    finally:
        connection.close()
    with pytest.raises(PersistenceError, match="foreign_key_check"):
        _artifact_expectations(fk_settings.database_path)


@pytest.mark.asyncio
async def test_corrupt_artifact_member_and_snapshot_schema_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await asyncio.to_thread(_seed, settings)
    stored = create_backup(settings)
    original_open = zipfile.ZipFile.open

    def corrupt_open(
        self: zipfile.ZipFile, name: object, mode: str = "r", *args: object, **kwargs: object
    ) -> object:
        filename = name.filename if isinstance(name, zipfile.ZipInfo) else str(name)
        if filename.startswith("artifacts/"):
            raise zipfile.BadZipFile("corrupt member")
        return original_open(self, name, mode, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "open", corrupt_open)
    with pytest.raises(PersistenceError, match="Corrupt artifact"):
        verify_backup(stored)
    monkeypatch.setattr(zipfile.ZipFile, "open", original_open)

    settings2 = _settings(tmp_path / "snapshot")
    await asyncio.to_thread(_seed, settings2)
    snapshot = tmp_path / "snapshot.sqlite3"
    _create_database_backup_file(settings2, snapshot)
    monkeypatch.setattr(
        backups_module, "_database_snapshot", lambda settings_arg, snapshot_dir: snapshot
    )
    monkeypatch.setattr(backups_module, "_schema_version", lambda connection: 0)
    with pytest.raises(backups_module._InconsistentSnapshot, match="no schema"):
        backups_module._build_full_archive(settings2, tmp_path / "out.zip")
    monkeypatch.undo()

    original_zip = backups_module.zipfile.ZipFile

    class FailWriteZip:
        def __init__(self, file: object, mode: str = "r", *args: object, **kwargs: object) -> None:
            if mode == "w":
                raise zipfile.BadZipFile("write failed")
            self._inner = original_zip(file, mode, *args, **kwargs)

        def __enter__(self) -> object:
            return self._inner.__enter__()

        def __exit__(self, *args: object) -> object:
            return self._inner.__exit__(*args)

    monkeypatch.setattr(backups_module.zipfile, "ZipFile", FailWriteZip)
    with pytest.raises(PersistenceError, match="instantánea coherente"):
        create_backup(settings2)
