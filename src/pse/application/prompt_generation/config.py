"""Prompt generation configuration and section definitions as data."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.models import SpecificationState, SpecificationStatus


@dataclass(frozen=True, slots=True)
class SectionDefinition:
    key: str
    title: str
    description: str
    required: bool = False
    dimensions: tuple[str, ...] = ()


PROMPT_SECTIONS: tuple[SectionDefinition, ...] = (
    SectionDefinition(
        key="role",
        title="Rol",
        description="Papel que debe asumir el modelo.",
        required=True,
    ),
    SectionDefinition(
        key="context",
        title="Contexto",
        description="Situación y audiencia que enmarcan el trabajo.",
        dimensions=("audience",),
    ),
    SectionDefinition(
        key="objective",
        title="Objetivo",
        description="Resultado que debe conseguir el prompt.",
        required=True,
        dimensions=("objective",),
    ),
    SectionDefinition(
        key="inputs",
        title="Entradas",
        description="Datos o documentos que recibirá el modelo.",
        dimensions=("inputs",),
    ),
    SectionDefinition(
        key="instructions",
        title="Instrucciones",
        description="Pasos y reglas operativas.",
        required=True,
    ),
    SectionDefinition(
        key="output_format",
        title="Formato de salida",
        description="Estructura y formato esperados.",
        dimensions=("outputs",),
    ),
    SectionDefinition(
        key="constraints",
        title="Restricciones",
        description="Límites y prohibiciones obligatorias.",
        dimensions=("constraints",),
    ),
    SectionDefinition(
        key="examples",
        title="Ejemplos",
        description="Ejemplos positivos o negativos.",
        dimensions=("examples",),
    ),
    SectionDefinition(
        key="quality_criteria",
        title="Criterios de calidad",
        description="Cómo comprobar que la salida es correcta.",
        dimensions=("quality",),
    ),
)

SECTIONS_BY_KEY = {section.key: section for section in PROMPT_SECTIONS}
SECTION_KEYS_BY_DIMENSION = {
    dimension: section.key for section in PROMPT_SECTIONS for dimension in section.dimensions
}


@dataclass(frozen=True, slots=True)
class PromptGenerationConfig:
    language: str = "es"
    max_chars: int = 60_000
    max_section_chars: int = 8_000
    max_repair_attempts: int = 1
    max_optimization_iterations: int = 5
    required_sections: tuple[str, ...] = tuple(
        section.key for section in PROMPT_SECTIONS if section.required
    )


def supported_required_sections(state: SpecificationState) -> tuple[str, ...]:
    """Return mandatory sections whose dimensions are explicitly confirmed.

    ``role`` and ``instructions`` are structural and always required. Other
    required sections are added only when at least one confirmed item in the
    matching dimension exists. This avoids inventing unsupported sections in a
    specification closed with pending items.
    """
    confirmed_dimensions = {
        item.dimension for item in state.items if item.status is SpecificationStatus.CONFIRMED
    }
    required: list[str] = []
    for section in PROMPT_SECTIONS:
        if section.key in {"role", "instructions"}:
            required.append(section.key)
            continue
        if not section.required:
            continue
        if any(dimension in confirmed_dimensions for dimension in section.dimensions):
            required.append(section.key)
    return tuple(required)
