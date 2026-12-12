"""Application-owned ports for prompt generation and optimization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pse.domain.prompt import (
    PromptGeneration,
    PromptIteration,
    PromptProposal,
    PromptReview,
)


@dataclass(frozen=True, slots=True)
class PromptModelRequest:
    system_prompt: str
    user_prompt: str
    timeout_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class PromptModelResponse:
    content: str
    provider: str
    model: str
    request_id: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class PromptModel(Protocol):
    async def complete(self, request: PromptModelRequest) -> PromptModelResponse: ...

    async def aclose(self) -> None: ...


class PromptGenerationRepository(Protocol):
    async def add(self, generation: PromptGeneration) -> None: ...

    async def get(self, generation_id: UUID) -> PromptGeneration | None: ...

    async def update(self, generation: PromptGeneration) -> bool: ...

    async def latest_for_session(self, session_id: UUID) -> PromptGeneration | None: ...

    async def list_pending(self) -> tuple[PromptGeneration, ...]: ...


class PromptReviewRepository(Protocol):
    async def add(self, review: PromptReview) -> None: ...

    async def get(self, review_id: UUID) -> PromptReview | None: ...

    async def latest_for_generation(self, generation_id: UUID) -> PromptReview | None: ...


class PromptProposalRepository(Protocol):
    async def add(self, proposal: PromptProposal) -> None: ...

    async def get(self, proposal_id: UUID) -> PromptProposal | None: ...

    async def update(self, proposal: PromptProposal) -> bool: ...

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptProposal, ...]: ...

    async def list_for_report(self, report_id: UUID) -> tuple[PromptProposal, ...]: ...


class PromptIterationRepository(Protocol):
    async def add(self, iteration: PromptIteration) -> None: ...

    async def get(self, iteration_id: UUID) -> PromptIteration | None: ...

    async def update(self, iteration: PromptIteration) -> bool: ...

    async def list_for_generation(self, generation_id: UUID) -> tuple[PromptIteration, ...]: ...

    async def list_pending(self) -> tuple[PromptIteration, ...]: ...


@dataclass(frozen=True, slots=True)
class PromptRepositories:
    generations: PromptGenerationRepository
    reviews: PromptReviewRepository
    proposals: PromptProposalRepository
    iterations: PromptIterationRepository
