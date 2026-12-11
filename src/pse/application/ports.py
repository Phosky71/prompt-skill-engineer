"""Repository ports.

Ports are expressed with ``typing.Protocol`` so infrastructure implementations
are structurally compatible without importing this module at runtime.
Artifact versions are append-only by design: they are never updated or deleted.
"""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.application.pagination import DEFAULT_PAGE_SIZE, Page
from pse.domain.models import (
    Artifact,
    ArtifactVersion,
    Project,
    Session,
    SessionSpecification,
)


class TransactionManager(Protocol):
    """Atomic write boundary supplied by infrastructure."""

    def transaction(self) -> AbstractAsyncContextManager[None]: ...


class ProjectRepository(Protocol):
    async def add(self, project: Project) -> None: ...

    async def get(self, project_id: UUID) -> Project | None: ...

    async def update(self, project: Project) -> bool: ...

    async def delete(self, project_id: UUID) -> bool: ...

    async def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> Page[Project]: ...


class SessionRepository(Protocol):
    async def add(self, session: Session) -> None: ...

    async def get(self, session_id: UUID) -> Session | None: ...

    async def update(self, session: Session) -> bool: ...

    async def delete(self, session_id: UUID) -> bool: ...

    async def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> Page[Session]: ...

    async def list_for_project(
        self, project_id: UUID, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[Session]: ...


class ArtifactRepository(Protocol):
    async def add(self, artifact: Artifact) -> None: ...

    async def get(self, artifact_id: UUID) -> Artifact | None: ...

    async def update(self, artifact: Artifact) -> bool: ...

    async def delete(self, artifact_id: UUID) -> bool: ...

    async def list(self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0) -> Page[Artifact]: ...

    async def list_for_project(
        self, project_id: UUID, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[Artifact]: ...


class ArtifactVersionRepository(Protocol):
    async def add(self, version: ArtifactVersion) -> None: ...

    async def get(self, version_id: UUID) -> ArtifactVersion | None: ...

    async def get_by_number(
        self, artifact_id: UUID, version_number: int
    ) -> ArtifactVersion | None: ...

    async def list_for_artifact(
        self, artifact_id: UUID, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[ArtifactVersion]: ...


class SpecificationRepository(Protocol):
    async def get(self, session_id: UUID) -> SessionSpecification | None: ...

    async def save(self, specification: SessionSpecification) -> None: ...

    async def delete(self, session_id: UUID) -> bool: ...


@dataclass(frozen=True, slots=True)
class Repositories:
    """Bundle of repository ports injected into application services."""

    projects: ProjectRepository
    sessions: SessionRepository
    artifacts: ArtifactRepository
    artifact_versions: ArtifactVersionRepository
    specifications: SpecificationRepository
