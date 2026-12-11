"""SQLite repository implementations for the Phase 1 ports."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.ports import Repositories
from pse.domain.errors import DuplicateEntityError, PersistenceError
from pse.domain.models import Artifact, ArtifactVersion, Project, Session
from pse.infrastructure.database.connection import Database

ModelT = TypeVar("ModelT", bound=BaseModel)


def _from_row(model_type: type[ModelT], row: sqlite3.Row) -> ModelT:
    try:
        return model_type.model_validate(dict(row))
    except ValidationError as exc:
        raise PersistenceError(
            f"Stored {model_type.__name__} data is not valid: {exc.error_count()} error(s)"
        ) from exc


async def _insert(database: Database, sql: str, parameters: Sequence[object]) -> None:
    try:
        await database.execute(sql, parameters)
    except PersistenceError as exc:
        cause = exc.__cause__
        if isinstance(cause, sqlite3.IntegrityError) and "UNIQUE constraint failed" in str(cause):
            raise DuplicateEntityError("The entity violates a uniqueness constraint") from exc
        raise


class SqliteProjectRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, project: Project) -> None:
        await _insert(
            self._database,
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

    async def get(self, project_id: UUID) -> Project | None:
        row = await self._database.fetch_one(
            "SELECT id, name, description, created_at, updated_at FROM projects WHERE id = ?",
            (str(project_id),),
        )
        return _from_row(Project, row) if row is not None else None

    async def list(self) -> list[Project]:
        rows = await self._database.fetch_all(
            "SELECT id, name, description, created_at, updated_at "
            "FROM projects ORDER BY created_at, id"
        )
        return [_from_row(Project, row) for row in rows]


class SqliteSessionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, session: Session) -> None:
        await _insert(
            self._database,
            "INSERT INTO sessions "
            "(id, project_id, title, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(session.id),
                str(session.project_id),
                session.title,
                session.status.value,
                session.created_at.isoformat(),
                session.updated_at.isoformat(),
            ),
        )

    async def get(self, session_id: UUID) -> Session | None:
        row = await self._database.fetch_one(
            "SELECT id, project_id, title, status, created_at, updated_at "
            "FROM sessions WHERE id = ?",
            (str(session_id),),
        )
        return _from_row(Session, row) if row is not None else None

    async def list_for_project(self, project_id: UUID) -> list[Session]:
        rows = await self._database.fetch_all(
            "SELECT id, project_id, title, status, created_at, updated_at "
            "FROM sessions WHERE project_id = ? ORDER BY created_at, id",
            (str(project_id),),
        )
        return [_from_row(Session, row) for row in rows]


class SqliteArtifactRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, artifact: Artifact) -> None:
        await _insert(
            self._database,
            "INSERT INTO artifacts "
            "(id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(artifact.id),
                str(artifact.project_id),
                str(artifact.session_id) if artifact.session_id is not None else None,
                artifact.kind.value,
                artifact.title,
                artifact.relative_path,
                artifact.current_version,
                artifact.created_at.isoformat(),
                artifact.updated_at.isoformat(),
            ),
        )

    async def get(self, artifact_id: UUID) -> Artifact | None:
        row = await self._database.fetch_one(
            "SELECT id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at "
            "FROM artifacts WHERE id = ?",
            (str(artifact_id),),
        )
        return _from_row(Artifact, row) if row is not None else None

    async def list_for_project(self, project_id: UUID) -> list[Artifact]:
        rows = await self._database.fetch_all(
            "SELECT id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at "
            "FROM artifacts WHERE project_id = ? ORDER BY created_at, id",
            (str(project_id),),
        )
        return [_from_row(Artifact, row) for row in rows]


class SqliteArtifactVersionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, version: ArtifactVersion) -> None:
        await _insert(
            self._database,
            "INSERT INTO artifact_versions "
            "(id, artifact_id, version_number, relative_path, content_hash, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(version.id),
                str(version.artifact_id),
                version.version_number,
                version.relative_path,
                version.content_hash,
                version.note,
                version.created_at.isoformat(),
            ),
        )

    async def get(self, version_id: UUID) -> ArtifactVersion | None:
        row = await self._database.fetch_one(
            "SELECT id, artifact_id, version_number, relative_path, content_hash, note, "
            "created_at FROM artifact_versions WHERE id = ?",
            (str(version_id),),
        )
        return _from_row(ArtifactVersion, row) if row is not None else None

    async def list_for_artifact(self, artifact_id: UUID) -> list[ArtifactVersion]:
        rows = await self._database.fetch_all(
            "SELECT id, artifact_id, version_number, relative_path, content_hash, note, "
            "created_at FROM artifact_versions WHERE artifact_id = ? "
            "ORDER BY version_number",
            (str(artifact_id),),
        )
        return [_from_row(ArtifactVersion, row) for row in rows]


def build_sqlite_repositories(database: Database) -> Repositories:
    """Wire all SQLite adapters behind the application ports."""
    return Repositories(
        projects=SqliteProjectRepository(database),
        sessions=SqliteSessionRepository(database),
        artifacts=SqliteArtifactRepository(database),
        artifact_versions=SqliteArtifactVersionRepository(database),
    )
