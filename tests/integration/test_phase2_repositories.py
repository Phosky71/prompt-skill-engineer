from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from pse.application.ports import Repositories
from pse.application.sessions import SessionRecoveryService
from pse.domain.errors import DomainValidationError
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    ArtifactVersion,
    Project,
    Provenance,
    Session,
    SessionStatus,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)


def _artifact(project_id: object, session_id: object) -> Artifact:

    assert isinstance(project_id, UUID)
    assert isinstance(session_id, UUID)
    return Artifact(
        project_id=project_id,
        session_id=session_id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/p.md",
        current_version=1,
    )


def _version(artifact_id: object) -> ArtifactVersion:

    assert isinstance(artifact_id, UUID)
    return ArtifactVersion(
        artifact_id=artifact_id,
        version_number=1,
        relative_path=".pse/history/x/v1.md",
        content_hash=hashlib.sha256(b"x").hexdigest(),
        size_bytes=1,
    )


@pytest.mark.asyncio
async def test_update_and_delete_repositories(repositories: Repositories) -> None:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    project = Project(name="Original", created_at=base, updated_at=base)
    session = Session(project_id=project.id, title="S", created_at=base, updated_at=base)
    artifact = _artifact(project.id, session.id).model_copy(
        update={"created_at": base, "updated_at": base}
    )
    version = _version(artifact.id)
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    await repositories.artifacts.add(artifact)
    await repositories.artifact_versions.add(version)

    renamed = project.model_copy(
        update={"name": "Renamed", "updated_at": base + timedelta(minutes=1)}
    )
    assert await repositories.projects.update(renamed) is True
    loaded_project = await repositories.projects.get(project.id)
    assert loaded_project is not None and loaded_project.name == "Renamed"

    archived = session.model_copy(
        update={"status": SessionStatus.ARCHIVED, "updated_at": base + timedelta(minutes=1)}
    )
    assert await repositories.sessions.update(archived) is True
    loaded_session = await repositories.sessions.get(session.id)
    assert loaded_session is not None
    assert loaded_session.status is SessionStatus.ARCHIVED

    assert await repositories.artifacts.delete(artifact.id) is True
    assert await repositories.artifacts.get(artifact.id) is None
    assert await repositories.artifact_versions.get(version.id) is None
    assert await repositories.sessions.delete(session.id) is True
    assert await repositories.projects.delete(project.id) is True
    assert await repositories.projects.update(renamed) is False
    assert await repositories.projects.delete(uuid4()) is False


@pytest.mark.asyncio
async def test_pagination_and_bounds(repositories: Repositories) -> None:
    base = datetime(2024, 1, 1, tzinfo=UTC)
    projects = [
        Project(
            name=f"P{index}",
            created_at=base + timedelta(seconds=index),
            updated_at=base + timedelta(seconds=index),
        )
        for index in range(5)
    ]
    for project in projects:
        await repositories.projects.add(project)

    first = await repositories.projects.list(limit=2, offset=0)
    assert first.total == 5
    assert first.items == tuple(projects[:2])
    assert first.has_more is True
    second = await repositories.projects.list(limit=2, offset=first.next_offset)
    assert second.items == tuple(projects[2:4])
    last = await repositories.projects.list(limit=2, offset=4)
    assert last.items == (projects[4],)
    assert last.has_more is False

    with pytest.raises(DomainValidationError):
        await repositories.projects.list(limit=0)
    with pytest.raises(DomainValidationError):
        await repositories.projects.list(limit=201)
    with pytest.raises(DomainValidationError):
        await repositories.projects.list(offset=-1)


@pytest.mark.asyncio
async def test_session_specification_persistence_and_recovery(
    repositories: Repositories,
) -> None:
    project = Project(name="P")
    session = Session(project_id=project.id, title="S")
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    service = SessionRecoveryService(repositories.sessions, repositories.specifications)
    state = SpecificationState(
        items=(
            SpecificationItem(
                statement="Confirmado",
                status=SpecificationStatus.CONFIRMED,
                provenance=Provenance.USER,
            ),
            SpecificationItem(
                statement="Pendiente",
                status=SpecificationStatus.PENDING,
                provenance=Provenance.SYSTEM,
            ),
        )
    )
    saved = await service.save_specification(session.id, state)
    assert saved.session_id == session.id
    recovered = await service.recover(session.id)
    assert recovered is not None
    assert recovered.specification is not None
    assert recovered.specification.state == state
    assert len(recovered.specification.state.confirmed) == 1

    replacement = SpecificationState(
        items=(
            SpecificationItem(
                statement="Inferido",
                status=SpecificationStatus.INFERRED,
                provenance=Provenance.MODEL,
            ),
        )
    )
    await service.save_specification(session.id, replacement)
    recovered = await service.recover(session.id)
    assert recovered is not None and recovered.specification is not None
    assert recovered.specification.state == replacement

    page = await service.list_sessions(limit=10)
    assert page.items == (session,)
    assert await repositories.specifications.delete(session.id) is True
    assert await repositories.specifications.get(session.id) is None
    assert await repositories.specifications.delete(session.id) is False


@pytest.mark.asyncio
async def test_recovery_missing_session_is_reported(
    repositories: Repositories,
) -> None:
    from pse.domain.errors import SessionNotFoundError

    service = SessionRecoveryService(repositories.sessions, repositories.specifications)
    missing = uuid4()
    assert await service.recover(missing) is None
    with pytest.raises(SessionNotFoundError):
        await service.save_specification(missing, SpecificationState())
