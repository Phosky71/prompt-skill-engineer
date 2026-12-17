"""Shared state and snapshots for Skill Suite Architect."""

from __future__ import annotations

import logging
from uuid import UUID

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories, TransactionManager
from pse.application.prompt_generation.ports import PromptModel, PromptModelResponse
from pse.application.skill_architect.config import SkillArchitectConfig
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import SkillTemplates
from pse.application.skill_architect.service import SkillArchitectService
from pse.application.skill_manifest import (
    parse_skill_manifest,
)
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteRepositories, SuiteSkillSnapshot
from pse.application.suite.prompt_loader import SuiteTemplates
from pse.domain.errors import PSEError, SuiteError
from pse.domain.i18n import t
from pse.domain.skill import SkillFile
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteDefinition,
    SuiteImpactReport,
    SuiteWorkspace,
)

logger = logging.getLogger(__name__)


class SuiteServiceBase:
    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        skill_repositories: SkillRepositories,
        optimizer_repositories: OptimizerRepositories,
        suite_repositories: SuiteRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: PromptModel | None,
        skill_templates: SkillTemplates,
        suite_templates: SuiteTemplates,
        config: SuiteConfig | None = None,
    ) -> None:
        self._repositories = repositories
        self._skill_repos = skill_repositories
        self._optimizer_repos = optimizer_repositories
        self._repos = suite_repositories
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._templates = suite_templates
        self._config = config or SuiteConfig()
        self._skill_service = SkillArchitectService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            skill_repositories=skill_repositories,
            transactions=transactions,
            artifact_store=artifact_store,
            model=model,
            templates=skill_templates,
            config=SkillArchitectConfig(
                language=self._config.language,
                max_repair_attempts=self._config.max_repair_attempts,
            ),
        )

    @property
    def ai_available(self) -> bool:
        return self._model is not None

    async def _call_model(self, system: str, user: str) -> PromptModelResponse:
        from pse.application.prompt_generation.ports import (
            PromptModelRequest,
        )
        from pse.domain.errors import PSEError, SuiteError

        if self._model is None:
            raise SuiteError("No suite model is available")
        try:
            return await self._model.complete(
                PromptModelRequest(system_prompt=system, user_prompt=user)
            )
        except PSEError:
            raise
        except Exception as error:
            raise SuiteError(f"Suite model transport failed: {type(error).__name__}") from error

    async def analyze_impact(
        self, suite_id: UUID, items: tuple[SuiteChangeItem, ...]
    ) -> SuiteImpactReport:
        raise NotImplementedError

    async def list_suites(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[tuple[SuiteDefinition, ...], int]:
        suites = await self._repos.suites.list(limit=limit, offset=offset)
        return suites, await self._repos.suites.count()

    async def get_suite(self, suite_id: UUID) -> SuiteDefinition:
        suite = await self._repos.suites.get(suite_id)
        if suite is None:
            raise SuiteError(
                "The suite does not exist",
                user_message=t(
                    "extra.application.suite.service_base.SuiteServiceBase.get_suite.001"
                ),
            )
        return suite

    async def workspace(self, suite_id: UUID) -> SuiteWorkspace:
        suite = await self.get_suite(suite_id)
        versions = await self._repos.versions.list_for_suite(suite_id)
        review = await self._repos.reviews.latest(suite_id)
        impact = await self._repos.impacts.latest(suite_id)
        changes = await self._repos.changes.list_for_suite(suite_id)
        snapshots = await self.snapshots(suite)
        member_versions = {
            skill_id: snapshot.artifact_version for skill_id, snapshot in snapshots.items()
        }
        return SuiteWorkspace(
            suite=suite,
            versions=versions,
            latest_review=review,
            latest_impact=impact,
            changes=changes,
            member_versions=member_versions,
            available_versions={
                skill_id: snapshot.available_versions for skill_id, snapshot in snapshots.items()
            },
        )

    async def snapshots(
        self,
        definition: SuiteDefinition,
        *,
        overrides: dict[str, tuple[SkillFile, ...]] | None = None,
    ) -> dict[str, SuiteSkillSnapshot]:
        snapshots: dict[str, SuiteSkillSnapshot] = {}
        overrides = overrides or {}
        for member in definition.members:
            generation = await self._skill_repos.generations.get(member.generation_id)
            if generation is None:
                continue
            artifact_id = member.artifact_id or generation.artifact_id
            if artifact_id is None:
                continue
            try:
                if member.pinned_version is not None:
                    stored = await self._artifact_store.read_version(
                        artifact_id, member.pinned_version
                    )
                else:
                    stored = await self._artifact_store.get_current(artifact_id)
            except (PSEError, OSError):
                logger.warning(
                    "Could not read suite member artifact version for %s",
                    member.skill_id,
                    exc_info=True,
                )
                continue
            files, _ = parse_skill_manifest(stored.content)
            files = overrides.get(member.skill_id, files)
            available: list[int] = []
            offset = 0
            while True:
                page = await self._artifact_store.list_versions(
                    artifact_id, limit=200, offset=offset
                )
                available.extend(version.version_number for version in page.items)
                if not page.has_more:
                    break
                offset = page.next_offset
            snapshots[member.skill_id] = SuiteSkillSnapshot(
                member=member,
                generation=generation.model_copy(update={"files": files}),
                files=files,
                content_hash=stored.version.content_hash,
                artifact_version=stored.version.version_number,
                available_versions=tuple(sorted(available)),
            )
        return snapshots


__all__ = ["SuiteServiceBase"]
