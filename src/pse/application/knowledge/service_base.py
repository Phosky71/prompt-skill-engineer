"""Shared state and deterministic helpers for Project Knowledge."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from pse.application.knowledge.selection import KnowledgeCandidate
    from pse.application.knowledge.service_context import KnowledgeSendResult

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.ports import KnowledgeEntryFilters, KnowledgeRepositories
from pse.application.knowledge.prompt_loader import KnowledgeTemplates
from pse.application.knowledge.security import redact_knowledge
from pse.application.ports import Repositories, TransactionManager
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.suite.ports import SuiteRepositories
from pse.domain.errors import KnowledgeError, KnowledgeNotFoundError, PSEError
from pse.domain.knowledge import (
    KnowledgeContextItem,
    KnowledgeContextPackage,
    KnowledgeContextPolicy,
    KnowledgeEntry,
    KnowledgeEntryStatus,
    KnowledgeLinkKind,
    KnowledgeMetadata,
    KnowledgeProjectProfile,
    KnowledgeProjectStatus,
    KnowledgeUsage,
    KnowledgeWorkspace,
    default_knowledge_types,
)
from pse.domain.models import ArtifactKind, Project, utc_now

logger = logging.getLogger(__name__)


class KnowledgeServiceBase:
    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        suite_repositories: SuiteRepositories,
        knowledge_repositories: KnowledgeRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: PromptModel | None,
        templates: KnowledgeTemplates | None = None,
        provider_name: str = "fake",
        model_name: str = "fake",
        config: KnowledgeConfig | None = None,
    ) -> None:
        self._repositories = repositories
        self._interview_repositories = interview_repositories
        self._suite_repositories = suite_repositories
        self._repos = knowledge_repositories
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._templates = templates
        self._provider_name = provider_name
        self._model_name = model_name
        self._config = config or KnowledgeConfig()

    @property
    def ai_available(self) -> bool:
        return self._model is not None

    @property
    def config(self) -> KnowledgeConfig:
        return self._config

    @property
    def templates(self) -> KnowledgeTemplates:
        if self._templates is None:
            raise KnowledgeError("Knowledge prompt templates are not configured")
        return self._templates

    async def _call_model(self, system: str, user: str) -> PromptModelResponse:
        if self._model is None:
            raise KnowledgeError("No knowledge model is available")
        try:
            return await self._model.complete(
                PromptModelRequest(system_prompt=system, user_prompt=user)
            )
        except PSEError:
            raise
        except Exception as error:
            # Provider transports may raise SDK-specific errors; normalize them
            # without leaking response bodies or secrets.
            raise KnowledgeError(
                f"Knowledge model transport failed: {type(error).__name__}"
            ) from error

    async def _ensure_defaults(self) -> None:
        await self._repos.types.ensure(default_knowledge_types())

    async def _project(self, project_id: UUID) -> Project:
        project = await self._repositories.projects.get(project_id)
        if project is None:
            raise KnowledgeNotFoundError("The project does not exist")
        return project

    async def profile(self, project_id: UUID) -> KnowledgeProjectProfile:
        await self._project(project_id)
        profile = await self._repos.projects.get(project_id)
        if profile is not None:
            return profile
        now = utc_now()
        profile = KnowledgeProjectProfile(project_id=project_id, created_at=now, updated_at=now)
        await self._repos.projects.add(profile)
        return profile

    async def _get_entry(self, entry_id: UUID) -> KnowledgeEntry:
        entry = await self._repos.entries.get(entry_id)
        if entry is None:
            raise KnowledgeNotFoundError("The knowledge entry does not exist")
        return entry

    async def _content(self, entry: KnowledgeEntry) -> str:
        stored = await self._artifact_store.get_current(entry.artifact_id)
        return stored.content

    async def _index_entry(self, entry: KnowledgeEntry, content: str) -> None:
        title = redact_knowledge(entry.title)
        tags = redact_knowledge(", ".join(entry.tags))
        await self._repos.search.index(
            entry,
            title=title,
            content=redact_knowledge(content),
            tags=tags,
        )

    async def _validate_type(self, type_key: str) -> None:
        await self._ensure_defaults()
        definition = await self._repos.types.get(type_key)
        if definition is None:
            raise KnowledgeError(f"Unknown knowledge type: {type_key}")

    async def entry_content(self, entry: KnowledgeEntry) -> str:
        return await self._content(entry)

    async def _visible_entries(self, project_id: UUID) -> tuple[KnowledgeEntry, ...]:
        return await self._repos.entries.list_all(
            project_id,
            include_deleted=False,
            limit=self._config.max_entries_per_project,
        )

    async def workspace(self, project_id: UUID) -> KnowledgeWorkspace:
        project = await self._project(project_id)
        del project
        profile = await self.profile(project_id)
        entries = await self._repos.entries.list_all(
            project_id,
            include_deleted=True,
            limit=self._config.max_entries_per_project,
        )
        analysis = await self._repos.analyses.latest(project_id)
        proposals = await self._repos.proposals.list_for_project(project_id)
        packages = (await self._repos.packages.list_for_project(project_id, limit=20)).items
        sends = (await self._repos.sends.list_for_project(project_id, limit=20)).items
        return KnowledgeWorkspace(
            project_id=project_id,
            profile=profile,
            entries=entries,
            latest_analysis=analysis,
            proposals=proposals,
            packages=packages,
            sends=sends,
        )

    async def _validate_link_target(
        self,
        project_id: UUID,
        kind: KnowledgeLinkKind,
        target_id: UUID,
    ) -> None:
        if kind in {KnowledgeLinkKind.PROMPT, KnowledgeLinkKind.SKILL, KnowledgeLinkKind.ARTIFACT}:
            artifact = await self._repositories.artifacts.get(target_id)
            if artifact is None:
                raise KnowledgeNotFoundError("The linked artifact does not exist")
            if kind is KnowledgeLinkKind.PROMPT and artifact.kind is not ArtifactKind.PROMPT:
                raise KnowledgeError("The target is not a prompt artifact")
            if kind is KnowledgeLinkKind.SKILL and artifact.kind is not ArtifactKind.SKILL:
                raise KnowledgeError("The target is not a skill artifact")
            return
        if kind is KnowledgeLinkKind.SKILL_SUITE:
            suite = await self._suite_repositories.suites.get(target_id)
            if suite is None:
                raise KnowledgeNotFoundError("The linked suite does not exist")
            return
        if kind is KnowledgeLinkKind.SESSION:
            session = await self._repositories.sessions.get(target_id)
            if session is None:
                raise KnowledgeNotFoundError("The linked session does not exist")
            return
        if kind is KnowledgeLinkKind.KNOWLEDGE_ENTRY:
            target = await self._repos.entries.get(target_id)
            if target is None or target.project_id != project_id:
                raise KnowledgeNotFoundError("The linked knowledge entry does not exist")
            return

    async def _archive_created_entries(self, entry_ids: tuple[UUID, ...]) -> None:
        for entry_id in entry_ids:
            entry = await self._repos.entries.get(entry_id)
            if entry is None:
                continue
            archived = entry.model_copy(
                update={"status": KnowledgeEntryStatus.DELETED, "updated_at": utc_now()}
            )
            await self._repos.entries.update(archived)
            await self._repos.search.remove(entry.id)

    async def _project_is_active(self, project_id: UUID) -> bool:
        profile = await self.profile(project_id)
        return profile.status is KnowledgeProjectStatus.ACTIVE

    # Cross-mixin application operations. Concrete implementations live in the
    # corresponding mixins; these stubs keep mypy strict across the composition.
    async def create_entry(
        self,
        project_id: UUID,
        *,
        stable_key: str,
        metadata: KnowledgeMetadata,
        content: str,
        note: str = "",
        confirm_state: bool = False,
        import_job_id: UUID | None = None,
    ) -> KnowledgeEntry:
        raise NotImplementedError

    async def update_entry(
        self,
        entry_id: UUID,
        *,
        metadata: KnowledgeMetadata,
        content: str,
        note: str = "",
        confirm_state: bool = False,
    ) -> KnowledgeEntry:
        raise NotImplementedError

    async def select_context(
        self,
        project_id: UUID,
        task: str,
        *,
        policy: KnowledgeContextPolicy | None = None,
        entry_ids: tuple[UUID, ...] | None = None,
    ) -> tuple[tuple[KnowledgeContextItem, ...], str, str]:
        raise NotImplementedError

    async def ranked_candidates(
        self,
        project_id: UUID,
        task: str,
        *,
        filters: KnowledgeEntryFilters | None = None,
    ) -> tuple[KnowledgeCandidate, ...]:
        raise NotImplementedError

    async def get_package(self, package_id: UUID) -> KnowledgeContextPackage:
        raise NotImplementedError

    async def send_package(
        self,
        package_id: UUID,
        *,
        system_prompt: str,
        instruction: str,
        confirm: bool = False,
        purpose: str | None = None,
    ) -> KnowledgeSendResult:
        raise NotImplementedError

    async def record_usage(
        self,
        package_id: UUID,
        *,
        target_kind: str,
        target_id: UUID,
        purpose: str = "project_context",
    ) -> KnowledgeUsage:
        raise NotImplementedError

    async def usages_for_target(
        self, target_kind: str, target_id: UUID
    ) -> tuple[KnowledgeUsage, ...]:
        raise NotImplementedError


__all__ = ["KnowledgeServiceBase"]
