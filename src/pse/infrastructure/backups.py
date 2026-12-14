"""Consistent SQLite backups, rotation and restoration.

Backups use SQLite's online backup API, so they are safe while the application
holds the database in WAL mode. A backup is verified with ``integrity_check``
before it is kept, and restoration verifies both the source and the resulting
database. Restoration creates a safety backup of the current data first.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pse.domain.errors import PersistenceError
from pse.infrastructure.permissions import restrict_directory, restrict_file
from pse.infrastructure.settings import Settings

logger = logging.getLogger(__name__)

BACKUP_DIRECTORY = "backups"
BACKUP_PREFIX = "pse-"
BACKUP_SUFFIX = ".sqlite3"
_SQLITE_SIDECARS = ("-wal", "-shm")


@dataclass(frozen=True, slots=True)
class BackupInfo:
    path: Path
    created_at: datetime
    size_bytes: int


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
    return connection


def _integrity(connection: sqlite3.Connection) -> str:
    row = connection.execute("PRAGMA integrity_check").fetchone()
    return str(row[0]) if row else "no result"


def verify_backup(path: Path) -> None:
    """Raise ``PersistenceError`` unless ``path`` is a readable, sound database."""
    if not path.is_file():
        raise PersistenceError(f"Backup file does not exist: {path}")
    try:
        connection = _connect(path, read_only=True)
    except sqlite3.Error as exc:
        raise PersistenceError(f"Backup cannot be opened: {path}: {exc}") from exc
    try:
        result = _integrity(connection)
    except sqlite3.Error as exc:
        raise PersistenceError(f"Backup is not a valid SQLite database: {path}: {exc}") from exc
    finally:
        connection.close()
    if result != "ok":
        raise PersistenceError(f"Backup failed the integrity check: {path}: {result}")


def list_backups(settings: Settings) -> tuple[BackupInfo, ...]:
    directory = backup_directory(settings)
    if not directory.is_dir():
        return ()
    items: list[BackupInfo] = []
    for path in sorted(directory.glob(f"{BACKUP_PREFIX}*{BACKUP_SUFFIX}")):
        try:
            stat = path.stat()
        except OSError:
            continue
        items.append(
            BackupInfo(
                path=path,
                created_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
                size_bytes=stat.st_size,
            )
        )
    return tuple(items)


def rotate_backups(settings: Settings) -> int:
    """Keep the newest ``backup_keep`` backups and return how many were removed."""
    items = list_backups(settings)
    surplus = items[: -settings.backup_keep] if settings.backup_keep else items
    removed = 0
    for item in surplus:
        try:
            item.path.unlink()
        except OSError as exc:
            logger.warning("Could not remove old backup %s: %s", item.path, exc)
            continue
        removed += 1
    return removed


def create_backup(settings: Settings, *, reason: str = "manual") -> Path:
    """Create and verify one consistent backup, then apply rotation."""
    source = settings.database_path
    assert source is not None
    if not source.is_file() or source.stat().st_size == 0:
        raise PersistenceError("There is no database to back up yet")

    directory = backup_directory(settings)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise PersistenceError(f"Could not create the backup directory {directory}: {exc}") from exc
    restrict_directory(directory)

    safe_reason = (
        "".join(
            character for character in reason.lower() if character.isalnum() or character == "-"
        )[:40]
        or "manual"
    )
    target = directory / f"{BACKUP_PREFIX}{_timestamp()}-{safe_reason}{BACKUP_SUFFIX}"
    temporary = target.with_name(f"{target.name}.tmp")
    temporary.unlink(missing_ok=True)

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
        os.replace(temporary, target)
        restrict_file(target)
    except (OSError, sqlite3.Error, PersistenceError) as exc:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise PersistenceError(f"Could not create a database backup: {exc}") from exc

    removed = rotate_backups(settings)
    logger.info("Database backup created path=%s rotated=%s", target, removed)
    return target


def pre_migration_backup(
    settings: Settings, current_version: int, latest_version: int
) -> Path | None:
    """Back up an existing database before pending migrations are applied."""
    if not settings.backup_before_migration:
        return None
    if current_version <= 0 or current_version >= latest_version:
        return None
    assert settings.database_path is not None
    if not settings.database_path.is_file() or settings.database_path.stat().st_size == 0:
        return None
    return create_backup(settings, reason=f"pre-migration-v{current_version}")


def restore_backup(settings: Settings, backup_path: Path) -> tuple[Path, Path | None]:
    """Restore ``backup_path`` and return the database path and safety backup."""
    source = backup_path.expanduser().resolve()
    verify_backup(source)
    assert settings.database_path is not None
    database = settings.database_path

    safety: Path | None = None
    if database.is_file() and database.stat().st_size > 0:
        safety = create_backup(settings, reason="pre-restore")

    temporary = database.with_name(f"{database.name}.restore-tmp")
    temporary.unlink(missing_ok=True)
    try:
        source_connection = _connect(source, read_only=True)
        target_connection = sqlite3.connect(str(temporary))
        try:
            source_connection.backup(target_connection)
        finally:
            target_connection.close()
            source_connection.close()
        verify_backup(temporary)
        os.replace(temporary, database)
        restrict_file(database)
        for suffix in _SQLITE_SIDECARS:
            database.with_name(database.name + suffix).unlink(missing_ok=True)
    except (OSError, sqlite3.Error, PersistenceError) as exc:
        temporary.unlink(missing_ok=True)
        raise PersistenceError(f"Could not restore the database backup: {exc}") from exc

    logger.info("Database restored from %s safety=%s", source, safety)
    return database, safety


async def create_backup_async(settings: Settings, *, reason: str = "manual") -> Path:
    """Run :func:`create_backup` without blocking the event loop."""
    return await asyncio.to_thread(create_backup, settings, reason=reason)
