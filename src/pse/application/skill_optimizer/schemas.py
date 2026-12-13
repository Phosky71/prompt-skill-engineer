"""Structured outputs proposed by the imported-skill analyzer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pse.domain.prompt import FindingCategory, FindingSeverity


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class SkillFindingDraft(_StrictModel):
    category: FindingCategory
    severity: FindingSeverity
    file: str = Field(min_length=1, max_length=300)
    section: str = Field(default="", max_length=80)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    excerpt: str = Field(min_length=1, max_length=20_000)
    justification: str = Field(min_length=1, max_length=20_000)
    proposed_text: str | None = Field(default=None, max_length=20_000)
    impact: str | None = Field(default=None, max_length=2_000)
    risk: str | None = Field(default=None, max_length=2_000)
    behavior_change: bool = False

    @model_validator(mode="after")
    def _ordered_lines(self) -> SkillFindingDraft:
        if (
            self.line_start is not None
            and self.line_end is not None
            and self.line_end < self.line_start
        ):
            raise ValueError("line_end must not precede line_start")
        return self


class SkillAnalysisOutput(_StrictModel):
    findings: tuple[SkillFindingDraft, ...] = Field(default=(), max_length=80)


__all__ = ["SkillAnalysisOutput", "SkillFindingDraft"]
