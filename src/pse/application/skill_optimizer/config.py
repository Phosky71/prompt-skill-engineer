"""Configuration and limits for imported skill optimization."""

from __future__ import annotations

from dataclasses import dataclass

from pse.application.skill_optimizer.importer import ImportLimits
from pse.application.skill_optimizer.quality import AnalysisLimits


@dataclass(frozen=True, slots=True)
class SkillOptimizerConfig:
    language: str = "es"
    import_limits: ImportLimits = ImportLimits()
    analysis_limits: AnalysisLimits = AnalysisLimits()
    max_description_chars: int = 1_024
    max_repair_attempts: int = 1
    max_optimization_iterations: int = 5
    max_context_chars: int = 60_000


__all__ = ["SkillOptimizerConfig"]
