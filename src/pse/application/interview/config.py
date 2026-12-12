"""Interview configuration and bounded constants."""

from __future__ import annotations

from dataclasses import dataclass

from pse.domain.specification import DEFAULT_DIMENSIONS, DimensionDefinition

MAX_TEXT_LENGTH = 20_000
HISTORY_LIMIT_DEFAULT = 8
MAX_REPAIR_ATTEMPTS_DEFAULT = 1


@dataclass(frozen=True, slots=True)
class InterviewConfig:
    language: str = "es"
    history_limit: int = HISTORY_LIMIT_DEFAULT
    max_repair_attempts: int = MAX_REPAIR_ATTEMPTS_DEFAULT
    max_critical_pending: int = 0
    dimensions: tuple[DimensionDefinition, ...] = DEFAULT_DIMENSIONS
