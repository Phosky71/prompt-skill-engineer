"""Facade for imported skill inspection, analysis, proposals and export."""

from __future__ import annotations

from pse.application.skill_optimizer.service_analysis import SkillAnalysisOperations
from pse.application.skill_optimizer.service_export import SkillExportOperations
from pse.application.skill_optimizer.service_history import SkillHistoryOperations
from pse.application.skill_optimizer.service_import import SkillImportOperations
from pse.application.skill_optimizer.service_proposals import SkillProposalOperations


class SkillOptimizerService(
    SkillImportOperations,
    SkillAnalysisOperations,
    SkillProposalOperations,
    SkillHistoryOperations,
    SkillExportOperations,
):
    """Application service for Phase 6 imported skill optimization."""


__all__ = ["SkillOptimizerService"]
