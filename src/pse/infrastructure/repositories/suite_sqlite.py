"""SQLite persistence for suites, immutable versions, reviews and impacts."""

from __future__ import annotations

import json
import sqlite3
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.suite.ports import SuiteRepositories
from pse.domain.errors import PersistenceError
from pse.domain.suite import (
    SuiteChangeSet,
    SuiteDefinition,
    SuiteImpactReport,
    SuiteReview,
    SuiteVersion,
)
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


def _suite(row: sqlite3.Row) -> SuiteDefinition:
    payload = dict(row)
    try:
        definition = json.loads(str(payload.pop("definition_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored suite definition is not valid") from exc
    return _load(SuiteDefinition, definition)


def _version(row: sqlite3.Row) -> SuiteVersion:
    payload = dict(row)
    try:
        definition = json.loads(str(payload.pop("definition_json")))
        payload["definition"] = definition
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored suite version is not valid") from exc
    return _load(SuiteVersion, payload)


def _review(row: sqlite3.Row) -> SuiteReview:
    payload = dict(row)
    try:
        payload["findings"] = json.loads(str(payload.pop("findings_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored suite review is not valid") from exc
    return _load(SuiteReview, payload)


def _impact(row: sqlite3.Row) -> SuiteImpactReport:
    payload = dict(row)
    try:
        report = json.loads(str(payload.pop("report_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored suite impact is not valid") from exc
    return _load(SuiteImpactReport, report)


def _change(row: sqlite3.Row) -> SuiteChangeSet:
    payload = dict(row)
    try:
        payload["items"] = json.loads(str(payload.pop("items_json")))
        raw_impact = payload.pop("impact_json", None)
        payload["impact"] = json.loads(str(raw_impact)) if raw_impact else None
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored suite change set is not valid") from exc
    return _load(SuiteChangeSet, payload)


class SqliteSuiteRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, suite: SuiteDefinition) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_suites "
            "(id, name, description, version, status, definition_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(suite.id),
                suite.name,
                suite.description,
                suite.version,
                suite.status.value,
                _json(suite.model_dump(mode="json")),
                suite.created_at.isoformat(),
                suite.updated_at.isoformat(),
            ),
        )

    async def get(self, suite_id: UUID) -> SuiteDefinition | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_suites WHERE id = ?", (str(suite_id),)
        )
        return _suite(row) if row is not None else None

    async def update(self, suite: SuiteDefinition) -> bool:
        changed = await _write(
            self._database,
            "UPDATE skill_suites SET name = ?, description = ?, version = ?, "
            "status = ?, definition_json = ?, updated_at = ? WHERE id = ?",
            (
                suite.name,
                suite.description,
                suite.version,
                suite.status.value,
                _json(suite.model_dump(mode="json")),
                suite.updated_at.isoformat(),
                str(suite.id),
            ),
        )
        return changed > 0

    async def list(self, *, limit: int = 50, offset: int = 0) -> tuple[SuiteDefinition, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_suites ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )
        return tuple(_suite(row) for row in rows)

    async def count(self) -> int:
        row = await self._database.fetch_one("SELECT COUNT(*) AS total FROM skill_suites")
        return int(row["total"]) if row is not None else 0


class SqliteSuiteVersionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, version: SuiteVersion) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_suite_versions "
            "(id, suite_id, version, definition_json, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(version.id),
                str(version.suite_id),
                version.version,
                _json(version.definition.model_dump(mode="json")),
                version.note,
                version.created_at.isoformat(),
            ),
        )

    async def get(self, suite_id: UUID, version: int) -> SuiteVersion | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_suite_versions WHERE suite_id = ? AND version = ?",
            (str(suite_id), version),
        )
        return _version(row) if row is not None else None

    async def delete(self, suite_id: UUID, version: int) -> bool:
        changed = await _write(
            self._database,
            "DELETE FROM skill_suite_versions WHERE suite_id = ? AND version = ?",
            (str(suite_id), version),
        )
        return changed > 0

    async def list_for_suite(self, suite_id: UUID) -> tuple[SuiteVersion, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_suite_versions WHERE suite_id = ? ORDER BY version DESC",
            (str(suite_id),),
        )
        return tuple(_version(row) for row in rows)


class SqliteSuiteReviewRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, review: SuiteReview) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_suite_reviews "
            "(id, suite_id, suite_version, verdict, findings_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(review.id),
                str(review.suite_id),
                review.suite_version,
                review.verdict.value,
                _json([finding.model_dump(mode="json") for finding in review.findings]),
                review.created_at.isoformat(),
            ),
        )

    async def latest(self, suite_id: UUID) -> SuiteReview | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_suite_reviews WHERE suite_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(suite_id),),
        )
        return _review(row) if row is not None else None


class SqliteSuiteImpactRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, impact: SuiteImpactReport) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_suite_impacts "
            "(id, suite_id, suite_version, report_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                str(impact.id),
                str(impact.suite_id),
                impact.suite_version,
                _json(impact.model_dump(mode="json")),
                impact.created_at.isoformat(),
            ),
        )

    async def latest(self, suite_id: UUID) -> SuiteImpactReport | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_suite_impacts WHERE suite_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(suite_id),),
        )
        return _impact(row) if row is not None else None


class SqliteSuiteChangeRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, change: SuiteChangeSet) -> None:
        await _write(
            self._database,
            "INSERT INTO skill_suite_changes "
            "(id, suite_id, base_suite_version, target_suite_version, items_json, "
            "impact_json, status, error_message, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(change.id),
                str(change.suite_id),
                change.base_suite_version,
                change.target_suite_version,
                _json([item.model_dump(mode="json") for item in change.items]),
                (
                    _json(change.impact.model_dump(mode="json"))
                    if change.impact is not None
                    else None
                ),
                change.status.value,
                change.error_message,
                change.created_at.isoformat(),
                change.updated_at.isoformat(),
            ),
        )

    async def update(self, change: SuiteChangeSet) -> bool:
        changed = await _write(
            self._database,
            "UPDATE skill_suite_changes SET target_suite_version = ?, items_json = ?, "
            "impact_json = ?, status = ?, error_message = ?, updated_at = ? WHERE id = ?",
            (
                change.target_suite_version,
                _json([item.model_dump(mode="json") for item in change.items]),
                (
                    _json(change.impact.model_dump(mode="json"))
                    if change.impact is not None
                    else None
                ),
                change.status.value,
                change.error_message,
                change.updated_at.isoformat(),
                str(change.id),
            ),
        )
        return changed > 0

    async def get(self, change_id: UUID) -> SuiteChangeSet | None:
        row = await self._database.fetch_one(
            "SELECT * FROM skill_suite_changes WHERE id = ?", (str(change_id),)
        )
        return _change(row) if row is not None else None

    async def list_for_suite(self, suite_id: UUID) -> tuple[SuiteChangeSet, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_suite_changes WHERE suite_id = ? "
            "ORDER BY created_at DESC, id DESC",
            (str(suite_id),),
        )
        return tuple(_change(row) for row in rows)

    async def list_pending(self) -> tuple[SuiteChangeSet, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM skill_suite_changes "
            "WHERE status IN ('proposed', 'accepted', 'applying') "
            "ORDER BY created_at, id"
        )
        return tuple(_change(row) for row in rows)


def build_suite_repositories(database: Database) -> SuiteRepositories:
    return SuiteRepositories(
        suites=SqliteSuiteRepository(database),
        versions=SqliteSuiteVersionRepository(database),
        reviews=SqliteSuiteReviewRepository(database),
        impacts=SqliteSuiteImpactRepository(database),
        changes=SqliteSuiteChangeRepository(database),
    )


__all__ = [
    "SqliteSuiteChangeRepository",
    "SqliteSuiteImpactRepository",
    "SqliteSuiteRepository",
    "SqliteSuiteReviewRepository",
    "SqliteSuiteVersionRepository",
    "build_suite_repositories",
]
