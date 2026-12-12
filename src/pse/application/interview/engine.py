"""Adaptive Prompt Architect interview engine.

The model only proposes JSON. This module validates every proposal, applies it
through deterministic rules, persists the user turn before calling the provider,
and stores the result atomically. It never executes user or model content.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from string import Template
from uuid import UUID, uuid4

from pydantic import ValidationError

from pse.application.artifacts import ArtifactStore
from pse.application.interview.models import InterviewSnapshot, InterviewTurnResult
from pse.application.interview.ports import (
    InterviewModel,
    InterviewModelRequest,
    InterviewModelResponse,
    InterviewRepositories,
)
from pse.application.interview.prompt_loader import InterviewPromptTemplates
from pse.application.interview.schemas import (
    InterviewModelOutput,
    ProposedQuestion,
)
from pse.application.pagination import Page
from pse.application.ports import Repositories, TransactionManager
from pse.application.sessions import SessionRecoveryService
from pse.domain.errors import (
    InterviewModelError,
    InterviewStateError,
    InterviewValidationError,
    PSEError,
)
from pse.domain.interview import (
    ChangeKind,
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    QuestionStatus,
    SpecificationChange,
    TurnAction,
    TurnRole,
    TurnStatus,
)
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    Project,
    Provenance,
    Session,
    SessionSpecification,
    SessionStatus,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.domain.redaction import redact_text
from pse.domain.specification import (
    DEFAULT_DIMENSIONS,
    DimensionDefinition,
    SufficiencyResult,
    evaluate_sufficiency,
    transition_allowed,
)

logger = logging.getLogger(__name__)

MAX_TEXT_LENGTH = 20_000
HISTORY_LIMIT_DEFAULT = 8
MAX_REPAIR_ATTEMPTS_DEFAULT = 1


@dataclass(frozen=True, slots=True)
class InterviewConfig:
    language: str = "es"
    history_limit: int = HISTORY_LIMIT_DEFAULT
    max_repair_attempts: int = MAX_REPAIR_ATTEMPTS_DEFAULT
    max_critical_pending: int = 0
    dimensions: tuple[DimensionDefinition, ...] = DEFAULT_DIMENSIONS


@dataclass(frozen=True, slots=True)
class _Plan:
    analysis: str
    specification: SpecificationState
    changes: tuple[SpecificationChange, ...]
    contradictions: tuple[Contradiction, ...]
    next_question: InterviewQuestion | None
    sufficiency: SufficiencyResult


class _OutputError(Exception):
    """Internal marker for a repairable model output."""


class InterviewService:
    """Turn-based, persistent interview application service."""

    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: InterviewModel | None,
        prompts: InterviewPromptTemplates,
        config: InterviewConfig = InterviewConfig(),
    ) -> None:
        self._sessions = repositories.sessions
        self._projects = repositories.projects
        self._specifications = repositories.specifications
        self._interviews = interview_repositories
        self._recovery = SessionRecoveryService(repositories.sessions, repositories.specifications)
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._prompts = prompts
        self._config = config
        keys = [dimension.key for dimension in config.dimensions]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate interview dimension keys")
        if config.history_limit < 2 or config.history_limit > 50:
            raise ValueError("history_limit must be between 2 and 50")
        if config.max_repair_attempts < 0 or config.max_repair_attempts > 3:
            raise ValueError("max_repair_attempts must be between 0 and 3")
        self._dimensions = {dimension.key: dimension for dimension in config.dimensions}
        self._schema = json.dumps(InterviewModelOutput.model_json_schema(), ensure_ascii=False)

    # ------------------------------------------------------------------ public
    async def get_or_create_project(self, name: str) -> Project:
        clean = name.strip()
        if not clean:
            raise InterviewValidationError("El nombre del proyecto no puede estar vacío")
        if len(clean) > 200:
            raise InterviewValidationError("El nombre del proyecto es demasiado largo")
        offset = 0
        while True:
            page = await self._projects.list(limit=200, offset=offset)
            for project in page.items:
                if project.name.casefold() == clean.casefold():
                    return project
            if not page.has_more:
                break
            offset = page.next_offset
        project = Project(name=clean)
        await self._projects.add(project)
        return project

    async def list_interviews(self, *, limit: int = 50, offset: int = 0) -> Page[Session]:
        return await self._interviews.sessions.list_sessions(limit=limit, offset=offset)

    async def start_interview(
        self, *, project_id: UUID, title: str, idea: str
    ) -> InterviewTurnResult:
        self._require_model()
        clean_title = title.strip()
        clean_idea = idea.strip()
        if not clean_title:
            raise InterviewValidationError("El título de la sesión no puede estar vacío")
        if not clean_idea:
            raise InterviewValidationError("La idea inicial no puede estar vacía")
        self._require_length(clean_idea, "idea inicial")
        project = await self._projects.get(project_id)
        if project is None:
            raise InterviewValidationError("El proyecto de la entrevista no existe")
        now = utc_now()
        session = Session(project_id=project_id, title=clean_title, created_at=now, updated_at=now)
        interview = InterviewSession(
            session_id=session.id,
            initial_idea=clean_idea,
            last_turn_sequence=1,
            created_at=now,
            updated_at=now,
        )
        user_turn = InterviewTurn(
            session_id=session.id,
            sequence=1,
            role=TurnRole.USER,
            action=TurnAction.USER_MESSAGE,
            content=clean_idea,
            created_at=now,
        )
        initial_dimension = (
            "objective" if "objective" in self._dimensions else self._default_dimension()
        )
        initial_item = SpecificationItem(
            dimension=initial_dimension,
            statement=f"Idea inicial: {clean_idea}",
            status=SpecificationStatus.CONFIRMED,
            provenance=Provenance.INITIAL_IDEA,
            confidence=1.0,
            source_turn_id=user_turn.id,
            rationale="Idea inicial proporcionada explícitamente por el usuario.",
            created_at=now,
            updated_at=now,
        )
        state = SpecificationState(items=(initial_item,))
        specification = SessionSpecification(session_id=session.id, state=state, updated_at=now)
        async with self._transactions.transaction():
            await self._sessions.add(session)
            await self._interviews.sessions.add(interview)
            await self._specifications.save(specification)
            await self._interviews.turns.add(user_turn)
        return await self._run_model_for_user_turn(
            session=session,
            interview=interview,
            user_turn=user_turn,
        )

    async def submit_answer(self, session_id: UUID, text: str) -> InterviewTurnResult:
        clean = text.strip()
        if not clean:
            raise InterviewValidationError("La respuesta no puede estar vacía")
        self._require_length(clean, "respuesta")
        session, interview, _ = await self._load_open(session_id)
        self._require_model()
        now = utc_now()
        sequence = interview.last_turn_sequence + 1
        user_turn = InterviewTurn(
            session_id=session_id,
            sequence=sequence,
            role=TurnRole.USER,
            action=TurnAction.USER_MESSAGE,
            content=clean,
            created_at=now,
        )
        questions = await self._all_questions(session_id)
        answered = tuple(
            question.model_copy(
                update={
                    "status": QuestionStatus.ANSWERED,
                    "answered_turn_id": user_turn.id,
                    "updated_at": now,
                }
            )
            for question in questions
            if question.status is QuestionStatus.ASKED
        )
        updated_interview = interview.model_copy(
            update={"last_turn_sequence": sequence, "updated_at": now}
        )
        updated_session = session.model_copy(update={"updated_at": now})
        async with self._transactions.transaction():
            await self._interviews.turns.add(user_turn)
            for question in answered:
                await self._interviews.questions.update(question)
            await self._interviews.sessions.update(updated_interview)
            await self._sessions.update(updated_session)
        return await self._run_model_for_user_turn(
            session=updated_session,
            interview=updated_interview,
            user_turn=user_turn,
        )

    async def retry_last(self, session_id: UUID) -> InterviewTurnResult:
        self._require_model()
        session, interview, _ = await self._load_open(session_id)
        last = await self._interviews.turns.last_for_session(session_id)
        if last is None:
            raise InterviewStateError("La sesión no tiene turnos para reintentar")
        user_turn: InterviewTurn | None = None
        if last.status is TurnStatus.FAILED and last.related_user_turn_id is not None:
            user_turn = await self._interviews.turns.get(last.related_user_turn_id)
        elif last.role is TurnRole.USER and last.status is TurnStatus.COMPLETED:
            user_turn = last
        if user_turn is None:
            raise InterviewStateError("No hay un turno de usuario pendiente de reintento")
        return await self._run_model_for_user_turn(
            session=session, interview=interview, user_turn=user_turn
        )

    async def confirm_inferences(
        self, session_id: UUID, item_ids: Sequence[UUID] | None = None
    ) -> InterviewTurnResult:
        return await self._change_inference_status(session_id, item_ids, confirm=True)

    async def reject_inferences(
        self, session_id: UUID, item_ids: Sequence[UUID] | None = None
    ) -> InterviewTurnResult:
        return await self._change_inference_status(session_id, item_ids, confirm=False)

    async def force_close(self, session_id: UUID, *, reason: str = "") -> InterviewSnapshot:
        session, interview, state = await self._load_open(session_id)
        now = utc_now()
        closure = InterviewTurn(
            session_id=session_id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.USER,
            action=TurnAction.FORCED_CLOSE,
            content=reason.strip() or "Cierre forzado por el usuario; quedan pendientes.",
            created_at=now,
        )
        updated_interview = interview.model_copy(
            update={
                "last_turn_sequence": closure.sequence,
                "closure_reason": "closed_with_pending",
                "updated_at": now,
            }
        )
        async with self._transactions.transaction():
            await self._interviews.turns.add(closure)
            await self._interviews.sessions.update(updated_interview)
        await self.save_specification(session_id)
        await self._sessions.update(
            session.model_copy(update={"status": SessionStatus.COMPLETED, "updated_at": now})
        )
        return await self.resume(session_id)

    async def resolve_contradiction(
        self,
        session_id: UUID,
        contradiction_id: UUID,
        resolution: str,
        *,
        dismiss: bool = False,
    ) -> InterviewSnapshot:
        session, interview, _ = await self._load_open(session_id)
        contradiction = await self._interviews.contradictions.get(contradiction_id)
        if contradiction is None or contradiction.session_id != session_id:
            raise InterviewStateError("La contradicción no existe en esta sesión")
        clean = resolution.strip()
        if not clean:
            raise InterviewValidationError("La resolución no puede estar vacía")
        now = utc_now()
        updated = contradiction.model_copy(
            update={
                "status": (
                    ContradictionStatus.DISMISSED if dismiss else ContradictionStatus.RESOLVED
                ),
                "resolution": clean,
                "updated_at": now,
            }
        )
        turn = InterviewTurn(
            session_id=session_id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.USER,
            action=TurnAction.RESOLUTION,
            content=clean,
            created_at=now,
        )
        updated_interview = interview.model_copy(
            update={"last_turn_sequence": turn.sequence, "updated_at": now}
        )
        async with self._transactions.transaction():
            await self._interviews.contradictions.update(updated)
            await self._interviews.turns.add(turn)
            await self._interviews.sessions.update(updated_interview)
        await self._finalize_if_sufficient(session_id)
        return await self.resume(session_id)

    async def resume(self, session_id: UUID, *, turn_limit: int = 100) -> InterviewSnapshot:
        recovered = await self._recovery.recover(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if recovered is None or interview is None:
            raise InterviewStateError("La sesión de entrevista no existe")
        session = recovered.session
        specification = recovered.specification
        state = specification.state if specification is not None else SpecificationState()
        turns = await self._interviews.turns.list_for_session(
            session_id, limit=turn_limit, offset=0
        )
        questions = await self._all_questions(session_id)
        contradictions = await self._all_contradictions(session_id)
        open_contradictions = sum(
            1
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        )
        return InterviewSnapshot(
            session=session,
            interview=interview,
            specification=state,
            turns=turns,
            questions=questions,
            contradictions=contradictions,
            sufficiency=self._sufficiency(state, open_contradictions),
        )

    async def save_specification(self, session_id: UUID) -> Artifact:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise InterviewStateError("La sesión de entrevista no existe")
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        questions = await self._all_questions(session_id)
        contradictions = await self._all_contradictions(session_id)
        content = self._render_markdown(session, interview, state, questions, contradictions)
        relative_path = f"specifications/{session_id}.md"
        artifact_title = f"Especificación: {session.title}"[:200]
        if interview.specification_artifact_id is None:
            stored = await self._artifact_store.create_artifact(
                project_id=session.project_id,
                session_id=session.id,
                kind=ArtifactKind.KNOWLEDGE_NOTE,
                title=artifact_title,
                relative_path=relative_path,
                content=content,
                author="PSE",
                origin=Provenance.SYSTEM,
                note="Especificación viva de entrevista.",
            )
            artifact = stored.artifact
        else:
            stored = await self._artifact_store.get_current(interview.specification_artifact_id)
            artifact = stored.artifact
            await self._artifact_store.save_version(
                artifact.id,
                content,
                author="PSE",
                origin=Provenance.SYSTEM,
                note="Actualización de especificación de entrevista.",
            )
            artifact = (await self._artifact_store.get_current(artifact.id)).artifact
        updated = interview.model_copy(
            update={
                "specification_artifact_id": artifact.id,
                "updated_at": utc_now(),
            }
        )
        await self._interviews.sessions.update(updated)
        return artifact

    # ------------------------------------------------------------------ model
    async def _run_model_for_user_turn(
        self,
        *,
        session: Session,
        interview: InterviewSession,
        user_turn: InterviewTurn,
    ) -> InterviewTurnResult:
        self._require_model()
        specification = await self._specifications.get(session.id)
        state = specification.state if specification is not None else SpecificationState()
        turns = await self._all_turns(session.id)
        questions = await self._all_questions(session.id)
        contradictions = await self._all_contradictions(session.id)
        assistant_turn_id = uuid4()
        try:
            response, plan = await self._call_model_with_repairs(
                session=session,
                interview=interview,
                state=state,
                turns=turns,
                questions=questions,
                contradictions=contradictions,
                user_turn=user_turn,
                assistant_turn_id=assistant_turn_id,
            )
        except asyncio.CancelledError:
            raise
        except PSEError as error:
            await self._persist_error_turn(
                interview=interview,
                user_turn=user_turn,
                error=error,
            )
            raise
        except Exception as error:
            wrapped = InterviewModelError(
                f"Interview model failed: {type(error).__name__}",
                user_message=(
                    "El proveedor no devolvió una respuesta válida para la entrevista. "
                    "El turno del usuario se ha conservado para reintentar."
                ),
            )
            await self._persist_error_turn(interview=interview, user_turn=user_turn, error=wrapped)
            raise wrapped from error

        assistant_turn = InterviewTurn(
            id=assistant_turn_id,
            session_id=session.id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.ASSISTANT,
            action=TurnAction.ANALYSIS,
            content=plan.analysis or "Análisis aplicado a la especificación.",
            changes=plan.changes,
            provider=response.provider,
            model=response.model,
            request_id=response.request_id,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            total_tokens=response.total_tokens,
            created_at=utc_now(),
        )
        now = utc_now()
        updated_interview = interview.model_copy(
            update={
                "last_turn_sequence": assistant_turn.sequence,
                "updated_at": now,
            }
        )
        updated_session = session.model_copy(update={"updated_at": now})
        specification = SessionSpecification(
            session_id=session.id, state=plan.specification, updated_at=now
        )
        async with self._transactions.transaction():
            await self._specifications.save(specification)
            await self._interviews.turns.add(assistant_turn)
            for contradiction in plan.contradictions:
                await self._interviews.contradictions.add(contradiction)
            if plan.next_question is not None:
                await self._interviews.questions.add(plan.next_question)
            await self._interviews.sessions.update(updated_interview)
            await self._sessions.update(updated_session)
        await self._finalize_if_sufficient(session.id)
        snapshot = await self.resume(session.id)
        return InterviewTurnResult(
            snapshot=snapshot,
            assistant_turn=assistant_turn,
            next_question=plan.next_question,
        )

    async def _call_model_with_repairs(
        self,
        *,
        session: Session,
        interview: InterviewSession,
        state: SpecificationState,
        turns: tuple[InterviewTurn, ...],
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        user_turn: InterviewTurn,
        assistant_turn_id: UUID,
    ) -> tuple[InterviewModelResponse, _Plan]:
        model = self._require_model()
        feedback = ""
        last_error = ""
        for attempt in range(self._config.max_repair_attempts + 1):
            request = InterviewModelRequest(
                system_prompt=self._render_system_prompt(),
                user_prompt=self._render_user_prompt(
                    interview=interview,
                    state=state,
                    turns=turns,
                    questions=questions,
                    contradictions=contradictions,
                    user_turn=user_turn,
                    feedback=feedback,
                ),
            )
            try:
                response = await model.complete(request)
            except asyncio.CancelledError:
                raise
            except PSEError:
                raise
            except Exception as exc:
                raise InterviewModelError(
                    f"Interview model transport failed: {type(exc).__name__}",
                ) from exc
            try:
                parsed = InterviewModelOutput.model_validate_json(response.content)
                plan = self._validate_output(
                    output=parsed,
                    state=state,
                    questions=questions,
                    contradictions=contradictions,
                    session_id=session.id,
                    assistant_turn_id=assistant_turn_id,
                )
                return response, plan
            except (ValidationError, ValueError, _OutputError) as exc:
                last_error = self._repair_feedback(exc)
                feedback = last_error
                logger.info(
                    "Interview output rejected attempt=%s provider=%s",
                    attempt + 1,
                    response.provider,
                )
            except Exception as exc:
                last_error = self._repair_feedback(exc)
                feedback = last_error
        raise InterviewModelError(
            f"Interview model output failed validation: {last_error[:500]}",
            user_message=(
                "El proveedor devolvió una propuesta no válida para la entrevista. "
                "El turno del usuario se ha conservado para reintentar."
            ),
        )

    def _validate_output(
        self,
        *,
        output: InterviewModelOutput,
        state: SpecificationState,
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        session_id: UUID,
        assistant_turn_id: UUID,
    ) -> _Plan:
        now = utc_now()
        by_id = {item.id: item for item in state.items}
        seen_targets: set[UUID] = set()
        updated_items: list[SpecificationItem] = []
        changed_ids: set[UUID] = set()
        changes: list[SpecificationChange] = []
        for proposal in output.updates:
            self._validate_dimension(proposal.dimension)
            if proposal.item_id is not None:
                if proposal.item_id in seen_targets:
                    raise _OutputError(f"duplicate update target {proposal.item_id}")
                seen_targets.add(proposal.item_id)
                existing = by_id.get(proposal.item_id)
                if existing is None:
                    raise _OutputError(f"update references unknown item {proposal.item_id}")
                if existing.dimension != proposal.dimension:
                    raise _OutputError(f"update changes dimension of item {proposal.item_id}")
                if existing.status is SpecificationStatus.CONFIRMED:
                    if proposal.statement != existing.statement:
                        raise _OutputError(
                            f"model attempted to rewrite confirmed item {proposal.item_id}"
                        )
                    if proposal.status is not SpecificationStatus.CONFIRMED:
                        raise _OutputError(
                            f"model attempted to downgrade confirmed item {proposal.item_id}"
                        )
                    continue
                if not transition_allowed(existing.status, proposal.status):
                    raise _OutputError(
                        f"illegal transition for item {proposal.item_id}: "
                        f"{existing.status.value} -> {proposal.status.value}"
                    )
                if proposal.status is SpecificationStatus.CONFIRMED:
                    raise _OutputError(
                        f"model cannot confirm item {proposal.item_id} without the user"
                    )
                item = existing.model_copy(
                    update={
                        "statement": proposal.statement,
                        "status": proposal.status,
                        "confidence": proposal.confidence,
                        "rationale": proposal.rationale,
                        "source_turn_id": assistant_turn_id,
                        "updated_at": now,
                    }
                )
                changed_ids.add(item.id)
                changes.append(
                    SpecificationChange(
                        item_id=item.id,
                        kind=ChangeKind.UPDATED,
                        dimension=item.dimension,
                        from_status=existing.status,
                        to_status=item.status,
                    )
                )
            else:
                if proposal.status is SpecificationStatus.CONFIRMED:
                    raise _OutputError("model cannot add confirmed items")
                item = SpecificationItem(
                    dimension=proposal.dimension,
                    statement=proposal.statement,
                    status=proposal.status,
                    provenance=Provenance.MODEL,
                    confidence=proposal.confidence,
                    source_turn_id=assistant_turn_id,
                    rationale=proposal.rationale,
                    created_at=now,
                    updated_at=now,
                )
                changed_ids.add(item.id)
                changes.append(
                    SpecificationChange(
                        item_id=item.id,
                        kind=ChangeKind.ADDED,
                        dimension=item.dimension,
                        to_status=item.status,
                    )
                )
            updated_items.append(item)
        replaced = [by_id[item_id] for item_id in by_id if item_id not in changed_ids]
        spec_items = sorted(
            (*replaced, *updated_items),
            key=lambda item: (
                self._dimensions[item.dimension].order
                if item.dimension in self._dimensions
                else 999,
                item.created_at,
                str(item.id),
            ),
        )
        new_state = SpecificationState(items=tuple(spec_items))

        valid_ids = {item.id for item in new_state.items}
        new_contradictions: list[Contradiction] = []
        open_existing = {
            tuple(sorted(str(item_id) for item_id in contradiction.item_ids))
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        }
        for contradiction_proposal in output.contradictions:
            self._validate_dimension(contradiction_proposal.dimension)
            if any(item_id not in valid_ids for item_id in contradiction_proposal.item_ids):
                raise _OutputError("contradiction references an unknown item")
            if len(set(contradiction_proposal.item_ids)) < 2:
                raise _OutputError("contradiction must reference two distinct items")
            key = tuple(sorted(str(item_id) for item_id in contradiction_proposal.item_ids))
            if key in open_existing:
                continue
            open_existing.add(key)
            new_contradictions.append(
                Contradiction(
                    session_id=session_id,
                    dimension=contradiction_proposal.dimension,
                    item_ids=contradiction_proposal.item_ids,
                    description=contradiction_proposal.description,
                    source_turn_id=assistant_turn_id,
                    created_at=now,
                    updated_at=now,
                )
            )

        selected = self._select_question(
            proposals=output.questions,
            state=new_state,
            questions=questions,
            session_id=session_id,
            assistant_turn_id=assistant_turn_id,
            now=now,
        )
        open_count = sum(
            1
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        ) + len(new_contradictions)
        sufficiency = self._sufficiency(
            new_state,
            open_count,
            model_suggested=output.sufficiency_suggested,
        )
        if sufficiency.sufficient:
            selected = None
        return _Plan(
            analysis=output.analysis,
            specification=new_state,
            changes=tuple(changes),
            contradictions=tuple(new_contradictions),
            next_question=selected,
            sufficiency=sufficiency,
        )

    def _select_question(
        self,
        *,
        proposals: tuple[ProposedQuestion, ...],
        state: SpecificationState,
        questions: tuple[InterviewQuestion, ...],
        session_id: UUID,
        assistant_turn_id: UUID,
        now: datetime,
    ) -> InterviewQuestion | None:
        existing_keys = {self._question_key(question.text) for question in questions}
        candidates = sorted(proposals, key=lambda proposal: proposal.priority, reverse=True)
        for proposal in candidates:
            self._validate_dimension(proposal.dimension)
            if self._question_key(proposal.text) in existing_keys:
                continue
            return InterviewQuestion(
                session_id=session_id,
                dimension=proposal.dimension,
                text=proposal.text,
                rationale=proposal.rationale,
                priority=proposal.priority,
                status=QuestionStatus.ASKED,
                source_turn_id=assistant_turn_id,
                created_at=now,
                updated_at=now,
            )
        missing = [
            dimension
            for dimension in self._config.dimensions
            if dimension.required
            and not any(item.dimension == dimension.key for item in state.items)
        ]
        for dimension in missing:
            text = dimension.question_hint
            if self._question_key(text) not in existing_keys:
                return InterviewQuestion(
                    session_id=session_id,
                    dimension=dimension.key,
                    text=text,
                    rationale="Pregunta determinista para cubrir una dimensión obligatoria.",
                    priority=80,
                    status=QuestionStatus.ASKED,
                    source_turn_id=assistant_turn_id,
                    created_at=now,
                    updated_at=now,
                )
        return None

    # ------------------------------------------------------------------ state
    async def _change_inference_status(
        self,
        session_id: UUID,
        item_ids: Sequence[UUID] | None,
        *,
        confirm: bool,
    ) -> InterviewTurnResult:
        session, interview, state = await self._load_open(session_id)
        targets = set(item_ids) if item_ids is not None else None
        inferred = [
            item
            for item in state.items
            if item.status is SpecificationStatus.INFERRED
            and (targets is None or item.id in targets)
        ]
        if not inferred:
            raise InterviewValidationError("No hay inferencias que actualizar")
        if targets is not None:
            found = {item.id for item in inferred}
            missing = targets - found
            if missing:
                raise InterviewValidationError(
                    f"Algunas inferencias no existen: {', '.join(map(str, sorted(missing)))}"
                )
        now = utc_now()
        sequence = interview.last_turn_sequence + 1
        action = TurnAction.CONFIRMATION if confirm else TurnAction.REJECTION
        turn = InterviewTurn(
            session_id=session_id,
            sequence=sequence,
            role=TurnRole.USER,
            action=action,
            content=(
                "Confirmación explícita de inferencias."
                if confirm
                else "Rechazo explícito de inferencias."
            ),
            created_at=now,
        )
        target_ids = {item.id for item in inferred}
        updated_items = tuple(
            item.model_copy(
                update={
                    "status": (
                        SpecificationStatus.CONFIRMED if confirm else SpecificationStatus.PENDING
                    ),
                    "source_turn_id": turn.id,
                    "rationale": (
                        "Confirmado explícitamente por el usuario."
                        if confirm
                        else "Rechazado explícitamente por el usuario; queda pendiente."
                    ),
                    "updated_at": now,
                }
            )
            if item.id in target_ids
            else item
            for item in state.items
        )
        new_state = SpecificationState(items=updated_items)
        changes = tuple(
            SpecificationChange(
                item_id=item.id,
                kind=ChangeKind.CONFIRMED if confirm else ChangeKind.REJECTED,
                dimension=item.dimension,
                from_status=item.status,
                to_status=(
                    SpecificationStatus.CONFIRMED if confirm else SpecificationStatus.PENDING
                ),
            )
            for item in inferred
        )
        updated_turn = turn.model_copy(update={"changes": changes})
        specification = SessionSpecification(session_id=session_id, state=new_state, updated_at=now)
        updated_interview = interview.model_copy(
            update={"last_turn_sequence": sequence, "updated_at": now}
        )
        async with self._transactions.transaction():
            await self._specifications.save(specification)
            await self._interviews.turns.add(updated_turn)
            await self._interviews.sessions.update(updated_interview)
            await self._sessions.update(session.model_copy(update={"updated_at": now}))
        await self._finalize_if_sufficient(session_id)
        return InterviewTurnResult(
            snapshot=await self.resume(session_id),
            assistant_turn=None,
            next_question=None,
        )

    async def _finalize_if_sufficient(self, session_id: UUID) -> None:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        specification = await self._specifications.get(session_id)
        if session is None or interview is None or specification is None:
            return
        if session.status is SessionStatus.COMPLETED:
            return
        contradictions = await self._all_contradictions(session_id)
        open_count = sum(
            1
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        )
        sufficiency = self._sufficiency(specification.state, open_count)
        if not sufficiency.sufficient:
            return
        await self.save_specification(session_id)
        interview = await self._interviews.sessions.get(session_id) or interview
        now = utc_now()
        await self._sessions.update(
            session.model_copy(update={"status": SessionStatus.COMPLETED, "updated_at": now})
        )
        await self._interviews.sessions.update(
            interview.model_copy(update={"closure_reason": "sufficient", "updated_at": now})
        )

    def _sufficiency(
        self,
        state: SpecificationState,
        open_contradictions: int,
        *,
        model_suggested: bool = False,
    ) -> SufficiencyResult:
        return evaluate_sufficiency(
            state,
            self._config.dimensions,
            open_contradictions=open_contradictions,
            max_critical_pending=self._config.max_critical_pending,
            model_suggested=model_suggested,
        )

    # ------------------------------------------------------------------ prompt
    def _render_system_prompt(self) -> str:
        return Template(self._prompts.system).safe_substitute(
            language=self._config.language,
            schema=self._schema,
        )

    def _render_user_prompt(
        self,
        *,
        interview: InterviewSession,
        state: SpecificationState,
        turns: tuple[InterviewTurn, ...],
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        user_turn: InterviewTurn,
        feedback: str,
    ) -> str:
        prior = [
            turn
            for turn in turns
            if turn.id != user_turn.id and turn.status is TurnStatus.COMPLETED
        ]
        omitted = max(0, len(prior) - self._config.history_limit)
        visible = prior[-self._config.history_limit :]
        lines: list[str] = []
        if omitted:
            lines.append(
                f"{omitted} earlier turns omitted; the full confirmed specification "
                "is included above."
            )
        for turn in visible:
            lines.append(f"{turn.role.value}/{turn.action.value}: {self._as_data(turn.content)}")
        if not lines:
            lines.append("(sin turnos anteriores)")
        dimensions = [dimension.model_dump(mode="json") for dimension in self._config.dimensions]
        repair_note = (
            f"\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
            f"{self._as_data(feedback)}"
            if feedback
            else ""
        )
        open_questions = [
            {
                "dimension": question.dimension,
                "text": question.text,
                "status": question.status.value,
            }
            for question in questions
            if question.status in {QuestionStatus.ASKED, QuestionStatus.OPEN}
        ]
        open_contradictions = [
            {
                "dimension": contradiction.dimension,
                "description": contradiction.description,
                "item_ids": [str(item_id) for item_id in contradiction.item_ids],
            }
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        ]
        return Template(self._prompts.turn).safe_substitute(
            turn_number=user_turn.sequence,
            language=self._config.language,
            idea=self._as_data(interview.initial_idea),
            specification=self._as_data(
                json.dumps(state.model_dump(mode="json"), ensure_ascii=False)
            ),
            dimensions=self._as_data(json.dumps(dimensions, ensure_ascii=False)),
            history="\n".join(lines),
            user_message=self._as_data(user_turn.content),
            open_questions=self._as_data(json.dumps(open_questions, ensure_ascii=False)),
            open_contradictions=self._as_data(json.dumps(open_contradictions, ensure_ascii=False)),
            repair_note=repair_note,
        )

    @staticmethod
    def _as_data(value: str) -> str:
        """Prevent data from closing the prompt's structural delimiters."""
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    # ------------------------------------------------------------------ loading
    async def _load_open(
        self, session_id: UUID
    ) -> tuple[Session, InterviewSession, SpecificationState]:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise InterviewStateError("La sesión de entrevista no existe")
        if session.status is SessionStatus.COMPLETED:
            raise InterviewStateError("La sesión de entrevista ya está cerrada")
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        return session, interview, state

    async def _all_turns(self, session_id: UUID) -> tuple[InterviewTurn, ...]:
        page = await self._interviews.turns.list_for_session(session_id, limit=200, offset=0)
        return page.items

    async def _all_questions(self, session_id: UUID) -> tuple[InterviewQuestion, ...]:
        page = await self._interviews.questions.list_for_session(session_id, limit=200, offset=0)
        return page.items

    async def _all_contradictions(self, session_id: UUID) -> tuple[Contradiction, ...]:
        page = await self._interviews.contradictions.list_for_session(
            session_id, limit=200, offset=0
        )
        return page.items

    async def _persist_error_turn(
        self,
        *,
        interview: InterviewSession,
        user_turn: InterviewTurn,
        error: PSEError,
    ) -> None:
        now = utc_now()
        turn = InterviewTurn(
            session_id=interview.session_id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.ASSISTANT,
            action=TurnAction.ERROR,
            status=TurnStatus.FAILED,
            content=error.user_message,
            error_message=redact_text(str(error))[:2_000],
            related_user_turn_id=user_turn.id,
            provider=getattr(error, "provider", None),
            request_id=getattr(error, "request_id", None),
            created_at=now,
        )
        updated = interview.model_copy(
            update={"last_turn_sequence": turn.sequence, "updated_at": now}
        )
        try:
            async with self._transactions.transaction():
                await self._interviews.turns.add(turn)
                await self._interviews.sessions.update(updated)
        except Exception:
            logger.exception("Could not persist failed interview turn")

    # ------------------------------------------------------------------ helpers
    def _require_model(self) -> InterviewModel:
        if self._model is None:
            raise InterviewModelError(
                "No interview model is available because the provider is not configured."
            )
        return self._model

    def _require_length(self, value: str, label: str) -> None:
        if len(value) > MAX_TEXT_LENGTH:
            raise InterviewValidationError(
                f"La {label} supera el límite de {MAX_TEXT_LENGTH} caracteres"
            )

    def _validate_dimension(self, key: str) -> None:
        if key not in self._dimensions:
            raise _OutputError(f"unknown dimension {key}")

    def _default_dimension(self) -> str:
        return self._config.dimensions[0].key if self._config.dimensions else "general"

    @staticmethod
    def _question_key(text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^\wáéíóúñü]+", " ", text.casefold())).strip()

    @staticmethod
    def _repair_feedback(error: Exception) -> str:
        messages: list[str] = []
        if isinstance(error, ValidationError):
            for detail in error.errors(include_url=False):
                messages.append(f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}")
        else:
            messages.append(str(error))
        return "\n".join(messages)[:4_000]

    @staticmethod
    def _render_markdown(
        session: Session,
        interview: InterviewSession,
        state: SpecificationState,
        questions: tuple[InterviewQuestion, ...] = (),
        contradictions: tuple[Contradiction, ...] = (),
    ) -> str:
        def section(title: str, status: SpecificationStatus) -> str:
            items = [item for item in state.items if item.status is status]
            lines = [f"## {title}", ""]
            if not items:
                lines.append("_(sin elementos)_")
            for item in items:
                dimension = item.dimension
                lines.append(f"- **{dimension}**: {item.statement}")
                if item.rationale:
                    lines.append(f"  - Motivo: {item.rationale}")
            lines.append("")
            return "\n".join(lines)

        contradiction_lines = [
            f"- **{contradiction.dimension}**: {contradiction.description}"
            for contradiction in contradictions
            if contradiction.status is ContradictionStatus.OPEN
        ]
        question_lines = [
            f"- **{question.dimension}**: {question.text}"
            for question in questions
            if question.status in {QuestionStatus.ASKED, QuestionStatus.OPEN}
        ]
        return "\n".join(
            [
                f"# Especificación del prompt: {session.title}",
                "",
                f"Sesión: `{session.id}`",
                f"Idea inicial: {interview.initial_idea}",
                "",
                section("Confirmado", SpecificationStatus.CONFIRMED),
                section("Inferido", SpecificationStatus.INFERRED),
                section("Pendiente", SpecificationStatus.PENDING),
                "## Contradicciones abiertas",
                "",
                *(
                    contradiction_lines
                    if contradiction_lines
                    else ["_(sin contradicciones abiertas)_"]
                ),
                "",
                "## Preguntas abiertas",
                "",
                *(question_lines if question_lines else ["_(sin preguntas abiertas)_"]),
                "",
                f"Cierre: {interview.closure_reason or 'en curso'}",
            ]
        )
