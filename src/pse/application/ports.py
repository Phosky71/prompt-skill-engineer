"""Repository ports.

Ports are expressed with ``typing.Protocol`` so infrastructure implementations
are structurally compatible without importing this module at runtime.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.domain.models import Artifact, ArtifactVersion, Project, Session


class ProjectRepository(Protocol):
    async def add(self, project: Project) -> None: ...

    async def get(self, project_id: UUID) -> Project | None: ...

    async def list(self) -> list[Project]: ...


class SessionRepository(Protocol):
    async def add(self, session: Session) -> None: ...

    async def get(self, session_id: UUID) -> Session | None: ...

    async def list_for_project(self, project_id: UUID) -> list[Session]: ...


class ArtifactRepository(Protocol):
    async def add(self, artifact: Artifact) -> None: ...

    async def get(self, artifact_id: UUID) -> Artifact | None: ...

    async def list_for_project(self, project_id: UUID) -> list[Artifact]: ...


class ArtifactVersionRepository(Protocol):
    async def add(self, version: ArtifactVersion) -> None: ...

    async def get(self, version_id: UUID) -> ArtifactVersion | None: ...

    async def list_for_artifact(self, artifact_id: UUID) -> list[ArtifactVersion]: ...


@dataclass(frozen=True, slots=True)
class Repositories:
    """Bundle of repository ports injected into application services."""

    projects: ProjectRepository
    sessions: SessionRepository
    artifacts: ArtifactRepository
    artifact_versions: ArtifactVersionRepository
