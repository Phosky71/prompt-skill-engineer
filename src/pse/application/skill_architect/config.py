"""Skill Architect dimensions, sections and configuration as data."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.models import SpecificationState, SpecificationStatus
from pse.domain.specification import DimensionDefinition


@dataclass(frozen=True, slots=True)
class SkillSectionDefinition:
    key: str
    title: str
    required: bool = False
    dimensions: tuple[str, ...] = ()


SKILL_DIMENSIONS: tuple[DimensionDefinition, ...] = (
    DimensionDefinition(
        key="purpose",
        label="Propósito",
        description="Qué problema resuelve la skill y para quién.",
        question_hint="¿Qué problema resuelve la skill y para quién?",
        order=10,
    ),
    DimensionDefinition(
        key="responsibilities",
        label="Responsabilidades",
        description="Tareas concretas que asume la skill.",
        question_hint="¿Qué responsabilidades concretas asume la skill?",
        order=20,
    ),
    DimensionDefinition(
        key="scope",
        label="Ámbito y exclusiones",
        description="Qué incluye y qué no incluye la skill.",
        question_hint="¿Qué queda dentro y qué queda fuera del ámbito de la skill?",
        order=30,
    ),
    DimensionDefinition(
        key="triggers",
        label="Activación",
        description="Cuándo debe activarse la skill.",
        question_hint="¿Cuándo debe activarse la skill?",
        order=40,
    ),
    DimensionDefinition(
        key="inputs",
        label="Entradas",
        description="Información y recursos que recibe.",
        question_hint="¿Qué entradas necesita la skill?",
        order=50,
    ),
    DimensionDefinition(
        key="outputs",
        label="Salidas",
        description="Resultados y formato esperados.",
        question_hint="¿Qué salidas debe producir y en qué formato?",
        order=60,
    ),
    DimensionDefinition(
        key="tools",
        label="Herramientas",
        description="Herramientas o capacidades que utiliza.",
        question_hint="¿Qué herramientas o capacidades utiliza?",
        order=70,
    ),
    DimensionDefinition(
        key="constraints",
        label="Restricciones",
        description="Límites y prohibiciones.",
        question_hint="¿Qué restricciones debe respetar?",
        order=80,
    ),
    DimensionDefinition(
        key="dependencies",
        label="Dependencias declaradas",
        description="Skills o recursos de los que depende, solo como metadatos.",
        question_hint="¿De qué otras skills o recursos depende?",
        order=90,
    ),
    DimensionDefinition(
        key="examples",
        label="Ejemplos",
        description="Ejemplos de uso o resultados.",
        question_hint="¿Hay ejemplos que la skill deba seguir o evitar?",
        required=False,
        critical=False,
        order=100,
    ),
    DimensionDefinition(
        key="quality",
        label="Criterios de calidad",
        description="Cómo verificar que el resultado es correcto.",
        question_hint="¿Cómo se comprueba que el resultado es correcto?",
        order=110,
    ),
    DimensionDefinition(
        key="risks",
        label="Riesgos",
        description="Riesgos conocidos y mitigaciones.",
        question_hint="¿Qué riesgos debe anticipar o evitar?",
        order=120,
    ),
)

SKILL_SECTIONS: tuple[SkillSectionDefinition, ...] = (
    SkillSectionDefinition("purpose", "Purpose", True, ("purpose",)),
    SkillSectionDefinition("responsibilities", "Responsibilities", True, ("responsibilities",)),
    SkillSectionDefinition("scope", "Scope", True, ("scope",)),
    SkillSectionDefinition("triggers", "When to use", True, ("triggers",)),
    SkillSectionDefinition("instructions", "Instructions", True),
    SkillSectionDefinition("inputs", "Inputs", True, ("inputs",)),
    SkillSectionDefinition("outputs", "Outputs", True, ("outputs",)),
    SkillSectionDefinition("tools", "Tools", True, ("tools",)),
    SkillSectionDefinition("constraints", "Constraints", True, ("constraints",)),
    SkillSectionDefinition("dependencies", "Dependencies", True, ("dependencies",)),
    SkillSectionDefinition("examples", "Examples", False, ("examples",)),
    SkillSectionDefinition("quality_criteria", "Quality criteria", True, ("quality",)),
    SkillSectionDefinition("risks", "Risks", True, ("risks",)),
)

SKILL_SECTION_KEYS = {section.key for section in SKILL_SECTIONS}
SKILL_SECTION_BY_KEY = {section.key: section for section in SKILL_SECTIONS}
SKILL_SECTION_BY_DIMENSION = {
    dimension: section.key for section in SKILL_SECTIONS for dimension in section.dimensions
}


@dataclass(frozen=True, slots=True)
class SkillArchitectConfig:
    language: str = "es"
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
