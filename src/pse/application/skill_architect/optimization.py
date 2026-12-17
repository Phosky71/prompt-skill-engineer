"""Skill proposal application, manual adoption and export."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_architect.ports import (
    SkillOptimizationResult,
    SkillWorkspace,
)
from pse.application.skill_architect.service_base import (
    SkillServiceBase,
)
from pse.application.skill_manifest import (
    build_skill_manifest,
    parse_skill_manifest,
    sha256_text,
)
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptValidationError,
)
from pse.domain.i18n import t
from pse.domain.models import (
    utc_now,
)
from pse.domain.paths import ArtifactPath
from pse.domain.prompt import (
    IterationStatus,
    PromptIteration,
    PromptProposal,
    ProposalStatus,
)
from pse.domain.skill import (
    SkillExportResult,
    SkillFile,
    SkillGeneration,
    SkillSection,
)

_ARTIFACT_PATH = TypeAdapter(ArtifactPath)


class SkillOptimizationOperations(SkillServiceBase):
    """Skill proposal application, manual adoption and export."""

    async def apply_accepted(
        self, generation_id: UUID, *, proposal_ids: tuple[UUID, ...] | None = None
    ) -> SkillOptimizationResult:
        generation = await self._repos.generations.get(generation_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.001"
                )
            )
        await self._current(generation.artifact_id, generation)
        accepted = [
            proposal
            for proposal in await self._repos.proposals.list_for_generation(generation.id)
            if proposal.status is ProposalStatus.ACCEPTED
            and (proposal_ids is None or proposal.id in proposal_ids)
        ]
        if not accepted:
            raise PromptValidationError(
                t(
                    "extra.application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.001"
                )
            )
        iterations = await self._repos.iterations.list_for_generation(generation.id)
        if len(iterations) >= self._config.max_optimization_iterations:
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.002"
                )
            )
        files, sections = self._apply_replacements(generation, accepted)
        manifest = build_skill_manifest(
            generation.skill_id, generation.name, generation.description, files
        )
        iteration = PromptIteration(
            generation_id=generation.id,
            number=max((item.number for item in iterations), default=0) + 1,
            proposal_ids=tuple(proposal.id for proposal in accepted),
            expected_content_hash=sha256_text(manifest),
        )
        await self._repos.iterations.add(iteration)
        try:
            version = await self._artifact_store.save_version(
                generation.artifact_id,
                manifest,
                author="PSE",
                origin=self._origin(),
                note=t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.003"
                )
                + ", ".join(str(proposal.id) for proposal in accepted),
            )
        except ArtifactIntegrityError as error:
            await self._repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptArtifactEditedError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.004"
                )
            ) from error
        except Exception as error:
            await self._repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.apply_accepted.005"
                )
            ) from error
        updated = generation.model_copy(
            update={
                "files": files,
                "sections": sections,
                "artifact_version": version.version_number,
                "content_hash": version.content_hash,
                "updated_at": utc_now(),
            }
        )
        await self._repos.generations.update(updated)
        async with self._transactions.transaction():
            for proposal in accepted:
                await self._repos.proposals.update(
                    proposal.model_copy(
                        update={"status": ProposalStatus.APPLIED, "updated_at": utc_now()}
                    )
                )
            await self._repos.iterations.update(
                iteration.model_copy(
                    update={
                        "status": IterationStatus.APPLIED,
                        "applied_version": version.version_number,
                        "updated_at": utc_now(),
                    }
                )
            )
        review = await self._save_review(
            updated, self._lint(updated, await self._state(generation.session_id))
        )
        return SkillOptimizationResult(
            workspace=await self.workspace(generation.session_id),
            applied_version=version.version_number,
            applied_proposals=tuple(accepted),
            review=review,
        )

    def _apply_replacements(
        self, generation: SkillGeneration, proposals: list[PromptProposal]
    ) -> tuple[tuple[SkillFile, ...], tuple[SkillSection, ...]]:
        from pse.application.skill_architect.replacements import (
            apply_skill_replacements,
        )

        return apply_skill_replacements(generation, proposals)

    async def adopt_manual_edit(self, session_id: UUID) -> SkillWorkspace:
        generation = await self._repos.generations.latest_for_session(session_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "extra.application.skill_architect.optimization.SkillOptimizationOperations.adopt_manual_edit.001"
                )
            )
        try:
            version = await self._artifact_store.adopt_external_changes(
                generation.artifact_id,
                author="user",
                note=t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.adopt_manual_edit.001"
                ),
            )
        except Exception as error:
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.adopt_manual_edit.002"
                )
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
                "files": files,
                "sections": sections,
                "name": str(payload["name"]),
                "description": str(payload["description"]),
                "skill_id": str(payload["skill_id"]),
                "artifact_version": version.version.version_number,
                "content_hash": version.version.content_hash,
                "updated_at": utc_now(),
            }
        )
        await self._repos.generations.update(updated)
        return await self.workspace(session_id)

    # ------------------------------------------------------------------ export

    async def export_skill(
        self,
        session_id: UUID,
        destination: str | Path,
        *,
        overwrite: bool = False,
    ) -> SkillExportResult:
        generation = await self._repos.generations.latest_for_session(session_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "extra.application.skill_architect.optimization.SkillOptimizationOperations.export_skill.001"
                )
            )
        current = await self._current(generation.artifact_id, generation)
        files, _ = parse_skill_manifest(current.content)
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        if target.is_symlink():
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.export_skill.001"
                )
            )
        if target.exists() and not target.is_dir():
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.export_skill.002"
                )
            )
        if target.exists() and not overwrite:
            raise PromptValidationError(
                t(
                    "application.skill_architect.optimization.SkillOptimizationOperations.export_skill.003"
                )
            )
        parent = target.parent
        if not parent.is_dir():
            raise PromptValidationError(
                t(
                    "extra.application.skill_architect.optimization.SkillOptimizationOperations.export_skill.002"
                )
            )
        temp_root = Path(tempfile.mkdtemp(prefix=".pse-skill-", dir=parent))
        backup: Path | None = None
        try:
            for file in files:
                path = temp_root / file.path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(file.content.encode("utf-8"))
                if not path.resolve().is_relative_to(temp_root.resolve()):
                    raise PromptValidationError(
                        t(
                            "application.skill_architect.optimization.SkillOptimizationOperations.export_skill.004"
                        )
                    )
                if sha256_text(path.read_bytes().decode("utf-8")) != file.sha256:
                    raise PromptValidationError(
                        t(
                            "extra.application.skill_architect.optimization.SkillOptimizationOperations.export_skill.003"
                        )
                    )
            if target.exists():
                backup = parent / f".pse-skill-backup-{uuid4().hex}"
                target.rename(backup)
            temp_root.rename(target)
        except Exception:
            if backup is not None and backup.exists() and not target.exists():
                backup.rename(target)
            shutil.rmtree(temp_root, ignore_errors=True)
            raise
        finally:
            if backup is not None and backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
        return SkillExportResult(
            skill_id=generation.skill_id,
            destination=str(target),
            files_written=len(files),
            manifest_hash=current.version.content_hash,
        )

    # ------------------------------------------------------------- persistence
