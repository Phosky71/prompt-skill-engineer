"""Structured outputs proposed by the prompt generation and review models."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pse.domain.prompt import FindingCategory, FindingSeverity


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PromptSectionDraft(_StrictModel):
    key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20_000)
    item_ids: tuple[UUID, ...] = Field(min_length=1, max_length=50)


class PromptVariableDraft(_StrictModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    description: str = Field(min_length=1, max_length=2_000)


class PromptGenerationOutput(_StrictModel):
    title: str = Field(min_length=1, max_length=200)
    sections: tuple[PromptSectionDraft, ...] = Field(min_length=1, max_length=20)
    variables: tuple[PromptVariableDraft, ...] = Field(default=(), max_length=30)

    @model_validator(mode="after")
    def _unique_section_keys(self) -> PromptGenerationOutput:
        keys = [section.key for section in self.sections]
        if len(keys) != len(set(keys)):
            raise ValueError("section keys must be unique")
        return self


class PromptReviewFindingDraft(_StrictModel):
    category: FindingCategory
    severity: FindingSeverity
    section: str = Field(min_length=1, max_length=80)
    excerpt: str = Field(min_length=1, max_length=20_000)
    justification: str = Field(min_length=1, max_length=20_000)
    proposed_text: str | None = Field(default=None, max_length=20_000)


class PromptReviewOutput(_StrictModel):
    findings: tuple[PromptReviewFindingDraft, ...] = Field(default=(), max_length=50)
