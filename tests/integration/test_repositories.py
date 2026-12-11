from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.ports import Repositories
from pse.domain.errors import DuplicateEntityError, PersistenceError
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    ArtifactVersion,
    Project,
    Session,
    SessionStatus,
)
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings


def _models() -> tuple[Project, Session, Artifact, ArtifactVersion]:
    project = Project(name="Proyecto", description="Descripción")
    session = Session(project_id=project.id, title="Sesión", status=SessionStatus.PAUSED)
    artifact = Artifact(
        project_id=project.id,
        session_id=session.id,
        kind=ArtifactKind.SKILL,
        title="Skill",
        relative_path="skills/demo/SKILL.md",
    )
    version = ArtifactVersion(
        artifact_id=artifact.id,
        version_number=1,
        relative_path=artifact.relative_path,
        content_hash=hashlib.sha256(b"content").hexdigest(),
        note="primera versión",
    )
    return project, session, artifact, version


@pytest.mark.asyncio
async def test_repositories_round_trip(
    repositories: Repositories,
) -> None:
    project, session, artifact, version = _models()
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    await repositories.artifacts.add(artifact)
    await repositories.artifact_versions.add(version)

    assert await repositories.projects.get(project.id) == project
    assert await repositories.sessions.get(session.id) == session
    assert await repositories.artifacts.get(artifact.id) == artifact
    assert await repositories.artifact_versions.get(version.id) == version

    project_page = await repositories.projects.list()
    assert project_page.items == (project,)
    assert project_page.total == 1
    session_page = await repositories.sessions.list_for_project(project.id)
    assert session_page.items == (session,)
    assert session_page.total == 1
    artifact_page = await repositories.artifacts.list_for_project(project.id)
    assert artifact_page.items == (artifact,)
    assert artifact_page.total == 1
    version_page = await repositories.artifact_versions.list_for_artifact(artifact.id)
    assert version_page.items == (version,)
    assert version_page.total == 1

    assert await repositories.projects.get(uuid4()) is None
    assert await repositories.sessions.get(uuid4()) is None
    assert await repositories.artifacts.get(uuid4()) is None
    assert await repositories.artifact_versions.get(uuid4()) is None


@pytest.mark.asyncio
async def test_duplicate_and_foreign_key_errors_are_translated(
    repositories: Repositories,
) -> None:
    project, session, artifact, _ = _models()
    await repositories.projects.add(project)
    with pytest.raises(DuplicateEntityError):
        await repositories.projects.add(project)

    await repositories.sessions.add(session)
    with pytest.raises(DuplicateEntityError):
        await repositories.sessions.add(session)

    await repositories.artifacts.add(artifact)
    with pytest.raises(DuplicateEntityError):
        await repositories.artifacts.add(artifact)

    missing_project_artifact = Artifact(
        project_id=uuid4(),
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/missing.md",
    )
    with pytest.raises(PersistenceError):
        await repositories.artifacts.add(missing_project_artifact)


@pytest.mark.asyncio
async def test_persistence_survives_reconnect(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    settings.ensure_directories()
    assert settings.database_path is not None

    db = await Database.connect(settings.database_path)
    await apply_migrations(db)
    repositories = build_sqlite_repositories(db)
    project, session, artifact, version = _models()
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    await repositories.artifacts.add(artifact)
    await repositories.artifact_versions.add(version)
    await db.close()

    db2 = await Database.connect(settings.database_path)
    try:
        repositories2 = build_sqlite_repositories(db2)
        assert await repositories2.projects.get(project.id) == project
        assert await repositories2.sessions.get(session.id) == session
        assert await repositories2.artifacts.get(artifact.id) == artifact
        assert await repositories2.artifact_versions.get(version.id) == version
    finally:
        await db2.close()


@pytest.mark.asyncio
async def test_project_deletion_cascades(database: Database, repositories: Repositories) -> None:
    project, session, artifact, version = _models()
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    await repositories.artifacts.add(artifact)
    await repositories.artifact_versions.add(version)

    await database.execute("DELETE FROM projects WHERE id = ?", (str(project.id),))

    assert await repositories.projects.get(project.id) is None
    assert await repositories.sessions.get(session.id) is None
    assert await repositories.artifacts.get(artifact.id) is None
    assert await repositories.artifact_versions.get(version.id) is None


@pytest.mark.asyncio
async def test_version_ordering_and_uniqueness(repositories: Repositories) -> None:
    project, session, artifact, first = _models()
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    await repositories.artifacts.add(artifact)
    await repositories.artifact_versions.add(first)
    second = first.model_copy(
        update={
            "id": uuid4(),
            "version_number": 2,
            "content_hash": hashlib.sha256(b"second").hexdigest(),
        }
    )
    await repositories.artifact_versions.add(second)
    versions = await repositories.artifact_versions.list_for_artifact(artifact.id)
    assert [version.version_number for version in versions.items] == [1, 2]

    with pytest.raises(DuplicateEntityError):
        await repositories.artifact_versions.add(first.model_copy(update={"id": uuid4()}))
