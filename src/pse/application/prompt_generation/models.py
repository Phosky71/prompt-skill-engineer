"""Application DTOs for prompt generation workspaces."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.models import Artifact, Session, SpecificationState
from pse.domain.prompt import (
    PromptGeneration,
    PromptIteration,
    PromptProposal,
    PromptReview,
)


@dataclass(frozen=True, slots=True)
class PromptWorkspace:
    session: Session
    specification: SpecificationState
    generation: PromptGeneration | None
    artifact: Artifact | None
    content: str | None
    review: PromptReview | None
    proposals: tuple[PromptProposal, ...]
    iterations: tuple[PromptIteration, ...]
    external_edit: bool = False


@dataclass(frozen=True, slots=True)
class PromptOptimizationResult:
    workspace: PromptWorkspace
    applied_version: int
    applied_proposals: tuple[PromptProposal, ...]
    review: PromptReview
