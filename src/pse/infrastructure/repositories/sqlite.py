"""SQLite repository implementations for the application ports."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.pagination import Page, normalize_pagination
from pse.application.ports import Repositories
from pse.domain.errors import DuplicateEntityError, PersistenceError
from pse.domain.models import (
    Artifact,
    ArtifactVersion,
    Project,
    Session,
    SessionSpecification,
    SpecificationState,
)
from pse.infrastructure.database.connection import Database

ModelT = TypeVar("ModelT", bound=BaseModel)


def _from_row(model_type: type[ModelT], row: sqlite3.Row) -> ModelT:
    try:
        return model_type.model_validate(dict(row))
    except ValidationError as exc:
        raise PersistenceError(
            f"Stored {model_type.__name__} data is not valid: {exc.error_count()} error(s)"
        ) from exc


async def _write(database: Database, sql: str, parameters: Sequence[object]) -> int:
    try:
        return await database.execute(sql, parameters)
    except PersistenceError as exc:
        cause = exc.__cause__
        if isinstance(cause, sqlite3.IntegrityError) and "UNIQUE constraint failed" in str(cause):
            raise DuplicateEntityError("The entity violates a uniqueness constraint") from exc
        raise


async def _paginate(
    database: Database,
    model_type: type[ModelT],
    select_sql: str,
    count_sql: str,
    parameters: Sequence[object],
    *,
    limit: int,
    offset: int,
) -> Page[ModelT]:
    limit, offset = normalize_pagination(limit, offset)
    total_row = await database.fetch_one(count_sql, parameters)
    if total_row is None:
        raise PersistenceError("COUNT query returned no row")
    rows = await database.fetch_all(
        f"{select_sql} LIMIT ? OFFSET ?",
        (*parameters, limit, offset),
    )
    return Page(
        items=tuple(_from_row(model_type, row) for row in rows),
        total=int(total_row["total"]),
        limit=limit,
        offset=offset,
    )


class SqliteProjectRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, project: Project) -> None:
        await _write(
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

    async def update(self, project: Project) -> bool:
        changed = await _write(
            self._database,
            "UPDATE projects SET name = ?, description = ?, updated_at = ? WHERE id = ?",
            (
                project.name,
                project.description,
                project.updated_at.isoformat(),
                str(project.id),
            ),
        )
        return changed > 0

    async def delete(self, project_id: UUID) -> bool:
        changed = await _write(
            self._database,
            "DELETE FROM projects WHERE id = ?",
            (str(project_id),),
        )
        return changed > 0

    async def list(self, *, limit: int = 50, offset: int = 0) -> Page[Project]:
        return await _paginate(
            self._database,
            Project,
            "SELECT id, name, description, created_at, updated_at "
            "FROM projects ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM projects",
            (),
            limit=limit,
            offset=offset,
        )


class SqliteSessionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, session: Session) -> None:
        await _write(
            self._database,
            "INSERT INTO sessions "
            "(id, project_id, title, kind, role, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(session.id),
                str(session.project_id),
                session.title,
                session.kind.value,
                session.role.value,
                session.status.value,
                session.created_at.isoformat(),
                session.updated_at.isoformat(),
            ),
        )

    async def get(self, session_id: UUID) -> Session | None:
        row = await self._database.fetch_one(
            "SELECT id, project_id, title, kind, role, status, created_at, updated_at "
            "FROM sessions WHERE id = ?",
            (str(session_id),),
        )
        return _from_row(Session, row) if row is not None else None

    async def update(self, session: Session) -> bool:
        changed = await _write(
            self._database,
            "UPDATE sessions SET project_id = ?, title = ?, kind = ?, role = ?, status = ?, "
            "updated_at = ? WHERE id = ?",
            (
                str(session.project_id),
                session.title,
                session.kind.value,
                session.role.value,
                session.status.value,
                session.updated_at.isoformat(),
                str(session.id),
            ),
        )
        return changed > 0

    async def delete(self, session_id: UUID) -> bool:
        changed = await _write(
            self._database,
            "DELETE FROM sessions WHERE id = ?",
            (str(session_id),),
        )
        return changed > 0

    async def list(self, *, limit: int = 50, offset: int = 0) -> Page[Session]:
        return await _paginate(
            self._database,
            Session,
            "SELECT id, project_id, title, kind, role, status, created_at, updated_at "
            "FROM sessions ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM sessions",
            (),
            limit=limit,
            offset=offset,
        )

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[Session]:
        return await _paginate(
            self._database,
            Session,
            "SELECT id, project_id, title, kind, role, status, created_at, updated_at "
            "FROM sessions WHERE project_id = ? ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM sessions WHERE project_id = ?",
            (str(project_id),),
            limit=limit,
            offset=offset,
        )


class SqliteArtifactRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, artifact: Artifact) -> None:
        await _write(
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

    async def update(self, artifact: Artifact) -> bool:
        changed = await _write(
            self._database,
            "UPDATE artifacts SET project_id = ?, session_id = ?, kind = ?, title = ?, "
            "relative_path = ?, current_version = ?, updated_at = ? WHERE id = ?",
            (
                str(artifact.project_id),
                str(artifact.session_id) if artifact.session_id is not None else None,
                artifact.kind.value,
                artifact.title,
                artifact.relative_path,
                artifact.current_version,
                artifact.updated_at.isoformat(),
                str(artifact.id),
            ),
        )
        return changed > 0

    async def delete(self, artifact_id: UUID) -> bool:
        changed = await _write(
            self._database,
            "DELETE FROM artifacts WHERE id = ?",
            (str(artifact_id),),
        )
        return changed > 0

    async def list(self, *, limit: int = 50, offset: int = 0) -> Page[Artifact]:
        return await _paginate(
            self._database,
            Artifact,
            "SELECT id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at "
            "FROM artifacts ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM artifacts",
            (),
            limit=limit,
            offset=offset,
        )

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[Artifact]:
        return await _paginate(
            self._database,
            Artifact,
            "SELECT id, project_id, session_id, kind, title, relative_path, "
            "current_version, created_at, updated_at "
            "FROM artifacts WHERE project_id = ? ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM artifacts WHERE project_id = ?",
            (str(project_id),),
            limit=limit,
            offset=offset,
        )


class SqliteArtifactVersionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, version: ArtifactVersion) -> None:
        await _write(
            self._database,
            "INSERT INTO artifact_versions "
            "(id, artifact_id, version_number, relative_path, content_hash, "
            "size_bytes, author, origin, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(version.id),
                str(version.artifact_id),
                version.version_number,
                version.relative_path,
                version.content_hash,
                version.size_bytes,
                version.author,
                version.origin.value,
                version.note,
                version.created_at.isoformat(),
            ),
        )

    async def get(self, version_id: UUID) -> ArtifactVersion | None:
        row = await self._database.fetch_one(
            "SELECT id, artifact_id, version_number, relative_path, content_hash, "
            "size_bytes, author, origin, note, created_at "
            "FROM artifact_versions WHERE id = ?",
            (str(version_id),),
        )
        return _from_row(ArtifactVersion, row) if row is not None else None

    async def get_by_number(self, artifact_id: UUID, version_number: int) -> ArtifactVersion | None:
        row = await self._database.fetch_one(
            "SELECT id, artifact_id, version_number, relative_path, content_hash, "
            "size_bytes, author, origin, note, created_at "
            "FROM artifact_versions WHERE artifact_id = ? AND version_number = ?",
            (str(artifact_id), version_number),
        )
        return _from_row(ArtifactVersion, row) if row is not None else None

    async def list_for_artifact(
        self, artifact_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[ArtifactVersion]:
        return await _paginate(
            self._database,
            ArtifactVersion,
            "SELECT id, artifact_id, version_number, relative_path, content_hash, "
            "size_bytes, author, origin, note, created_at "
            "FROM artifact_versions WHERE artifact_id = ? ORDER BY version_number",
            "SELECT COUNT(*) AS total FROM artifact_versions WHERE artifact_id = ?",
            (str(artifact_id),),
            limit=limit,
            offset=offset,
        )


class SqliteSpecificationRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def get(self, session_id: UUID) -> SessionSpecification | None:
        row = await self._database.fetch_one(
            "SELECT session_id, state_json, updated_at "
            "FROM session_specifications WHERE session_id = ?",
            (str(session_id),),
        )
        if row is None:
            return None
        try:
            state = SpecificationState.model_validate_json(str(row["state_json"]))
        except (ValueError, ValidationError) as exc:
            raise PersistenceError("Stored specification state is not valid") from exc
        try:
            return SessionSpecification.model_validate(
                {
                    "session_id": row["session_id"],
                    "state": state,
                    "updated_at": row["updated_at"],
                }
            )
        except ValidationError as exc:
            raise PersistenceError("Stored session specification metadata is not valid") from exc

    async def save(self, specification: SessionSpecification) -> None:
        state_json = json.dumps(
            specification.state.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        await _write(
            self._database,
            "INSERT INTO session_specifications (session_id, state_json, updated_at) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(session_id) DO UPDATE SET "
            "state_json = excluded.state_json, updated_at = excluded.updated_at",
            (
                str(specification.session_id),
                state_json,
                specification.updated_at.isoformat(),
            ),
        )

    async def delete(self, session_id: UUID) -> bool:
        changed = await _write(
            self._database,
            "DELETE FROM session_specifications WHERE session_id = ?",
            (str(session_id),),
        )
        return changed > 0


def build_sqlite_repositories(database: Database) -> Repositories:
    """Wire all SQLite adapters behind the application ports."""
    return Repositories(
        projects=SqliteProjectRepository(database),
        sessions=SqliteSessionRepository(database),
        artifacts=SqliteArtifactRepository(database),
        artifact_versions=SqliteArtifactVersionRepository(database),
        specifications=SqliteSpecificationRepository(database),
    )
