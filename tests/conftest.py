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
from pse.application.interview.prompt_loader import load_interview_prompts
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import PromptRepositories
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.application.sessions import SessionRecoveryService
from pse.infrastructure.database import Database, apply_migrations
from pse.infrastructure.logging import reset_logging
from pse.infrastructure.repositories.interview_sqlite import build_interview_repositories
from pse.infrastructure.repositories.prompt_sqlite import build_prompt_repositories
from pse.infrastructure.repositories.sqlite import build_sqlite_repositories
from pse.infrastructure.settings import Settings
from pse.intelligence.interview_model import ProviderInterviewModel
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider

SettingsFactory = Callable[..., Settings]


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
            language=settings.interview_language,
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
            language=settings.interview_language,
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
