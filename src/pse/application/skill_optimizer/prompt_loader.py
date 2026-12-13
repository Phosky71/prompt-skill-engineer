"""Load the versioned optimizer analysis prompts from package data."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True, slots=True)
class OptimizerTemplates:
    version: str
    analysis_system: str
    analysis_user: str


def load_optimizer_templates() -> OptimizerTemplates:
    package = resources.files("pse.application.skill_optimizer.prompts")
    return OptimizerTemplates(
        version="skill-optimizer-v1",
        analysis_system=(package / "analysis_system_v1.md").read_text(encoding="utf-8"),
        analysis_user=(package / "analysis_user_v1.md").read_text(encoding="utf-8"),
    )


__all__ = ["OptimizerTemplates", "load_optimizer_templates"]
