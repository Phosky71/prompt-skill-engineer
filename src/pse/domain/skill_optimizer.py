"""Imported skill, safe-import reports and analysis entities."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from pse.domain.models import (
    ContentHash,
    DescriptionText,
    DomainModel,
    UTCDateTime,
    utc_now,
)
from pse.domain.prompt import PromptFinding, PromptProposal
from pse.domain.skill import SkillFile, SkillFileKind, SkillSection


class ImportStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ImportedFileStatus(StrEnum):
    ACCEPTED = "accepted"
    SKIPPED = "skipped"


class SkillImportFile(DomainModel):
    """One path inspected during import, accepted or explicitly skipped."""

    path: str = Field(min_length=1, max_length=300)
    status: ImportedFileStatus
    kind: SkillFileKind = SkillFileKind.REFERENCE
    size_bytes: int = Field(default=0, ge=0)
    sha256: str | None = Field(default=None, max_length=64)
    reason: str = Field(default="", max_length=500)


class SkillImportReport(DomainModel):
    """Deterministic report produced before anything is persisted."""

    format: str = Field(min_length=1, max_length=80)
    skill_id: str = Field(min_length=1, max_length=64)
    name: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=4_000)
    files: tuple[SkillImportFile, ...] = ()
    warnings: tuple[str, ...] = ()
    secret_warnings: tuple[str, ...] = ()
    total_bytes: int = Field(default=0, ge=0)
    max_files: int = Field(gt=0)
    max_file_bytes: int = Field(gt=0)
    max_total_bytes: int = Field(gt=0)
    max_depth: int = Field(gt=0)
    duplicate_of_session_id: UUID | None = None
    changed_from_session_id: UUID | None = None

    @property
    def accepted_files(self) -> tuple[SkillImportFile, ...]:
        return tuple(item for item in self.files if item.status is ImportedFileStatus.ACCEPTED)

    @property
    def skipped_files(self) -> tuple[SkillImportFile, ...]:
        return tuple(item for item in self.files if item.status is ImportedFileStatus.SKIPPED)


class SkillImport(DomainModel):
    """Persisted link between a session, its imported copy and the source."""

    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    project_id: UUID
    generation_id: UUID
    artifact_id: UUID | None = None
    source_path: str = Field(min_length=1, max_length=4_000)
    source_label: str = Field(min_length=1, max_length=300)
    source_hash: ContentHash
    format: str = Field(min_length=1, max_length=80)
    status: ImportStatus = ImportStatus.COMPLETED
    report: SkillImportReport
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class SkillAnalysisStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class SkillAnalysis(DomainModel):
    """One deterministic and optionally AI-assisted analysis run."""

    id: UUID = Field(default_factory=uuid4)
    import_id: UUID
    generation_id: UUID
    review_id: UUID | None = None
    status: SkillAnalysisStatus = SkillAnalysisStatus.PENDING
    input_hash: ContentHash
    provider: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=200)
    request_id: str | None = Field(default=None, max_length=200)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    error_message: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class SkillOptimizationPreview(DomainModel):
    """In-memory result of applying accepted proposals before committing."""

    generation_id: UUID
    files: tuple[SkillFile, ...]
    sections: tuple[SkillSection, ...]
    findings: tuple[PromptFinding, ...]
    current_score: int = Field(ge=0)
    proposed_score: int = Field(ge=0)
    regression: bool = False
    high_impact_proposal_ids: tuple[UUID, ...] = ()


class SkillVersionComparison(DomainModel):
    """Original imported version compared with the current version."""

    skill_id: str = Field(min_length=1, max_length=64)
    original_version: int = Field(ge=1)
    current_version: int = Field(ge=1)
    diff: str = ""
    applied_proposals: tuple[PromptProposal, ...] = ()


class SkillImportResult(DomainModel):
    """Session, generation, artifact and report returned by an import."""

    import_record: SkillImport
    report: SkillImportReport
    session_id: UUID
    generation_id: UUID
    artifact_id: UUID
    version: int = Field(ge=1)

    @model_validator(mode="after")
    def _consistent_ids(self) -> SkillImportResult:
        if self.session_id != self.import_record.session_id:
            raise ValueError("session mismatch")
        if self.generation_id != self.import_record.generation_id:
            raise ValueError("generation mismatch")
        if self.artifact_id != self.import_record.artifact_id:
            raise ValueError("artifact mismatch")
        return self
