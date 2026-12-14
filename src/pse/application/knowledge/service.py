"""Application facade for Project Knowledge."""

from __future__ import annotations

from pse.application.knowledge.service_ai import KnowledgeAIOperations
from pse.application.knowledge.service_context import KnowledgeContextOperations
from pse.application.knowledge.service_entries import KnowledgeEntryOperations
from pse.application.knowledge.service_export import KnowledgeExportOperations
from pse.application.knowledge.service_imports import KnowledgeImportOperations
from pse.application.knowledge.service_integration import KnowledgeIntegrationOperations
from pse.application.knowledge.service_projects import KnowledgeProjectOperations
from pse.application.knowledge.service_search import KnowledgeSearchOperations


class ProjectKnowledgeService(
    KnowledgeProjectOperations,
    KnowledgeEntryOperations,
    KnowledgeSearchOperations,
    KnowledgeContextOperations,
    KnowledgeImportOperations,
    KnowledgeIntegrationOperations,
    KnowledgeAIOperations,
    KnowledgeExportOperations,
):
    """Application service for persistent project knowledge."""

    async def reconcile(self) -> int:
        return await self.reconcile_imports()


__all__ = ["ProjectKnowledgeService"]
