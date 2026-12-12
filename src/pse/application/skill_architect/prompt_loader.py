"""Load versioned Skill Architect resources."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

from pse.domain.errors import ConfigurationError

SKILL_TEMPLATE_VERSION = "1"


@dataclass(frozen=True, slots=True)
class SkillTemplates:
    version: str
    interview_system: str
    interview_turn: str
    generation_system: str
    generation_user: str
    review_system: str
    review_user: str


def _read(name: str) -> str:
    try:
        return (
            resources.files("pse.application.skill_architect.prompts")
            .joinpath(name)
            .read_text(encoding="utf-8")
        )
    except (FileNotFoundError, OSError) as exc:
        raise ConfigurationError(f"Skill template resource is missing: {name}") from exc


def load_skill_templates() -> SkillTemplates:
    return SkillTemplates(
        version=SKILL_TEMPLATE_VERSION,
        interview_system=_read("interview_system_v1.md"),
        interview_turn=_read("interview_turn_v1.md"),
        generation_system=_read("generation_system_v1.md"),
        generation_user=_read("generation_user_v1.md"),
        review_system=_read("review_system_v1.md"),
        review_user=_read("review_user_v1.md"),
    )
