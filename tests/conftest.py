from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio

from pse.application.ports import Repositories
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.logging import reset_logging
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings

SettingsFactory = Callable[..., Settings]


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep tests away from user environment, .env files and local config."""
    for key in list(os.environ):
        if key.upper().startswith("PSE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def clean_logging() -> Iterator[None]:
    yield
    reset_logging()


@pytest.fixture
def settings_factory(tmp_path: Path) -> SettingsFactory:
    def make(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "data_dir": tmp_path / "data",
            "ai_provider": "fake",
        }
        values.update(overrides)
        return Settings(_env_file=None, **values)

    return make


@pytest.fixture
def settings(settings_factory: SettingsFactory) -> Settings:
    return settings_factory()


@pytest_asyncio.fixture
async def database(settings: Settings) -> AsyncIterator[Database]:
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    await apply_migrations(db)
    try:
        yield db
    finally:
        await db.close()


@pytest_asyncio.fixture
async def repositories(database: Database) -> AsyncIterator[Repositories]:
    yield build_sqlite_repositories(database)
