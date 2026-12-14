"""Repository ports for project knowledge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.application.pagination import DEFAULT_PAGE_SIZE, Page
from pse.domain.knowledge import (
    KnowledgeAnalysis,
    KnowledgeContextPackage,
    KnowledgeEntry,
    KnowledgeEntryVersion,
    KnowledgeImportJob,
    KnowledgeLink,
    KnowledgeLinkKind,
    KnowledgeProjectProfile,
    KnowledgeProposal,
    KnowledgeRelation,
    KnowledgeSendLog,
    KnowledgeSessionContext,
    KnowledgeTypeDefinition,
    KnowledgeUsage,
)


@dataclass(frozen=True, slots=True)
class KnowledgeEntryFilters:
    type_key: str | None = None
    tag: str | None = None
    state: str | None = None
    freshness: str | None = None
    origin: str | None = None
    include_archived: bool = False


class KnowledgeProjectRepository(Protocol):
    async def add(self, profile: KnowledgeProjectProfile) -> None: ...

    async def get(self, project_id: UUID) -> KnowledgeProjectProfile | None: ...

    async def update(self, profile: KnowledgeProjectProfile) -> bool: ...

    async def list(
        self, *, limit: int = DEFAULT_PAGE_SIZE, offset: int = 0
    ) -> Page[KnowledgeProjectProfile]: ...


class KnowledgeTypeRepository(Protocol):
    async def ensure(self, definitions: tuple[KnowledgeTypeDefinition, ...]) -> None: ...

    async def list(self) -> tuple[KnowledgeTypeDefinition, ...]: ...

    async def get(self, key: str) -> KnowledgeTypeDefinition | None: ...


class KnowledgeEntryRepository(Protocol):
    async def add(self, entry: KnowledgeEntry) -> None: ...

    async def get(self, entry_id: UUID) -> KnowledgeEntry | None: ...

    async def update(self, entry: KnowledgeEntry) -> bool: ...

    async def list_for_project(
        self,
        project_id: UUID,
        *,
        filters: KnowledgeEntryFilters | None = None,
        include_deleted: bool = False,
        limit: int = DEFAULT_PAGE_SIZE,
        offset: int = 0,
    ) -> Page[KnowledgeEntry]: ...

    async def list_all(
        self,
        project_id: UUID,
        *,
        include_deleted: bool = False,
        limit: int = 5_000,
    ) -> tuple[KnowledgeEntry, ...]: ...

    async def list_by_ids(self, entry_ids: tuple[UUID, ...]) -> tuple[KnowledgeEntry, ...]: ...

    async def count(self, project_id: UUID) -> int: ...


class KnowledgeVersionRepository(Protocol):
    async def add(self, version: KnowledgeEntryVersion) -> None: ...

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeEntryVersion, ...]: ...

    async def get(self, entry_id: UUID, version: int) -> KnowledgeEntryVersion | None: ...


class KnowledgeLinkRepository(Protocol):
    async def add(self, link: KnowledgeLink) -> None: ...

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeLink, ...]: ...

    async def list_for_target(
        self, project_id: UUID, kind: KnowledgeLinkKind, target_id: UUID
    ) -> tuple[KnowledgeLink, ...]: ...


class KnowledgeEntityLinkRepository(Protocol):
    async def add(
        self,
        project_id: UUID,
        kind: str,
        entity_id: UUID,
        *,
        note: str = "",
    ) -> None: ...

    async def list_for_project(self, project_id: UUID) -> tuple[tuple[str, UUID], ...]: ...

    async def list_for_entity(self, kind: str, entity_id: UUID) -> tuple[UUID, ...]: ...


class KnowledgeRelationRepository(Protocol):
    async def add(self, relation: KnowledgeRelation) -> None: ...

    async def list_for_entry(self, entry_id: UUID) -> tuple[KnowledgeRelation, ...]: ...

    async def list_for_project(self, project_id: UUID) -> tuple[KnowledgeRelation, ...]: ...


class KnowledgeImportRepository(Protocol):
    async def add(self, job: KnowledgeImportJob) -> None: ...

    async def update(self, job: KnowledgeImportJob) -> bool: ...

    async def get(self, job_id: UUID) -> KnowledgeImportJob | None: ...

    async def list_applying(self) -> tuple[KnowledgeImportJob, ...]: ...


class KnowledgePackageRepository(Protocol):
    async def add(self, package: KnowledgeContextPackage) -> None: ...

    async def update(self, package: KnowledgeContextPackage) -> bool: ...

    async def get(self, package_id: UUID) -> KnowledgeContextPackage | None: ...

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[KnowledgeContextPackage]: ...


class KnowledgeSendRepository(Protocol):
    async def add(self, entry: KnowledgeSendLog) -> None: ...

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> Page[KnowledgeSendLog]: ...


class KnowledgeUsageRepository(Protocol):
    async def add(self, usage: KnowledgeUsage) -> None: ...

    async def list_for_target(
        self, target_kind: str, target_id: UUID
    ) -> tuple[KnowledgeUsage, ...]: ...

    async def list_for_package(self, package_id: UUID) -> tuple[KnowledgeUsage, ...]: ...


class KnowledgeSessionContextRepository(Protocol):
    async def attach(self, session_id: UUID, package_id: UUID | None) -> None: ...

    async def get(self, session_id: UUID) -> KnowledgeSessionContext | None: ...


class KnowledgeProposalRepository(Protocol):
    async def add(self, proposal: KnowledgeProposal) -> None: ...

    async def update(self, proposal: KnowledgeProposal) -> bool: ...

    async def get(self, proposal_id: UUID) -> KnowledgeProposal | None: ...

    async def list_for_project(
        self, project_id: UUID, *, limit: int = 100
    ) -> tuple[KnowledgeProposal, ...]: ...

    async def list_for_session(self, session_id: UUID) -> tuple[KnowledgeProposal, ...]: ...


class KnowledgeAnalysisRepository(Protocol):
    async def add(self, analysis: KnowledgeAnalysis) -> None: ...

    async def latest(self, project_id: UUID) -> KnowledgeAnalysis | None: ...


class KnowledgeSearchIndex(Protocol):
    @property
    def fts_available(self) -> bool: ...

    async def index(
        self,
        entry: KnowledgeEntry,
        *,
        title: str,
        content: str,
        tags: str,
    ) -> None: ...

    async def remove(self, entry_id: UUID) -> None: ...

    async def search_fts(
        self, project_id: UUID, tokens: tuple[str, ...], *, limit: int = 5_000
    ) -> tuple[UUID, ...]: ...

    async def search_like(
        self, project_id: UUID, tokens: tuple[str, ...], *, limit: int = 5_000
    ) -> tuple[UUID, ...]: ...

    async def texts(self, entry_ids: tuple[UUID, ...]) -> dict[UUID, tuple[str, str, str]]: ...


@dataclass(frozen=True, slots=True)
class KnowledgeRepositories:
    projects: KnowledgeProjectRepository
    types: KnowledgeTypeRepository
    entries: KnowledgeEntryRepository
    versions: KnowledgeVersionRepository
    links: KnowledgeLinkRepository
    entity_links: KnowledgeEntityLinkRepository
    relations: KnowledgeRelationRepository
    imports: KnowledgeImportRepository
    packages: KnowledgePackageRepository
    sends: KnowledgeSendRepository
    usages: KnowledgeUsageRepository
    session_contexts: KnowledgeSessionContextRepository
    proposals: KnowledgeProposalRepository
    analyses: KnowledgeAnalysisRepository
    search: KnowledgeSearchIndex


__all__ = [
    "KnowledgeAnalysisRepository",
    "KnowledgeEntityLinkRepository",
    "KnowledgeEntryFilters",
    "KnowledgeEntryRepository",
    "KnowledgeImportRepository",
    "KnowledgeLinkRepository",
    "KnowledgePackageRepository",
    "KnowledgeProjectRepository",
    "KnowledgeProposalRepository",
    "KnowledgeRelationRepository",
    "KnowledgeRepositories",
    "KnowledgeSearchIndex",
    "KnowledgeSendRepository",
    "KnowledgeSessionContextRepository",
    "KnowledgeTypeRepository",
    "KnowledgeUsageRepository",
    "KnowledgeVersionRepository",
]
