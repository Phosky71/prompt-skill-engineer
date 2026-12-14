"""Application ports and DTOs for Skill Suite Architect."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.domain.skill import SkillFile, SkillGeneration
from pse.domain.suite import (
    SuiteChangeSet,
    SuiteDefinition,
    SuiteImpactReport,
    SuiteMember,
    SuiteReview,
    SuiteVersion,
)


@dataclass(frozen=True, slots=True)
class SuiteSkillSnapshot:
    member: SuiteMember
    generation: SkillGeneration
    files: tuple[SkillFile, ...]
    content_hash: str
    artifact_version: int
    available_versions: tuple[int, ...]


class SuiteRepository(Protocol):
    async def add(self, suite: SuiteDefinition) -> None: ...

    async def get(self, suite_id: UUID) -> SuiteDefinition | None: ...

    async def update(self, suite: SuiteDefinition) -> bool: ...

    async def list(self, *, limit: int = 50, offset: int = 0) -> tuple[SuiteDefinition, ...]: ...

    async def count(self) -> int: ...


class SuiteVersionRepository(Protocol):
    async def add(self, version: SuiteVersion) -> None: ...

    async def get(self, suite_id: UUID, version: int) -> SuiteVersion | None: ...

    async def delete(self, suite_id: UUID, version: int) -> bool: ...

    async def list_for_suite(self, suite_id: UUID) -> tuple[SuiteVersion, ...]: ...


class SuiteReviewRepository(Protocol):
    async def add(self, review: SuiteReview) -> None: ...

    async def latest(self, suite_id: UUID) -> SuiteReview | None: ...


class SuiteImpactRepository(Protocol):
    async def add(self, impact: SuiteImpactReport) -> None: ...

    async def latest(self, suite_id: UUID) -> SuiteImpactReport | None: ...


class SuiteChangeRepository(Protocol):
    async def add(self, change: SuiteChangeSet) -> None: ...

    async def update(self, change: SuiteChangeSet) -> bool: ...

    async def get(self, change_id: UUID) -> SuiteChangeSet | None: ...

    async def list_for_suite(self, suite_id: UUID) -> tuple[SuiteChangeSet, ...]: ...

    async def list_pending(self) -> tuple[SuiteChangeSet, ...]: ...


@dataclass(frozen=True, slots=True)
class SuiteRepositories:
    suites: SuiteRepository
    versions: SuiteVersionRepository
    reviews: SuiteReviewRepository
    impacts: SuiteImpactRepository
    changes: SuiteChangeRepository


__all__ = [
    "SuiteChangeRepository",
    "SuiteImpactRepository",
    "SuiteRepositories",
    "SuiteRepository",
    "SuiteReviewRepository",
    "SuiteSkillSnapshot",
    "SuiteVersionRepository",
]
