"""Ports and read models for imported skill optimization."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from pse.domain.prompt import PromptFinding, PromptIteration, PromptProposal, PromptReview
from pse.domain.skill import SkillFile, SkillGeneration, SkillSection
from pse.domain.skill_optimizer import (
    SkillAnalysis,
    SkillImport,
    SkillImportReport,
    SkillImportResult,
)


class SkillImportRepository(Protocol):
    async def add(self, record: SkillImport) -> None: ...

    async def update(self, record: SkillImport) -> bool: ...

    async def get(self, import_id: UUID) -> SkillImport | None: ...

    async def latest_for_session(self, session_id: UUID) -> SkillImport | None: ...

    async def find_by_source_hash(self, source_hash: str) -> tuple[SkillImport, ...]: ...

    async def list(self, *, limit: int = 50, offset: int = 0) -> tuple[SkillImport, ...]: ...

    async def count(self) -> int: ...


class SkillAnalysisRepository(Protocol):
    async def add(self, analysis: SkillAnalysis) -> None: ...

    async def update(self, analysis: SkillAnalysis) -> bool: ...

    async def get(self, analysis_id: UUID) -> SkillAnalysis | None: ...

    async def latest_for_import(self, import_id: UUID) -> SkillAnalysis | None: ...

    async def list_pending(self) -> tuple[SkillAnalysis, ...]: ...


@dataclass(frozen=True, slots=True)
class OptimizerRepositories:
    imports: SkillImportRepository
    analyses: SkillAnalysisRepository


@dataclass(frozen=True, slots=True)
class SkillImportSummary:
    import_id: UUID
    session_id: UUID
    generation_id: UUID
    skill_id: str
    name: str
    source_label: str
    format: str
    status: str
    file_count: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class OptimizerWorkspace:
    session_id: UUID
    import_record: SkillImport
    generation: SkillGeneration
    content: str
    files: tuple[SkillFile, ...]
    sections: tuple[SkillSection, ...]
    analysis: SkillAnalysis | None
    review: PromptReview | None
    findings: tuple[PromptFinding, ...]
    proposals: tuple[PromptProposal, ...]
    iterations: tuple[PromptIteration, ...]
    external_edit: bool = False


@dataclass(frozen=True, slots=True)
class OptimizerApplyResult:
    workspace: OptimizerWorkspace
    applied_version: int
    applied_proposals: tuple[PromptProposal, ...]
    review: PromptReview


__all__ = [
    "OptimizerApplyResult",
    "OptimizerRepositories",
    "OptimizerWorkspace",
    "SkillAnalysisRepository",
    "SkillImportRepository",
    "SkillImportResult",
    "SkillImportReport",
    "SkillImportSummary",
]
