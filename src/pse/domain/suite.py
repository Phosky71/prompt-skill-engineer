"""Skill Suite domain: members, graph declarations, versions and impact reports."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from pse.domain.models import (
    ContentHash,
    DescriptionText,
    DomainModel,
    ShortText,
    UTCDateTime,
    utc_now,
)
from pse.domain.prompt import FindingCategory, FindingSeverity, FindingSource


class SuiteStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class SuiteVerdict(StrEnum):
    READY = "ready"
    WARNINGS = "warnings"
    BLOCKED = "blocked"


class SuiteImpactClassification(StrEnum):
    COMPATIBLE = "compatible"
    POTENTIALLY_INCOMPATIBLE = "potentially_incompatible"
    INCOMPATIBLE = "incompatible"


class SuiteChangeStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    APPLYING = "applying"
    APPLIED = "applied"
    FAILED = "failed"
    REVERTED = "reverted"


class DependencyKind(StrEnum):
    REQUIRED = "required"
    OPTIONAL = "optional"


class InterfaceKind(StrEnum):
    INPUT = "input"
    OUTPUT = "output"
    FILE = "file"
    CONVENTION = "convention"


class SuiteMember(DomainModel):
    """A skill pinned to a generation/artifact version inside a suite."""

    generation_id: UUID
    session_id: UUID | None = None
    artifact_id: UUID
    skill_id: ShortText
    directory: str = Field(default="", max_length=64)
    pinned_version: int | None = Field(default=None, ge=1)
    role: str = Field(default="member", max_length=120)
    responsibilities: tuple[DescriptionText, ...] = ()
    provides: tuple[ShortText, ...] = ()
    consumes: tuple[ShortText, ...] = ()
    notes: DescriptionText = ""

    @property
    def version_selector(self) -> str:
        return str(self.pinned_version) if self.pinned_version is not None else "latest"


class SuiteDependency(DomainModel):
    from_skill_id: ShortText
    to_skill_id: ShortText
    kind: DependencyKind = DependencyKind.REQUIRED
    version_constraint: str = Field(default="", max_length=80)
    reason: DescriptionText = ""

    @model_validator(mode="after")
    def _not_self(self) -> SuiteDependency:
        if self.from_skill_id == self.to_skill_id:
            raise ValueError("a skill cannot depend on itself")
        return self


class SuiteContract(DomainModel):
    name: ShortText
    version: int = Field(default=1, ge=1)
    description: DescriptionText = ""
    input_fields: tuple[ShortText, ...] = ()
    output_fields: tuple[ShortText, ...] = ()
    producers: tuple[ShortText, ...] = ()
    consumers: tuple[ShortText, ...] = ()

    @model_validator(mode="after")
    def _non_empty_fields(self) -> SuiteContract:
        for field in (*self.input_fields, *self.output_fields):
            if not field.strip():
                raise ValueError("contract fields cannot be empty")
        return self


class SuiteInterface(DomainModel):
    from_skill_id: ShortText
    to_skill_id: ShortText
    kind: InterfaceKind
    contract_name: str = Field(default="", max_length=120)
    description: DescriptionText = ""

    @model_validator(mode="after")
    def _not_self(self) -> SuiteInterface:
        if self.from_skill_id == self.to_skill_id:
            raise ValueError("an interface cannot point to itself")
        return self


class SuiteConvention(DomainModel):
    key: ShortText
    rule: str = Field(min_length=1, max_length=40)
    value: str = Field(default="", max_length=500)
    severity: FindingSeverity = FindingSeverity.WARNING
    description: DescriptionText = ""


class SuiteDefinition(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    name: ShortText
    description: DescriptionText = ""
    version: int = Field(default=1, ge=1)
    status: SuiteStatus = SuiteStatus.DRAFT
    members: tuple[SuiteMember, ...] = ()
    dependencies: tuple[SuiteDependency, ...] = ()
    contracts: tuple[SuiteContract, ...] = ()
    interfaces: tuple[SuiteInterface, ...] = ()
    conventions: tuple[SuiteConvention, ...] = ()
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _unique_members_and_contracts(self) -> SuiteDefinition:
        # Invalid suites must remain representable so the analyzer can report
        # collisions instead of the model silently rejecting user data.
        return self


class SuiteVersion(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    suite_id: UUID
    version: int = Field(ge=1)
    definition: SuiteDefinition
    note: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)


class SuiteFinding(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    category: FindingCategory
    severity: FindingSeverity
    source: FindingSource = FindingSource.DETERMINISTIC
    member_skill_id: str = Field(default="", max_length=64)
    contract_name: str = Field(default="", max_length=120)
    section: str = Field(default="", max_length=120)
    excerpt: DescriptionText = ""
    justification: DescriptionText


class SuiteReview(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    suite_id: UUID
    suite_version: int = Field(ge=1)
    verdict: SuiteVerdict = SuiteVerdict.READY
    findings: tuple[SuiteFinding, ...] = ()
    created_at: UTCDateTime = Field(default_factory=utc_now)

    @property
    def blockers(self) -> tuple[SuiteFinding, ...]:
        return tuple(item for item in self.findings if item.severity is FindingSeverity.ERROR)


class SuiteChangeItem(DomainModel):
    skill_id: ShortText
    generation_id: UUID
    proposal_ids: tuple[UUID, ...] = ()
    description: DescriptionText = ""
    before_content_hash: ContentHash | None = None
    after_content_hash: ContentHash | None = None
    before_artifact_version: int | None = Field(default=None, ge=1)
    new_artifact_version: int | None = Field(default=None, ge=1)


class SuiteImpactReport(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    suite_id: UUID
    suite_version: int = Field(ge=1)
    classification: SuiteImpactClassification
    affected_direct: tuple[ShortText, ...] = ()
    affected_indirect: tuple[ShortText, ...] = ()
    contracts_touched: tuple[ShortText, ...] = ()
    conventions_touched: tuple[ShortText, ...] = ()
    findings: tuple[SuiteFinding, ...] = ()
    base_verdict: SuiteVerdict = SuiteVerdict.READY
    proposed_verdict: SuiteVerdict = SuiteVerdict.READY
    regression: bool = False
    summary: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)

    @property
    def requires_confirmation(self) -> bool:
        return self.classification is not SuiteImpactClassification.COMPATIBLE

    @property
    def requires_strong_confirmation(self) -> bool:
        return self.classification is SuiteImpactClassification.INCOMPATIBLE


class SuiteChangeSet(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    suite_id: UUID
    base_suite_version: int = Field(ge=1)
    target_suite_version: int | None = Field(default=None, ge=1)
    items: tuple[SuiteChangeItem, ...] = ()
    impact: SuiteImpactReport | None = None
    status: SuiteChangeStatus = SuiteChangeStatus.PROPOSED
    error_message: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class SuiteWorkspace(DomainModel):
    suite: SuiteDefinition
    versions: tuple[SuiteVersion, ...] = ()
    latest_review: SuiteReview | None = None
    latest_impact: SuiteImpactReport | None = None
    changes: tuple[SuiteChangeSet, ...] = ()
    member_versions: dict[str, int] = Field(default_factory=dict)
    available_versions: dict[str, tuple[int, ...]] = Field(default_factory=dict)


class SuiteExportResult(DomainModel):
    suite_id: UUID
    destination: str = Field(min_length=1, max_length=2_000)
    skills_exported: int = Field(ge=0)
    manifest_hash: ContentHash
    files_written: int = Field(ge=0)
    created_at: UTCDateTime = Field(default_factory=utc_now)


__all__ = [
    "DependencyKind",
    "InterfaceKind",
    "SuiteChangeItem",
    "SuiteChangeSet",
    "SuiteChangeStatus",
    "SuiteContract",
    "SuiteConvention",
    "SuiteDefinition",
    "SuiteDependency",
    "SuiteExportResult",
    "SuiteFinding",
    "SuiteImpactClassification",
    "SuiteImpactReport",
    "SuiteInterface",
    "SuiteMember",
    "SuiteReview",
    "SuiteStatus",
    "SuiteVerdict",
    "SuiteVersion",
    "SuiteWorkspace",
]
