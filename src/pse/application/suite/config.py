"""Configuration limits for Skill Suite Architect."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SuiteConfig:
    language: str = "en"
    max_members: int = 200
    max_dependencies: int = 1_000
    max_contracts: int = 200
    high_in_degree: int = 4
    responsibility_threshold: float = 0.82
    max_context_chars: int = 60_000
    max_repair_attempts: int = 1


__all__ = ["SuiteConfig"]
