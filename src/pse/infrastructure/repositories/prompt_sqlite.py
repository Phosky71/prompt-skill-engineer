"""SQLite adapters for prompt generation, review and optimization."""

from __future__ import annotations

import json
import sqlite3
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel, ValidationError

from pse.application.prompt_generation.ports import PromptRepositories
from pse.domain.errors import PersistenceError
from pse.domain.prompt import (
    PromptGeneration,
    PromptIteration,
    PromptProposal,
    PromptReview,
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


def _generation(row: sqlite3.Row) -> PromptGeneration:
    payload = dict(row)
    try:
        payload["sections"] = json.loads(str(payload.pop("sections_json")))
        payload["variables"] = json.loads(str(payload.pop("variables_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored prompt generation JSON is not valid") from exc
    return _load(PromptGeneration, payload)


def _review(row: sqlite3.Row) -> PromptReview:
    payload = dict(row)
    try:
        payload["findings"] = json.loads(str(payload.pop("findings_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored prompt review JSON is not valid") from exc
    return _load(PromptReview, payload)


def _proposal(row: sqlite3.Row) -> PromptProposal:
    payload = dict(row)
    try:
        payload["finding_ids"] = json.loads(str(payload.pop("finding_ids_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored prompt proposal JSON is not valid") from exc
    return _load(PromptProposal, payload)


def _iteration(row: sqlite3.Row) -> PromptIteration:
    payload = dict(row)
    try:
        payload["proposal_ids"] = json.loads(str(payload.pop("proposal_ids_json")))
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise PersistenceError("Stored prompt iteration JSON is not valid") from exc
    return _load(PromptIteration, payload)


class SqlitePromptGenerationRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, generation: PromptGeneration) -> None:
        await _write(
            self._database,
            "INSERT INTO prompt_generations "
            "(id, session_id, project_id, artifact_id, artifact_version, status, "
            "template_version, provider, model, request_id, prompt_tokens, "
            "completion_tokens, total_tokens, spec_snapshot_hash, sections_json, "
            "variables_json, content_hash, expected_content_hash, error_message, "
            "created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(generation.id),
                str(generation.session_id),
                str(generation.project_id),
                str(generation.artifact_id) if generation.artifact_id is not None else None,
                generation.artifact_version,
                generation.status.value,
                generation.template_version,
                generation.provider,
                generation.model,
                generation.request_id,
                generation.prompt_tokens,
                generation.completion_tokens,
                generation.total_tokens,
                generation.spec_snapshot_hash,
                _json([section.model_dump(mode="json") for section in generation.sections]),
                _json([variable.model_dump(mode="json") for variable in generation.variables]),
                generation.content_hash,
                generation.expected_content_hash,
                generation.error_message,
                generation.created_at.isoformat(),
                generation.updated_at.isoformat(),
            ),
        )

    async def get(self, generation_id: UUID) -> PromptGeneration | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_generations WHERE id = ?", (str(generation_id),)
        )
        return _generation(row) if row is not None else None

    async def update(self, generation: PromptGeneration) -> bool:
        changed = await _write(
            self._database,
            "UPDATE prompt_generations SET artifact_id = ?, artifact_version = ?, "
            "status = ?, provider = ?, model = ?, request_id = ?, prompt_tokens = ?, "
            "completion_tokens = ?, total_tokens = ?, spec_snapshot_hash = ?, "
            "sections_json = ?, variables_json = ?, content_hash = ?, "
            "expected_content_hash = ?, error_message = ?, updated_at = ? WHERE id = ?",
            (
                str(generation.artifact_id) if generation.artifact_id is not None else None,
                generation.artifact_version,
                generation.status.value,
                generation.provider,
                generation.model,
                generation.request_id,
                generation.prompt_tokens,
                generation.completion_tokens,
                generation.total_tokens,
                generation.spec_snapshot_hash,
                _json([section.model_dump(mode="json") for section in generation.sections]),
                _json([variable.model_dump(mode="json") for variable in generation.variables]),
                generation.content_hash,
                generation.expected_content_hash,
                generation.error_message,
                generation.updated_at.isoformat(),
                str(generation.id),
            ),
        )
        return changed > 0

    async def latest_for_session(self, session_id: UUID) -> PromptGeneration | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_generations WHERE session_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(session_id),),
        )
        return _generation(row) if row is not None else None

    async def list_pending(self) -> tuple[PromptGeneration, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM prompt_generations WHERE status = 'pending' ORDER BY created_at, id"
        )
        return tuple(_generation(row) for row in rows)


class SqlitePromptReviewRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, review: PromptReview) -> None:
        await _write(
            self._database,
            "INSERT INTO prompt_reviews (id, generation_id, findings_json, created_at) "
            "VALUES (?, ?, ?, ?)",
            (
                str(review.id),
                str(review.generation_id),
                _json([finding.model_dump(mode="json") for finding in review.findings]),
                review.created_at.isoformat(),
            ),
        )

    async def get(self, review_id: UUID) -> PromptReview | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_reviews WHERE id = ?", (str(review_id),)
        )
        return _review(row) if row is not None else None

    async def latest_for_generation(self, generation_id: UUID) -> PromptReview | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_reviews WHERE generation_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (str(generation_id),),
        )
        return _review(row) if row is not None else None


class SqlitePromptProposalRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, proposal: PromptProposal) -> None:
        await _write(
            self._database,
            "INSERT INTO prompt_proposals "
            "(id, generation_id, report_id, finding_ids_json, section, original_text, "
            "proposed_text, justification, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(proposal.id),
                str(proposal.generation_id),
                str(proposal.report_id),
                _json([str(item) for item in proposal.finding_ids]),
                proposal.section,
                proposal.original_text,
                proposal.proposed_text,
                proposal.justification,
                proposal.status.value,
                proposal.created_at.isoformat(),
                proposal.updated_at.isoformat(),
            ),
        )

    async def get(self, proposal_id: UUID) -> PromptProposal | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_proposals WHERE id = ?", (str(proposal_id),)
        )
        return _proposal(row) if row is not None else None

    async def update(self, proposal: PromptProposal) -> bool:
        changed = await _write(
            self._database,
            "UPDATE prompt_proposals SET finding_ids_json = ?, section = ?, "
            "original_text = ?, proposed_text = ?, justification = ?, status = ?, "
            "updated_at = ? WHERE id = ?",
            (
                _json([str(item) for item in proposal.finding_ids]),
                proposal.section,
                proposal.original_text,
                proposal.proposed_text,
                proposal.justification,
                proposal.status.value,
                proposal.updated_at.isoformat(),
                str(proposal.id),
            ),
        )
        return changed > 0

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptProposal, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM prompt_proposals WHERE generation_id = ? ORDER BY created_at, id",
            (str(generation_id),),
        )
        return tuple(_proposal(row) for row in rows)

    async def list_for_report(self, report_id: UUID) -> tuple[PromptProposal, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM prompt_proposals WHERE report_id = ? ORDER BY created_at, id",
            (str(report_id),),
        )
        return tuple(_proposal(row) for row in rows)


class SqlitePromptIterationRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    async def add(self, iteration: PromptIteration) -> None:
        await _write(
            self._database,
            "INSERT INTO prompt_iterations "
            "(id, generation_id, number, status, proposal_ids_json, applied_version, "
            "expected_content_hash, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(iteration.id),
                str(iteration.generation_id),
                iteration.number,
                iteration.status.value,
                _json([str(item) for item in iteration.proposal_ids]),
                iteration.applied_version,
                iteration.expected_content_hash,
                iteration.created_at.isoformat(),
                iteration.updated_at.isoformat(),
            ),
        )

    async def get(self, iteration_id: UUID) -> PromptIteration | None:
        row = await self._database.fetch_one(
            "SELECT * FROM prompt_iterations WHERE id = ?", (str(iteration_id),)
        )
        return _iteration(row) if row is not None else None

    async def update(self, iteration: PromptIteration) -> bool:
        changed = await _write(
            self._database,
            "UPDATE prompt_iterations SET status = ?, proposal_ids_json = ?, "
            "applied_version = ?, expected_content_hash = ?, updated_at = ? WHERE id = ?",
            (
                iteration.status.value,
                _json([str(item) for item in iteration.proposal_ids]),
                iteration.applied_version,
                iteration.expected_content_hash,
                iteration.updated_at.isoformat(),
                str(iteration.id),
            ),
        )
        return changed > 0

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptIteration, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM prompt_iterations WHERE generation_id = ? ORDER BY number",
            (str(generation_id),),
        )
        return tuple(_iteration(row) for row in rows)

    async def list_pending(self) -> tuple[PromptIteration, ...]:
        rows = await self._database.fetch_all(
            "SELECT * FROM prompt_iterations WHERE status = 'pending' ORDER BY created_at, id"
        )
        return tuple(_iteration(row) for row in rows)


def build_prompt_repositories(database: Database) -> PromptRepositories:
    return PromptRepositories(
        generations=SqlitePromptGenerationRepository(database),
        reviews=SqlitePromptReviewRepository(database),
        proposals=SqlitePromptProposalRepository(database),
        iterations=SqlitePromptIterationRepository(database),
    )
