"""Adaptive Prompt Architect interview service.

The implementation is split into cohesive modules: shared construction and
repository helpers, deterministic output validation, prompt rendering, turn
orchestration, state transitions and Markdown artifacts.
"""

from __future__ import annotations

from pse.application.interview.config import InterviewConfig
from pse.application.interview.state_operations import InterviewStateOperations
from pse.application.interview.turn_operations import InterviewTurnOperations
from pse.application.interview.validation import OutputError as _OutputError
from pse.application.interview.validation import Plan as _Plan

__all__ = ["InterviewConfig", "InterviewService", "_OutputError", "_Plan"]


class InterviewService(InterviewTurnOperations, InterviewStateOperations):
    """Turn-based, persistent interview application service."""
