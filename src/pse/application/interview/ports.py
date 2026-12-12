"""Ports and DTOs for the adaptive interview engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.application.pagination import Page
from pse.domain.interview import (
    Contradiction,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
)
from pse.domain.models import Session, SessionKind


@dataclass(frozen=True, slots=True)
class InterviewModelRequest:
    """The complete provider-facing context; the engine builds every field."""

    system_prompt: str
    user_prompt: str
    timeout_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class InterviewModelResponse:
    content: str
    provider: str
    model: str
    request_id: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class InterviewModel(Protocol):
    """Application-owned structured completion port."""

    async def complete(self, request: InterviewModelRequest) -> InterviewModelResponse: ...

    async def aclose(self) -> None: ...


class InterviewSessionRepository(Protocol):
    async def add(self, interview: InterviewSession) -> None: ...

    async def get(self, session_id: UUID) -> InterviewSession | None: ...

    async def update(self, interview: InterviewSession) -> bool: ...

    async def list_sessions(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        kind: SessionKind | None = None,
    ) -> Page[Session]: ...


class InterviewTurnRepository(Protocol):
    async def add(self, turn: InterviewTurn) -> None: ...

    async def get(self, turn_id: UUID) -> InterviewTurn | None: ...

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[InterviewTurn]: ...

    async def last_for_session(self, session_id: UUID) -> InterviewTurn | None: ...


class InterviewQuestionRepository(Protocol):
    async def add(self, question: InterviewQuestion) -> None: ...

    async def get(self, question_id: UUID) -> InterviewQuestion | None: ...

    async def update(self, question: InterviewQuestion) -> bool: ...

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[InterviewQuestion]: ...


class ContradictionRepository(Protocol):
    async def add(self, contradiction: Contradiction) -> None: ...

    async def get(self, contradiction_id: UUID) -> Contradiction | None: ...

    async def update(self, contradiction: Contradiction) -> bool: ...

    async def list_for_session(
        self, session_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[Contradiction]: ...


@dataclass(frozen=True, slots=True)
class InterviewRepositories:
    """Bundle of interview-only persistence ports."""

    sessions: InterviewSessionRepository
    turns: InterviewTurnRepository
    questions: InterviewQuestionRepository
    contradictions: ContradictionRepository
