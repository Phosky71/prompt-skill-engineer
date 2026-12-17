"""Interview state transitions, resumption and specification artifacts."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from pse.application.interview.base import InterviewServiceBase
from pse.application.interview.markdown import render_specification_markdown
from pse.application.interview.models import InterviewSnapshot, InterviewTurnResult
from pse.domain.errors import InterviewStateError, InterviewValidationError
from pse.domain.i18n import t
from pse.domain.interview import (
    ChangeKind,
    ContradictionStatus,
    InterviewTurn,
    SpecificationChange,
    TurnAction,
    TurnRole,
)
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    Provenance,
    SessionSpecification,
    SessionStatus,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)


class InterviewStateOperations(InterviewServiceBase):
    """Confirmations, closures, resumption and Markdown artifacts."""

    async def confirm_inferences(
        self, session_id: UUID, item_ids: Sequence[UUID] | None = None
    ) -> InterviewTurnResult:
        return await self._change_inference_status(session_id, item_ids, confirm=True)

    async def reject_inferences(
        self, session_id: UUID, item_ids: Sequence[UUID] | None = None
    ) -> InterviewTurnResult:
        return await self._change_inference_status(session_id, item_ids, confirm=False)

    async def force_close(self, session_id: UUID, *, reason: str = "") -> InterviewSnapshot:
        session, interview, _ = await self._load_open(session_id)
        now = utc_now()
        closure = InterviewTurn(
            session_id=session_id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.USER,
            action=TurnAction.FORCED_CLOSE,
            content=reason.strip()
            or t(
                "extra.application.interview.state_operations.InterviewStateOperations.force_close.001"
            ),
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
        _, interview, _ = await self._load_open(session_id)
        contradiction = await self._interviews.contradictions.get(contradiction_id)
        if contradiction is None or contradiction.session_id != session_id:
            raise InterviewStateError(
                t(
                    "application.interview.state_operations.InterviewStateOperations.resolve_contradiction.001"
                )
            )
        clean = resolution.strip()
        if not clean:
            raise InterviewValidationError(
                t(
                    "application.interview.state_operations.InterviewStateOperations.resolve_contradiction.002"
                )
            )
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
            raise InterviewStateError(
                t("application.interview.state_operations.InterviewStateOperations.resume.001")
            )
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
            sufficiency=self._validator.sufficiency(state, open_contradictions),
        )

    async def save_specification(self, session_id: UUID) -> Artifact:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise InterviewStateError(
                t(
                    "application.interview.state_operations.InterviewStateOperations.save_specification.001"
                )
            )
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        questions = await self._all_questions(session_id)
        contradictions = await self._all_contradictions(session_id)
        content = render_specification_markdown(
            session, interview, state, questions, contradictions
        )
        relative_path = f"specifications/{session_id}.md"
        artifact_title = t(
            "application.interview.state_operations.InterviewStateOperations.save_specification.002",
            p1=session.title,
        )[:200]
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
                note=t(
                    "application.interview.state_operations.InterviewStateOperations.save_specification.003"
                ),
            )
            artifact = stored.artifact
        else:
            await self._artifact_store.get_current(interview.specification_artifact_id)
            await self._artifact_store.save_version(
                interview.specification_artifact_id,
                content,
                author="PSE",
                origin=Provenance.SYSTEM,
                note=t(
                    "application.interview.state_operations.InterviewStateOperations.save_specification.004"
                ),
            )
            artifact = (
                await self._artifact_store.get_current(interview.specification_artifact_id)
            ).artifact
        updated = interview.model_copy(
            update={
                "specification_artifact_id": artifact.id,
                "updated_at": utc_now(),
            }
        )
        await self._interviews.sessions.update(updated)
        return artifact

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
            raise InterviewValidationError(
                t(
                    "extra.application.interview.state_operations.InterviewStateOperations._change_inference_status.001"
                )
            )
        if targets is not None:
            found = {item.id for item in inferred}
            missing = targets - found
            if missing:
                raise InterviewValidationError(
                    t(
                        "extra5.application.interview.state_operations.InterviewStateOperations._change_inference_status.001",
                        p1=", ".join(map(str, sorted(missing))),
                    )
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
                t(
                    "application.interview.state_operations.InterviewStateOperations._change_inference_status.001"
                )
                if confirm
                else t(
                    "application.interview.state_operations.InterviewStateOperations._change_inference_status.002"
                )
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
                        t(
                            "application.interview.state_operations.InterviewStateOperations._change_inference_status.003"
                        )
                        if confirm
                        else t(
                            "application.interview.state_operations.InterviewStateOperations._change_inference_status.004"
                        )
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
        sufficiency = self._validator.sufficiency(specification.state, open_count)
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
