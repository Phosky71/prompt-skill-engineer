"""Load versioned prompt generation and review templates."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

from pse.domain.errors import ConfigurationError

PROMPT_TEMPLATE_VERSION = "1"


@dataclass(frozen=True, slots=True)
class PromptTemplates:
    version: str
    generation_system: str
    generation_user: str
    review_system: str
    review_user: str


def _read(name: str) -> str:
    try:
        return (
            resources.files("pse.application.prompt_generation.prompts")
            .joinpath(name)
            .read_text(encoding="utf-8")
        )
    except (FileNotFoundError, OSError) as exc:
        raise ConfigurationError(f"Prompt template resource is missing: {name}") from exc


def load_prompt_templates() -> PromptTemplates:
    return PromptTemplates(
        version=PROMPT_TEMPLATE_VERSION,
        generation_system=_read("system_v1.md"),
        generation_user=_read("user_v1.md"),
        review_system=_read("review_system_v1.md"),
        review_user=_read("review_user_v1.md"),
    )
