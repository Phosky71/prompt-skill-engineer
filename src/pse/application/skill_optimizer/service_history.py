"""Version comparison and manual adoption for imported skills."""

from __future__ import annotations

import difflib
from uuid import UUID

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_manifest import (
    parse_skill_manifest,
)
from pse.application.skill_optimizer.ports import OptimizerWorkspace
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import SkillImportError
from pse.domain.i18n import t
from pse.domain.models import utc_now
from pse.domain.prompt import ProposalStatus
from pse.domain.skill_optimizer import SkillVersionComparison


class SkillHistoryOperations(SkillOptimizerBase):
    """Compare versions and adopt explicit external edits."""

    async def compare_with_original(self, session_id: UUID) -> SkillVersionComparison:
        context = await self._context(session_id)
        artifact_id = context.generation.artifact_id
        if artifact_id is None:
            raise SkillImportError("The imported artifact is missing")
        original = await self._artifact_store.read_version(artifact_id, 1)
        before, before_payload = parse_skill_manifest(original.content)
        after, after_payload = parse_skill_manifest(context.current.content)
        before_by_path = {file.path: file.content for file in before}
        after_by_path = {file.path: file.content for file in after}
        chunks: list[str] = []
        if before_payload.get("name") != after_payload.get("name"):
            chunks.append(
                f"--- metadata\n-name: {before_payload.get('name')}\n"
                f"+name: {after_payload.get('name')}"
            )
        if before_payload.get("description") != after_payload.get("description"):
            chunks.append(
                f"--- metadata\n-description: {before_payload.get('description')}\n"
                f"+description: {after_payload.get('description')}"
            )
        for path in sorted(set(before_by_path) | set(after_by_path)):
            chunks.extend(
                difflib.unified_diff(
                    before_by_path.get(path, "").splitlines(),
                    after_by_path.get(path, "").splitlines(),
                    fromfile=f"original/{path}",
                    tofile=f"current/{path}",
                    lineterm="",
                )
            )
        applied = tuple(
            proposal
            for proposal in await self._skill_repos.proposals.list_for_generation(
                context.generation.id
            )
            if proposal.status is ProposalStatus.APPLIED
        )
        return SkillVersionComparison(
            skill_id=context.generation.skill_id,
            original_version=1,
            current_version=context.current.version.version_number,
            diff="\n".join(chunks),
            applied_proposals=applied,
        )

    async def adopt_manual_edit(self, session_id: UUID) -> OptimizerWorkspace:
        record = await self._repos.imports.latest_for_session(session_id)
        if record is None or record.artifact_id is None:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_history.SkillHistoryOperations.adopt_manual_edit.001"
                )
            )
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_history.SkillHistoryOperations.adopt_manual_edit.002"
                )
            )
        try:
            version = await self._artifact_store.adopt_external_changes(
                generation.artifact_id,
                author="user",
                note=t(
                    "application.skill_optimizer.service_history.SkillHistoryOperations.adopt_manual_edit.003"
                ),
            )
        except Exception as error:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_history.SkillHistoryOperations.adopt_manual_edit.004"
                ),
                user_message=t(
                    "application.skill_optimizer.service_history.SkillHistoryOperations.adopt_manual_edit.005"
                ),
            ) from error
        files, payload = parse_skill_manifest(version.content)
        parsed = parse_skill_sections(
            next(file.content for file in files if file.path == "SKILL.md")
        )
        sections = tuple(
            section.model_copy(update={"content": parsed[section.key]})
            if section.key in parsed
            else section
            for section in generation.sections
        )
        updated = generation.model_copy(
            update={
                "files": self._masked_files(files),
                "sections": self._masked_sections(sections),
                "name": str(payload["name"]),
                "description": str(payload["description"]),
                "skill_id": str(payload["skill_id"]),
                "artifact_version": version.version.version_number,
                "content_hash": version.version.content_hash,
                "updated_at": utc_now(),
            }
        )
        await self._skill_repos.generations.update(updated)
        return await self.workspace(session_id)


__all__ = ["SkillHistoryOperations"]


__all__ = ["SkillHistoryOperations"]
