"""Versioned prompt resources for the interview engine."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

from pse.domain.errors import ConfigurationError

PROMPT_VERSION = "1"


@dataclass(frozen=True, slots=True)
class InterviewPromptTemplates:
    version: str
    system: str
    turn: str


def _read_prompt(name: str) -> str:
    try:
        return (
            resources.files("pse.application.interview.prompts")
            .joinpath(name)
            .read_text(encoding="utf-8")
        )
    except (FileNotFoundError, OSError) as exc:
        raise ConfigurationError(f"Interview prompt resource is missing: {name}") from exc


def load_interview_prompts() -> InterviewPromptTemplates:
    """Load packaged, versioned templates; no provider string is embedded in code."""
    return InterviewPromptTemplates(
        version=PROMPT_VERSION,
        system=_read_prompt("system_v1.md"),
        turn=_read_prompt("turn_v1.md"),
    )
