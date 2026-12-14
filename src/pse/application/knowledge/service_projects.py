"""Project lifecycle, policies and entity associations for Project Knowledge."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from pse.application.knowledge.ports import KnowledgeEntryFilters
from pse.application.knowledge.security import redact_knowledge
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.domain.errors import KnowledgeError, KnowledgeNotFoundError
from pse.domain.knowledge import (
    KnowledgeContextPolicy,
    KnowledgeEntryStatus,
    KnowledgeProjectProfile,
    KnowledgeProjectStatus,
)
from pse.domain.models import Project, utc_now


@dataclass(frozen=True, slots=True)
class KnowledgeProject:
    project: Project
    profile: KnowledgeProjectProfile

    @property
    def title(self) -> str:
        return self.project.name


class KnowledgeProjectOperations(KnowledgeServiceBase):
    async def create_project(self, *, name: str, description: str = "") -> KnowledgeProject:
        clean = name.strip()
        if not clean:
            raise KnowledgeError("The project name is required")
        if len(clean) > 200:
            raise KnowledgeError("The project name is too long")
        now = utc_now()
        project = Project(
            name=redact_knowledge(clean),
            description=redact_knowledge(description.strip()),
            created_at=now,
            updated_at=now,
        )
        profile = KnowledgeProjectProfile(
            project_id=project.id,
            policy=KnowledgeContextPolicy(
                budget_chars=self._config.default_budget_chars,
                budget_tokens=self._config.default_budget_tokens,
            ),
            created_at=now,
            updated_at=now,
        )
        async with self._transactions.transaction():
            await self._repositories.projects.add(project)
            await self._repos.projects.add(profile)
        return KnowledgeProject(project=project, profile=profile)

    async def list_projects(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        include_archived: bool = False,
    ) -> tuple[tuple[KnowledgeProject, ...], int]:
        page = await self._repositories.projects.list(limit=200, offset=0)
        items: list[KnowledgeProject] = []
        for project in page.items:
            profile = await self.profile(project.id)
            if profile.status is KnowledgeProjectStatus.DELETED:
                continue
            if not include_archived and profile.status is not KnowledgeProjectStatus.ACTIVE:
                continue
            items.append(KnowledgeProject(project=project, profile=profile))
        offset = max(0, offset)
        return tuple(items[offset : offset + limit]), len(items)

    async def rename_project(
        self, project_id: UUID, *, name: str, description: str = ""
    ) -> KnowledgeProject:
        project = await self._project(project_id)
        clean = name.strip()
        if not clean:
            raise KnowledgeError("The project name is required")
        updated = project.model_copy(
            update={
                "name": redact_knowledge(clean),
                "description": redact_knowledge(description.strip()),
                "updated_at": utc_now(),
            }
        )
        await self._repositories.projects.update(updated)
        profile = await self.profile(project_id)
        return KnowledgeProject(project=updated, profile=profile)

    async def project_summary(self, project_id: UUID) -> KnowledgeProject:
        return KnowledgeProject(
            project=await self._project(project_id), profile=await self.profile(project_id)
        )

    async def archive_project(self, project_id: UUID) -> KnowledgeProject:
        project = await self._project(project_id)
        profile = await self.profile(project_id)
        updated = profile.model_copy(
            update={"status": KnowledgeProjectStatus.ARCHIVED, "updated_at": utc_now()}
        )
        await self._repos.projects.update(updated)
        return KnowledgeProject(project=project, profile=updated)

    async def delete_project(self, project_id: UUID, *, confirm: bool = False) -> int:
        """Soft-delete a project, its knowledge and links; never delete artifacts.

        Shared prompts, skills and suites are owned by the ArtifactStore and
        may be linked to other projects, so physical deletion is deliberately
        forbidden. The project row and artifacts remain for audit/traceability.
        """
        if not confirm:
            raise KnowledgeError("Deleting a project requires explicit confirmation")
        project = await self._project(project_id)
        del project
        profile = await self.profile(project_id)
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=True, limit=self._config.max_entries_per_project
        )
        now = utc_now()
        for entry in entries:
            if entry.status is KnowledgeEntryStatus.DELETED:
                continue
            deleted = entry.model_copy(
                update={"status": KnowledgeEntryStatus.DELETED, "updated_at": now}
            )
            await self._repos.entries.update(deleted)
            await self._repos.search.remove(deleted.id)
        updated = profile.model_copy(
            update={"status": KnowledgeProjectStatus.DELETED, "updated_at": now}
        )
        await self._repos.projects.update(updated)
        return len(entries)

    async def update_policy(
        self, project_id: UUID, policy: KnowledgeContextPolicy
    ) -> KnowledgeProjectProfile:
        await self._project(project_id)
        profile = await self.profile(project_id)
        updated = profile.model_copy(update={"policy": policy, "updated_at": utc_now()})
        await self._repos.projects.update(updated)
        return updated

    async def set_never_send(self, project_id: UUID, blocked: bool) -> KnowledgeProjectProfile:
        profile = await self.profile(project_id)
        policy = profile.policy.model_copy(update={"never_send": blocked})
        return await self.update_policy(project_id, policy)

    async def associate_entity(
        self,
        project_id: UUID,
        *,
        kind: str,
        entity_id: UUID,
        note: str = "",
    ) -> None:
        await self._project(project_id)
        if kind not in {"prompt", "skill", "skill_suite", "session", "artifact"}:
            raise KnowledgeError("Unsupported entity kind")
        if kind in {"prompt", "skill", "artifact"}:
            artifact = await self._repositories.artifacts.get(entity_id)
            if artifact is None:
                raise KnowledgeNotFoundError("The associated artifact does not exist")
            if kind == "prompt" and artifact.kind.value != "prompt":
                raise KnowledgeError("The target is not a prompt artifact")
            if kind == "skill" and artifact.kind.value != "skill":
                raise KnowledgeError("The target is not a skill artifact")
        elif kind == "session":
            if await self._repositories.sessions.get(entity_id) is None:
                raise KnowledgeNotFoundError("The associated session does not exist")
        elif kind == "skill_suite":
            if await self._suite_repositories.suites.get(entity_id) is None:
                raise KnowledgeNotFoundError("The associated suite does not exist")
        await self._repos.entity_links.add(project_id, kind, entity_id, note=note)

    async def entities_for_project(self, project_id: UUID) -> tuple[tuple[str, UUID], ...]:
        await self._project(project_id)
        return await self._repos.entity_links.list_for_project(project_id)

    async def projects_for_entity(self, kind: str, entity_id: UUID) -> tuple[UUID, ...]:
        return await self._repos.entity_links.list_for_entity(kind, entity_id)

    async def entry_count(self, project_id: UUID) -> int:
        return (
            await self._repos.entries.list_for_project(
                project_id,
                filters=KnowledgeEntryFilters(),
                include_deleted=False,
                limit=1,
            )
        ).total


__all__ = ["KnowledgeProject", "KnowledgeProjectOperations"]
