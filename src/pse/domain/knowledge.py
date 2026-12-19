"""Project knowledge: typed entries, versions, links, context and audit models."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints, model_validator

from pse.domain.i18n import t
from pse.domain.models import (
    ContentHash,
    DescriptionText,
    DomainModel,
    Provenance,
    ShortText,
    SpecificationStatus,
    UTCDateTime,
    utc_now,
)

KnowledgeContent = Annotated[str, StringConstraints(max_length=200_000)]
StableKey = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=120,
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
    ),
]


class KnowledgeEntryState(StrEnum):
    CONFIRMED = "confirmed"
    INFERRED = "inferred"
    PENDING = "pending"


class KnowledgeFreshness(StrEnum):
    CURRENT = "current"
    POSSIBLY_OBSOLETE = "possibly_obsolete"
    OBSOLETE = "obsolete"


class KnowledgeEntryStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


class KnowledgeOrigin(StrEnum):
    USER = "user"
    SESSION = "session"
    IMPORTED = "imported"
    ARTIFACT = "artifact"
    MODEL = "model"


class KnowledgeProjectStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"


class KnowledgeLinkKind(StrEnum):
    PROMPT = "prompt"
    SKILL = "skill"
    SKILL_SUITE = "skill_suite"
    SESSION = "session"
    ARTIFACT = "artifact"
    KNOWLEDGE_ENTRY = "knowledge_entry"


class KnowledgeRelationKind(StrEnum):
    SUPERSEDES = "supersedes"
    CONTRADICTS = "contradicts"
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"


class KnowledgeContextStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    SENDING = "sending"
    SENT = "sent"
    FAILED = "failed"
    DISCARDED = "discarded"


class KnowledgeContextSource(StrEnum):
    KNOWLEDGE = "knowledge"
    PROJECT_SCAN = "project_scan"


class KnowledgeSendStatus(StrEnum):
    SENT = "sent"
    FAILED = "failed"


class KnowledgeImportStatus(StrEnum):
    APPLYING = "applying"
    COMPLETED = "completed"
    FAILED = "failed"


class KnowledgeProposalStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    APPLIED = "applied"
    FAILED = "failed"


class KnowledgeProposalKind(StrEnum):
    CREATE = "create"
    UPDATE = "update"


class KnowledgeAnalysisCategory(StrEnum):
    CONTRADICTION = "contradiction"
    DUPLICATE = "duplicate"
    VAGUE = "vague"
    MISSING_ACCEPTANCE = "missing_acceptance"
    INCOMPLETE_DECISION = "incomplete_decision"
    GAP = "gap"
    BROKEN_LINK = "broken_link"
    OBSOLETE = "obsolete"
    SIGNAL = "signal"


class KnowledgeAnalysisSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class KnowledgeFindingSource(StrEnum):
    DETERMINISTIC = "deterministic"
    AI = "ai"


class KnowledgeTypeDefinition(DomainModel):
    key: StableKey
    label: ShortText
    description: DescriptionText = ""
    sensitive: bool = False
    order: int = Field(default=0, ge=0)
    expected_dimensions: tuple[str, ...] = ()


def default_knowledge_types() -> tuple[KnowledgeTypeDefinition, ...]:
    """Return localized built-in knowledge type definitions."""
    return (
        KnowledgeTypeDefinition(
            key="objective",
            label=t("domain.knowledge_type.objective.label"),
            description=t("domain.knowledge_type.objective.description"),
            order=10,
            expected_dimensions=("objective",),
        ),
        KnowledgeTypeDefinition(
            key="requirement",
            label=t("domain.knowledge_type.requirement.label"),
            description=t("domain.knowledge_type.requirement.description"),
            order=20,
            expected_dimensions=("quality", "outputs"),
        ),
        KnowledgeTypeDefinition(
            key="constraint",
            label=t("domain.knowledge_type.constraint.label"),
            description=t("domain.knowledge_type.constraint.description"),
            order=30,
            expected_dimensions=("constraints",),
        ),
        KnowledgeTypeDefinition(
            key="architecture-decision",
            label=t("domain.knowledge_type.architecture-decision.label"),
            description=t("domain.knowledge_type.architecture-decision.description"),
            order=40,
            expected_dimensions=("constraints",),
        ),
        KnowledgeTypeDefinition(
            key="documentation",
            label=t("domain.knowledge_type.documentation.label"),
            description=t("domain.knowledge_type.documentation.description"),
            order=50,
            expected_dimensions=(),
        ),
        KnowledgeTypeDefinition(
            key="glossary",
            label=t("domain.knowledge_type.glossary.label"),
            description=t("domain.knowledge_type.glossary.description"),
            order=60,
            expected_dimensions=(),
        ),
        KnowledgeTypeDefinition(
            key="risk",
            label=t("domain.knowledge_type.risk.label"),
            description=t("domain.knowledge_type.risk.description"),
            order=70,
            expected_dimensions=(),
        ),
        KnowledgeTypeDefinition(
            key="open-question",
            label=t("domain.knowledge_type.open-question.label"),
            description=t("domain.knowledge_type.open-question.description"),
            order=80,
            expected_dimensions=(),
        ),
    )


def __getattr__(name: str) -> object:
    if name == "DEFAULT_KNOWLEDGE_TYPES":
        return default_knowledge_types()
    raise AttributeError(name)


class KnowledgeContextPolicy(DomainModel):
    allowed_types: tuple[str, ...] = (
        "objective",
        "requirement",
        "constraint",
        "architecture-decision",
        "documentation",
        "glossary",
        "risk",
    )
    include_inferred: bool = True
    include_secrets: bool = False
    never_send: bool = False
    budget_chars: int = Field(default=12_000, ge=500, le=200_000)
    budget_tokens: int = Field(default=3_000, ge=100, le=50_000)

    @model_validator(mode="after")
    def _unique_types(self) -> KnowledgeContextPolicy:
        if len(self.allowed_types) != len(set(self.allowed_types)):
            raise ValueError("allowed knowledge types must be unique")
        return self


class KnowledgeProjectProfile(DomainModel):
    project_id: UUID
    status: KnowledgeProjectStatus = KnowledgeProjectStatus.ACTIVE
    policy: KnowledgeContextPolicy = Field(default_factory=KnowledgeContextPolicy)
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeEntry(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    stable_key: StableKey
    type_key: ShortText
    title: ShortText
    tags: tuple[ShortText, ...] = ()
    state: KnowledgeEntryState = KnowledgeEntryState.PENDING
    status: KnowledgeEntryStatus = KnowledgeEntryStatus.ACTIVE
    origin: KnowledgeOrigin = KnowledgeOrigin.USER
    source_ref: str = Field(default="", max_length=4_000)
    source_hash: ContentHash | None = None
    content_hash: ContentHash
    artifact_id: UUID
    artifact_version: int = Field(default=1, ge=1)
    freshness: KnowledgeFreshness = KnowledgeFreshness.CURRENT
    freshness_reason: DescriptionText = ""
    has_secrets: bool = False
    details: dict[str, str] = Field(default_factory=dict)
    import_job_id: UUID | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _unique_tags_and_details(self) -> KnowledgeEntry:
        folded = [tag.casefold() for tag in self.tags]
        if len(folded) != len(set(folded)):
            raise ValueError("knowledge tags must be unique")
        if len(self.tags) > 20:
            raise ValueError("a knowledge entry accepts at most 20 tags")
        for key, value in self.details.items():
            if not key.strip() or len(key) > 80 or len(value) > 20_000:
                raise ValueError("invalid knowledge detail")
        return self

    @property
    def is_visible(self) -> bool:
        return self.status is KnowledgeEntryStatus.ACTIVE


class KnowledgeEntryVersion(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    entry_id: UUID
    version: int = Field(ge=1)
    artifact_version: int = Field(ge=1)
    title: ShortText
    content_hash: ContentHash
    state: KnowledgeEntryState
    freshness: KnowledgeFreshness
    details: dict[str, str] = Field(default_factory=dict)
    note: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeLink(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    entry_id: UUID
    target_kind: KnowledgeLinkKind
    target_id: UUID
    label: str = Field(default="", max_length=200)
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeRelation(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    from_entry_id: UUID
    to_entry_id: UUID
    kind: KnowledgeRelationKind
    note: DescriptionText = ""
    created_at: UTCDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _not_self(self) -> KnowledgeRelation:
        if self.from_entry_id == self.to_entry_id:
            raise ValueError("a knowledge relation needs two distinct entries")
        return self


class KnowledgeMetadata(DomainModel):
    """Metadata snapshot used when creating or updating an entry."""

    type_key: ShortText
    title: ShortText
    tags: tuple[ShortText, ...] = ()
    state: KnowledgeEntryState = KnowledgeEntryState.PENDING
    origin: KnowledgeOrigin = KnowledgeOrigin.USER
    source_ref: str = Field(default="", max_length=4_000)
    source_hash: ContentHash | None = None
    details: dict[str, str] = Field(default_factory=dict)


class KnowledgeContextItem(DomainModel):
    entry_id: UUID
    entry_version: int = Field(ge=1)
    stable_key: StableKey
    title: ShortText
    type_key: ShortText
    state: KnowledgeEntryState
    freshness: KnowledgeFreshness
    reason: DescriptionText
    masked_content: KnowledgeContent
    content_chars: int = Field(ge=0)
    estimated_tokens: int = Field(ge=0)
    has_secrets: bool = False


class KnowledgeContextPackage(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    task: DescriptionText
    purpose: ShortText = "knowledge_analysis"
    items: tuple[KnowledgeContextItem, ...] = ()
    omitted_summary: DescriptionText = ""
    budget_chars: int = Field(ge=1)
    budget_tokens: int = Field(ge=1)
    rendered_text: KnowledgeContent
    rendered_hash: ContentHash
    approved_hash: ContentHash | None = None
    status: KnowledgeContextStatus = KnowledgeContextStatus.DRAFT
    source_kind: KnowledgeContextSource = KnowledgeContextSource.KNOWLEDGE
    source_label: str = Field(default="", max_length=4_000)
    source_scan_hash: ContentHash | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    approved_at: UTCDateTime | None = None
    sent_at: UTCDateTime | None = None

    @model_validator(mode="after")
    def _validate_project_scan_source(self) -> KnowledgeContextPackage:
        if self.source_kind is KnowledgeContextSource.PROJECT_SCAN:
            if self.source_scan_hash is None:
                raise ValueError("a project scan package requires its scan hash")
            if not self.source_label.strip():
                raise ValueError("a project scan package requires its source label")
        return self

    @property
    def content_chars(self) -> int:
        return len(self.rendered_text)

    @property
    def estimated_tokens(self) -> int:
        return max(1, (len(self.rendered_text) + 3) // 4)


class KnowledgeSendLog(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    package_id: UUID
    project_id: UUID
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=80)
    package_hash: ContentHash
    content_chars: int = Field(ge=0)
    estimated_tokens: int = Field(ge=0)
    entry_ids: tuple[UUID, ...] = ()
    source_scan_hash: ContentHash | None = None
    status: KnowledgeSendStatus = KnowledgeSendStatus.SENT
    error_type: str | None = Field(default=None, max_length=120)
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeUsage(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    package_id: UUID
    project_id: UUID
    target_kind: ShortText
    target_id: UUID
    purpose: ShortText = "project_context"
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeSessionContext(DomainModel):
    session_id: UUID
    package_id: UUID | None = None
    attached_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeImportFile(DomainModel):
    label: str = Field(min_length=1, max_length=500)
    path_hash: ContentHash
    size_bytes: int = Field(ge=0)
    content_hash: ContentHash | None = None
    status: str = Field(min_length=1, max_length=40)
    reason: str = Field(default="", max_length=500)


class KnowledgeImportJob(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    source_label: str = Field(min_length=1, max_length=500)
    source_hash: ContentHash
    status: KnowledgeImportStatus = KnowledgeImportStatus.APPLYING
    files: tuple[KnowledgeImportFile, ...] = ()
    created_entry_ids: tuple[UUID, ...] = ()
    error_message: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeImportReport(DomainModel):
    job_id: UUID
    project_id: UUID
    accepted: tuple[KnowledgeImportFile, ...] = ()
    skipped: tuple[KnowledgeImportFile, ...] = ()
    created_entry_ids: tuple[UUID, ...] = ()
    warnings: tuple[str, ...] = ()
    total_bytes: int = Field(default=0, ge=0)


class KnowledgeProposal(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    session_id: UUID | None = None
    entry_id: UUID | None = None
    kind: KnowledgeProposalKind
    type_key: ShortText
    title: ShortText
    content: KnowledgeContent
    details: dict[str, str] = Field(default_factory=dict)
    justification: DescriptionText
    diff: str = Field(default="", max_length=200_000)
    base_version: int | None = Field(default=None, ge=1)
    status: KnowledgeProposalStatus = KnowledgeProposalStatus.PROPOSED
    applied_entry_id: UUID | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeAnalysisFinding(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    category: KnowledgeAnalysisCategory
    severity: KnowledgeAnalysisSeverity
    source: KnowledgeFindingSource = KnowledgeFindingSource.DETERMINISTIC
    entry_ids: tuple[UUID, ...] = ()
    justification: DescriptionText
    excerpt: DescriptionText = ""


class KnowledgeAnalysis(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    package_id: UUID | None = None
    findings: tuple[KnowledgeAnalysisFinding, ...] = ()
    score: int = Field(default=100, ge=0, le=100)
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeExportResult(DomainModel):
    project_id: UUID
    destination: str = Field(min_length=1, max_length=2_000)
    entries_exported: int = Field(ge=0)
    files_written: int = Field(ge=0)
    manifest_hash: ContentHash
    created_at: UTCDateTime = Field(default_factory=utc_now)


class KnowledgeWorkspace(DomainModel):
    project_id: UUID
    profile: KnowledgeProjectProfile
    entries: tuple[KnowledgeEntry, ...] = ()
    latest_analysis: KnowledgeAnalysis | None = None
    proposals: tuple[KnowledgeProposal, ...] = ()
    packages: tuple[KnowledgeContextPackage, ...] = ()
    sends: tuple[KnowledgeSendLog, ...] = ()


def knowledge_state_from_spec(status: SpecificationStatus) -> KnowledgeEntryState:
    return {
        SpecificationStatus.CONFIRMED: KnowledgeEntryState.CONFIRMED,
        SpecificationStatus.INFERRED: KnowledgeEntryState.INFERRED,
        SpecificationStatus.PENDING: KnowledgeEntryState.PENDING,
    }[status]


def transition_knowledge_state(
    current: KnowledgeEntryState,
    proposed: KnowledgeEntryState,
    *,
    user_confirmation: bool = False,
) -> bool:
    """Only an explicit user action may promote knowledge to confirmed."""
    if current is proposed:
        return True
    if current is KnowledgeEntryState.CONFIRMED:
        return False
    if proposed is KnowledgeEntryState.CONFIRMED:
        return user_confirmation
    return True


def mark_possibly_obsolete(
    current: KnowledgeFreshness, *, source_changed: bool, reason: str
) -> tuple[KnowledgeFreshness, str]:
    """Return the automatic freshness; it never confirms or archives entries."""
    if source_changed and current is KnowledgeFreshness.CURRENT:
        return KnowledgeFreshness.POSSIBLY_OBSOLETE, reason
    return current, ""


def provenance_for_origin(origin: KnowledgeOrigin) -> Provenance:
    return {
        KnowledgeOrigin.USER: Provenance.USER,
        KnowledgeOrigin.SESSION: Provenance.IMPORTED,
        KnowledgeOrigin.IMPORTED: Provenance.IMPORTED,
        KnowledgeOrigin.ARTIFACT: Provenance.SYSTEM,
        KnowledgeOrigin.MODEL: Provenance.MODEL,
    }[origin]


__all__ = [
    "DEFAULT_KNOWLEDGE_TYPES",  # noqa: F822 (provided dynamically by __getattr__)
    "KnowledgeAnalysis",
    "KnowledgeAnalysisCategory",
    "KnowledgeAnalysisFinding",
    "KnowledgeAnalysisSeverity",
    "KnowledgeContent",
    "KnowledgeContextItem",
    "KnowledgeContextPackage",
    "KnowledgeContextPolicy",
    "KnowledgeContextSource",
    "KnowledgeContextStatus",
    "KnowledgeEntry",
    "KnowledgeEntryState",
    "KnowledgeEntryStatus",
    "KnowledgeEntryVersion",
    "KnowledgeExportResult",
    "KnowledgeFindingSource",
    "KnowledgeFreshness",
    "KnowledgeImportFile",
    "KnowledgeImportJob",
    "KnowledgeImportReport",
    "KnowledgeImportStatus",
    "KnowledgeLink",
    "KnowledgeLinkKind",
    "KnowledgeMetadata",
    "KnowledgeOrigin",
    "KnowledgeProjectProfile",
    "KnowledgeProjectStatus",
    "KnowledgeProposal",
    "KnowledgeProposalKind",
    "KnowledgeProposalStatus",
    "KnowledgeRelation",
    "KnowledgeRelationKind",
    "KnowledgeSendLog",
    "KnowledgeSendStatus",
    "KnowledgeSessionContext",
    "KnowledgeTypeDefinition",
    "KnowledgeUsage",
    "KnowledgeWorkspace",
    "mark_possibly_obsolete",
    "provenance_for_origin",
    "knowledge_state_from_spec",
    "transition_knowledge_state",
]
