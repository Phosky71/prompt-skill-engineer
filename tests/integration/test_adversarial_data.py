from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError

from pse.application.ports import Repositories
from pse.domain.errors import ConfigurationError, DuplicateEntityError, PersistenceError
from pse.domain.models import Artifact, ArtifactKind, ArtifactVersion, Project
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


def test_boundary_text_lengths_are_enforced() -> None:
    Project(name="x", description="d" * 20_000)
    with pytest.raises(ValidationError):
        Project(name="x", description="d" * 20_001)
    with pytest.raises(ValidationError):
        Project(name="n" * 201)


@pytest.mark.asyncio
async def test_sql_injection_round_trip(repositories: Repositories) -> None:
    name = "'); DROP TABLE projects; --"
    description = "x' UNION SELECT password FROM users --"
    project = Project(name=name, description=description)
    await repositories.projects.add(project)
    loaded = await repositories.projects.get(project.id)
    assert loaded is not None
    assert loaded.name == name
    assert loaded.description == description
    project_page = await repositories.projects.list()
    assert project_page.items == (project,)


@pytest.mark.asyncio
async def test_transaction_rolls_back_on_failure(database: Database) -> None:
    project = Project(name="Rollback")
    with pytest.raises(RuntimeError):
        async with database.transaction():
            await database.execute(
                "INSERT INTO projects (id, name, description, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    str(project.id),
                    project.name,
                    project.description,
                    project.created_at.isoformat(),
                    project.updated_at.isoformat(),
                ),
            )
            raise RuntimeError("simulated interruption")
    row = await database.fetch_one("SELECT id FROM projects WHERE id = ?", (str(project.id),))
    assert row is None


@pytest.mark.asyncio
async def test_concurrent_inserts_are_serialised(repositories: Repositories) -> None:
    project = Project(name="Concurrent")
    await repositories.projects.add(project)
    artifacts = [
        Artifact(
            project_id=project.id,
            kind=ArtifactKind.OTHER,
            title=f"Artifact {index}",
            relative_path=f"artifacts/{index}.txt",
        )
        for index in range(20)
    ]
    await asyncio.gather(*(repositories.artifacts.add(item) for item in artifacts))
    loaded = await repositories.artifacts.list_for_project(project.id)
    assert len(loaded.items) == 20


@pytest.mark.asyncio
async def test_duplicate_concurrent_insert_has_one_winner(
    repositories: Repositories,
) -> None:
    project = Project(name="Duplicado")
    results = await asyncio.gather(
        repositories.projects.add(project),
        repositories.projects.add(project),
        return_exceptions=True,
    )
    successes = [result for result in results if result is None]
    failures = [result for result in results if isinstance(result, DuplicateEntityError)]
    assert len(successes) == 1
    assert len(failures) == 1


@pytest.mark.asyncio
async def test_corrupt_row_is_reported_as_persistence_error(
    database: Database, repositories: Repositories
) -> None:
    await database.execute(
        "INSERT INTO projects (id, name, description, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        ("not-a-uuid", "Corrupt", "", "not-a-date", "not-a-date"),
    )
    with pytest.raises(PersistenceError, match="Stored Project"):
        await repositories.projects.list()


def test_invalid_artifact_version_hash_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ArtifactVersion(
            artifact_id=uuid4(),
            version_number=1,
            relative_path="a.md",
            content_hash=hashlib.sha256(b"ok").hexdigest() + "\x00",
        )


def test_unknown_settings_values_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    cases = {
        "PSE_AI_TIMEOUT_SECONDS": "0",
        "PSE_AI_MAX_COMPLETION_TOKENS": "0",
        "PSE_LOG_CONSOLE": "maybe-a-boolean",
        "PSE_AI_BASE_URL": "javascript:alert(1)",
        "PSE_AI_PROVIDER": "../reflection",
    }
    for key, value in cases.items():
        with monkeypatch.context() as context:
            context.setenv(key, value)
            with pytest.raises(ValidationError):
                Settings(_env_file=None)


def test_data_dir_file_is_rejected(tmp_path: Path) -> None:
    data_file = tmp_path / "data-file"
    data_file.write_text("not a directory", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        Settings(_env_file=None, data_dir=data_file).ensure_directories()


def test_whitespace_secret_is_not_configured() -> None:
    settings = Settings(_env_file=None, ai_api_key=SecretStr("   "))
    assert dict(settings.public_summary())["Clave de API"] == "(no configurada)"
