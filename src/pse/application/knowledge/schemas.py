"""Structured AI outputs for knowledge analysis and proposals."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class KnowledgeFindingOutput(_Strict):
    category: str = Field(min_length=1, max_length=40)
    severity: str = Field(min_length=1, max_length=20)
    entry_ids: tuple[str, ...] = ()
    justification: str = Field(min_length=1, max_length=20_000)
    excerpt: str = Field(default="", max_length=20_000)


class KnowledgeAnalysisOutput(_Strict):
    findings: tuple[KnowledgeFindingOutput, ...] = ()


class KnowledgeProposalOutput(_Strict):
    type_key: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=200_000)
    justification: str = Field(min_length=1, max_length=20_000)
    entry_id: str = Field(default="", max_length=80)
    details: dict[str, str] = Field(default_factory=dict)


class KnowledgeProposalsOutput(_Strict):
    proposals: tuple[KnowledgeProposalOutput, ...] = ()


__all__ = [
    "KnowledgeAnalysisOutput",
    "KnowledgeFindingOutput",
    "KnowledgeProposalOutput",
    "KnowledgeProposalsOutput",
]
