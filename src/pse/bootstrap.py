"""Composition root for Phase 1.

The TUI calls :func:`startup` inside its event loop so the SQLite connection and
its background thread belong to the same loop that uses them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from pse.application.artifacts import ArtifactStore, ReconcileReport
from pse.application.interview.engine import InterviewConfig, InterviewService
from pse.application.interview.ports import InterviewModel, InterviewRepositories
from pse.application.interview.prompt_loader import load_interview_prompts
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import PromptModel, PromptRepositories
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.application.sessions import SessionRecoveryService
from pse.domain.errors import PersistenceError, PSEError
from pse.infrastructure.database.connection import Database
from pse.infrastructure.database.migrations import apply_migrations
from pse.infrastructure.logging import configure_logging
from pse.infrastructure.repositories.interview_sqlite import build_interview_repositories
from pse.infrastructure.repositories.prompt_sqlite import build_prompt_repositories
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings
from pse.intelligence.interview_model import ProviderInterviewModel
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers import AIProvider, ProviderConfig, default_registry

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ApplicationContext:
    """Initialised services shared by the interface layer."""

    settings: Settings
    database: Database
    repositories: Repositories
    interview_repositories: InterviewRepositories
    prompt_repositories: PromptRepositories
    artifact_store: ArtifactStore
    session_service: SessionRecoveryService
    interview_service: InterviewService
    interview_model: InterviewModel | None
    interview_model_error: str | None
    prompt_service: PromptService
    prompt_model: PromptModel | None
    prompt_model_error: str | None
    schema_version: int
    log_path: Path
    reconcile_report: ReconcileReport

    async def close(self) -> None:
        if self.interview_model is not None:
            try:
                await self.interview_model.aclose()
            except Exception:
                logger.exception("Could not close the interview provider")
        if self.prompt_model is not None:
            try:
                await self.prompt_model.aclose()
            except Exception:
                logger.exception("Could not close the prompt provider")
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
        interview_repositories = build_interview_repositories(database)
        prompt_repositories = build_prompt_repositories(database)
        artifact_store = ArtifactStore(repositories, database, settings.artifacts_dir)
        reconcile_report = await artifact_store.reconcile()
        session_service = SessionRecoveryService(repositories.sessions, repositories.specifications)
        interview_model: InterviewModel | None = None
        interview_model_error: str | None = None
        try:
            interview_model = create_interview_model(settings)
        except PSEError as error:
            interview_model_error = error.user_message
            logger.warning("Interview provider is unavailable: %s", error)
        prompt_model: PromptModel | None = None
        prompt_model_error: str | None = None
        try:
            prompt_model = create_prompt_model(settings)
        except PSEError as error:
            prompt_model_error = error.user_message
            logger.warning("Prompt provider is unavailable: %s", error)
        prompt_service = PromptService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            prompt_repositories=prompt_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=prompt_model,
            templates=load_prompt_templates(),
            config=PromptGenerationConfig(
                language=settings.interview_language,
                max_chars=settings.prompt_max_chars,
                max_section_chars=settings.prompt_max_section_chars,
                max_repair_attempts=settings.prompt_max_repair_attempts,
                max_optimization_iterations=settings.prompt_max_optimization_iterations,
            ),
        )
        await prompt_service.reconcile()
        interview_service = InterviewService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=interview_model,
            prompts=load_interview_prompts(),
            config=InterviewConfig(
                language=settings.interview_language,
                history_limit=settings.interview_history_limit,
                max_repair_attempts=settings.interview_max_repair_attempts,
                max_critical_pending=settings.interview_max_critical_pending,
            ),
        )
    except PSEError:
        await database.close()
        logger.exception("Database or interview services initialisation failed")
        raise
    except Exception as exc:
        await database.close()
        raise PersistenceError(f"Unexpected database initialisation failure: {exc}") from exc

    logger.info(
        "Database ready schema_version=%s reconcile=%s provider=%s",
        schema_version,
        reconcile_report,
        settings.ai_provider,
    )
    return ApplicationContext(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        session_service=session_service,
        interview_service=interview_service,
        interview_model=interview_model,
        interview_model_error=interview_model_error,
        prompt_service=prompt_service,
        prompt_model=prompt_model,
        prompt_model_error=prompt_model_error,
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

    Called by application workflows, never automatically at startup.
    """
    return default_registry().create(provider_config_from_settings(settings))


def create_interview_model(settings: Settings) -> ProviderInterviewModel:
    """Build the provider-neutral interview adapter without making a request."""
    return ProviderInterviewModel(
        create_provider(settings),
        model=settings.ai_model,
        max_completion_tokens=settings.ai_max_completion_tokens,
    )


def create_prompt_model(settings: Settings) -> ProviderPromptModel:
    """Build the provider-neutral prompt adapter without making a request."""
    return ProviderPromptModel(
        create_provider(settings),
        model=settings.ai_model,
        max_completion_tokens=settings.ai_max_completion_tokens,
    )
