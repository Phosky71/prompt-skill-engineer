from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio

from pse.application.artifacts import ArtifactStore
from pse.application.interview.engine import InterviewConfig, InterviewService
from pse.application.interview.ports import InterviewRepositories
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
from pse.application.prompt_generation.ports import PromptRepositories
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
from pse.domain.i18n import clear_catalog_cache, set_language
from pse.infrastructure import credentials
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.logging import reset_logging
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
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider

SettingsFactory = Callable[..., Settings]


@pytest.fixture(autouse=True, scope="session")
def _textual_renderable_compat() -> None:
    """Expose the removed ``renderable`` attribute on newer Textual versions.

    Textual 6 renamed ``Static.renderable``/``Label.renderable`` to ``content``.
    Existing UI tests read the rendered value through the old attribute; the
    application itself does not use it. The alias keeps the tests readable on
    Textual 8.x without changing runtime behaviour.
    """
    from textual.widgets import Label, Static

    for widget_class in (Static, Label):
        if not hasattr(widget_class, "renderable"):
            widget_class.renderable = property(lambda self: self.content)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep tests away from user environment, .env files and local config."""
    for key in list(os.environ):
        if key.upper().startswith("PSE_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture(autouse=True)
def clean_logging() -> Iterator[None]:
    yield
    reset_logging()


@pytest.fixture(autouse=True)
def block_real_credential_store(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep every test away from the real OS credential store."""
    status = credentials.BackendStatus(
        usable=False,
        label="almacén de pruebas",
        backend_id="tests.disabled",
        reason="almacén de credenciales deshabilitado en la suite de tests",
    )
    monkeypatch.setattr(credentials, "current_backend", lambda: (None, status))


@pytest.fixture
def settings_factory(tmp_path: Path) -> SettingsFactory:
    def make(**overrides: Any) -> Settings:
        values: dict[str, Any] = {
            "data_dir": tmp_path / "data",
            "ai_provider": "fake",
        }
        values.update(overrides)
        return Settings(_env_file=None, **values)

    return make


@pytest.fixture
def settings(settings_factory: SettingsFactory) -> Settings:
    return settings_factory()


@pytest_asyncio.fixture
async def database(settings: Settings) -> AsyncIterator[Database]:
    settings.ensure_directories()
    assert settings.database_path is not None
    db = await Database.connect(settings.database_path)
    await apply_migrations(db)
    try:
        yield db
    finally:
        await db.close()


@pytest_asyncio.fixture
async def repositories(database: Database) -> AsyncIterator[Repositories]:
    yield build_sqlite_repositories(database)


@pytest_asyncio.fixture
async def interview_repositories(
    database: Database,
) -> AsyncIterator[InterviewRepositories]:
    yield build_interview_repositories(database)


@pytest_asyncio.fixture
async def artifact_store(
    database: Database,
    repositories: Repositories,
    settings: Settings,
) -> AsyncIterator[ArtifactStore]:
    assert settings.artifacts_dir is not None
    store = ArtifactStore(repositories, database, settings.artifacts_dir)
    try:
        yield store
    finally:
        # The fixture owns no external connection; reconcile tests clean their files.
        pass


@pytest_asyncio.fixture
async def session_service(
    repositories: Repositories,
) -> AsyncIterator[SessionRecoveryService]:
    yield SessionRecoveryService(repositories.sessions, repositories.specifications)


@pytest_asyncio.fixture
async def interview_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[InterviewService]:
    model = ProviderInterviewModel(FakeProvider(ProviderConfig(name="fake")))
    service = InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        prompts=load_interview_prompts(),
        config=InterviewConfig(
            language=settings.language,
            history_limit=settings.interview_history_limit,
            max_repair_attempts=settings.interview_max_repair_attempts,
        ),
    )
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def prompt_repositories(
    database: Database,
) -> AsyncIterator[PromptRepositories]:
    yield build_prompt_repositories(database)


@pytest_asyncio.fixture
async def prompt_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[PromptService]:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    service = PromptService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_prompt_templates(),
        config=PromptGenerationConfig(
            language=settings.language,
            max_chars=settings.prompt_max_chars,
            max_section_chars=settings.prompt_max_section_chars,
            max_repair_attempts=settings.prompt_max_repair_attempts,
            max_optimization_iterations=settings.prompt_max_optimization_iterations,
        ),
    )
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def skill_repositories(
    database: Database,
) -> AsyncIterator[SkillRepositories]:
    yield build_skill_repositories(database)


@pytest_asyncio.fixture
async def optimizer_repositories(
    database: Database,
) -> AsyncIterator[OptimizerRepositories]:
    yield build_optimizer_repositories(database)


@pytest_asyncio.fixture
async def skill_interview_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[InterviewService]:
    templates = load_skill_templates()
    model = ProviderInterviewModel(FakeProvider(ProviderConfig(name="fake")))
    service = InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        prompts=InterviewPromptTemplates(
            version=templates.version,
            system=templates.interview_system,
            turn=templates.interview_turn,
        ),
        config=InterviewConfig(
            language=settings.language,
            history_limit=settings.interview_history_limit,
            max_repair_attempts=settings.interview_max_repair_attempts,
            dimensions=SKILL_DIMENSIONS,
        ),
    )
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def skill_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[SkillArchitectService]:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    service = SkillArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_skill_templates(),
        config=SkillArchitectConfig(
            language=settings.language,
            max_chars=settings.skill_max_chars,
            max_section_chars=settings.skill_max_section_chars,
            max_description_chars=settings.skill_max_description_chars,
            max_repair_attempts=settings.skill_max_repair_attempts,
            max_optimization_iterations=settings.skill_max_optimization_iterations,
        ),
    )
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def optimizer_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[SkillOptimizerService]:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    service = SkillOptimizerService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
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
    )
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def suite_repositories(
    database: Database,
) -> AsyncIterator[SuiteRepositories]:
    yield build_suite_repositories(database)


