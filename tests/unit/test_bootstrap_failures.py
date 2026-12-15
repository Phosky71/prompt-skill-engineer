from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from pse import bootstrap
from pse.domain.errors import MigrationError, PersistenceError
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.database import migrations as migrations_module
from pse.infrastructure.settings import Settings


class _FailingModel:
    def __init__(self) -> None:
        self.calls = 0

    async def aclose(self) -> None:
        self.calls += 1
        raise RuntimeError("close failed")


def _settings(tmp_path: Path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", ai_provider="fake")


async def _database_at_version(settings: Settings, version: int) -> None:
    settings.ensure_directories()
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    original_migrations = migrations_module.MIGRATIONS
    original_latest = migrations_module.LATEST_SCHEMA_VERSION
    try:
        migrations_module.MIGRATIONS = original_migrations[:version]
        migrations_module.LATEST_SCHEMA_VERSION = version
        await apply_migrations(database)
        await database.execute(
            "INSERT INTO projects (id, name, description, created_at, updated_at) "
            "VALUES ('seed', 'Seed', '', '2026-01-01', '2026-01-01')"
        )
    finally:
        migrations_module.MIGRATIONS = original_migrations
        migrations_module.LATEST_SCHEMA_VERSION = original_latest
        await database.close()


@pytest.mark.asyncio
async def test_context_close_logs_and_continues_when_models_fail(tmp_path: Path) -> None:
    context = await bootstrap.startup(_settings(tmp_path))
    failing = _FailingModel()
    broken = replace(
        context,
        interview_model=failing,  # type: ignore[arg-type]
        prompt_model=failing,  # type: ignore[arg-type]
        skill_interview_model=failing,  # type: ignore[arg-type]
        skill_model=failing,  # type: ignore[arg-type]
    )
    await broken.close()
    assert failing.calls == 4
    assert context.database.is_closed is True


@pytest.mark.asyncio
async def test_startup_refuses_to_migrate_when_backup_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await _database_at_version(settings, 7)

    def fail_backup(*args: object, **kwargs: object) -> None:
        raise PersistenceError("backup exploded")

    monkeypatch.setattr(bootstrap, "pre_migration_backup", fail_backup)
    with pytest.raises(PersistenceError, match="backup exploded"):
        await bootstrap.startup(settings)
    assert settings.database_path is not None
    database = await Database.connect(settings.database_path)
    try:
        rows = await database.fetch_all("SELECT version FROM schema_migrations ORDER BY version")
        assert [int(row["version"]) for row in rows] == list(range(1, 8))
    finally:
        await database.close()


@pytest.mark.asyncio
async def test_startup_logs_backup_when_migration_fails_after_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    await _database_at_version(settings, 7)

    async def fail_migrations(database: Database) -> int:
        del database
        raise MigrationError("migration exploded")

    monkeypatch.setattr(bootstrap, "apply_migrations", fail_migrations)
    with pytest.raises(MigrationError, match="migration exploded"):
        await bootstrap.startup(settings)
    assert settings.data_dir.joinpath("backups").is_dir()
    backups = list(settings.data_dir.joinpath("backups").glob("pse-*-pre-migration-v7.sqlite3"))
    assert len(backups) == 1
