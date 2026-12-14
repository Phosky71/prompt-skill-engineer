"""Versioned prompts for optional knowledge analysis."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True, slots=True)
class KnowledgeTemplates:
    version: str
    analysis_system: str
    analysis_user: str
    proposal_system: str


def load_knowledge_templates() -> KnowledgeTemplates:
    package = resources.files("pse.application.knowledge.prompts")
    return KnowledgeTemplates(
        version="knowledge-v1",
        analysis_system=(package / "analysis_system_v1.md").read_text(encoding="utf-8"),
        analysis_user=(package / "analysis_user_v1.md").read_text(encoding="utf-8"),
        proposal_system=(package / "proposal_system_v1.md").read_text(encoding="utf-8"),
    )


__all__ = ["KnowledgeTemplates", "load_knowledge_templates"]
