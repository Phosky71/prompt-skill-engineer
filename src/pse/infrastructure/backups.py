"""Consistent PSE backups including SQLite data and artifact files.

A ``.zip`` backup contains:

* ``database/pse.sqlite3``: an online SQLite backup taken at one point in time;
* ``artifacts/...``: current files and immutable version snapshots referenced
  by that database snapshot;
* ``manifest.json``: format and schema versions, sizes, SHA-256 hashes and the
  hashes registered in the database for cross-checking.

Consistency is verified: if the files on disk do not match the database
snapshot (for example because a concurrent writer changed them), the backup is
retried a bounded number of times and finally refused instead of producing a
falsely complete archive. Legacy ``.sqlite3`` backups (database only) remain
supported for restore, with an explicit warning.

Restore validates the manifest, archive paths, limits, hashes, SQLite integrity
and artifact/database consistency before touching current data. It creates a
complete pre-restore backup, swaps state through a recovery journal and
reconciles the artifact store afterwards.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import time
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pse.domain.errors import PersistenceError
from pse.infrastructure.database.migrations import LATEST_SCHEMA_VERSION
from pse.infrastructure.permissions import restrict_directory, restrict_file
from pse.infrastructure.settings import Settings

logger = logging.getLogger(__name__)

BACKUP_DIRECTORY = "backups"
BACKUP_PREFIX = "pse-"
LEGACY_SUFFIX = ".sqlite3"
ARCHIVE_SUFFIX = ".zip"
BACKUP_FORMAT = "pse-backup"
BACKUP_FORMAT_VERSION = 1
DATABASE_ARCHIVE_PATH = "database/pse.sqlite3"
MANIFEST_NAME = "manifest.json"
RESTORE_JOURNAL_NAME = ".restore-journal.json"
RESTORE_JOURNAL_FORMAT = "pse-restore-journal"
RESTORE_JOURNAL_VERSION = 1

MAX_MANIFEST_BYTES = 5_000_000
MAX_ARCHIVE_ENTRIES = 20_000
MAX_ARCHIVE_BYTES = 2_000_000_000
CONSISTENCY_RETRIES = 3
CONSISTENCY_RETRY_DELAY_SECONDS = 0.05

_SQLITE_SIDECARS = ("-wal", "-shm")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RESERVED_WINDOWS_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}
_BACKUP_KINDS = Literal["full", "db-only"]


class _InconsistentSnapshot(Exception):
    """Internal signal: database snapshot and artifact files do not match."""


@dataclass(frozen=True, slots=True)
class BackupInfo:
    path: Path
    created_at: datetime
    size_bytes: int
    kind: Literal["full", "db-only", "unknown"] = "unknown"
    legacy: bool = False
    app_version: str | None = None
    schema_version: int | None = None


class ManifestDatabase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    size_bytes: int = Field(ge=0)
    sha256: str
    schema_version: int = Field(ge=1)


class ManifestArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str
    size_bytes: int = Field(ge=0)
    sha256: str
    registered_hash: str
    role: Literal["current", "version"]
    artifact_id: str
    version_number: int = Field(ge=1)


class BackupManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format: Literal["pse-backup"] = "pse-backup"
    format_version: int
    app_version: str
    schema_version: int = Field(ge=1)
    created_at: str
    kind: Literal["full", "db-only"]
    database: ManifestDatabase
    artifacts: tuple[ManifestArtifact, ...] = ()


@dataclass(frozen=True, slots=True)
class ValidatedArchive:
    manifest: BackupManifest
    database_file: Path


@dataclass(frozen=True, slots=True)
class RestoreResult:
    database: Path
    safety_backup: Path | None
    kind: Literal["full", "db-only", "legacy-db-only"]
    warnings: tuple[str, ...]
    migrated_from: int | None = None


@dataclass(frozen=True, slots=True)
class _ArtifactRow:
    path: str
    role: Literal["current", "version"]
    artifact_id: str
    version_number: int
    size_bytes: int
    registered_hash: str


def backup_directory(settings: Settings) -> Path:
    return settings.data_dir / BACKUP_DIRECTORY


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def _connect(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    if read_only:
        connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    else:
        connection = sqlite3.connect(str(path), timeout=10.0)
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.row_factory = sqlite3.Row
    return connection


def _integrity(connection: sqlite3.Connection) -> str:
    row = connection.execute("PRAGMA integrity_check").fetchone()
    return str(row[0]) if row else "no result"


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _schema_version(connection: sqlite3.Connection) -> int:
    table = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
    ).fetchone()
    if table is None:
        return 0
    rows = connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
    versions = [int(row[0]) for row in rows]
    if versions != list(range(1, len(versions) + 1)):
        raise PersistenceError(
            f"schema_migrations contains gaps or unexpected versions: {versions}"
        )
    return versions[-1] if versions else 0


def _verify_sqlite_file(path: Path) -> int:
    if not path.is_file():
        raise PersistenceError(f"Backup file does not exist: {path}")
    try:
        connection = _connect(path, read_only=True)
    except sqlite3.Error as exc:
        raise PersistenceError(f"Backup cannot be opened: {path}: {exc}") from exc
    try:
        result = _integrity(connection)
        foreign = connection.execute("PRAGMA foreign_key_check").fetchall()
        schema = _schema_version(connection)
    except sqlite3.Error as exc:
        raise PersistenceError(f"Backup is not a valid SQLite database: {path}: {exc}") from exc
    finally:
        connection.close()
    if result != "ok":
        raise PersistenceError(f"Backup failed the integrity check: {path}: {result}")
    if foreign:
        raise PersistenceError(f"Backup failed the foreign key check: {path}")
    if schema < 1:
        raise PersistenceError(f"Backup database has no PSE schema: {path}")
    return schema


def _normalise_manifest(manifest: BackupManifest) -> BackupManifest:
    for value in (
        manifest.database.sha256,
        *(artifact.sha256 for artifact in manifest.artifacts),
        *(artifact.registered_hash for artifact in manifest.artifacts),
    ):
        if not _SHA256_RE.fullmatch(value):
            raise PersistenceError(f"Backup manifest contains an invalid SHA-256 value: {value!r}")
    if manifest.database.path != DATABASE_ARCHIVE_PATH:
        raise PersistenceError("Backup manifest points to an unexpected database path")
    if manifest.schema_version != manifest.database.schema_version:
        raise PersistenceError("Backup manifest schema versions do not match")
    try:
        datetime.fromisoformat(manifest.created_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise PersistenceError("Backup manifest has an invalid creation date") from exc
    if manifest.kind == "db-only" and manifest.artifacts:
        raise PersistenceError("A db-only backup cannot contain artifact entries")
    seen: set[str] = set()
    for artifact in manifest.artifacts:
        if artifact.path in seen:
            raise PersistenceError(f"Duplicate artifact path in backup manifest: {artifact.path}")
        seen.add(artifact.path)
        _validate_archive_name(artifact.path)
        if not artifact.path.startswith("artifacts/"):
            raise PersistenceError(f"Unexpected artifact path in manifest: {artifact.path}")
        if artifact.sha256 != artifact.registered_hash:
            raise PersistenceError(
                f"Artifact hash does not match the registered hash: {artifact.path}"
            )
    return manifest


def _validate_archive_name(name: str) -> str:
    if not name or "\x00" in name or "\\" in name:
        raise PersistenceError(f"Unsafe path inside backup: {name!r}")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise PersistenceError(f"Absolute path inside backup: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts:
        raise PersistenceError(f"Invalid path inside backup: {name!r}")
    for part in path.parts:
        if part in ("", ".", ".."):
            raise PersistenceError(f"Path traversal inside backup: {name!r}")
        if part.endswith((" ", ".")):
            raise PersistenceError(f"Unsafe path component inside backup: {name!r}")
        if ":" in part:
            raise PersistenceError(f"Drive or stream component inside backup: {name!r}")
        base = part.split(".", 1)[0].upper()
        if base in _RESERVED_WINDOWS_NAMES:
            raise PersistenceError(f"Reserved Windows name inside backup: {name!r}")
    return path.as_posix()


def _read_zip_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    limit = min(info.file_size, MAX_ARCHIVE_BYTES)
    if info.file_size > MAX_ARCHIVE_BYTES:
        raise PersistenceError(f"Backup entry exceeds the size limit: {info.filename}")
    chunks: list[bytes] = []
    total = 0
    try:
        with archive.open(info, "r") as handle:
            while chunk := handle.read(1024 * 1024):
                total += len(chunk)
                if total > limit:
                    raise PersistenceError(f"Backup entry is larger than declared: {info.filename}")
                chunks.append(chunk)
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        raise PersistenceError(f"Corrupt backup entry {info.filename}: {exc}") from exc
    if total != info.file_size:
        raise PersistenceError(f"Backup entry size mismatch: {info.filename}")
    return b"".join(chunks)


def _safe_destination(root: Path, arcname: str) -> Path:
    relative = PurePosixPath(_validate_archive_name(arcname))
    target = (root / Path(*relative.parts)).resolve(strict=False)
    resolved_root = root.resolve()
    if target == resolved_root or not target.is_relative_to(resolved_root):
        raise PersistenceError(f"Path escapes the restore directory: {arcname}")
    return target


def _validate_manifest(data: object) -> BackupManifest:
    try:
        manifest = BackupManifest.model_validate(data)
    except ValidationError as exc:
        raise PersistenceError(f"Invalid backup manifest: {exc.errors(include_url=False)}") from exc
    if manifest.format_version != BACKUP_FORMAT_VERSION:
        raise PersistenceError(
            f"Unsupported backup format version: {manifest.format_version} "
            f"(expected {BACKUP_FORMAT_VERSION})"
        )
    return _normalise_manifest(manifest)


def _artifact_expectations(database_file: Path) -> dict[str, _ArtifactRow]:
    connection = _connect(database_file, read_only=True)
    try:
        integrity = _integrity(connection)
        if integrity != "ok":
            raise PersistenceError(f"Backup database failed integrity_check: {integrity}")
        foreign = connection.execute("PRAGMA foreign_key_check").fetchall()
        if foreign:
            raise PersistenceError("Backup database failed foreign_key_check")
        current_rows = connection.execute(
            "SELECT a.id, a.relative_path, a.current_version, v.content_hash, v.size_bytes "
            "FROM artifacts a LEFT JOIN artifact_versions v "
            "ON v.artifact_id = a.id AND v.version_number = a.current_version"
        ).fetchall()
        versions = connection.execute(
            "SELECT artifact_id, version_number, relative_path, content_hash, size_bytes "
            "FROM artifact_versions"
        ).fetchall()
    except sqlite3.Error as exc:
        raise PersistenceError(f"Could not inspect backup database: {exc}") from exc
    finally:
        connection.close()
    expected: dict[str, _ArtifactRow] = {}
    for row in current_rows:
        if row["content_hash"] is None:
            raise PersistenceError(
                f"Artifact {row['id']} points to a missing current version in the backup"
            )
        relative = _validate_relative_artifact_path(str(row["relative_path"]))
        path = f"artifacts/{relative}"
        expected[path] = _ArtifactRow(
            path=path,
            role="current",
            artifact_id=str(row["id"]),
            version_number=int(row["current_version"]),
            size_bytes=int(row["size_bytes"]),
            registered_hash=str(row["content_hash"]),
        )
    for row in versions:
        relative = _validate_relative_artifact_path(str(row["relative_path"]))
        path = f"artifacts/{relative}"
        if path in expected:
            raise PersistenceError(f"Duplicate artifact path in database: {path}")
        expected[path] = _ArtifactRow(
            path=path,
            role="version",
            artifact_id=str(row["artifact_id"]),
            version_number=int(row["version_number"]),
            size_bytes=int(row["size_bytes"]),
            registered_hash=str(row["content_hash"]),
        )
    return expected


def _validate_relative_artifact_path(relative: str) -> str:
    if not relative or "\\" in relative:
        raise PersistenceError(f"Unsafe artifact path in database: {relative!r}")
    validated = _validate_archive_name(relative)
    if validated.startswith(".pse/pending/") or validated.startswith(".pse/tmp/"):
        raise PersistenceError(f"Transient artifact path in database: {relative!r}")
    return validated


def _validate_archive(path: Path, *, destination: Path | None = None) -> ValidatedArchive:
    try:
        archive_file = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise PersistenceError(f"Backup is not a valid ZIP archive: {path}: {exc}") from exc
    with archive_file as archive:
        infos = archive.infolist()
        if not infos:
            raise PersistenceError("Backup archive is empty")
        if len(infos) > MAX_ARCHIVE_ENTRIES:
            raise PersistenceError("Backup archive contains too many entries")
        by_name: dict[str, zipfile.ZipInfo] = {}
        declared_total = 0
        for info in infos:
            name = _validate_archive_name(info.filename)
            if info.is_dir():
                raise PersistenceError(f"Directory entries are not allowed in backups: {name}")
            if info.flag_bits & 0x1:
                raise PersistenceError(f"Encrypted backup entries are not supported: {name}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise PersistenceError(f"Symlink entry inside backup: {name}")
            if mode not in (0, stat.S_IFREG):
                raise PersistenceError(f"Unsupported entry type inside backup: {name}")
            if name in by_name:
                raise PersistenceError(f"Duplicate entry inside backup: {name}")
            declared_total += info.file_size
            if declared_total > MAX_ARCHIVE_BYTES:
                raise PersistenceError("Backup archive exceeds the uncompressed size limit")
            by_name[name] = info
        if MANIFEST_NAME not in by_name:
            raise PersistenceError("Backup archive has no manifest.json")
        manifest_info = by_name[MANIFEST_NAME]
        if manifest_info.file_size > MAX_MANIFEST_BYTES:
            raise PersistenceError("Backup manifest is too large")
        try:
            payload = json.loads(_read_zip_member(archive, manifest_info).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PersistenceError(f"Backup manifest is not valid JSON: {exc}") from exc
        manifest = _validate_manifest(payload)
        if manifest.schema_version > LATEST_SCHEMA_VERSION:
            raise PersistenceError(
                "El respaldo proviene de un esquema más nuevo que esta aplicación "
                f"({manifest.schema_version} > {LATEST_SCHEMA_VERSION}). No se ha modificado nada."
            )
        expected_names = {MANIFEST_NAME, DATABASE_ARCHIVE_PATH} | {
            artifact.path for artifact in manifest.artifacts
        }
        if set(by_name) != expected_names:
            unexpected = sorted(set(by_name) - expected_names)
            missing = sorted(expected_names - set(by_name))
            raise PersistenceError(
                f"Backup archive entries do not match the manifest (unexpected={unexpected[:3]}, "
                f"missing={missing[:3]})"
            )
        workdir: tempfile.TemporaryDirectory[str] | None = None
        if destination is None:
            workdir = tempfile.TemporaryDirectory(prefix="pse-verify-")
            extract_root = Path(workdir.name)
        else:
            extract_root = destination
            extract_root.mkdir(parents=True, exist_ok=True)
        try:
            database_target = _safe_destination(extract_root, DATABASE_ARCHIVE_PATH)
            database_target.parent.mkdir(parents=True, exist_ok=True)
            database_info = by_name[DATABASE_ARCHIVE_PATH]
            database_bytes = _read_zip_member(archive, database_info)
            if len(database_bytes) != manifest.database.size_bytes:
                raise PersistenceError("Backup database size does not match the manifest")
            if hashlib.sha256(database_bytes).hexdigest() != manifest.database.sha256:
                raise PersistenceError("Backup database hash does not match the manifest")
            database_target.write_bytes(database_bytes)
            restrict_file(database_target)

            for artifact in manifest.artifacts:
                info = by_name[artifact.path]
                target = _safe_destination(extract_root, artifact.path)
                if destination is not None:
                    target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                size = 0
                try:
                    with archive.open(info, "r") as handle:
                        output = target.open("wb") if destination is not None else None
                        try:
                            while chunk := handle.read(1024 * 1024):
                                size += len(chunk)
                                if size > artifact.size_bytes or size > MAX_ARCHIVE_BYTES:
                                    raise PersistenceError(
                                        f"Artifact is larger than declared: {artifact.path}"
                                    )
                                digest.update(chunk)
                                if output is not None:
                                    output.write(chunk)
                        finally:
                            if output is not None:
                                output.close()
                except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
                    raise PersistenceError(
                        f"Corrupt artifact in backup {artifact.path}: {exc}"
                    ) from exc
                if size != artifact.size_bytes or size != info.file_size:
                    raise PersistenceError(f"Artifact size mismatch: {artifact.path}")
                if digest.hexdigest() != artifact.sha256:
                    raise PersistenceError(f"Artifact hash mismatch: {artifact.path}")
                if destination is not None:
                    restrict_file(target)

            schema = _verify_sqlite_file(database_target)
            if schema != manifest.schema_version:
                raise PersistenceError(
                    f"Backup database schema {schema} does not match manifest "
                    f"{manifest.schema_version}"
                )
            if manifest.kind == "full":
                expected = _artifact_expectations(database_target)
                manifest_rows = {
                    artifact.path: _ArtifactRow(
                        path=artifact.path,
                        role=artifact.role,
                        artifact_id=artifact.artifact_id,
                        version_number=artifact.version_number,
                        size_bytes=artifact.size_bytes,
                        registered_hash=artifact.registered_hash,
                    )
                    for artifact in manifest.artifacts
                }
                if set(expected) != set(manifest_rows):
                    missing = sorted(set(expected) - set(manifest_rows))
                    extra = sorted(set(manifest_rows) - set(expected))
                    raise PersistenceError(
                        "Backup artifacts do not match the database "
                        f"(missing={missing[:3]}, extra={extra[:3]})"
                    )
                for path_key, row in expected.items():
                    other = manifest_rows[path_key]
                    if row != other:
                        raise PersistenceError(
                            f"Backup artifact metadata does not match the database: {path_key}"
                        )
            return ValidatedArchive(manifest=manifest, database_file=database_target)
        finally:
            if workdir is not None:
                workdir.cleanup()


def verify_backup(path: Path) -> None:
    """Validate a full ZIP backup or a legacy DB-only SQLite backup."""
    if path.suffix == ARCHIVE_SUFFIX:
        _validate_archive(path)
        return
    schema = _verify_sqlite_file(path)
    if schema > LATEST_SCHEMA_VERSION:
        raise PersistenceError(
            "El respaldo proviene de un esquema más nuevo que esta aplicación "
            f"({schema} > {LATEST_SCHEMA_VERSION}). No se ha modificado nada."
        )


def _inspect_zip_info(path: Path, stat_result: os.stat_result) -> BackupInfo:
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo(MANIFEST_NAME)
            if info.file_size > MAX_MANIFEST_BYTES:
                raise ValueError("manifest too large")
            manifest = _validate_manifest(json.loads(archive.read(info).decode("utf-8")))
        created_at = datetime.fromisoformat(manifest.created_at.replace("Z", "+00:00"))
        return BackupInfo(
            path=path,
            created_at=created_at,
            size_bytes=stat_result.st_size,
            kind=manifest.kind,
            legacy=False,
            app_version=manifest.app_version,
            schema_version=manifest.schema_version,
        )
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, PersistenceError, ValidationError):
        return BackupInfo(
            path=path,
            created_at=datetime.fromtimestamp(stat_result.st_mtime, tz=UTC),
            size_bytes=stat_result.st_size,
            kind="unknown",
            legacy=False,
        )


def list_backups(settings: Settings) -> tuple[BackupInfo, ...]:
    directory = backup_directory(settings)
    if not directory.is_dir():
        return ()
    items: list[BackupInfo] = []
    try:
        candidates = sorted(directory.glob(f"{BACKUP_PREFIX}*"))
    except OSError:
        return ()
    for path in candidates:
        try:
            if not path.is_file() or path.is_symlink():
                continue
            stat_result = path.stat()
        except OSError:
            continue
        if path.suffix not in (LEGACY_SUFFIX, ARCHIVE_SUFFIX):
            continue
        if path.suffix == ARCHIVE_SUFFIX:
            items.append(_inspect_zip_info(path, stat_result))
        else:
            created_at = datetime.fromtimestamp(stat_result.st_mtime, tz=UTC)
            items.append(
                BackupInfo(
                    path=path,
                    created_at=created_at,
                    size_bytes=stat_result.st_size,
                    kind="db-only",
                    legacy=True,
                )
            )
    items.sort(key=lambda item: item.path.name)
    return tuple(items)


def rotate_backups(settings: Settings, *, protect: set[Path] | None = None) -> int:
    """Keep the newest ``backup_keep`` backups and return how many were removed."""
    protected = {path.resolve() for path in (protect or set())}
    items = [item for item in list_backups(settings) if item.path.resolve() not in protected]
    total = len(list_backups(settings))
    excess = total - settings.backup_keep
    removed = 0
    if excess <= 0:
        return 0
    for item in items:
        if removed >= excess:
            break
        try:
            item.path.unlink()
        except OSError as exc:
            logger.warning("Could not remove old backup %s: %s", item.path, exc)
            continue
        removed += 1
    return removed


def _safe_reason(reason: str) -> str:
    return (
        "".join(
            character for character in reason.lower() if character.isalnum() or character == "-"
        )[:40]
        or "manual"
    )


def _backup_target(settings: Settings, reason: str, *, suffix: str) -> tuple[Path, Path]:
    directory = backup_directory(settings)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PersistenceError(f"Could not create the backup directory {directory}: {exc}") from exc
    restrict_directory(directory)
    target = directory / f"{BACKUP_PREFIX}{_timestamp()}-{_safe_reason(reason)}{suffix}"
    temporary = target.with_name(f"{target.name}.tmp")
    temporary.unlink(missing_ok=True)
    return target, temporary


def _create_database_backup_file(settings: Settings, temporary: Path) -> None:
    source = settings.database_path
    assert source is not None
    if not source.is_file() or source.stat().st_size == 0:
        raise PersistenceError("There is no database to back up yet")
    try:
        source_connection = _connect(source)
        target_connection = sqlite3.connect(str(temporary))
        try:
            source_connection.backup(target_connection)
            target_connection.execute("PRAGMA journal_mode = DELETE")
        finally:
            target_connection.close()
            source_connection.close()
        verify_backup(temporary)
    except (OSError, sqlite3.Error, PersistenceError) as exc:
        temporary.unlink(missing_ok=True)
        raise PersistenceError(f"Could not create a database backup: {exc}") from exc


def _database_snapshot(settings: Settings, snapshot_dir: Path) -> Path:
    """Take the online SQLite snapshot used by both full and DB-only backups."""
    snapshot = snapshot_dir / "pse.sqlite3"
    _create_database_backup_file(settings, snapshot)
    restrict_file(snapshot)
    return snapshot


def _artifact_root(settings: Settings) -> Path:
    assert settings.artifacts_dir is not None
    return settings.artifacts_dir.resolve()


def _artifact_path(root: Path, relative: str) -> Path:
    validated = _validate_relative_artifact_path(relative)
    candidate = (root / Path(*PurePosixPath(validated).parts)).resolve(strict=False)
    if candidate == root or not candidate.is_relative_to(root):
        raise _InconsistentSnapshot(f"Artifact path escapes the root: {relative}")
    return candidate


def _build_full_archive(settings: Settings, temporary_zip: Path) -> BackupManifest:
    directory = temporary_zip.parent
    snapshot_dir = Path(tempfile.mkdtemp(prefix=".pse-snapshot-", dir=directory))
    restrict_directory(snapshot_dir)
    try:
        database_snapshot = _database_snapshot(settings, snapshot_dir)
        # Test hook point: concurrent writes may modify files after this call.
        schema_snapshot: int
        expected: dict[str, _ArtifactRow]
        try:
            connection = _connect(database_snapshot, read_only=True)
            try:
                schema_snapshot = _schema_version(connection)
            finally:
                connection.close()
            expected = _artifact_expectations(database_snapshot)
        except PersistenceError as exc:
            raise _InconsistentSnapshot(str(exc)) from exc
        if schema_snapshot < 1:
            raise _InconsistentSnapshot("snapshot has no schema")
        root = _artifact_root(settings)
        artifact_entries: list[ManifestArtifact] = []
        source_files: list[tuple[str, Path]] = []
        for path_key in sorted(expected):
            row = expected[path_key]
            relative = path_key.removeprefix("artifacts/")
            candidate = _artifact_path(root, relative)
            if not candidate.is_file():
                raise _InconsistentSnapshot(f"Artifact file is missing: {relative}")
            try:
                sha256, size = _sha256_file(candidate)
            except OSError as exc:
                raise _InconsistentSnapshot(
                    f"Artifact file is unreadable: {relative}: {exc}"
                ) from exc
            if size != row.size_bytes or sha256 != row.registered_hash:
                raise _InconsistentSnapshot(
                    f"Artifact file does not match the database snapshot: {relative}"
                )
            artifact_entries.append(
                ManifestArtifact(
                    path=path_key,
                    size_bytes=size,
                    sha256=sha256,
                    registered_hash=row.registered_hash,
                    role=row.role,
                    artifact_id=row.artifact_id,
                    version_number=row.version_number,
                )
            )
            source_files.append((path_key, candidate))
        database_hash, database_size = _sha256_file(database_snapshot)
        manifest = BackupManifest(
            format_version=BACKUP_FORMAT_VERSION,
            app_version=_app_version(),
            schema_version=schema_snapshot,
            created_at=datetime.now(UTC).isoformat(),
            kind="full",
            database=ManifestDatabase(
                path=DATABASE_ARCHIVE_PATH,
                size_bytes=database_size,
                sha256=database_hash,
                schema_version=schema_snapshot,
            ),
            artifacts=tuple(artifact_entries),
        )
        manifest = _normalise_manifest(manifest)
        try:
            with zipfile.ZipFile(
                temporary_zip, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True
            ) as archive:
                archive.write(database_snapshot, DATABASE_ARCHIVE_PATH)
                for path_key, candidate in source_files:
                    archive.write(candidate, path_key)
                archive.writestr(MANIFEST_NAME, manifest.model_dump_json(indent=2))
        except (OSError, zipfile.BadZipFile) as exc:
            raise _InconsistentSnapshot(f"Could not write backup archive: {exc}") from exc
        try:
            _validate_archive(temporary_zip)
        except PersistenceError as exc:
            raise _InconsistentSnapshot(f"Backup archive failed verification: {exc}") from exc
        return manifest
    finally:
        shutil.rmtree(snapshot_dir, ignore_errors=True)


def _app_version() -> str:
    from pse import __version__

    return __version__


def _finish_backup(
    settings: Settings, target: Path, temporary: Path, *, protect: Path | None = None
) -> int:
    try:
        os.replace(temporary, target)
        restrict_file(target)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise PersistenceError(f"Could not publish backup {target}: {exc}") from exc
    protected = {protect} if protect is not None else None
    removed = rotate_backups(settings, protect=protected)
    logger.info("Backup created path=%s rotated=%s", target, removed)
    return removed


def create_backup(
    settings: Settings,
    *,
    reason: str = "manual",
    include_artifacts: bool = True,
    _protect: Path | None = None,
) -> Path:
    """Create a verified backup: full ZIP by default, partial legacy DB-only if requested."""
    source = settings.database_path
    assert source is not None
    if not source.is_file() or source.stat().st_size == 0:
        raise PersistenceError("There is no database to back up yet")
    suffix = ARCHIVE_SUFFIX if include_artifacts else LEGACY_SUFFIX
    target, temporary = _backup_target(settings, reason, suffix=suffix)
    if not include_artifacts:
        _create_database_backup_file(settings, temporary)
        _finish_backup(settings, target, temporary, protect=_protect)
        return target

    last_error: Exception | None = None
    for attempt in range(1, CONSISTENCY_RETRIES + 1):
        temporary.unlink(missing_ok=True)
        try:
            _build_full_archive(settings, temporary)
        except _InconsistentSnapshot as exc:
            last_error = exc
            temporary.unlink(missing_ok=True)
            logger.warning(
                "Backup snapshot attempt %s/%s was inconsistent: %s",
                attempt,
                CONSISTENCY_RETRIES,
                exc,
            )
            if attempt < CONSISTENCY_RETRIES:
                time.sleep(CONSISTENCY_RETRY_DELAY_SECONDS)
            continue
        except PersistenceError:
            temporary.unlink(missing_ok=True)
            raise
        try:
            _finish_backup(settings, target, temporary, protect=_protect)
        except PersistenceError:
            temporary.unlink(missing_ok=True)
            raise
        return target
    temporary.unlink(missing_ok=True)
    raise PersistenceError(
        "No se pudo obtener una instantánea coherente entre la base de datos y los artefactos; "
        f"no se creó ningún respaldo ({last_error})"
    )


def pre_migration_backup(
    settings: Settings, current_version: int, latest_version: int
) -> Path | None:
    """Database-only backup before migrations (migrations never modify artifact files)."""
    if not settings.backup_before_migration:
        return None
    if current_version <= 0 or current_version >= latest_version:
        return None
    assert settings.database_path is not None
    if not settings.database_path.is_file() or settings.database_path.stat().st_size == 0:
        return None
    return create_backup(
        settings,
        reason=f"pre-migration-v{current_version}",
        include_artifacts=False,
    )


def _journal_path(settings: Settings) -> Path:
    return settings.data_dir / RESTORE_JOURNAL_NAME


def _remove_artifacts_tree(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink(missing_ok=True)


def _move_database_with_sidecars(source: Path, target: Path) -> None:
    if not source.exists():
        return
    os.replace(source, target)
    for suffix in _SQLITE_SIDECARS:
        sidecar = source.with_name(source.name + suffix)
        if sidecar.exists():
            os.replace(sidecar, target.with_name(target.name + suffix))


def _remove_database_with_sidecars(path: Path) -> None:
    path.unlink(missing_ok=True)
    for suffix in _SQLITE_SIDECARS:
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def _write_journal(settings: Settings, payload: dict[str, object]) -> Path:
    path = _journal_path(settings)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    restrict_file(temporary)
    os.replace(temporary, path)
    restrict_file(path)
    return path


def recover_interrupted_restore(settings: Settings) -> bool:
    """Roll back a restore interrupted between filesystem swaps. Returns True if recovered."""
    path = _journal_path(settings)
    if not path.is_file():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.get("format") != RESTORE_JOURNAL_FORMAT
            or payload.get("version") != RESTORE_JOURNAL_VERSION
        ):
            raise ValueError("invalid restore journal")
        token = str(payload["token"])
        if not re.fullmatch(r"[0-9a-f]{32}", token):
            raise ValueError("invalid restore token")
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        raise PersistenceError(f"Could not recover the interrupted restore: {exc}") from exc
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    data_dir = settings.data_dir
    old_db = data_dir / f".restore-old-db-{token}"
    old_artifacts = data_dir / f".restore-old-artifacts-{token}"
    stage_dir = data_dir / f".restore-stage-{token}"
    database = settings.database_path
    artifacts = settings.artifacts_dir
    try:
        if old_artifacts.exists():
            _remove_artifacts_tree(artifacts)
            os.replace(old_artifacts, artifacts)
        elif bool(payload.get("swapped_artifacts")) and not bool(payload.get("had_artifacts")):
            _remove_artifacts_tree(artifacts)
        if old_db.exists():
            _remove_database_with_sidecars(database)
            _move_database_with_sidecars(old_db, database)
        elif bool(payload.get("swapped_database")) and not bool(payload.get("had_database")):
            _remove_database_with_sidecars(database)
        _remove_artifacts_tree(stage_dir)
        old_db.unlink(missing_ok=True)
        for suffix in _SQLITE_SIDECARS:
            old_db.with_name(old_db.name + suffix).unlink(missing_ok=True)
        _remove_artifacts_tree(old_artifacts)
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise PersistenceError(f"Could not recover the interrupted restore: {exc}") from exc
    logger.warning("Interrupted restore recovered (token=%s)", token)
    return True


def _swap_state(
    settings: Settings,
    *,
    staged_database: Path,
    staged_artifacts: Path | None,
    token: str,
    protect: Path | None,
) -> None:
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    data_dir = settings.data_dir
    database = settings.database_path
    artifacts = settings.artifacts_dir
    old_db = data_dir / f".restore-old-db-{token}"
    old_artifacts = data_dir / f".restore-old-artifacts-{token}"
    had_db = database.exists()
    had_artifacts = artifacts.exists()
    journal_payload: dict[str, object] = {
        "format": RESTORE_JOURNAL_FORMAT,
        "version": RESTORE_JOURNAL_VERSION,
        "token": token,
        "had_database": had_db,
        "had_artifacts": had_artifacts,
        "swapped_artifacts": False,
        "swapped_database": False,
    }
    journal = _write_journal(settings, journal_payload)
    swapped_artifacts = False
    swapped_database = False
    try:
        if staged_artifacts is not None:
            if had_artifacts:
                os.replace(artifacts, old_artifacts)
            journal_payload["swapped_artifacts"] = True
            swapped_artifacts = True
            # Update journal before moving the staged tree to narrow the crash window.
            _write_journal(settings, journal_payload)
            os.replace(staged_artifacts, artifacts)
            restrict_directory(artifacts)
        if had_db:
            _move_database_with_sidecars(database, old_db)
        journal_payload["swapped_database"] = True
        swapped_database = True
        _write_journal(settings, journal_payload)
        os.replace(staged_database, database)
        restrict_file(database)
    except BaseException as exc:
        try:
            if swapped_database:
                if old_db.exists():
                    _remove_database_with_sidecars(database)
                    _move_database_with_sidecars(old_db, database)
                elif not had_db:
                    _remove_database_with_sidecars(database)
            if swapped_artifacts:
                if old_artifacts.exists():
                    _remove_artifacts_tree(artifacts)
                    os.replace(old_artifacts, artifacts)
                elif not had_artifacts:
                    _remove_artifacts_tree(artifacts)
            old_db.unlink(missing_ok=True)
            for suffix in _SQLITE_SIDECARS:
                old_db.with_name(old_db.name + suffix).unlink(missing_ok=True)
            _remove_artifacts_tree(old_artifacts)
            journal.unlink(missing_ok=True)
        except OSError:
            logger.exception("Restore rollback failed; a recovery journal was retained")
        if isinstance(exc, PersistenceError):
            raise
        if isinstance(exc, Exception):
            raise PersistenceError(f"Could not replace current data during restore: {exc}") from exc
        raise
    journal.unlink(missing_ok=True)
    old_db.unlink(missing_ok=True)
    for suffix in _SQLITE_SIDECARS:
        old_db.with_name(old_db.name + suffix).unlink(missing_ok=True)
    _remove_artifacts_tree(old_artifacts)
    protected = {protect.resolve()} if protect is not None else None
    if protected:
        rotate_backups(settings, protect=protected)


def _has_current_state(settings: Settings) -> bool:
    assert settings.database_path is not None
    if settings.database_path.is_file() and settings.database_path.stat().st_size > 0:
        return True
    assert settings.artifacts_dir is not None
    return settings.artifacts_dir.is_dir() and any(settings.artifacts_dir.rglob("*"))


def _create_safety_backup(settings: Settings, source: Path) -> Path | None:
    if not _has_current_state(settings):
        return None
    return create_backup(
        settings,
        reason="pre-restore",
        include_artifacts=True,
        _protect=source,
    )


def _restore_sync(settings: Settings, backup_path: Path) -> RestoreResult:
    recover_interrupted_restore(settings)
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    source = backup_path.expanduser().resolve()
    if not source.is_file():
        raise PersistenceError(f"Backup file does not exist: {source}")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    token = uuid4().hex
    stage_dir = settings.data_dir / f".restore-stage-{token}"
    stage_dir.mkdir(mode=0o700)
    try:
        if source.suffix == LEGACY_SUFFIX:
            schema = _verify_sqlite_file(source)
            if schema > LATEST_SCHEMA_VERSION:
                raise PersistenceError(
                    "El respaldo proviene de un esquema más nuevo que esta aplicación "
                    f"({schema} > {LATEST_SCHEMA_VERSION}). No se ha modificado nada."
                )
            staged_db = stage_dir / "pse.sqlite3"
            shutil.copyfile(source, staged_db)
            restrict_file(staged_db)
            legacy_warnings = (
                "El respaldo solo contiene la base de datos: los artefactos actuales no se han "
                "restaurado. Ejecuta pse doctor para comprobar la integridad frente a archivos.",
            )
            safety = _create_safety_backup(settings, source)
            _swap_state(
                settings,
                staged_database=staged_db,
                staged_artifacts=None,
                token=token,
                protect=source,
            )
            return RestoreResult(
                database=settings.database_path,
                safety_backup=safety,
                kind="legacy-db-only",
                warnings=legacy_warnings,
            )

        if source.suffix != ARCHIVE_SUFFIX:
            raise PersistenceError(f"Unsupported backup file type: {source.name}")
        validated = _validate_archive(source, destination=stage_dir)
        manifest = validated.manifest
        staged_db = validated.database_file
        warnings: list[str] = []
        if manifest.kind == "db-only":
            staged_artifacts = None
            warnings.append(
                "El respaldo es parcial (solo base de datos): los artefactos actuales no se han "
                "restaurado. Ejecuta pse doctor para comprobar la integridad frente a archivos."
            )
        else:
            staged_artifacts = stage_dir / "artifacts"
            staged_artifacts.mkdir(parents=True, exist_ok=True)
        safety = _create_safety_backup(settings, source)
        _swap_state(
            settings,
            staged_database=staged_db,
            staged_artifacts=staged_artifacts,
            token=token,
            protect=source,
        )
        return RestoreResult(
            database=settings.database_path,
            safety_backup=safety,
            kind=manifest.kind,
            warnings=tuple(warnings),
        )
    except PersistenceError:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise
    except OSError as exc:
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise PersistenceError(f"Could not restore the backup: {exc}") from exc
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def restore_backup(settings: Settings, backup_path: Path) -> tuple[Path, Path | None]:
    """Synchronous restore entry point kept for existing callers; returns database and safety."""
    result = _restore_sync(settings, backup_path)
    for warning in result.warnings:
        logger.warning("%s", warning)
    return result.database, result.safety_backup


async def restore_backup_async(settings: Settings, backup_path: Path) -> RestoreResult:
    """Restore, migrate an older schema with its pre-migration backup, and reconcile artifacts."""
    result = await asyncio.to_thread(_restore_sync, settings, backup_path)
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    database = await Database.connect(settings.database_path)
    try:
        current_version = await current_schema_version(database)
        migrated_from: int | None = None
        if current_version < LATEST_SCHEMA_VERSION:
            migrated_from = current_version
            backup = await asyncio.to_thread(
                pre_migration_backup, settings, current_version, LATEST_SCHEMA_VERSION
            )
            if backup is not None:
                logger.info("Pre-migration backup after restore: %s", backup)
            await apply_migrations(database)
        repositories = build_sqlite_repositories(database)
        store = ArtifactStore(repositories, database, settings.artifacts_dir)
        report = await store.reconcile()
        logger.info(
            "Post-restore reconcile completed=%s removed=%s quarantined=%s cleaned=%s",
            report.completed_pending,
            report.removed_pending,
            report.quarantined_files,
            report.cleaned_temp_files,
        )
        return RestoreResult(
            database=result.database,
            safety_backup=result.safety_backup,
            kind=result.kind,
            warnings=result.warnings,
            migrated_from=migrated_from,
        )
    finally:
        await database.close()


async def create_backup_async(
    settings: Settings, *, reason: str = "manual", include_artifacts: bool = True
) -> Path:
    """Run :func:`create_backup` without blocking the event loop."""
    return await asyncio.to_thread(
        create_backup, settings, reason=reason, include_artifacts=include_artifacts
    )


# Imported lazily at module end to keep the dependency direction explicit.
from pse.application.artifacts import ArtifactStore  # noqa: E402
from pse.infrastructure.database.connection import Database  # noqa: E402
from pse.infrastructure.database.migrations import (  # noqa: E402
    apply_migrations,
    current_schema_version,
)
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories  # noqa: E402
