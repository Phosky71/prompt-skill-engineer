"""Interview turn orchestration and bounded structured-output repair."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID, uuid4

from pydantic import ValidationError

from pse.application.context_gate import send_prompt_with_context
from pse.application.interview.base import InterviewServiceBase
from pse.application.interview.models import InterviewTurnResult
from pse.application.interview.ports import (
    InterviewModelRequest,
    InterviewModelResponse,
)
from pse.application.interview.schemas import InterviewModelOutput
from pse.application.interview.validation import OutputError, Plan
from pse.domain.errors import (
    InterviewModelError,
    InterviewStateError,
    InterviewValidationError,
    PSEError,
)
from pse.domain.i18n import t
from pse.domain.interview import (
    Contradiction,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    QuestionStatus,
    TurnAction,
    TurnRole,
    TurnStatus,
)
from pse.domain.models import (
    Provenance,
    Session,
    SessionKind,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)

logger = logging.getLogger(__name__)


class InterviewTurnOperations(InterviewServiceBase):
    """Start, answer and retry interview turns."""

    async def start_interview(
        self,
        *,
        project_id: UUID,
        title: str,
        idea: str,
        kind: SessionKind = SessionKind.PROMPT,
        context_package_id: UUID | None = None,
    ) -> InterviewTurnResult:
        self._require_model()
        clean_title = title.strip()
        clean_idea = idea.strip()
        if not clean_title:
            raise InterviewValidationError(
                t(
                    "application.interview.turn_operations.InterviewTurnOperations.start_interview.001"
                )
            )
        if not clean_idea:
            raise InterviewValidationError(
                t(
                    "application.interview.turn_operations.InterviewTurnOperations.start_interview.002"
                )
            )
        self._require_length(
            clean_idea,
            t(
                "extra4.application.interview.turn_operations.InterviewTurnOperations.start_interview.001"
            ),
        )
        project = await self._projects.get(project_id)
        if project is None:
            raise InterviewValidationError(
                t(
                    "application.interview.turn_operations.InterviewTurnOperations.start_interview.003"
                )
            )
        now = utc_now()
        session = Session(
            project_id=project_id,
            title=clean_title,
            kind=kind,
            created_at=now,
            updated_at=now,
        )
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
            "objective" if "objective" in self._validator.dimensions else self._default_dimension()
        )
        initial_item = SpecificationItem(
            dimension=initial_dimension,
            statement=t(
                "extra5.application.interview.turn_operations.InterviewTurnOperations.start_interview.001",
                p1=clean_idea,
            ),
            status=SpecificationStatus.CONFIRMED,
            provenance=Provenance.INITIAL_IDEA,
            confidence=1.0,
            source_turn_id=user_turn.id,
            rationale=t(
                "application.interview.turn_operations.InterviewTurnOperations.start_interview.004"
            ),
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
        if context_package_id is not None:
            if self._context_gate is None:
                raise InterviewValidationError(
                    t(
                        "application.interview.turn_operations.InterviewTurnOperations.start_interview.005"
                    )
                )
            await self._context_gate.attach_to_session(session.id, context_package_id)
        return await self._run_model_for_user_turn(
            session=session,
            interview=interview,
            user_turn=user_turn,
        )

    async def submit_answer(self, session_id: UUID, text: str) -> InterviewTurnResult:
        clean = text.strip()
        if not clean:
            raise InterviewValidationError(
                t("application.interview.turn_operations.InterviewTurnOperations.submit_answer.001")
            )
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
            raise InterviewStateError(
                t("application.interview.turn_operations.InterviewTurnOperations.retry_last.001")
            )
        user_turn: InterviewTurn | None = None
        if last.status is TurnStatus.FAILED and last.related_user_turn_id is not None:
            user_turn = await self._interviews.turns.get(last.related_user_turn_id)
        elif last.role is TurnRole.USER and last.status is TurnStatus.COMPLETED:
            user_turn = last
        if user_turn is None:
            raise InterviewStateError(
                t(
                    "extra.application.interview.turn_operations.InterviewTurnOperations.retry_last.001"
                )
            )
        return await self._run_model_for_user_turn(
            session=session, interview=interview, user_turn=user_turn
        )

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
                    t(
                        "application.interview.turn_operations.InterviewTurnOperations._run_model_for_user_turn.001"
                    )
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
            content=plan.analysis
            or t(
                "application.interview.turn_operations.InterviewTurnOperations._run_model_for_user_turn.002"
            ),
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
    ) -> tuple[InterviewModelResponse, Plan]:
        model = self._require_model()
        feedback = ""
        last_error = ""
        for attempt in range(self._config.max_repair_attempts + 1):
            request = InterviewModelRequest(
                system_prompt=self._renderer.system_prompt(),
                user_prompt=self._renderer.user_prompt(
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
                purpose = (
                    "skill_interview" if session.kind is SessionKind.SKILL else "prompt_interview"
                )
                provider_hint = str(getattr(model, "provider_id", "") or "configured")

                async def complete(
                    prompt: str,
                    *,
                    system_prompt: str = request.system_prompt,
                    timeout_seconds: float | None = request.timeout_seconds,
                ) -> InterviewModelResponse:
                    return await model.complete(
                        InterviewModelRequest(
                            system_prompt=system_prompt,
                            user_prompt=prompt,
                            timeout_seconds=timeout_seconds,
                        )
                    )

                response = await send_prompt_with_context(
                    self._context_gate,
                    session_id=session.id,
                    purpose=purpose,
                    user_prompt=request.user_prompt,
                    complete=complete,
                    provider_hint=provider_hint,
                )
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
            except (ValidationError, ValueError, OutputError) as exc:
                last_error = self._renderer.repair_feedback(exc)
                feedback = last_error
                logger.info(
                    "Interview output rejected attempt=%s provider=%s",
                    attempt + 1,
                    response.provider,
                )
            except Exception as exc:
                last_error = self._renderer.repair_feedback(exc)
                feedback = last_error
        raise InterviewModelError(
            f"Interview model output failed validation: {last_error[:500]}",
            user_message=(
                t(
                    "application.interview.turn_operations.InterviewTurnOperations._call_model_with_repairs.001"
                )
            ),
        )
