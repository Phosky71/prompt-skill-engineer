"""Facade for skill generation, review, optimization and export."""

from __future__ import annotations

from pse.application.skill_architect.generation import SkillGenerationOperations
from pse.application.skill_architect.optimization import SkillOptimizationOperations
from pse.application.skill_architect.recovery import SkillRecoveryOperations
from pse.application.skill_architect.review import SkillReviewOperations


class SkillArchitectService(
    SkillGenerationOperations,
    SkillReviewOperations,
    SkillOptimizationOperations,
    SkillRecoveryOperations,
):
    """Application service for the Skill Architect post-interview flow."""
