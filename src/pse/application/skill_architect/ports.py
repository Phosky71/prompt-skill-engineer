"""Application ports and workspace DTOs for Skill Architect."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.domain.models import Artifact, Session, SpecificationState
from pse.domain.prompt import PromptIteration, PromptProposal, PromptReview
from pse.domain.skill import SkillFile, SkillGeneration


class SkillGenerationRepository(Protocol):
    async def add(self, generation: SkillGeneration) -> None: ...

    async def get(self, generation_id: UUID) -> SkillGeneration | None: ...

    async def update(self, generation: SkillGeneration) -> bool: ...

    async def latest_for_session(self, session_id: UUID) -> SkillGeneration | None: ...

    async def list_pending(self) -> tuple[SkillGeneration, ...]: ...


class SkillReviewRepository(Protocol):
    async def add(self, review: PromptReview) -> None: ...

    async def get(self, review_id: UUID) -> PromptReview | None: ...

    async def latest_for_generation(self, generation_id: UUID) -> PromptReview | None: ...


class SkillProposalRepository(Protocol):
    async def add(self, proposal: PromptProposal) -> None: ...

    async def get(self, proposal_id: UUID) -> PromptProposal | None: ...

    async def update(self, proposal: PromptProposal) -> bool: ...

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptProposal, ...]: ...

    async def list_for_report(self, report_id: UUID) -> tuple[PromptProposal, ...]: ...


class SkillIterationRepository(Protocol):
    async def add(self, iteration: PromptIteration) -> None: ...

    async def get(self, iteration_id: UUID) -> PromptIteration | None: ...

    async def update(self, iteration: PromptIteration) -> bool: ...

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptIteration, ...]: ...

    async def list_pending(self) -> tuple[PromptIteration, ...]: ...


@dataclass(frozen=True, slots=True)
class SkillRepositories:
    generations: SkillGenerationRepository
    reviews: SkillReviewRepository
    proposals: SkillProposalRepository
    iterations: SkillIterationRepository


@dataclass(frozen=True, slots=True)
class SkillWorkspace:
    session: Session
    specification: SpecificationState
    generation: SkillGeneration | None
    artifact: Artifact | None
    content: str | None
    files: tuple[SkillFile, ...]
    review: PromptReview | None
    proposals: tuple[PromptProposal, ...]
    iterations: tuple[PromptIteration, ...]
    external_edit: bool = False


@dataclass(frozen=True, slots=True)
class SkillOptimizationResult:
    workspace: SkillWorkspace
    applied_version: int
    applied_proposals: tuple[PromptProposal, ...]
    review: PromptReview
