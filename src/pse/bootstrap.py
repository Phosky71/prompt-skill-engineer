"""Composition root for Phase 1.

The TUI calls :func:`startup` inside its event loop so the SQLite connection and
its background thread belong to the same loop that uses them.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from pathlib import Path

from pse.application.artifacts import ArtifactStore, ReconcileReport
from pse.application.interview.engine import InterviewConfig, InterviewService
from pse.application.interview.ports import InterviewModel, InterviewRepositories
from pse.application.interview.prompt_loader import (
    InterviewPromptTemplates,
    load_interview_prompts,
)
from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.ports import KnowledgeRepositories
from pse.application.knowledge.prompt_loader import load_knowledge_templates
from pse.application.knowledge.service import ProjectKnowledgeService
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import PromptModel, PromptRepositories
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.application.sessions import SessionRecoveryService
from pse.application.skill_architect.config import (
    SKILL_DIMENSIONS,
    SkillArchitectConfig,
)
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_architect.service import SkillArchitectService
from pse.application.skill_optimizer.config import SkillOptimizerConfig
from pse.application.skill_optimizer.importer import ImportLimits
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.prompt_loader import load_optimizer_templates
from pse.application.skill_optimizer.quality import AnalysisLimits
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteRepositories
from pse.application.suite.prompt_loader import load_suite_templates
from pse.application.suite.service import SuiteArchitectService
from pse.domain.errors import PersistenceError, PSEError
from pse.infrastructure.backups import pre_migration_backup, recover_interrupted_restore
from pse.infrastructure.credentials import resolve_provider_credential
from pse.infrastructure.database.connection import Database
from pse.infrastructure.database.migrations import (
    LATEST_SCHEMA_VERSION,
    apply_migrations,
    current_schema_version,
)
from pse.infrastructure.logging import configure_logging
from pse.infrastructure.repositories.interview_sqlite import build_interview_repositories
from pse.infrastructure.repositories.knowledge_sqlite import build_knowledge_repositories
from pse.infrastructure.repositories.prompt_sqlite import build_prompt_repositories
from pse.infrastructure.repositories.skill_optimizer_sqlite import (
    build_optimizer_repositories,
)
from pse.infrastructure.repositories.skill_sqlite import build_skill_repositories
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.repositories.suite_sqlite import build_suite_repositories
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
    skill_repositories: SkillRepositories
    optimizer_repositories: OptimizerRepositories
    suite_repositories: SuiteRepositories
    knowledge_repositories: KnowledgeRepositories
    artifact_store: ArtifactStore
    session_service: SessionRecoveryService
    interview_service: InterviewService
    interview_model: InterviewModel | None
    interview_model_error: str | None
    prompt_service: PromptService
    prompt_model: PromptModel | None
    prompt_model_error: str | None
    skill_interview_service: InterviewService
    skill_interview_model: InterviewModel | None
    skill_interview_model_error: str | None
    skill_service: SkillArchitectService
    skill_model: PromptModel | None
    skill_model_error: str | None
    optimizer_service: SkillOptimizerService
    suite_service: SuiteArchitectService
    knowledge_service: ProjectKnowledgeService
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
        if self.skill_interview_model is not None:
            try:
                await self.skill_interview_model.aclose()
            except Exception:
                logger.exception("Could not close the skill interview provider")
        if self.skill_model is not None:
            try:
                await self.skill_model.aclose()
            except Exception:
                logger.exception("Could not close the skill provider")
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
    recovered = await asyncio.to_thread(recover_interrupted_restore, settings)
    if recovered:
        logger.warning("An interrupted restore was rolled back before startup")
    database = await Database.connect(settings.database_path)
    try:
        current_version = await current_schema_version(database)
        backup_path: Path | None = None
        try:
            backup_path = await asyncio.to_thread(
                pre_migration_backup, settings, current_version, LATEST_SCHEMA_VERSION
            )
        except PSEError as exc:
            logger.error("Refusing to migrate without a backup: %s", exc)
            raise
        if backup_path is not None:
            logger.info(
                "Pre-migration backup created from schema %s: %s",
                current_version,
                backup_path,
            )
        try:
            schema_version = await apply_migrations(database)
        except PSEError:
            if backup_path is not None:
                logger.error(
                    "Migration failed; the pre-migration backup is available at %s",
                    backup_path,
                )
            raise
        repositories = build_sqlite_repositories(database)
        interview_repositories = build_interview_repositories(database)
        prompt_repositories = build_prompt_repositories(database)
        skill_repositories = build_skill_repositories(database)
        optimizer_repositories = build_optimizer_repositories(database)
        suite_repositories = build_suite_repositories(database)
        knowledge_repositories = build_knowledge_repositories(
            database, use_fts=settings.knowledge_use_fts
        )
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
        knowledge_service = ProjectKnowledgeService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            suite_repositories=suite_repositories,
            knowledge_repositories=knowledge_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=prompt_model,
            templates=load_knowledge_templates(),
            provider_name=settings.ai_provider,
            model_name=settings.ai_model,
            config=KnowledgeConfig(
                language=settings.language,
                max_entries_per_project=settings.knowledge_max_entries,
                max_entry_content_chars=settings.knowledge_entry_max_chars,
                max_import_files=settings.knowledge_import_max_files,
                max_import_file_bytes=settings.knowledge_import_max_file_bytes,
                max_import_total_bytes=settings.knowledge_import_max_total_bytes,
                max_import_depth=settings.knowledge_import_max_depth,
                default_budget_chars=settings.knowledge_context_max_chars,
                default_budget_tokens=settings.knowledge_context_max_tokens,
                max_context_entries=settings.knowledge_context_max_entries,
                max_context_item_chars=settings.knowledge_context_item_max_chars,
                max_search_candidates=settings.knowledge_search_max_candidates,
                duplicate_similarity=settings.knowledge_duplicate_similarity,
                use_fts=settings.knowledge_use_fts,
                max_ai_repair_attempts=settings.skill_max_repair_attempts,
            ),
        )
        await knowledge_service.reconcile()
        prompt_service = PromptService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            prompt_repositories=prompt_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=prompt_model,
            templates=load_prompt_templates(),
            config=PromptGenerationConfig(
                language=settings.language,
                max_chars=settings.prompt_max_chars,
                max_section_chars=settings.prompt_max_section_chars,
                max_repair_attempts=settings.prompt_max_repair_attempts,
                max_optimization_iterations=settings.prompt_max_optimization_iterations,
            ),
            context_gate=knowledge_service,
        )
        await prompt_service.reconcile()
        skill_templates = load_skill_templates()
        skill_interview_model: InterviewModel | None = None
        skill_interview_model_error: str | None = None
        try:
            skill_interview_model = create_interview_model(settings)
        except PSEError as error:
            skill_interview_model_error = error.user_message
            logger.warning("Skill interview provider is unavailable: %s", error)
        skill_interview_service = InterviewService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=skill_interview_model,
            prompts=InterviewPromptTemplates(
                version=skill_templates.version,
                system=skill_templates.interview_system,
                turn=skill_templates.interview_turn,
            ),
            config=InterviewConfig(
                language=settings.language,
                history_limit=settings.interview_history_limit,
                max_repair_attempts=settings.interview_max_repair_attempts,
                max_critical_pending=settings.interview_max_critical_pending,
                dimensions=SKILL_DIMENSIONS,
            ),
            context_gate=knowledge_service,
        )
        skill_model: PromptModel | None = None
        skill_model_error: str | None = None
        try:
            skill_model = create_prompt_model(settings)
        except PSEError as error:
            skill_model_error = error.user_message
            logger.warning("Skill provider is unavailable: %s", error)
        skill_service = SkillArchitectService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            skill_repositories=skill_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=skill_model,
            templates=skill_templates,
            config=SkillArchitectConfig(
                language=settings.language,
                max_chars=settings.skill_max_chars,
                max_section_chars=settings.skill_max_section_chars,
                max_description_chars=settings.skill_max_description_chars,
                max_repair_attempts=settings.skill_max_repair_attempts,
                max_optimization_iterations=settings.skill_max_optimization_iterations,
            ),
            context_gate=knowledge_service,
        )
        await skill_service.reconcile()
        optimizer_service = SkillOptimizerService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            skill_repositories=skill_repositories,
            optimizer_repositories=optimizer_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=skill_model,
            skill_templates=skill_templates,
            optimizer_templates=load_optimizer_templates(),
            config=SkillOptimizerConfig(
                language=settings.language,
                import_limits=ImportLimits(
                    max_files=settings.skill_import_max_files,
                    max_file_bytes=settings.skill_import_max_file_bytes,
                    max_total_bytes=settings.skill_import_max_total_bytes,
                    max_depth=settings.skill_import_max_depth,
                ),
                analysis_limits=AnalysisLimits(
                    max_description_chars=settings.skill_max_description_chars,
                    redundancy_threshold=settings.skill_redundancy_threshold,
                ),
                max_description_chars=settings.skill_max_description_chars,
                max_repair_attempts=settings.skill_max_repair_attempts,
                max_optimization_iterations=settings.skill_max_optimization_iterations,
                max_context_chars=settings.skill_analysis_max_context_chars,
            ),
            context_gate=knowledge_service,
        )
        await optimizer_service.reconcile()
        suite_service = SuiteArchitectService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            skill_repositories=skill_repositories,
            optimizer_repositories=optimizer_repositories,
            suite_repositories=suite_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=skill_model,
            skill_templates=skill_templates,
            suite_templates=load_suite_templates(),
            config=SuiteConfig(
                language=settings.language,
                max_members=settings.suite_max_members,
                max_dependencies=settings.suite_max_dependencies,
                high_in_degree=settings.suite_high_in_degree,
                responsibility_threshold=settings.suite_responsibility_threshold,
                max_context_chars=settings.suite_analysis_max_context_chars,
                max_repair_attempts=settings.skill_max_repair_attempts,
            ),
        )
        await suite_service.reconcile()
        interview_service = InterviewService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            transactions=database,
            artifact_store=artifact_store,
            model=interview_model,
            prompts=load_interview_prompts(),
            config=InterviewConfig(
                language=settings.language,
                history_limit=settings.interview_history_limit,
                max_repair_attempts=settings.interview_max_repair_attempts,
                max_critical_pending=settings.interview_max_critical_pending,
            ),
            context_gate=knowledge_service,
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
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        session_service=session_service,
        interview_service=interview_service,
        interview_model=interview_model,
        interview_model_error=interview_model_error,
        prompt_service=prompt_service,
        prompt_model=prompt_model,
        prompt_model_error=prompt_model_error,
        skill_interview_service=skill_interview_service,
        skill_interview_model=skill_interview_model,
        skill_interview_model_error=skill_interview_model_error,
        skill_service=skill_service,
        skill_model=skill_model,
        skill_model_error=skill_model_error,
        optimizer_service=optimizer_service,
        suite_service=suite_service,
        knowledge_service=knowledge_service,
        schema_version=schema_version,
        log_path=log_path,
        reconcile_report=reconcile_report,
    )


def provider_config_from_settings(settings: Settings) -> ProviderConfig:
    """Map application settings and the resolved key to provider-neutral configuration."""
    credential = resolve_provider_credential(
        settings.ai_provider, str(settings.ai_base_url), settings.ai_api_key_value
    )
    return ProviderConfig(
        name=settings.ai_provider,
        base_url=str(settings.ai_base_url),
        api_key=credential.value,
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
