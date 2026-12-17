"""Deterministic validation of structured interview proposals."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pse.application.interview.schemas import (
    InterviewModelOutput,
    ProposedQuestion,
)
from pse.domain.i18n import t
from pse.domain.interview import (
    ChangeKind,
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
    QuestionStatus,
    SpecificationChange,
)
from pse.domain.models import (
    Provenance,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.domain.specification import (
    DimensionDefinition,
    SufficiencyResult,
    evaluate_sufficiency,
    transition_allowed,
)

MAX_TEXT_LENGTH = 20_000


@dataclass(frozen=True, slots=True)
class Plan:
    analysis: str
    specification: SpecificationState
    changes: tuple[SpecificationChange, ...]
    contradictions: tuple[Contradiction, ...]
    next_question: InterviewQuestion | None
    sufficiency: SufficiencyResult


class OutputError(Exception):
    """Internal marker for a repairable model output."""


class OutputValidator:
    """Apply all deterministic rules to one model proposal."""

    def __init__(
        self,
        dimensions: tuple[DimensionDefinition, ...],
        *,
        max_critical_pending: int = 0,
    ) -> None:
        self._dimensions = {dimension.key: dimension for dimension in dimensions}
        self._dimension_order = dimensions
        self._max_critical_pending = max_critical_pending

    @property
    def dimensions(self) -> dict[str, DimensionDefinition]:
        return self._dimensions

    def default_dimension(self) -> str:
        return self._dimension_order[0].key if self._dimension_order else "general"

    def validate(
        self,
        *,
        output: InterviewModelOutput,
        state: SpecificationState,
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        session_id: UUID,
        assistant_turn_id: UUID,
    ) -> Plan:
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
                    raise OutputError(f"duplicate update target {proposal.item_id}")
                seen_targets.add(proposal.item_id)
                existing = by_id.get(proposal.item_id)
                if existing is None:
                    raise OutputError(f"update references unknown item {proposal.item_id}")
                if existing.dimension != proposal.dimension:
                    raise OutputError(f"update changes dimension of item {proposal.item_id}")
                if existing.status is SpecificationStatus.CONFIRMED:
                    if proposal.statement != existing.statement:
                        raise OutputError(
                            f"model attempted to rewrite confirmed item {proposal.item_id}"
                        )
                    if proposal.status is not SpecificationStatus.CONFIRMED:
                        raise OutputError(
                            f"model attempted to downgrade confirmed item {proposal.item_id}"
                        )
                    continue
                if not transition_allowed(existing.status, proposal.status):
                    raise OutputError(
                        f"illegal transition for item {proposal.item_id}: "
                        f"{existing.status.value} -> {proposal.status.value}"
                    )
                if proposal.status is SpecificationStatus.CONFIRMED:
                    raise OutputError(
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
                    raise OutputError("model cannot add confirmed items")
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
                raise OutputError("contradiction references an unknown item")
            if len(set(contradiction_proposal.item_ids)) < 2:
                raise OutputError("contradiction must reference two distinct items")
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
        sufficiency = self.sufficiency(
            new_state,
            open_count,
            model_suggested=output.sufficiency_suggested,
        )
        if sufficiency.sufficient:
            selected = None
        return Plan(
            analysis=output.analysis,
            specification=new_state,
            changes=tuple(changes),
            contradictions=tuple(new_contradictions),
            next_question=selected,
            sufficiency=sufficiency,
        )

    def sufficiency(
        self,
        state: SpecificationState,
        open_contradictions: int,
        *,
        model_suggested: bool = False,
    ) -> SufficiencyResult:
        return evaluate_sufficiency(
            state,
            self._dimension_order,
            open_contradictions=open_contradictions,
            max_critical_pending=self._max_critical_pending,
            model_suggested=model_suggested,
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
        existing_keys = {self.question_key(question.text) for question in questions}
        ordered = sorted(
            proposals,
            key=lambda proposal: (-proposal.priority, proposal.text.casefold()),
        )
        for proposal in ordered:
            self._validate_dimension(proposal.dimension)
            key = self.question_key(proposal.text)
            if key in existing_keys:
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
            for dimension in self._dimension_order
            if dimension.required
            and not any(item.dimension == dimension.key for item in state.items)
        ]
        for dimension in missing:
            text = dimension.question_hint
            if self.question_key(text) not in existing_keys:
                return InterviewQuestion(
                    session_id=session_id,
                    dimension=dimension.key,
                    text=text,
                    rationale=t(
                        "application.interview.validation.OutputValidator._select_question.001"
                    ),
                    priority=80,
                    status=QuestionStatus.ASKED,
                    source_turn_id=assistant_turn_id,
                    created_at=now,
                    updated_at=now,
                )
        return None

    def _validate_dimension(self, key: str) -> None:
        if key not in self._dimensions:
            raise OutputError(f"unknown dimension {key}")

    @staticmethod
    def question_key(text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^\wáéíóúñü]+", " ", text.casefold())).strip()
