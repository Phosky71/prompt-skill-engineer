"""Suite creation, member editing and immutable version management."""

from __future__ import annotations

from uuid import UUID

from pse.application.suite.analysis import analyze_suite
from pse.application.suite.graph import build_graph, topological_order
from pse.application.suite.service_base import SuiteServiceBase
from pse.domain.errors import SuiteError
from pse.domain.i18n import t
from pse.domain.models import ArtifactKind, utc_now
from pse.domain.suite import (
    SuiteContract,
    SuiteConvention,
    SuiteDefinition,
    SuiteDependency,
    SuiteInterface,
    SuiteMember,
    SuiteReview,
    SuiteStatus,
    SuiteVersion,
    SuiteWorkspace,
)


class SuiteManagementOperations(SuiteServiceBase):
    async def create_suite(
        self,
        *,
        name: str,
        description: str = "",
        status: SuiteStatus = SuiteStatus.ACTIVE,
    ) -> SuiteWorkspace:
        suite = SuiteDefinition(
            name=name,
            description=description,
            status=status,
        )
        await self._repos.suites.add(suite)
        await self._snapshot(
            suite,
            note=t(
                "extra4.application.suite.service_management.SuiteManagementOperations.create_suite.001"
            ),
        )
        return await self.workspace(suite.id)

    async def save_definition(
        self,
        suite_id: UUID,
        *,
        name: str,
        description: str,
        status: SuiteStatus,
        members: tuple[SuiteMember, ...],
        dependencies: tuple[SuiteDependency, ...],
        contracts: tuple[SuiteContract, ...],
        interfaces: tuple[SuiteInterface, ...],
        conventions: tuple[SuiteConvention, ...],
        note: str = "",
    ) -> SuiteWorkspace:
        current = await self.get_suite(suite_id)
        updated = current.model_copy(
            update={
                "name": name,
                "description": description,
                "status": status,
                "members": members,
                "dependencies": tuple(dependencies),
                "contracts": tuple(contracts),
                "interfaces": tuple(interfaces),
                "conventions": tuple(conventions),
                "version": current.version + 1,
                "updated_at": utc_now(),
            }
        )
        await self._snapshot(
            updated,
            note=note
            or t(
                "application.suite.service_management.SuiteManagementOperations.save_definition.001"
            ),
        )
        return await self.workspace(suite_id)

    async def add_member(
        self,
        suite_id: UUID,
        *,
        generation_id: UUID,
        role: str = "member",
        responsibilities: tuple[str, ...] = (),
        provides: tuple[str, ...] = (),
        consumes: tuple[str, ...] = (),
        pinned_version: int | None = None,
    ) -> SuiteWorkspace:
        current = await self.get_suite(suite_id)
        generation = await self._skill_repos.generations.get(generation_id)
        if generation is None or generation.artifact_id is None:
            raise SuiteError("The skill generation does not exist")
        member = SuiteMember(
            generation_id=generation.id,
            session_id=generation.session_id,
            artifact_id=generation.artifact_id,
            skill_id=generation.skill_id,
            directory=generation.skill_id,
            pinned_version=pinned_version,
            role=role,
            responsibilities=responsibilities,
            provides=provides,
            consumes=consumes,
        )
        members = tuple(item for item in current.members if item.skill_id != member.skill_id) + (
            member,
        )
        return await self.save_definition(
            suite_id,
            name=current.name,
            description=current.description,
            status=current.status,
            members=members,
            dependencies=current.dependencies,
            contracts=current.contracts,
            interfaces=current.interfaces,
            conventions=current.conventions,
            note=t(
                "application.suite.service_management.SuiteManagementOperations.add_member.001",
                p1=member.skill_id,
            ),
        )

    async def remove_member(self, suite_id: UUID, skill_id: str) -> SuiteWorkspace:
        current = await self.get_suite(suite_id)
        members = tuple(item for item in current.members if item.skill_id != skill_id)
        if len(members) == len(current.members):
            raise SuiteError("The suite member does not exist")
        dependencies = tuple(
            item
            for item in current.dependencies
            if item.from_skill_id != skill_id and item.to_skill_id != skill_id
        )
        interfaces = tuple(
            item
            for item in current.interfaces
            if item.from_skill_id != skill_id and item.to_skill_id != skill_id
        )
        return await self.save_definition(
            suite_id,
            name=current.name,
            description=current.description,
            status=current.status,
            members=members,
            dependencies=dependencies,
            contracts=current.contracts,
            interfaces=interfaces,
            conventions=current.conventions,
            note=t(
                "extra5.application.suite.service_management.SuiteManagementOperations.remove_member.001",
                p1=skill_id,
            ),
        )

    async def validate_suite(self, suite_id: UUID) -> SuiteReview:
        suite = await self.get_suite(suite_id)
        snapshots = await self.snapshots(suite)
        review = analyze_suite(suite, snapshots, config=self._config)
        await self._repos.reviews.add(review)
        return review

    async def revert_suite(self, suite_id: UUID, version: int, *, note: str = "") -> SuiteWorkspace:
        current = await self.get_suite(suite_id)
        snapshot = await self._repos.versions.get(suite_id, version)
        if snapshot is None:
            raise SuiteError("The suite version does not exist")
        restored = snapshot.definition.model_copy(
            update={
                "version": current.version + 1,
                "updated_at": utc_now(),
            }
        )
        await self._snapshot(
            restored,
            note=note
            or t(
                "application.suite.service_management.SuiteManagementOperations.revert_suite.001",
                p1=version,
            ),
        )
        return await self.workspace(suite_id)

    async def versions(self, suite_id: UUID) -> tuple[SuiteVersion, ...]:
        await self.get_suite(suite_id)
        return await self._repos.versions.list_for_suite(suite_id)

    async def available_skills(self) -> tuple[tuple[UUID, str, str], ...]:
        page = await self._repositories.artifacts.list(limit=200, offset=0)
        available: list[tuple[UUID, str, str]] = []
        for artifact in page.items:
            if artifact.kind is not ArtifactKind.SKILL or artifact.session_id is None:
                continue
            generation = await self._skill_repos.generations.latest_for_session(artifact.session_id)
            if generation is not None and generation.artifact_id is not None:
                available.append((generation.id, generation.skill_id, generation.name))
        return tuple(sorted(available, key=lambda item: item[1]))

    async def suites_for_generation(self, generation_id: UUID) -> tuple[SuiteDefinition, ...]:
        suites = await self._repos.suites.list(limit=200, offset=0)
        return tuple(
            suite
            for suite in suites
            if any(member.generation_id == generation_id for member in suite.members)
        )

    async def graph_lines(self, suite_id: UUID) -> tuple[str, ...]:
        suite = await self.get_suite(suite_id)
        graph = build_graph([member.skill_id for member in suite.members], suite.dependencies)
        lines = [t("suite.graph.dependencies")]
        no_targets = t(
            "extra3.application.suite.service_management.SuiteManagementOperations.graph_lines.001"
        )
        for member in suite.members:
            targets = sorted(graph.get(member.skill_id, set()))
            lines.append(f"  {member.skill_id} -> {', '.join(targets) if targets else no_targets}")
        order = topological_order(graph)
        lines.append("")
        lines.append(t("suite.graph.order") if order is not None else t("suite.graph.cycle"))
        if order is not None:
            lines.append("  " + " -> ".join(order))
        return tuple(lines)

    async def _snapshot(self, suite: SuiteDefinition, *, note: str) -> SuiteVersion:
        version = SuiteVersion(
            suite_id=suite.id,
            version=suite.version,
            definition=suite,
            note=note,
        )
        async with self._transactions.transaction():
            await self._repos.suites.update(suite)
            await self._repos.versions.add(version)
        return version


__all__ = ["SuiteManagementOperations"]
