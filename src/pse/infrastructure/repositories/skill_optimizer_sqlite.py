"""SQLite adapters for imported skills and optimizer analyses."""

from __future__ import annotations

import json
import sqlite3
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.domain.errors import PersistenceError
from pse.domain.skill_optimizer import SkillAnalysis, SkillImport
from pse.infrastructure.database.connection import Database
from pse.infrastructure.repositories.sqlite import _write

ModelT = TypeVar("ModelT", bound=BaseModel)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _load(model_type: type[ModelT], payload: dict[str, object]) -> ModelT:
    try:
        return model_type.model_validate(payload)
    except (ValidationError, ValueError, TypeError) as exc:
        raise PersistenceError(f"Stored {model_type.__name__} is not valid") from exc


def _import(row: sqlite3.Row) -> SkillImport:
    payload = dict(row)
    try:
        payload["report"] = json.loads(str(payload.pop("report_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored skill import report is not valid") from exc
    return _load(SkillImport, payload)


def _analysis(row: sqlite3.Row) -> SkillAnalysis:
    return _load(SkillAnalysis, dict(row))


class SqliteSkillImportRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, record: SkillImport) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_imports "
            "(id, session_id, project_id, generation_id, artifact_id, source_path, "
            "source_label, source_hash, format, status, report_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(record.id),
                str(record.session_id),
                str(record.project_id),
                str(record.generation_id),
                str(record.artifact_id) if record.artifact_id is not None else None,
                record.source_path,
                record.source_label,
                record.source_hash,
                record.format,
                record.status.value,
                _json(record.report.model_dump(mode="json")),
                record.created_at.isoformat(),
                record.updated_at.isoformat(),
            ),
        )

    async def get(self, import_id: UUID) -> SkillImport | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_imports WHERE id = ?", (str(import_id),)
        )
        return _import(row) if row is not None else None

    async def update(self, record: SkillImport) -> bool:
        changed = await _write(
            self._database,
            "UPDATE skill_imports SET artifact_id = ?, source_hash = ?, format = ?, "
            "status = ?, report_json = ?, updated_at = ? WHERE id = ?",
            (
                str(record.artifact_id) if record.artifact_id is not None else None,
                record.source_hash,
                record.format,
                record.status.value,
                _json(record.report.model_dump(mode="json")),
                record.updated_at.isoformat(),
                str(record.id),
            ),
        )
        return changed > 0

    async def latest_for_session(self, session_id: UUID) -> SkillImport | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_imports WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(session_id),),
        )
        return _import(row) if row is not None else None

    async def find_by_source_hash(self, source_hash: str) -> tuple[SkillImport, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_imports WHERE source_hash = ? ORDER BY created_at DESC, id DESC",
            (source_hash,),
        )
        return tuple(_import(row) for row in rows)

    async def list(self, *, limit: int = 50, offset: int = 0) -> tuple[SkillImport, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_imports ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        return tuple(_import(row) for row in rows)

    async def count(self) -> int:
        row = await self._database.fetch_one("SELECT COUNT(*) AS total FROM skill_imports")
        return int(row["total"]) if row is not None else 0


class SqliteSkillAnalysisRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, analysis: SkillAnalysis) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_analyses "
            "(id, import_id, generation_id, review_id, status, input_hash, provider, "
            "model, request_id, prompt_tokens, completion_tokens, total_tokens, "
            "error_message, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(analysis.id),
                str(analysis.import_id),
                str(analysis.generation_id),
                str(analysis.review_id) if analysis.review_id is not None else None,
                analysis.status.value,
                analysis.input_hash,
                analysis.provider,
                analysis.model,
                analysis.request_id,
                analysis.prompt_tokens,
                analysis.completion_tokens,
                analysis.total_tokens,
                analysis.error_message,
                analysis.created_at.isoformat(),
                analysis.updated_at.isoformat(),
            ),
        )

    async def update(self, analysis: SkillAnalysis) -> bool:
        changed = await _write(
            self._database,
            "UPDATE skill_analyses SET review_id = ?, status = ?, provider = ?, "
            "model = ?, request_id = ?, prompt_tokens = ?, completion_tokens = ?, "
            "total_tokens = ?, error_message = ?, updated_at = ? WHERE id = ?",
            (
                str(analysis.review_id) if analysis.review_id is not None else None,
                analysis.status.value,
                analysis.provider,
                analysis.model,
                analysis.request_id,
                analysis.prompt_tokens,
                analysis.completion_tokens,
                analysis.total_tokens,
                analysis.error_message,
                analysis.updated_at.isoformat(),
                str(analysis.id),
            ),
        )
        return changed > 0

    async def get(self, analysis_id: UUID) -> SkillAnalysis | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_analyses WHERE id = ?", (str(analysis_id),)
        )
        return _analysis(row) if row is not None else None

    async def latest_for_import(self, import_id: UUID) -> SkillAnalysis | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_analyses WHERE import_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(import_id),),
        )
        return _analysis(row) if row is not None else None

    async def list_pending(self) -> tuple[SkillAnalysis, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_analyses WHERE status = 'pending' ORDER BY created_at, id"
        )
        return tuple(_analysis(row) for row in rows)


def build_optimizer_repositories(database: Database) -> OptimizerRepositories:
    return OptimizerRepositories(
        imports=SqliteSkillImportRepository(database),
        analyses=SqliteSkillAnalysisRepository(database),
    )


__all__ = [
    "SqliteSkillAnalysisRepository",
    "SqliteSkillImportRepository",
    "build_optimizer_repositories",
]
