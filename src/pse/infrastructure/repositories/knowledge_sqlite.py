"""SQLite persistence and search for Project Knowledge."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Sequence
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.knowledge.ports import KnowledgeEntryFilters, KnowledgeRepositories
from pse.application.pagination import Page, normalize_pagination
from pse.domain.errors import PersistenceError
from pse.domain.knowledge import (
    KnowledgeAnalysis,
    KnowledgeContextPackage,
    KnowledgeEntry,
    KnowledgeEntryVersion,
    KnowledgeImportJob,
    KnowledgeLink,
    KnowledgeLinkKind,
    KnowledgeProjectProfile,
    KnowledgeProposal,
    KnowledgeRelation,
    KnowledgeSendLog,
    KnowledgeSessionContext,
    KnowledgeTypeDefinition,
    KnowledgeUsage,
)
from pse.domain.models import utc_now
from pse.infrastructure.database.connection import Database
from pse.infrastructure.repositories.sqlite import _write

ModelT = TypeVar("ModelT", bound=BaseModel)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _loads(value: str | None) -> object:
    if value is None:
        return None
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise PersistenceError("Stored knowledge JSON is invalid") from error


def _validated(model_type: type[ModelT], payload: dict[str, object]) -> ModelT:
    try:
        return model_type.model_validate(payload)
    except (ValidationError, ValueError, TypeError) as error:
        raise PersistenceError(f"Stored {model_type.__name__} is not valid") from error


def _profile(row: sqlite3.Row) -> KnowledgeProjectProfile:
    payload = dict(row)
    payload["policy"] = _loads(str(payload.pop("policy_json")))
    return _validated(KnowledgeProjectProfile, payload)


def _type(row: sqlite3.Row) -> KnowledgeTypeDefinition:
    payload = dict(row)
    payload["expected_dimensions"] = _loads(str(payload.pop("expected_dimensions_json")))
    payload["sensitive"] = bool(payload["sensitive"])
    payload["order"] = payload.pop("sort_order")
    payload.pop("created_at", None)
    return _validated(KnowledgeTypeDefinition, payload)


def _entry(row: sqlite3.Row) -> KnowledgeEntry:
    payload = dict(row)
    payload["tags"] = _loads(str(payload.pop("tags_json")))
    payload["details"] = _loads(str(payload.pop("details_json")))
    payload["has_secrets"] = bool(payload["has_secrets"])
    return _validated(KnowledgeEntry, payload)


def _version(row: sqlite3.Row) -> KnowledgeEntryVersion:
    payload = dict(row)
    payload["details"] = _loads(str(payload.pop("details_json")))
    return _validated(KnowledgeEntryVersion, payload)


def _link(row: sqlite3.Row) -> KnowledgeLink:
    return _validated(KnowledgeLink, dict(row))


def _relation(row: sqlite3.Row) -> KnowledgeRelation:
    return _validated(KnowledgeRelation, dict(row))


def _import(row: sqlite3.Row) -> KnowledgeImportJob:
    payload = dict(row)
    payload["files"] = _loads(str(payload.pop("files_json")))
    payload["created_entry_ids"] = _loads(str(payload.pop("created_entry_ids_json")))
    return _validated(KnowledgeImportJob, payload)


def _package(row: sqlite3.Row) -> KnowledgeContextPackage:
    payload = dict(row)
    payload["items"] = _loads(str(payload.pop("items_json")))
    return _validated(KnowledgeContextPackage, payload)


def _send(row: sqlite3.Row) -> KnowledgeSendLog:
    payload = dict(row)
    payload["entry_ids"] = _loads(str(payload.pop("entry_ids_json")))
    return _validated(KnowledgeSendLog, payload)


def _usage(row: sqlite3.Row) -> KnowledgeUsage:
    return _validated(KnowledgeUsage, dict(row))


def _session_context(row: sqlite3.Row) -> KnowledgeSessionContext:
    return _validated(KnowledgeSessionContext, dict(row))


def _proposal(row: sqlite3.Row) -> KnowledgeProposal:
    payload = dict(row)
    payload["details"] = _loads(str(payload.pop("details_json")))
    return _validated(KnowledgeProposal, payload)


def _analysis(row: sqlite3.Row) -> KnowledgeAnalysis:
    payload = dict(row)
    payload["findings"] = _loads(str(payload.pop("findings_json")))
    return _validated(KnowledgeAnalysis, payload)


async def _page(
    database: Database,
    select_sql: str,
    count_sql: str,
    parameters: Sequence[object],
    convert: Callable[[sqlite3.Row], ModelT],
    *,
    limit: int,
    offset: int,
) -> Page[ModelT]:
    limit, offset = normalize_pagination(limit, offset)
    total_row = await database.fetch_one(count_sql, parameters)
    if total_row is None:
        raise PersistenceError("COUNT query returned no row")
    rows = await database.fetch_all(f"{select_sql} LIMIT ? OFFSET ?", (*parameters, limit, offset))
    items = tuple(convert(row) for row in rows)
    return Page(items=items, total=int(total_row["total"]), limit=limit, offset=offset)


class SqliteKnowledgeProjectRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, profile: KnowledgeProjectProfile) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_profiles "
            "(project_id, status, policy_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                str(profile.project_id),
                profile.status.value,
                _json(profile.policy.model_dump(mode="json")),
                profile.created_at.isoformat(),
                profile.updated_at.isoformat(),
            ),
        )

    async def get(self, project_id: UUID) -> KnowledgeProjectProfile | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_profiles WHERE project_id = ?", (str(project_id),)
        )
        return _profile(row) if row is not None else None

    async def update(self, profile: KnowledgeProjectProfile) -> bool:
        changed = await _write(
            self._database,
            "UPDATE knowledge_profiles SET status = ?, policy_json = ?, updated_at = ? "
            "WHERE project_id = ?",
            (
                profile.status.value,
                _json(profile.policy.model_dump(mode="json")),
                profile.updated_at.isoformat(),
                str(profile.project_id),
            ),
        )
        return changed > 0

    async def list(self, *, limit: int = 50, offset: int = 0) -> Page[KnowledgeProjectProfile]:
        return await _page(
            self._database,
            "SELECT * FROM knowledge_profiles ORDER BY updated_at DESC, project_id",
            "SELECT COUNT(*) AS total FROM knowledge_profiles",
            (),
            _profile,
            limit=limit,
            offset=offset,
        )


class SqliteKnowledgeTypeRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def ensure(self, definitions: tuple[KnowledgeTypeDefinition, ...]) -> None:
        for definition in definitions:
            await _write(
                self._database,
                "INSERT OR IGNORE INTO knowledge_types "
                "(key, label, description, sensitive, expected_dimensions_json, "
                "sort_order, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    definition.key,
                    definition.label,
                    definition.description,
                    int(definition.sensitive),
                    _json(list(definition.expected_dimensions)),
                    definition.order,
                    utc_now().isoformat(),
                ),
            )

    async def list(self) -> tuple[KnowledgeTypeDefinition, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_types ORDER BY sort_order, key"
        )
        return tuple(_type(row) for row in rows)

    async def get(self, key: str) -> KnowledgeTypeDefinition | None:
        row = await self._database.fetch_one("SELECT * FROM knowledge_types WHERE key = ?", (key,))
        return _type(row) if row is not None else None


class SqliteKnowledgeEntryRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, entry: KnowledgeEntry) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_entries "
            "(id, project_id, stable_key, type_key, title, tags_json, state, status, origin, "
            "source_ref, source_hash, content_hash, artifact_id, artifact_version, freshness, "
            "freshness_reason, has_secrets, details_json, import_job_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(entry.id),
                str(entry.project_id),
                entry.stable_key,
                entry.type_key,
                entry.title,
                _json(list(entry.tags)),
                entry.state.value,
                entry.status.value,
                entry.origin.value,
                entry.source_ref,
                entry.source_hash,
                entry.content_hash,
                str(entry.artifact_id),
                entry.artifact_version,
                entry.freshness.value,
                entry.freshness_reason,
                int(entry.has_secrets),
                _json(entry.details),
                str(entry.import_job_id) if entry.import_job_id is not None else None,
                entry.created_at.isoformat(),
                entry.updated_at.isoformat(),
            ),
        )

    async def get(self, entry_id: UUID) -> KnowledgeEntry | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_entries WHERE id = ?", (str(entry_id),)
        )
        return _entry(row) if row is not None else None

    async def update(self, entry: KnowledgeEntry) -> bool:
        changed = await _write(
            self._database,
            "UPDATE knowledge_entries SET stable_key = ?, type_key = ?, title = ?, "
            "tags_json = ?, state = ?, status = ?, origin = ?, source_ref = ?, "
            "source_hash = ?, content_hash = ?, artifact_id = ?, artifact_version = ?, "
            "freshness = ?, freshness_reason = ?, has_secrets = ?, details_json = ?, "
            "import_job_id = ?, updated_at = ? WHERE id = ?",
            (
                entry.stable_key,
                entry.type_key,
                entry.title,
                _json(list(entry.tags)),
                entry.state.value,
                entry.status.value,
                entry.origin.value,
                entry.source_ref,
                entry.source_hash,
                entry.content_hash,
                str(entry.artifact_id),
                entry.artifact_version,
                entry.freshness.value,
                entry.freshness_reason,
                int(entry.has_secrets),
                _json(entry.details),
                str(entry.import_job_id) if entry.import_job_id is not None else None,
                entry.updated_at.isoformat(),
                str(entry.id),
            ),
        )
        return changed > 0

    def _filters(
        self,
        project_id: UUID,
        filters: KnowledgeEntryFilters | None,
        include_deleted: bool,
    ) -> tuple[str, list[object]]:
        clauses = ["project_id = ?"]
        parameters: list[object] = [str(project_id)]
        if not include_deleted:
            clauses.append("status = 'active'")
        if filters is not None:
            for column, value in (
                ("type_key", filters.type_key),
                ("state", filters.state),
                ("freshness", filters.freshness),
                ("origin", filters.origin),
            ):
                if value:
                    clauses.append(f"{column} = ?")
                    parameters.append(value)
            if filters.tag:
                clauses.append("tags_json LIKE ?")
                parameters.append(f'%"{filters.tag}"%')
            if not filters.include_archived and not include_deleted:
                clauses.append("status = 'active'")
        return " AND ".join(clauses), parameters

    async def list_for_project(
        self,
        project_id: UUID,
        *,
        filters: KnowledgeEntryFilters | None = None,
        include_deleted: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[KnowledgeEntry]:
        where, parameters = self._filters(project_id, filters, include_deleted)
        return await _page(
            self._database,
            f"SELECT * FROM knowledge_entries WHERE {where} ORDER BY updated_at DESC, id",  # noqa: S608 (fixed fragments; values are bound)
            f"SELECT COUNT(*) AS total FROM knowledge_entries WHERE {where}",  # noqa: S608 (fixed fragments; values are bound)
            parameters,
            _entry,
            limit=limit,
            offset=offset,
        )

    async def list_all(
        self,
        project_id: UUID,
        *,
        include_deleted: bool = False,
        limit: int = 5_000,
    ) -> tuple[KnowledgeEntry, ...]:
        where, parameters = self._filters(project_id, None, include_deleted)
        rows = await self._database.fetch_all(
            f"SELECT * FROM knowledge_entries WHERE {where} LIMIT ?",  # noqa: S608 (fixed fragments; values are bound)
            (*parameters, min(limit, 20_000)),
        )
        return tuple(_entry(row) for row in rows)

    async def list_by_ids(self, entry_ids: tuple[UUID, ...]) -> tuple[KnowledgeEntry, ...]:
        if not entry_ids:
            return ()
        placeholders = ",".join("?" for _ in entry_ids)
        rows = await self._database.fetch_all(
            f"SELECT * FROM knowledge_entries WHERE id IN ({placeholders})",  # noqa: S608 (fixed fragments; values are bound)
            tuple(str(entry_id) for entry_id in entry_ids),
        )
        return tuple(_entry(row) for row in rows)

    async def count(self, project_id: UUID) -> int:
        row = await self._database.fetch_one(
            "SELECT COUNT(*) AS total FROM knowledge_entries WHERE project_id = ?",
            (str(project_id),),
        )
        return int(row["total"]) if row is not None else 0


class SqliteKnowledgeVersionRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, version: KnowledgeEntryVersion) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_entry_versions "
            "(id, entry_id, version, artifact_version, title, content_hash, state, "
            "freshness, details_json, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(version.id),
                str(version.entry_id),
                version.version,
                version.artifact_version,
                version.title,
                version.content_hash,
                version.state.value,
                version.freshness.value,
                _json(version.details),
                version.note,
                version.created_at.isoformat(),
            ),
        )

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeEntryVersion, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_entry_versions WHERE entry_id = ? ORDER BY version DESC",
            (str(entry_id),),
        )
        return tuple(_version(row) for row in rows)

    async def get(self, entry_id: UUID, version: int) -> KnowledgeEntryVersion | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_entry_versions WHERE entry_id = ? AND version = ?",
            (str(entry_id), version),
        )
        return _version(row) if row is not None else None


class SqliteKnowledgeLinkRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, link: KnowledgeLink) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_links "
            "(id, project_id, entry_id, target_kind, target_id, label, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(link.id),
                str(link.project_id),
                str(link.entry_id),
                link.target_kind.value,
                str(link.target_id),
                link.label,
                link.created_at.isoformat(),
            ),
        )

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeLink, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_links WHERE entry_id = ? ORDER BY created_at, id",
            (str(entry_id),),
        )
        return tuple(_link(row) for row in rows)

    async def list_for_target(
        self, project_id: UUID, kind: KnowledgeLinkKind, target_id: UUID
    ) -> tuple[KnowledgeLink, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_links WHERE project_id = ? AND target_kind = ? "
            "AND target_id = ? ORDER BY created_at, id",
            (str(project_id), kind.value, str(target_id)),
        )
        return tuple(_link(row) for row in rows)


class SqliteKnowledgeEntityLinkRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, project_id: UUID, kind: str, entity_id: UUID, *, note: str = "") -> None:
        await _write(
            self._database,
            "INSERT OR IGNORE INTO knowledge_entity_links "
            "(project_id, kind, entity_id, note, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(project_id), kind, str(entity_id), note, utc_now().isoformat()),
        )

    async def list_for_project(self, project_id: UUID) -> tuple[tuple[str, UUID], ...]:
        rows = await self._database.fetch_all(
            "SELECT kind, entity_id FROM knowledge_entity_links WHERE project_id = ? "
            "ORDER BY kind, entity_id",
            (str(project_id),),
        )
        return tuple((str(row["kind"]), UUID(str(row["entity_id"]))) for row in rows)

    async def list_for_entity(self, kind: str, entity_id: UUID) -> tuple[UUID, ...]:
        rows = await self._database.fetch_all(
            "SELECT project_id FROM knowledge_entity_links WHERE kind = ? AND entity_id = ?",
            (kind, str(entity_id)),
        )
        return tuple(UUID(str(row["project_id"])) for row in rows)


class SqliteKnowledgeRelationRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, relation: KnowledgeRelation) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_relations "
            "(id, project_id, from_entry_id, to_entry_id, kind, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(relation.id),
                str(relation.project_id),
                str(relation.from_entry_id),
                str(relation.to_entry_id),
                relation.kind.value,
                relation.note,
                relation.created_at.isoformat(),
            ),
        )

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeRelation, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_relations WHERE from_entry_id = ? OR to_entry_id = ? "
            "ORDER BY created_at, id",
            (str(entry_id), str(entry_id)),
        )
        return tuple(_relation(row) for row in rows)

    async def list_for_project(self, project_id: UUID) -> tuple[KnowledgeRelation, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_relations WHERE project_id = ? ORDER BY created_at, id",
            (str(project_id),),
        )
        return tuple(_relation(row) for row in rows)


class SqliteKnowledgeImportRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, job: KnowledgeImportJob) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_imports "
            "(id, project_id, source_label, source_hash, status, files_json, "
            "created_entry_ids_json, error_message, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(job.id),
                str(job.project_id),
                job.source_label,
                job.source_hash,
                job.status.value,
                _json([item.model_dump(mode="json") for item in job.files]),
                _json([str(item) for item in job.created_entry_ids]),
                job.error_message,
                job.created_at.isoformat(),
                job.updated_at.isoformat(),
            ),
        )

    async def update(self, job: KnowledgeImportJob) -> bool:
        changed = await _write(
            self._database,
            "UPDATE knowledge_imports SET status = ?, files_json = ?, "
            "created_entry_ids_json = ?, error_message = ?, updated_at = ? WHERE id = ?",
            (
                job.status.value,
                _json([item.model_dump(mode="json") for item in job.files]),
                _json([str(item) for item in job.created_entry_ids]),
                job.error_message,
                job.updated_at.isoformat(),
                str(job.id),
            ),
        )
        return changed > 0

    async def get(self, job_id: UUID) -> KnowledgeImportJob | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_imports WHERE id = ?", (str(job_id),)
        )
        return _import(row) if row is not None else None

    async def list_applying(self) -> tuple[KnowledgeImportJob, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_imports WHERE status = 'applying' ORDER BY created_at, id"
        )
        return tuple(_import(row) for row in rows)


class SqliteKnowledgePackageRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, package: KnowledgeContextPackage) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_context_packages "
            "(id, project_id, task, purpose, items_json, omitted_summary, budget_chars, "
            "budget_tokens, rendered_text, rendered_hash, approved_hash, status, created_at, "
            "approved_at, sent_at, source_kind, source_label, source_scan_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(package.id),
                str(package.project_id),
                package.task,
                package.purpose,
                _json([item.model_dump(mode="json") for item in package.items]),
                package.omitted_summary,
                package.budget_chars,
                package.budget_tokens,
                package.rendered_text,
                package.rendered_hash,
                package.approved_hash,
                package.status.value,
                package.created_at.isoformat(),
                package.approved_at.isoformat() if package.approved_at else None,
                package.sent_at.isoformat() if package.sent_at else None,
                package.source_kind.value,
                package.source_label,
                package.source_scan_hash,
            ),
        )

    async def update(self, package: KnowledgeContextPackage) -> bool:
        changed = await _write(
            self._database,
            "UPDATE knowledge_context_packages SET items_json = ?, omitted_summary = ?, "
            "rendered_text = ?, rendered_hash = ?, approved_hash = ?, status = ?, "
            "approved_at = ?, sent_at = ?, source_kind = ?, source_label = ?, "
            "source_scan_hash = ? WHERE id = ?",
            (
                _json([item.model_dump(mode="json") for item in package.items]),
                package.omitted_summary,
                package.rendered_text,
                package.rendered_hash,
                package.approved_hash,
                package.status.value,
                package.approved_at.isoformat() if package.approved_at else None,
                package.sent_at.isoformat() if package.sent_at else None,
                package.source_kind.value,
                package.source_label,
                package.source_scan_hash,
                str(package.id),
            ),
        )
        return changed > 0

    async def get(self, package_id: UUID) -> KnowledgeContextPackage | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_context_packages WHERE id = ?", (str(package_id),)
        )
        return _package(row) if row is not None else None

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[KnowledgeContextPackage]:
        return await _page(
            self._database,
            "SELECT * FROM knowledge_context_packages WHERE project_id = ? "
            "ORDER BY created_at DESC, id",
            "SELECT COUNT(*) AS total FROM knowledge_context_packages WHERE project_id = ?",
            (str(project_id),),
            _package,
            limit=limit,
            offset=offset,
        )


class SqliteKnowledgeSendRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, entry: KnowledgeSendLog) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_sends "
            "(id, package_id, project_id, provider, model, purpose, package_hash, "
            "content_chars, estimated_tokens, entry_ids_json, status, error_type, created_at, "
            "source_scan_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(entry.id),
                str(entry.package_id),
                str(entry.project_id),
                entry.provider,
                entry.model,
                entry.purpose,
                entry.package_hash,
                entry.content_chars,
                entry.estimated_tokens,
                _json([str(item) for item in entry.entry_ids]),
                entry.status.value,
                entry.error_type,
                entry.created_at.isoformat(),
                entry.source_scan_hash,
            ),
        )

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[KnowledgeSendLog]:
        return await _page(
            self._database,
            "SELECT * FROM knowledge_sends WHERE project_id = ? ORDER BY created_at DESC, id",
            "SELECT COUNT(*) AS total FROM knowledge_sends WHERE project_id = ?",
            (str(project_id),),
            _send,
            limit=limit,
            offset=offset,
        )


class SqliteKnowledgeUsageRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, usage: KnowledgeUsage) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_usages "
            "(id, package_id, project_id, target_kind, target_id, purpose, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(usage.id),
                str(usage.package_id),
                str(usage.project_id),
                usage.target_kind,
                str(usage.target_id),
                usage.purpose,
                usage.created_at.isoformat(),
            ),
        )

    async def list_for_target(
        self, target_kind: str, target_id: UUID
    ) -> tuple[KnowledgeUsage, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_usages WHERE target_kind = ? AND target_id = ? "
            "ORDER BY created_at, id",
            (target_kind, str(target_id)),
        )
        return tuple(_usage(row) for row in rows)

    async def list_for_package(self, package_id: UUID) -> tuple[KnowledgeUsage, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_usages WHERE package_id = ? ORDER BY created_at, id",
            (str(package_id),),
        )
        return tuple(_usage(row) for row in rows)


class SqliteKnowledgeSessionContextRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def attach(self, session_id: UUID, package_id: UUID | None) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_session_contexts (session_id, package_id, attached_at) "
            "VALUES (?, ?, ?) ON CONFLICT(session_id) DO UPDATE SET "
            "package_id = excluded.package_id, attached_at = excluded.attached_at",
            (
                str(session_id),
                str(package_id) if package_id is not None else None,
                utc_now().isoformat(),
            ),
        )

    async def get(self, session_id: UUID) -> KnowledgeSessionContext | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_session_contexts WHERE session_id = ?",
            (str(session_id),),
        )
        return _session_context(row) if row is not None else None


class SqliteKnowledgeProposalRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, proposal: KnowledgeProposal) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_proposals "
            "(id, project_id, session_id, entry_id, kind, type_key, title, content, "
            "details_json, justification, diff, base_version, status, applied_entry_id, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(proposal.id),
                str(proposal.project_id),
                str(proposal.session_id) if proposal.session_id else None,
                str(proposal.entry_id) if proposal.entry_id else None,
                proposal.kind.value,
                proposal.type_key,
                proposal.title,
                proposal.content,
                _json(proposal.details),
                proposal.justification,
                proposal.diff,
                proposal.base_version,
                proposal.status.value,
                str(proposal.applied_entry_id) if proposal.applied_entry_id else None,
                proposal.created_at.isoformat(),
                proposal.updated_at.isoformat(),
            ),
        )

    async def update(self, proposal: KnowledgeProposal) -> bool:
        changed = await _write(
            self._database,
            "UPDATE knowledge_proposals SET status = ?, applied_entry_id = ?, updated_at = ? "
            "WHERE id = ?",
            (
                proposal.status.value,
                str(proposal.applied_entry_id) if proposal.applied_entry_id else None,
                proposal.updated_at.isoformat(),
                str(proposal.id),
            ),
        )
        return changed > 0

    async def get(self, proposal_id: UUID) -> KnowledgeProposal | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_proposals WHERE id = ?", (str(proposal_id),)
        )
        return _proposal(row) if row is not None else None

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 100
    ) -> tuple[KnowledgeProposal, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_proposals WHERE project_id = ? "
            "ORDER BY created_at DESC, id LIMIT ?",
            (str(project_id), limit),
        )
        return tuple(_proposal(row) for row in rows)

    async def list_for_session(self, session_id: UUID) -> tuple[KnowledgeProposal, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM knowledge_proposals WHERE session_id = ? ORDER BY created_at, id",
            (str(session_id),),
        )
        return tuple(_proposal(row) for row in rows)


class SqliteKnowledgeAnalysisRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, analysis: KnowledgeAnalysis) -> None:
        await _write(
            self._database,
            "INSERT INTO knowledge_analyses "
            "(id, project_id, package_id, findings_json, score, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(analysis.id),
                str(analysis.project_id),
                str(analysis.package_id) if analysis.package_id else None,
                _json([item.model_dump(mode="json") for item in analysis.findings]),
                analysis.score,
                analysis.created_at.isoformat(),
            ),
        )

    async def latest(self, project_id: UUID) -> KnowledgeAnalysis | None:
        row = await self._database.fetch_one(
            "SELECT * FROM knowledge_analyses WHERE project_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(project_id),),
        )
        return _analysis(row) if row is not None else None


class SqliteKnowledgeSearchIndex:
    """Normal search index plus an optional FTS5 acceleration table."""

    def __init__(self, database: Database, *, use_fts: bool = True) -> None:
        self._database = database
        self._fts_available = use_fts
        self._initialised = False

    @property
    def fts_available(self) -> bool:
        return self._fts_available

    async def initialise(self) -> None:
        if self._initialised:
            return
        self._initialised = True
        if not self._fts_available:
            return
        try:
            await self._database.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5("
                "entry_id UNINDEXED, project_id UNINDEXED, title, content, tags)"
            )
        except PersistenceError:
            self._fts_available = False

    async def index(
        self,
        entry: KnowledgeEntry,
        *,
        title: str,
        content: str,
        tags: str,
    ) -> None:
        await self.initialise()
        await _write(
            self._database,
            "INSERT INTO knowledge_search (entry_id, project_id, title, content, tags, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(entry_id) DO UPDATE SET "
            "project_id = excluded.project_id, title = excluded.title, "
            "content = excluded.content, tags = excluded.tags, "
            "updated_at = excluded.updated_at",
            (
                str(entry.id),
                str(entry.project_id),
                title,
                content,
                tags,
                entry.updated_at.isoformat(),
            ),
        )
        if not self._fts_available:
            return
        try:
            await self._database.execute(
                "DELETE FROM knowledge_fts WHERE entry_id = ?", (str(entry.id),)
            )
            await self._database.execute(
                "INSERT INTO knowledge_fts (entry_id, project_id, title, content, tags) "
                "VALUES (?, ?, ?, ?, ?)",
                (str(entry.id), str(entry.project_id), title, content, tags),
            )
        except PersistenceError:
            self._fts_available = False

    async def remove(self, entry_id: UUID) -> None:
        await _write(
            self._database, "DELETE FROM knowledge_search WHERE entry_id = ?", (str(entry_id),)
        )
        if self._fts_available:
            try:
                await self._database.execute(
                    "DELETE FROM knowledge_fts WHERE entry_id = ?", (str(entry_id),)
                )
            except PersistenceError:
                self._fts_available = False

    async def search_fts(
        self, project_id: UUID, tokens: tuple[str, ...], *, limit: int = 5_000
    ) -> tuple[UUID, ...]:
        await self.initialise()
        if not self._fts_available or not tokens:
            return ()
        query = " AND ".join(f'"{token}"' for token in tokens[:12])
        try:
            rows = await self._database.fetch_all(
                "SELECT entry_id FROM knowledge_fts WHERE project_id = ? "
                "AND knowledge_fts MATCH ? LIMIT ?",  # noqa: S608 (fixed fragments; values are bound)
                (str(project_id), query, min(limit, 20_000)),
            )
        except PersistenceError:
            self._fts_available = False
            return ()
        return tuple(UUID(str(row["entry_id"])) for row in rows)

    async def search_like(
        self, project_id: UUID, tokens: tuple[str, ...], *, limit: int = 5_000
    ) -> tuple[UUID, ...]:
        if not tokens:
            return ()
        clauses: list[str] = []
        parameters: list[object] = [str(project_id)]
        for token in tokens[:12]:
            clauses.append("(title LIKE ? OR content LIKE ? OR tags LIKE ?)")
            pattern = f"%{token}%"
            parameters.extend((pattern, pattern, pattern))
        rows = await self._database.fetch_all(
            "SELECT entry_id FROM knowledge_search WHERE project_id = ? AND "  # noqa: S608 (fixed fragments; values are bound)
            + " AND ".join(clauses)
            + " LIMIT ?",
            (*parameters, min(limit, 20_000)),
        )
        return tuple(UUID(str(row["entry_id"])) for row in rows)

    async def texts(self, entry_ids: tuple[UUID, ...]) -> dict[UUID, tuple[str, str, str]]:
        if not entry_ids:
            return {}
        placeholders = ",".join("?" for _ in entry_ids)
        rows = await self._database.fetch_all(
            f"SELECT entry_id, title, content, tags FROM knowledge_search "  # noqa: S608
            f"WHERE entry_id IN ({placeholders})",
            tuple(str(entry_id) for entry_id in entry_ids),
        )
        return {
            UUID(str(row["entry_id"])): (
                str(row["title"]),
                str(row["content"]),
                str(row["tags"]),
            )
            for row in rows
        }


def build_knowledge_repositories(
    database: Database, *, use_fts: bool = True
) -> KnowledgeRepositories:
    search = SqliteKnowledgeSearchIndex(database, use_fts=use_fts)
    return KnowledgeRepositories(
        projects=SqliteKnowledgeProjectRepository(database),
        types=SqliteKnowledgeTypeRepository(database),
        entries=SqliteKnowledgeEntryRepository(database),
        versions=SqliteKnowledgeVersionRepository(database),
        links=SqliteKnowledgeLinkRepository(database),
        entity_links=SqliteKnowledgeEntityLinkRepository(database),
        relations=SqliteKnowledgeRelationRepository(database),
        imports=SqliteKnowledgeImportRepository(database),
        packages=SqliteKnowledgePackageRepository(database),
        sends=SqliteKnowledgeSendRepository(database),
        usages=SqliteKnowledgeUsageRepository(database),
        session_contexts=SqliteKnowledgeSessionContextRepository(database),
        proposals=SqliteKnowledgeProposalRepository(database),
        analyses=SqliteKnowledgeAnalysisRepository(database),
        search=search,
    )


__all__ = [
    "SqliteKnowledgeAnalysisRepository",
    "SqliteKnowledgeEntryRepository",
    "SqliteKnowledgeImportRepository",
    "SqliteKnowledgePackageRepository",
    "SqliteKnowledgeProjectRepository",
    "SqliteKnowledgeProposalRepository",
    "SqliteKnowledgeSearchIndex",
    "SqliteKnowledgeSessionContextRepository",
    "SqliteKnowledgeTypeRepository",
    "build_knowledge_repositories",
]