@pytest_asyncio.fixture
async def suite_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[SuiteArchitectService]:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    service = SuiteArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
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
    try:
        yield service
    finally:
        await model.aclose()


@pytest_asyncio.fixture
async def knowledge_repositories(
    database: Database,
) -> AsyncIterator[KnowledgeRepositories]:
    yield build_knowledge_repositories(database, use_fts=True)


@pytest_asyncio.fixture
async def knowledge_service(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
) -> AsyncIterator[ProjectKnowledgeService]:
    model = ProviderPromptModel(FakeProvider(ProviderConfig(name="fake")))
    service = ProjectKnowledgeService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_knowledge_templates(),
        provider_name="fake",
        model_name=settings.ai_model,
        config=KnowledgeConfig(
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
        ),
    )
    try:
        yield service
    finally:
        await model.aclose()


_LEGACY_SPANISH_TESTS = frozenset(
    {
        "integration/test_adversarial_data.py",
        "integration/test_app.py",
        "integration/test_artifact_store.py",
        "integration/test_artifact_store_edges_extra.py",
        "integration/test_backup_adversarial_extra.py",
        "integration/test_backup_artifacts.py",
        "integration/test_bootstrap.py",
        "integration/test_context_cli.py",
        "integration/test_doctor_extra.py",
        "integration/test_history_ui.py",
        "integration/test_interview_engine.py",
        "integration/test_interview_repositories.py",
        "integration/test_interview_service_validation.py",
        "integration/test_interview_validation.py",
        "integration/test_knowledge_branches.py",
        "integration/test_knowledge_branches2.py",
        "integration/test_knowledge_core.py",
        "integration/test_knowledge_corpus.py",
        "integration/test_knowledge_ui.py",
        "integration/test_knowledge_ui_branches.py",
        "integration/test_migrations.py",
        "integration/test_operations.py",
        "integration/test_optimizer_ai.py",
        "integration/test_optimizer_branches.py",
        "integration/test_optimizer_errors.py",
        "integration/test_optimizer_ui.py",
        "integration/test_phase2_repositories.py",
        "integration/test_prompt_generation.py",
        "integration/test_prompt_generation_edges.py",
        "integration/test_prompt_optimization_adversarial.py",
        "integration/test_prompt_repositories.py",
        "integration/test_prompt_ui.py",
        "integration/test_repositories.py",
        "integration/test_skill_architect.py",
        "integration/test_skill_architect_adversarial.py",
        "integration/test_skill_optimizer.py",
        "integration/test_skill_repositories.py",
        "integration/test_suite_ai.py",
        "integration/test_suite_architect.py",
        "integration/test_suite_corpus.py",
        "integration/test_suite_errors.py",
        "integration/test_suite_services_edges.py",
        "integration/test_suite_ui.py",
        "integration/test_volume.py",
        "test_architecture.py",
        "test_ci_workflow.py",
        "test_packaging.py",
        "unit/test_adversarial_provider.py",
        "unit/test_bootstrap_failures.py",
        "unit/test_cli.py",
        "unit/test_cli_provider.py",
        "unit/test_context_unit.py",
        "unit/test_credentials.py",
        "unit/test_database_connection_errors.py",
        "unit/test_doctor_generic.py",
        "unit/test_doctor_verification.py",
        "unit/test_domain_models.py",
        "unit/test_errors.py",
        "unit/test_interview_model_adapter.py",
        "unit/test_interview_prompts.py",
        "unit/test_knowledge_domain.py",
        "unit/test_knowledge_sqlite_edges.py",
        "unit/test_logging.py",
        "unit/test_openai_compatible_provider.py",
        "unit/test_paths.py",
        "unit/test_permissions.py",
        "unit/test_prompt_linter.py",
        "unit/test_prompt_provider.py",
        "unit/test_provider_profile.py",
        "unit/test_provider_url.py",
        "unit/test_providers.py",
        "unit/test_redaction.py",
        "unit/test_reflection.py",
        "unit/test_settings.py",
        "unit/test_skill_frontmatter.py",
        "unit/test_skill_importer.py",
        "unit/test_skill_linter.py",
        "unit/test_skill_manifest_codec.py",
        "unit/test_specification_rules.py",
        "unit/test_suite_analysis.py",
        "unit/test_suite_analysis_edges.py",
        "unit/test_suite_graph.py",
        "unit/test_suite_sqlite_edges.py",
        "unit/test_textual_compat.py",
    }
)


@pytest.fixture(autouse=True)
def legacy_language(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
    isolated_environment: None,
) -> Iterator[None]:
    """Keep legacy suites on Spanish and run new tests in the English default."""
    del isolated_environment
    tests_root = Path(__file__).resolve().parent
    relative = Path(str(request.path)).resolve().relative_to(tests_root).as_posix()
    clear_catalog_cache()
    if relative in _LEGACY_SPANISH_TESTS:
        monkeypatch.setenv("PSE_LANGUAGE", "es")
        set_language("es")
    else:
        monkeypatch.delenv("PSE_LANGUAGE", raising=False)
        set_language("en")
    try:
        yield
    finally:
        set_language("en")
