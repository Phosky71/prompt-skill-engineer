"""Facade for prompt generation, review and optimization operations."""

from __future__ import annotations

from pse.application.prompt_generation.generation import PromptGenerationOperations
from pse.application.prompt_generation.optimization import PromptOptimizationOperations


class PromptService(PromptGenerationOperations, PromptOptimizationOperations):
    """Application service for the Prompt Architect post-interview flow."""

    async def reconcile(self) -> None:
        await self._reconcile_generations()
        await self._reconcile_iterations()
