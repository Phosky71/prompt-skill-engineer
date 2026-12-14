"""Interview persistence and traceability entities."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field

from pse.domain.models import (
    DescriptionText,
    DomainModel,
    NonEmptyText,
    SpecificationStatus,
    UTCDateTime,
    utc_now,
)


class TurnRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class TurnAction(StrEnum):
    USER_MESSAGE = "user_message"
    ANALYSIS = "analysis"
    CONFIRMATION = "confirmation"
    REJECTION = "rejection"
    RESOLUTION = "resolution"
    FORCED_CLOSE = "forced_close"
    ERROR = "error"


class TurnStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"


class ChangeKind(StrEnum):
    ADDED = "added"
    UPDATED = "updated"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class SpecificationChange(DomainModel):
    """A traceable change applied to one specification item."""

    item_id: UUID | None = None
    kind: ChangeKind
    dimension: str = Field(min_length=1, max_length=80)
    from_status: SpecificationStatus | None = None
    to_status: SpecificationStatus


class InterviewSession(DomainModel):
    """Interview-specific metadata attached to a regular Session."""

    session_id: UUID
    initial_idea: NonEmptyText
    closure_reason: DescriptionText = ""
    specification_artifact_id: UUID | None = None
    last_turn_sequence: int = Field(default=0, ge=0)
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class InterviewTurn(DomainModel):
    """One persisted user or assistant turn with provider metadata."""

    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    sequence: int = Field(gt=0)
    role: TurnRole
    action: TurnAction
    status: TurnStatus = TurnStatus.COMPLETED
    content: DescriptionText = ""
    changes: tuple[SpecificationChange, ...] = ()
    provider: str | None = None
    model: str | None = None
    request_id: str | None = None
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    error_message: DescriptionText | None = None
    related_user_turn_id: UUID | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)


class QuestionStatus(StrEnum):
    OPEN = "open"
    ASKED = "asked"
    ANSWERED = "answered"
    DISCARDED = "discarded"


class InterviewQuestion(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    dimension: str = Field(min_length=1, max_length=80)
    text: NonEmptyText
    rationale: DescriptionText | None = None
    priority: int = Field(default=50, ge=0, le=100)
    status: QuestionStatus = QuestionStatus.OPEN
    source_turn_id: UUID | None = None
    answered_turn_id: UUID | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class ContradictionStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class Contradiction(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    dimension: str = Field(min_length=1, max_length=80)
    item_ids: tuple[UUID, ...] = Field(min_length=2)
    knowledge_entry_id: UUID | None = None
    description: NonEmptyText
    status: ContradictionStatus = ContradictionStatus.OPEN
    resolution: DescriptionText | None = None
    source_turn_id: UUID | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)
