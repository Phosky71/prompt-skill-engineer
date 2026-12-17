"""Prompt generation configuration and section definitions as data."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.i18n import t
from pse.domain.models import SpecificationState, SpecificationStatus


@dataclass(frozen=True, slots=True)
class SectionDefinition:
    key: str
    title_key: str
    description_key: str
    required: bool = False
    dimensions: tuple[str, ...] = ()

    @property
    def title(self) -> str:
        return t(self.title_key)

    @property
    def description(self) -> str:
        return t(self.description_key)


PROMPT_SECTIONS: tuple[SectionDefinition, ...] = (
    SectionDefinition(
        key="role",
        title_key="prompt.section.role.title",
        description_key="prompt.section.role.description",
        required=True,
    ),
    SectionDefinition(
        key="context",
        title_key="prompt.section.context.title",
        description_key="prompt.section.context.description",
        required=False,
    ),
    SectionDefinition(
        key="objective",
        title_key="prompt.section.objective.title",
        description_key="prompt.section.objective.description",
        required=True,
    ),
    SectionDefinition(
        key="inputs",
        title_key="prompt.section.inputs.title",
        description_key="prompt.section.inputs.description",
        required=False,
    ),
    SectionDefinition(
        key="instructions",
        title_key="prompt.section.instructions.title",
        description_key="prompt.section.instructions.description",
        required=True,
    ),
    SectionDefinition(
        key="output_format",
        title_key="prompt.section.output_format.title",
        description_key="prompt.section.output_format.description",
        required=False,
    ),
    SectionDefinition(
        key="constraints",
        title_key="prompt.section.constraints.title",
        description_key="prompt.section.constraints.description",
        required=False,
    ),
    SectionDefinition(
        key="examples",
        title_key="prompt.section.examples.title",
        description_key="prompt.section.examples.description",
        required=False,
    ),
    SectionDefinition(
        key="quality_criteria",
        title_key="prompt.section.quality_criteria.title",
        description_key="prompt.section.quality_criteria.description",
        required=False,
    ),
)

SECTIONS_BY_KEY = {section.key: section for section in PROMPT_SECTIONS}
SECTION_KEYS_BY_DIMENSION = {
    dimension: section.key for section in PROMPT_SECTIONS for dimension in section.dimensions
}


@dataclass(frozen=True, slots=True)
class PromptGenerationConfig:
    language: str = "en"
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
