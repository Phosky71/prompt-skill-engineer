"""Application-level interview DTOs."""

from __future__ import annotations

from dataclasses import dataclass

from pse.application.pagination import Page
from pse.domain.interview import (
    Contradiction,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
)
from pse.domain.models import Session, SpecificationState
from pse.domain.specification import SufficiencyResult


@dataclass(frozen=True, slots=True)
class InterviewSnapshot:
    session: Session
    interview: InterviewSession
    specification: SpecificationState
    turns: Page[InterviewTurn]
    questions: tuple[InterviewQuestion, ...]
    contradictions: tuple[Contradiction, ...]
    sufficiency: SufficiencyResult


@dataclass(frozen=True, slots=True)
class InterviewTurnResult:
    snapshot: InterviewSnapshot
    assistant_turn: InterviewTurn | None
    next_question: InterviewQuestion | None
