"""Structured output schemas proposed by the interview model."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from pse.domain.models import SpecificationStatus


class ProposedSpecificationUpdate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: UUID | None = None
    dimension: str = Field(min_length=1, max_length=80)
    statement: str = Field(min_length=1, max_length=20_000)
    status: SpecificationStatus
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    rationale: str | None = Field(default=None, max_length=20_000)


class ProposedContradiction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    item_ids: tuple[UUID, ...] = Field(min_length=2, max_length=10)
    dimension: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=20_000)


class ProposedQuestion(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    dimension: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=2_000)
    rationale: str | None = Field(default=None, max_length=20_000)
    priority: int = Field(default=50, ge=0, le=100)


class InterviewModelOutput(BaseModel):
    """One validated assistant proposal. It is data, never executed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis: str = Field(default="", max_length=20_000)
    updates: tuple[ProposedSpecificationUpdate, ...] = Field(default=(), max_length=20)
    contradictions: tuple[ProposedContradiction, ...] = Field(default=(), max_length=5)
    questions: tuple[ProposedQuestion, ...] = Field(default=(), max_length=3)
    sufficiency_suggested: bool = False
