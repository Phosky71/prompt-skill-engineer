"""SQLite adapters for interview persistence."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.interview.ports import InterviewRepositories
from pse.application.pagination import Page, normalize_pagination
from pse.domain.errors import PersistenceError
from pse.domain.interview import (
    Contradiction,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    SpecificationChange,
)
from pse.domain.models import Session, SessionKind
from pse.infrastructure.database.connection import Database
from pse.infrastructure.repositories.sqlite import _from_row, _write

ModelT = TypeVar("ModelT", bound=BaseModel)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


async def _page(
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


class SqliteInterviewSessionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, interview: InterviewSession) -> None:
        await _write(
            self._database,
            "INSERT INTO interview_sessions "
            "(session_id, initial_idea, closure_reason, specification_artifact_id, "
            "last_turn_sequence, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(interview.session_id),
                interview.initial_idea,
                interview.closure_reason,
                str(interview.specification_artifact_id)
                if interview.specification_artifact_id is not None
                else None,
                interview.last_turn_sequence,
                interview.created_at.isoformat(),
                interview.updated_at.isoformat(),
            ),
        )

    async def get(self, session_id: UUID) -> InterviewSession | None:
        row = await self._database.fetch_one(
            "SELECT session_id, initial_idea, closure_reason, specification_artifact_id, "
            "last_turn_sequence, created_at, updated_at "
            "FROM interview_sessions WHERE session_id = ?",
            (str(session_id),),
        )
        return _from_row(InterviewSession, row) if row is not None else None

    async def update(self, interview: InterviewSession) -> bool:
        changed = await _write(
            self._database,
            "UPDATE interview_sessions SET initial_idea = ?, closure_reason = ?, "
            "specification_artifact_id = ?, last_turn_sequence = ?, updated_at = ? "
            "WHERE session_id = ?",
            (
                interview.initial_idea,
                interview.closure_reason,
                str(interview.specification_artifact_id)
                if interview.specification_artifact_id is not None
                else None,
                interview.last_turn_sequence,
                interview.updated_at.isoformat(),
                str(interview.session_id),
            ),
        )
        return changed > 0

    async def list_sessions(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        kind: SessionKind | None = None,
    ) -> Page[Session]:
        where = "WHERE s.kind = ?" if kind is not None else ""
        parameters: tuple[object, ...] = (kind.value,) if kind is not None else ()
        return await _page(
            self._database,
            Session,
            "SELECT s.id, s.project_id, s.title, s.kind, s.role, s.status, "  # noqa: S608
            "s.created_at, s.updated_at "
            "FROM sessions s INNER JOIN interview_sessions i ON i.session_id = s.id "
            f"{where} ORDER BY s.created_at, s.id",  # noqa: S608 (fixed fragments; values are bound)
            "SELECT COUNT(*) AS total FROM sessions s "  # noqa: S608
            f"INNER JOIN interview_sessions i ON i.session_id = s.id {where}",  # noqa: S608 (fixed fragments; values are bound)
            parameters,
            limit=limit,
            offset=offset,
        )


class SqliteInterviewTurnRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, turn: InterviewTurn) -> None:
        changes = [change.model_dump(mode="json") for change in turn.changes]
        await _write(
            self._database,
            "INSERT INTO interview_turns "
            "(id, session_id, sequence, role, action, status, content, changes_json, "
            "provider, model, request_id, prompt_tokens, completion_tokens, total_tokens, "
            "error_message, related_user_turn_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(turn.id),
                str(turn.session_id),
                turn.sequence,
                turn.role.value,
                turn.action.value,
                turn.status.value,
                turn.content,
                _json(changes),
                turn.provider,
                turn.model,
                turn.request_id,
                turn.prompt_tokens,
                turn.completion_tokens,
                turn.total_tokens,
                turn.error_message,
                str(turn.related_user_turn_id) if turn.related_user_turn_id is not None else None,
                turn.created_at.isoformat(),
            ),
        )

    async def get(self, turn_id: UUID) -> InterviewTurn | None:
        row = await self._database.fetch_one(
            "SELECT * FROM interview_turns WHERE id = ?", (str(turn_id),)
        )
        return _turn_from_row(row) if row is not None else None

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[InterviewTurn]:
        limit, offset = normalize_pagination(limit, offset)
        total_row = await self._database.fetch_one(
            "SELECT COUNT(*) AS total FROM interview_turns WHERE session_id = ?",
            (str(session_id),),
        )
        if total_row is None:
            raise PersistenceError("COUNT query returned no row")
        rows = await self._database.fetch_all(
            "SELECT * FROM interview_turns WHERE session_id = ? ORDER BY sequence LIMIT ? OFFSET ?",
            (str(session_id), limit, offset),
        )
        return Page(
            items=tuple(_turn_from_row(row) for row in rows),
            total=int(total_row["total"]),
            limit=limit,
            offset=offset,
        )

    async def last_for_session(self, session_id: UUID) -> InterviewTurn | None:
        row = await self._database.fetch_one(
            "SELECT * FROM interview_turns WHERE session_id = ? ORDER BY sequence DESC LIMIT 1",
            (str(session_id),),
        )
        return _turn_from_row(row) if row is not None else None


class SqliteInterviewQuestionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, question: InterviewQuestion) -> None:
        await _write(
            self._database,
            "INSERT INTO interview_questions "
            "(id, session_id, dimension, text, rationale, priority, status, "
            "source_turn_id, answered_turn_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(question.id),
                str(question.session_id),
                question.dimension,
                question.text,
                question.rationale,
                question.priority,
                question.status.value,
                str(question.source_turn_id) if question.source_turn_id is not None else None,
                str(question.answered_turn_id) if question.answered_turn_id is not None else None,
                question.created_at.isoformat(),
                question.updated_at.isoformat(),
            ),
        )

    async def get(self, question_id: UUID) -> InterviewQuestion | None:
        row = await self._database.fetch_one(
            "SELECT * FROM interview_questions WHERE id = ?", (str(question_id),)
        )
        return _from_row(InterviewQuestion, row) if row is not None else None

    async def update(self, question: InterviewQuestion) -> bool:
        changed = await _write(
            self._database,
            "UPDATE interview_questions SET dimension = ?, text = ?, rationale = ?, "
            "priority = ?, status = ?, source_turn_id = ?, answered_turn_id = ?, "
            "updated_at = ? WHERE id = ?",
            (
                question.dimension,
                question.text,
                question.rationale,
                question.priority,
                question.status.value,
                str(question.source_turn_id) if question.source_turn_id is not None else None,
                str(question.answered_turn_id) if question.answered_turn_id is not None else None,
                question.updated_at.isoformat(),
                str(question.id),
            ),
        )
        return changed > 0

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[InterviewQuestion]:
        return await _page(
            self._database,
            InterviewQuestion,
            "SELECT * FROM interview_questions WHERE session_id = ? ORDER BY created_at, id",
            "SELECT COUNT(*) AS total FROM interview_questions WHERE session_id = ?",
            (str(session_id),),
            limit=limit,
            offset=offset,
        )


class SqliteContradictionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, contradiction: Contradiction) -> None:
        await _write(
            self._database,
            "INSERT INTO interview_contradictions "
            "(id, session_id, dimension, item_ids_json, knowledge_entry_id, description, "
            "status, resolution, source_turn_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(contradiction.id),
                str(contradiction.session_id),
                contradiction.dimension,
                _json([str(item_id) for item_id in contradiction.item_ids]),
                str(contradiction.knowledge_entry_id)
                if contradiction.knowledge_entry_id is not None
                else None,
                contradiction.description,
                contradiction.status.value,
                contradiction.resolution,
                str(contradiction.source_turn_id)
                if contradiction.source_turn_id is not None
                else None,
                contradiction.created_at.isoformat(),
                contradiction.updated_at.isoformat(),
            ),
        )

    async def get(self, contradiction_id: UUID) -> Contradiction | None:
        row = await self._database.fetch_one(
            "SELECT * FROM interview_contradictions WHERE id = ?",
            (str(contradiction_id),),
        )
        return _contradiction_from_row(row) if row is not None else None

    async def update(self, contradiction: Contradiction) -> bool:
        changed = await _write(
            self._database,
            "UPDATE interview_contradictions SET dimension = ?, item_ids_json = ?, "
            "knowledge_entry_id = ?, description = ?, status = ?, resolution = ?, "
            "updated_at = ? WHERE id = ?",
            (
                contradiction.dimension,
                _json([str(item_id) for item_id in contradiction.item_ids]),
                str(contradiction.knowledge_entry_id)
                if contradiction.knowledge_entry_id is not None
                else None,
                contradiction.description,
                contradiction.status.value,
                contradiction.resolution,
                contradiction.updated_at.isoformat(),
                str(contradiction.id),
            ),
        )
        return changed > 0

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[Contradiction]:
        limit, offset = normalize_pagination(limit, offset)
        total_row = await self._database.fetch_one(
            "SELECT COUNT(*) AS total FROM interview_contradictions WHERE session_id = ?",
            (str(session_id),),
        )
        if total_row is None:
            raise PersistenceError("COUNT query returned no row")
        rows = await self._database.fetch_all(
            "SELECT * FROM interview_contradictions WHERE session_id = ? "
            "ORDER BY created_at, id LIMIT ? OFFSET ?",
            (str(session_id), limit, offset),
        )
        return Page(
            items=tuple(_contradiction_from_row(row) for row in rows),
            total=int(total_row["total"]),
            limit=limit,
            offset=offset,
        )


def _turn_from_row(row: sqlite3.Row) -> InterviewTurn:
    try:
        changes = [
            SpecificationChange.model_validate(item)
            for item in json.loads(str(row["changes_json"]))
        ]
        payload = dict(row)
        payload.pop("changes_json", None)
        payload["changes"] = changes
        return InterviewTurn.model_validate(payload)
    except (ValidationError, ValueError, TypeError) as exc:
        raise PersistenceError("Stored interview turn is not valid") from exc


def _contradiction_from_row(row: sqlite3.Row) -> Contradiction:
    try:
        payload = dict(row)
        payload.pop("item_ids_json", None)
        payload["item_ids"] = tuple(UUID(item) for item in json.loads(str(row["item_ids_json"])))
        return Contradiction.model_validate(payload)
    except (ValidationError, ValueError, TypeError) as exc:
        raise PersistenceError("Stored interview contradiction is not valid") from exc


def build_interview_repositories(database: Database) -> InterviewRepositories:
    return InterviewRepositories(
        sessions=SqliteInterviewSessionRepository(database),
        turns=SqliteInterviewTurnRepository(database),
        questions=SqliteInterviewQuestionRepository(database),
        contradictions=SqliteContradictionRepository(database),
    )
