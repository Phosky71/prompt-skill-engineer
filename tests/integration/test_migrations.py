from __future__ import annotations

from pathlib import Path

import pytest

from pse.domain.errors import MigrationError, PersistenceError
from pse.infrastructure.database import LATEST_SCHEMA_VERSION, Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.database.migrations import Migration
from pse.infrastructure.settings import Settings


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data")


@pytest.mark.asyncio
async def test_migrations_from_empty_are_idempotent(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        assert await apply_migrations(db) == LATEST_SCHEMA_VERSION
        assert await apply_migrations(db) == LATEST_SCHEMA_VERSION

        rows = await db.fetch_all(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
        names = {str(row["name"]) for row in rows}
        assert {"projects", "sessions", "artifacts", "artifact_versions"} <= names
        versions = await db.fetch_all("SELECT version FROM schema_migrations")
        assert [int(row["version"]) for row in versions] == [1]
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_foreign_keys_are_enabled(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        row = await db.fetch_one("PRAGMA foreign_keys")
        assert row is not None and int(row[0]) == 1
        with pytest.raises(PersistenceError):
            await db.execute(
                "INSERT INTO sessions "
                "(id, project_id, title, status, created_at, updated_at) "
                "VALUES ('s1', 'missing-project', 'x', 'active', '2024-01-01', '2024-01-01')"
            )
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_failed_migration_is_rolled_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        broken = (
            Migration(
                version=1,
                description="broken migration",
                statements=(
                    "CREATE TABLE should_not_survive (id TEXT PRIMARY KEY)",
                    "THIS IS NOT SQL",
                ),
            ),
        )
        monkeypatch.setattr(migrations_module, "MIGRATIONS", broken)
        monkeypatch.setattr(migrations_module, "LATEST_SCHEMA_VERSION", 1)

        with pytest.raises(MigrationError):
            await migrations_module.apply_migrations(db)

        row = await db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("should_not_survive",),
        )
        assert row is None
        control = await db.fetch_one(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            ("schema_migrations",),
        )
        assert control is None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_gap_in_schema_migrations_is_rejected(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        await db.execute("DELETE FROM schema_migrations WHERE version = 1")
        await db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) "
            "VALUES (2, 'future gap', '2024-01-01T00:00:00+00:00')"
        )
        with pytest.raises(MigrationError, match="gaps"):
            await apply_migrations(db)
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_newer_schema_is_rejected(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    try:
        await apply_migrations(db)
        await db.execute(
            "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
            (LATEST_SCHEMA_VERSION + 1, "future", "2024-01-01T00:00:00+00:00"),
        )
        with pytest.raises(MigrationError, match="newer"):
            await apply_migrations(db)
    finally:
        await db.close()
