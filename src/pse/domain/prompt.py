"""Prompt generation, review and optimization entities."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from pse.domain.models import (
    AuthorText,
    ContentHash,
    DescriptionText,
    DomainModel,
    NonEmptyText,
    ShortText,
    UTCDateTime,
    utc_now,
)


class PromptGenerationStatus(StrEnum):
    PENDING = "pending"
    GENERATED = "generated"
    FAILED = "failed"


class FindingSource(StrEnum):
    DETERMINISTIC = "deterministic"
    AI = "ai"


class FindingCategory(StrEnum):
    STRUCTURE = "structure"
    COVERAGE = "coverage"
    PLACEHOLDER = "placeholder"
    DUPLICATION = "duplication"
    CONTRADICTION = "contradiction"
    AMBIGUITY = "ambiguity"
    REDUNDANCY = "redundancy"
    WEAK_INSTRUCTION = "weak_instruction"
    MISSING_QUALITY = "missing_quality"
    RISK = "risk"
    MISALIGNMENT = "misalignment"
    TRACEABILITY = "traceability"
    SECURITY = "security"
    DEPENDENCY = "dependency"
    RESPONSIBILITY = "responsibility"
    IMPROVEMENT = "improvement"
    CONVENTION = "convention"
    CONTRACT = "contract"
    SUITE = "suite"
    IMPACT = "impact"


class FindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ProposalStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    OBSOLETE = "obsolete"
    APPLIED = "applied"


class IterationStatus(StrEnum):
    PENDING = "pending"
    APPLIED = "applied"
    FAILED = "failed"


class PromptSection(DomainModel):
    """One rendered prompt section with trace links to specification items."""

    key: str = Field(min_length=1, max_length=80)
    title: ShortText
    content: DescriptionText
    item_ids: tuple[UUID, ...] = ()


class PromptVariable(DomainModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    description: DescriptionText


class PromptGeneration(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    project_id: UUID
    artifact_id: UUID | None = None
    artifact_version: int | None = Field(default=None, gt=0)
    status: PromptGenerationStatus = PromptGenerationStatus.PENDING
    template_version: str = Field(min_length=1, max_length=40)
    provider: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=200)
    request_id: str | None = Field(default=None, max_length=200)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    spec_snapshot_hash: ContentHash
    sections: tuple[PromptSection, ...] = ()
    variables: tuple[PromptVariable, ...] = ()
    content_hash: ContentHash | None = None
    expected_content_hash: ContentHash | None = None
    error_message: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _has_identity(self) -> PromptGeneration:
        if not self.sections and self.status is PromptGenerationStatus.GENERATED:
            raise ValueError("generated prompt must contain sections")
        return self


class PromptFinding(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    report_id: UUID
    source: FindingSource
    category: FindingCategory
    severity: FindingSeverity
    section: str = Field(default="", max_length=80)
    file_path: str = Field(default="", max_length=300)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    excerpt: DescriptionText = ""
    justification: NonEmptyText
    proposed_text: DescriptionText | None = None
    impact: DescriptionText | None = None
    risk: DescriptionText | None = None
    behavior_change: bool = False
    created_at: UTCDateTime = Field(default_factory=utc_now)


class PromptReview(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    generation_id: UUID
    findings: tuple[PromptFinding, ...] = ()
    created_at: UTCDateTime = Field(default_factory=utc_now)

    @property
    def errors(self) -> tuple[PromptFinding, ...]:
        return tuple(item for item in self.findings if item.severity is FindingSeverity.ERROR)

    @property
    def warnings(self) -> tuple[PromptFinding, ...]:
        return tuple(item for item in self.findings if item.severity is FindingSeverity.WARNING)


class PromptProposal(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    generation_id: UUID
    report_id: UUID
    finding_ids: tuple[UUID, ...] = ()
    section: str = Field(min_length=1, max_length=80)
    original_text: NonEmptyText
    proposed_text: NonEmptyText
    justification: NonEmptyText
    category: FindingCategory | None = None
    impact: DescriptionText | None = None
    risk: DescriptionText | None = None
    requires_confirmation: bool = False
    behavior_change: bool = False
    decision_confirmed: bool = False
    base_content_hash: ContentHash | None = None
    status: ProposalStatus = ProposalStatus.PROPOSED
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class PromptIteration(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    generation_id: UUID
    number: int = Field(gt=0)
    status: IterationStatus = IterationStatus.PENDING
    proposal_ids: tuple[UUID, ...] = ()
    applied_version: int | None = Field(default=None, gt=0)
    expected_content_hash: ContentHash | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class PromptExportResult(DomainModel):
    artifact_id: UUID
    destination: str = Field(min_length=1, max_length=1_024)
    size_bytes: int = Field(ge=0)
    content_hash: ContentHash
    author: AuthorText = "PSE"
