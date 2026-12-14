"""Structured AI outputs for suite suggestions, review and semantic impact."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DependencySuggestion(_Strict):
    from_skill_id: str = Field(min_length=1, max_length=64)
    to_skill_id: str = Field(min_length=1, max_length=64)
    kind: str = "required"
    version_constraint: str = Field(default="", max_length=80)
    reason: str = Field(default="", max_length=2_000)


class ContractSuggestion(_Strict):
    name: str = Field(min_length=1, max_length=120)
    version: int = Field(default=1, ge=1)
    description: str = Field(default="", max_length=2_000)
    input_fields: tuple[str, ...] = ()
    output_fields: tuple[str, ...] = ()
    producers: tuple[str, ...] = ()
    consumers: tuple[str, ...] = ()


class InterfaceSuggestion(_Strict):
    from_skill_id: str = Field(min_length=1, max_length=64)
    to_skill_id: str = Field(min_length=1, max_length=64)
    kind: str = Field(default="output", max_length=20)
    contract_name: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=2_000)


class SuiteSuggestionOutput(_Strict):
    dependencies: tuple[DependencySuggestion, ...] = ()
    contracts: tuple[ContractSuggestion, ...] = ()
    interfaces: tuple[InterfaceSuggestion, ...] = ()


class SuiteFindingDraft(_Strict):
    category: str = Field(min_length=1, max_length=40)
    severity: str = Field(min_length=1, max_length=20)
    member_skill_id: str = Field(default="", max_length=64)
    contract_name: str = Field(default="", max_length=120)
    section: str = Field(default="", max_length=120)
    excerpt: str = Field(default="", max_length=20_000)
    justification: str = Field(min_length=1, max_length=20_000)
    proposed_text: str | None = Field(default=None, max_length=20_000)


class SuiteReviewOutput(_Strict):
    findings: tuple[SuiteFindingDraft, ...] = ()


class SuiteImpactOutput(_Strict):
    findings: tuple[SuiteFindingDraft, ...] = ()
    summary: str = Field(default="", max_length=4_000)


__all__ = [
    "ContractSuggestion",
    "DependencySuggestion",
    "InterfaceSuggestion",
    "SuiteFindingDraft",
    "SuiteImpactOutput",
    "SuiteReviewOutput",
    "SuiteSuggestionOutput",
]
