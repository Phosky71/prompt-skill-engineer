"""Skill Architect dimensions, sections and configuration as data."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.i18n import t
from pse.domain.models import SpecificationState, SpecificationStatus
from pse.domain.specification import DimensionDefinition


@dataclass(frozen=True, slots=True)
class SkillSectionDefinition:
    key: str
    required: bool = False
    dimensions: tuple[str, ...] = ()
    title_key: str = ""

    @property
    def title(self) -> str:
        return t(self.title_key)


SKILL_DIMENSIONS: tuple[DimensionDefinition, ...] = (
    DimensionDefinition(
        key="purpose",
        label_key="domain.dimension.skill.purpose.label",
        description_key="domain.dimension.skill.purpose.description",
        question_hint_key="domain.dimension.skill.purpose.question_hint",
        required=True,
        critical=True,
        order=10,
    ),
    DimensionDefinition(
        key="responsibilities",
        label_key="domain.dimension.skill.responsibilities.label",
        description_key="domain.dimension.skill.responsibilities.description",
        question_hint_key="domain.dimension.skill.responsibilities.question_hint",
        required=True,
        critical=True,
        order=20,
    ),
    DimensionDefinition(
        key="scope",
        label_key="domain.dimension.skill.scope.label",
        description_key="domain.dimension.skill.scope.description",
        question_hint_key="domain.dimension.skill.scope.question_hint",
        required=True,
        critical=True,
        order=30,
    ),
    DimensionDefinition(
        key="triggers",
        label_key="domain.dimension.skill.triggers.label",
        description_key="domain.dimension.skill.triggers.description",
        question_hint_key="domain.dimension.skill.triggers.question_hint",
        required=True,
        critical=True,
        order=40,
    ),
    DimensionDefinition(
        key="inputs",
        label_key="domain.dimension.skill.inputs.label",
        description_key="domain.dimension.skill.inputs.description",
        question_hint_key="domain.dimension.skill.inputs.question_hint",
        required=True,
        critical=True,
        order=50,
    ),
    DimensionDefinition(
        key="outputs",
        label_key="domain.dimension.skill.outputs.label",
        description_key="domain.dimension.skill.outputs.description",
        question_hint_key="domain.dimension.skill.outputs.question_hint",
        required=True,
        critical=True,
        order=60,
    ),
    DimensionDefinition(
        key="tools",
        label_key="domain.dimension.skill.tools.label",
        description_key="domain.dimension.skill.tools.description",
        question_hint_key="domain.dimension.skill.tools.question_hint",
        required=True,
        critical=True,
        order=70,
    ),
    DimensionDefinition(
        key="constraints",
        label_key="domain.dimension.skill.constraints.label",
        description_key="domain.dimension.skill.constraints.description",
        question_hint_key="domain.dimension.skill.constraints.question_hint",
        required=True,
        critical=True,
        order=80,
    ),
    DimensionDefinition(
        key="dependencies",
        label_key="domain.dimension.skill.dependencies.label",
        description_key="domain.dimension.skill.dependencies.description",
        question_hint_key="domain.dimension.skill.dependencies.question_hint",
        required=True,
        critical=True,
        order=90,
    ),
    DimensionDefinition(
        key="examples",
        label_key="domain.dimension.skill.examples.label",
        description_key="domain.dimension.skill.examples.description",
        question_hint_key="domain.dimension.skill.examples.question_hint",
        required=False,
        critical=False,
        order=100,
    ),
    DimensionDefinition(
        key="quality",
        label_key="domain.dimension.skill.quality.label",
        description_key="domain.dimension.skill.quality.description",
        question_hint_key="domain.dimension.skill.quality.question_hint",
        required=True,
        critical=True,
        order=110,
    ),
    DimensionDefinition(
        key="risks",
        label_key="domain.dimension.skill.risks.label",
        description_key="domain.dimension.skill.risks.description",
        question_hint_key="domain.dimension.skill.risks.question_hint",
        required=True,
        critical=True,
        order=120,
    ),
)

SKILL_SECTIONS: tuple[SkillSectionDefinition, ...] = (
    SkillSectionDefinition("purpose", True, ("purpose",), title_key="skill.section.purpose.title"),
    SkillSectionDefinition(
        "responsibilities",
        True,
        ("responsibilities",),
        title_key="skill.section.responsibilities.title",
    ),
    SkillSectionDefinition("scope", True, ("scope",), title_key="skill.section.scope.title"),
    SkillSectionDefinition(
        "triggers", True, ("triggers",), title_key="skill.section.triggers.title"
    ),
    SkillSectionDefinition("instructions", True, title_key="skill.section.instructions.title"),
    SkillSectionDefinition("inputs", True, ("inputs",), title_key="skill.section.inputs.title"),
    SkillSectionDefinition("outputs", True, ("outputs",), title_key="skill.section.outputs.title"),
    SkillSectionDefinition("tools", True, ("tools",), title_key="skill.section.tools.title"),
    SkillSectionDefinition(
        "constraints", True, ("constraints",), title_key="skill.section.constraints.title"
    ),
    SkillSectionDefinition(
        "dependencies", True, ("dependencies",), title_key="skill.section.dependencies.title"
    ),
    SkillSectionDefinition(
        "examples", False, ("examples",), title_key="skill.section.examples.title"
    ),
    SkillSectionDefinition(
        "quality_criteria", True, ("quality",), title_key="skill.section.quality_criteria.title"
    ),
    SkillSectionDefinition("risks", True, ("risks",), title_key="skill.section.risks.title"),
)

SKILL_SECTION_KEYS = {section.key for section in SKILL_SECTIONS}
SKILL_SECTION_BY_KEY = {section.key: section for section in SKILL_SECTIONS}
SKILL_SECTION_BY_DIMENSION = {
    dimension: section.key for section in SKILL_SECTIONS for dimension in section.dimensions
}


@dataclass(frozen=True, slots=True)
class SkillArchitectConfig:
    language: str = "en"
    max_chars: int = 80_000
    max_section_chars: int = 10_000
    max_description_chars: int = 1_024
    max_repair_attempts: int = 1
    max_optimization_iterations: int = 5
    dimensions: tuple[DimensionDefinition, ...] = SKILL_DIMENSIONS


def required_skill_sections(state: SpecificationState) -> tuple[str, ...]:
    confirmed = {
        item.dimension for item in state.items if item.status is SpecificationStatus.CONFIRMED
    }
    required: list[str] = []
    for section in SKILL_SECTIONS:
        if section.key in {"purpose", "responsibilities", "scope", "triggers", "instructions"}:
            required.append(section.key)
        elif section.required and any(dimension in confirmed for dimension in section.dimensions):
            required.append(section.key)
    return tuple(required)
