"""Session recovery application service.

This service only stores and retrieves session state. It does not run an
interview, call an AI provider or generate content.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from pse.application.pagination import DEFAULT_PAGE_SIZE, Page
from pse.application.ports import SessionRepository, SpecificationRepository
from pse.domain.errors import SessionNotFoundError
from pse.domain.models import Session, SessionSpecification, SpecificationState, utc_now


@dataclass(frozen=True, slots=True)
class RecoveredSession:
    session: Session
    specification: SessionSpecification | None


class SessionRecoveryService:
    """List and reopen persisted sessions with their specification state."""

    def __init__(
        self,
        sessions: SessionRepository,
        specifications: SpecificationRepository,
    ) -> None:
        self._sessions = sessions
        self._specifications = specifications

    async def list_sessions(
        self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[Session]:
        return await self._sessions.list(limit=limit, offset=offset)

    async def recover(self, session_id: UUID) -> RecoveredSession | None:
        session = await self._sessions.get(session_id)
        if session is None:
            return None
        specification = await self._specifications.get(session_id)
        return RecoveredSession(session=session, specification=specification)

    async def save_specification(
        self, session_id: UUID, state: SpecificationState
    ) -> SessionSpecification:
        session = await self._sessions.get(session_id)
        if session is None:
            raise SessionNotFoundError(
                f"Cannot save specification for missing session {session_id}"
            )
        specification = SessionSpecification(
            session_id=session_id,
            state=state,
            updated_at=utc_now(),
        )
        await self._specifications.save(specification)
        return specification
