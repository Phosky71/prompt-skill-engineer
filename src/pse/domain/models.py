"""Phase 1 domain models.

The models are intentionally small. They establish identities, timestamps,
provenance and the vocabulary needed by later phases without implementing
interview, generation, optimization or suite logic.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from pse.domain.paths import ArtifactPath


def utc_now() -> datetime:
    """Return the current time as an aware UTC datetime."""
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(UTC)


UTCDateTime = Annotated[datetime, AfterValidator(_as_utc)]
NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
DescriptionText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=20_000)]
ContentHash = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^[0-9a-f]{64}$",
    ),
]
AuthorText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class DomainModel(BaseModel):
    """Immutable base model with strict validation and UTC timestamps."""

    model_config = ConfigDict(frozen=True, extra="forbid", validate_assignment=False)

    @model_validator(mode="after")
    def _check_timestamp_order(self) -> DomainModel:
        created_at = getattr(self, "created_at", None)
        updated_at = getattr(self, "updated_at", None)
        if isinstance(created_at, datetime) and isinstance(updated_at, datetime):
            if updated_at < created_at:
                raise ValueError("updated_at must not be earlier than created_at")
        return self


class SessionStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class SessionKind(StrEnum):
    PROMPT = "prompt"
    SKILL = "skill"


class SessionRole(StrEnum):
    """How a session is used without changing the persisted kind."""

    INTERVIEW = "interview"
    SKILL_OPTIMIZATION = "skill_optimization"


class ArtifactKind(StrEnum):
    PROMPT = "prompt"
    SKILL = "skill"
    SKILL_SUITE = "skill_suite"
    KNOWLEDGE_NOTE = "knowledge_note"
    OTHER = "other"


class SpecificationStatus(StrEnum):
    """State of a piece of specification knowledge."""

    CONFIRMED = "confirmed"
    INFERRED = "inferred"
    PENDING = "pending"


class Provenance(StrEnum):
    """Where a piece of information came from."""

    USER = "user"
    INITIAL_IDEA = "initial_idea"
    IMPORTED = "imported"
    MODEL = "model"
    SYSTEM = "system"


class Project(DomainModel):
    """Workspace boundary for sessions, artifacts and knowledge."""

    id: UUID = Field(default_factory=uuid4)
    name: ShortText
    description: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class Session(DomainModel):
    """A resumable interaction attached to a project.

    Interview turns and messages are deliberately not modelled in Phase 1.
    """

    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    title: ShortText
    kind: SessionKind = SessionKind.PROMPT
    role: SessionRole = SessionRole.INTERVIEW
    status: SessionStatus = SessionStatus.ACTIVE
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


def _validate_relative_path(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("relative_path must not be empty")
    if "\\" in value:
        raise ValueError("relative_path must use forward slashes")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("relative_path must stay inside the artifacts directory")
    if ":" in path.parts[0]:
        raise ValueError("relative_path must not contain a drive prefix")
    return path.as_posix()


RelativePath = Annotated[
    str,
    StringConstraints(max_length=1024),
    AfterValidator(_validate_relative_path),
]


class Artifact(DomainModel):
    """Metadata for a user-owned artifact stored as a normal file on disk."""

    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    session_id: UUID | None = None
    kind: ArtifactKind
    title: ShortText
    relative_path: ArtifactPath
    current_version: int = Field(default=0, ge=0)
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class ArtifactVersion(DomainModel):
    """A durable reference to one version of an artifact file."""

    id: UUID = Field(default_factory=uuid4)
    artifact_id: UUID
    version_number: int = Field(gt=0)
    relative_path: RelativePath
    content_hash: ContentHash
    size_bytes: int = Field(default=0, ge=0)
    author: AuthorText = ""
    origin: Provenance = Provenance.USER
    note: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)

    @field_validator("content_hash", mode="before")
    @classmethod
    def _lowercase_hash(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class SpecificationItem(DomainModel):
    """One statement with its knowledge state, provenance and traceability."""

    id: UUID = Field(default_factory=uuid4)
    dimension: str = Field(default="general", min_length=1, max_length=80)
    statement: NonEmptyText
    status: SpecificationStatus
    provenance: Provenance
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_turn_id: UUID | None = None
    knowledge_entry_id: UUID | None = None
    rationale: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class SpecificationState(DomainModel):
    """Living specification items, grouped without promoting inferred facts."""

    items: tuple[SpecificationItem, ...] = ()

    @model_validator(mode="after")
    def _unique_item_ids(self) -> SpecificationState:
        ids = [item.id for item in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("specification item ids must be unique")
        return self

    @property
    def confirmed(self) -> tuple[SpecificationItem, ...]:
        return tuple(item for item in self.items if item.status is SpecificationStatus.CONFIRMED)

    @property
    def inferred(self) -> tuple[SpecificationItem, ...]:
        return tuple(item for item in self.items if item.status is SpecificationStatus.INFERRED)

    @property
    def pending(self) -> tuple[SpecificationItem, ...]:
        return tuple(item for item in self.items if item.status is SpecificationStatus.PENDING)


class SessionSpecification(DomainModel):
    """The persisted specification state attached to one session."""

    session_id: UUID
    state: SpecificationState
    updated_at: UTCDateTime = Field(default_factory=utc_now)
