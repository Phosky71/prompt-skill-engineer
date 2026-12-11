"""Composition root for Phase 1.

The TUI calls :func:`startup` inside its event loop so the SQLite connection and
its background thread belong to the same loop that uses them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from pse.application.artifacts import ArtifactStore, ReconcileReport
from pse.application.ports import Repositories
from pse.application.sessions import SessionRecoveryService
from pse.domain.errors import PersistenceError, PSEError
from pse.infrastructure.database.connection import Database
from pse.infrastructure.database.migrations import apply_migrations
from pse.infrastructure.logging import configure_logging
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings
from pse.intelligence.providers import AIProvider, ProviderConfig, default_registry

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ApplicationContext:
    """Initialised services shared by the interface layer."""

    settings: Settings
    database: Database
    repositories: Repositories
    artifact_store: ArtifactStore
    session_service: SessionRecoveryService
    schema_version: int
    log_path: Path
    reconcile_report: ReconcileReport

    async def close(self) -> None:
        await self.database.close()


async def startup(settings: Settings) -> ApplicationContext:
    """Prepare directories, logging, SQLite and migrations.

    Provider construction is deliberately not part of startup: Phase 1 never
    sends data to an external service, so a missing API key must not block the
    local application from opening.
    """
    settings.ensure_directories()
    log_path = configure_logging(settings)
    logger.info(
        "Starting PSE data_dir=%s log_level=%s ai_provider=%s",
        settings.data_dir,
        settings.log_level_name,
        settings.ai_provider,
    )
    assert settings.database_path is not None
    assert settings.artifacts_dir is not None
    database = await Database.connect(settings.database_path)
    try:
        schema_version = await apply_migrations(database)
        repositories = build_sqlite_repositories(database)
        artifact_store = ArtifactStore(repositories, database, settings.artifacts_dir)
        reconcile_report = await artifact_store.reconcile()
        session_service = SessionRecoveryService(repositories.sessions, repositories.specifications)
    except PSEError:
        await database.close()
        logger.exception("Database or artifact store initialisation failed")
        raise
    except Exception as exc:
        await database.close()
        raise PersistenceError(f"Unexpected database initialisation failure: {exc}") from exc

    logger.info(
        "Database ready schema_version=%s reconcile=%s",
        schema_version,
        reconcile_report,
    )
    return ApplicationContext(
        settings=settings,
        database=database,
        repositories=repositories,
        artifact_store=artifact_store,
        session_service=session_service,
        schema_version=schema_version,
        log_path=log_path,
        reconcile_report=reconcile_report,
    )


def provider_config_from_settings(settings: Settings) -> ProviderConfig:
    """Map application settings to the provider-neutral configuration."""
    return ProviderConfig(
        name=settings.ai_provider,
        base_url=str(settings.ai_base_url),
        api_key=settings.ai_api_key,
        model=settings.ai_model,
        timeout_seconds=settings.ai_timeout_seconds,
        max_completion_tokens=settings.ai_max_completion_tokens,
    )


def create_provider(settings: Settings) -> AIProvider:
    """Construct the configured provider on demand.

    Called by future application workflows, never automatically at startup.
    """
    return default_registry().create(provider_config_from_settings(settings))
