"""Versioned prompts for suite suggestion, review and semantic impact."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources


@dataclass(frozen=True, slots=True)
class SuiteTemplates:
    version: str
    suggestion_system: str
    suggestion_user: str
    review_system: str
    impact_system: str


def load_suite_templates() -> SuiteTemplates:
    package = resources.files("pse.application.suite.prompts")
    return SuiteTemplates(
        version="skill-suite-v1",
        suggestion_system=(package / "suggestion_system_v1.md").read_text(encoding="utf-8"),
        suggestion_user=(package / "suggestion_user_v1.md").read_text(encoding="utf-8"),
        review_system=(package / "review_system_v1.md").read_text(encoding="utf-8"),
        impact_system=(package / "impact_system_v1.md").read_text(encoding="utf-8"),
    )


__all__ = ["SuiteTemplates", "load_suite_templates"]
