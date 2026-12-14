"""Facade for Skill Suite Architect."""

from __future__ import annotations

from pse.application.suite.service_ai import SuiteAIOperations
from pse.application.suite.service_export import SuiteExportOperations
from pse.application.suite.service_impact import SuiteImpactOperations
from pse.application.suite.service_management import SuiteManagementOperations


class SuiteArchitectService(
    SuiteManagementOperations,
    SuiteImpactOperations,
    SuiteExportOperations,
    SuiteAIOperations,
):
    """Application service for suite composition, validation, impact and export."""


__all__ = ["SuiteArchitectService"]
