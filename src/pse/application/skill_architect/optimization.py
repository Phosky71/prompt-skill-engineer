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
    _sha256,
)
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptValidationError,
)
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
    SkillFileKind,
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
            raise PromptValidationError("La skill no tiene manifiesto")
        await self._current(generation.artifact_id, generation)
        accepted = [
            proposal
            for proposal in await self._repos.proposals.list_for_generation(generation.id)
            if proposal.status is ProposalStatus.ACCEPTED
            and (proposal_ids is None or proposal.id in proposal_ids)
        ]
        if not accepted:
            raise PromptValidationError("No hay propuestas aceptadas para aplicar")
        iterations = await self._repos.iterations.list_for_generation(generation.id)
        if len(iterations) >= self._config.max_optimization_iterations:
            raise PromptValidationError("Se alcanzó el límite de iteraciones de skill")
        files, sections = self._apply_replacements(generation, accepted)
        manifest = self._manifest(
            generation.skill_id, generation.name, generation.description, files
        )
        iteration = PromptIteration(
            generation_id=generation.id,
            number=max((item.number for item in iterations), default=0) + 1,
            proposal_ids=tuple(proposal.id for proposal in accepted),
            expected_content_hash=_sha256(manifest),
        )
        await self._repos.iterations.add(iteration)
        try:
            version = await self._artifact_store.save_version(
                generation.artifact_id,
                manifest,
                author="PSE",
                origin=self._origin(),
                note="Optimización de skill: "
                + ", ".join(str(proposal.id) for proposal in accepted),
            )
        except ArtifactIntegrityError as error:
            await self._repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptArtifactEditedError(
                "El manifiesto de la skill fue editado fuera de la aplicación"
            ) from error
        except Exception as error:
            await self._repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptValidationError(
                "No se pudo guardar la nueva versión de la skill"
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
        files = {file.path: file for file in generation.files}
        sections = {section.key: section for section in generation.sections}
        for proposal in proposals:
            if proposal.section in sections:
                content = sections[proposal.section].content
                count = content.count(proposal.original_text)
                if count == 0:
                    raise PromptValidationError("Propuesta obsoleta: el texto original cambió")
                if count > 1:
                    raise PromptValidationError("Propuesta ambigua: el texto aparece varias veces")
                sections[proposal.section] = sections[proposal.section].model_copy(
                    update={
                        "content": content.replace(
                            proposal.original_text, proposal.proposed_text, 1
                        )
                    }
                )
            elif proposal.section in files:
                file = files[proposal.section]
                if file.content.count(proposal.original_text) != 1:
                    raise PromptValidationError("Propuesta obsoleta o ambigua en recurso")
                files[proposal.section] = file.model_copy(
                    update={
                        "content": file.content.replace(
                            proposal.original_text, proposal.proposed_text, 1
                        )
                    }
                )
            else:
                raise PromptValidationError("Propuesta con destino inexistente")
        rendered = self._render_skill_markdown(
            generation.name, generation.description, tuple(sections.values())
        )
        files["SKILL.md"] = SkillFile(
            path="SKILL.md",
            content=rendered,
            sha256=_sha256(rendered),
            kind=SkillFileKind.DOCUMENT,
        )
        files = {
            path: file.model_copy(update={"sha256": _sha256(file.content)})
            for path, file in files.items()
        }
        updated_sections = parse_skill_sections(rendered)
        return tuple(files.values()), tuple(
            section.model_copy(
                update={"content": updated_sections.get(section.key, section.content)}
            )
            for section in sections.values()
        )

    async def adopt_manual_edit(self, session_id: UUID) -> SkillWorkspace:
        generation = await self._repos.generations.latest_for_session(session_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError("No hay una skill generada que adoptar")
        try:
            version = await self._artifact_store.adopt_external_changes(
                generation.artifact_id,
                author="user",
                note="Edición manual del manifiesto adoptada.",
            )
        except Exception as error:
            raise PromptValidationError("No se pudo adoptar la edición manual") from error
        files, payload = self._parse_manifest(version.content)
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
            raise PromptValidationError("No hay una skill generada para exportar")
        current = await self._current(generation.artifact_id, generation)
        files, _ = self._parse_manifest(current.content)
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        if target.is_symlink():
            raise PromptValidationError("La ruta de exportación no puede ser un symlink")
        if target.exists() and not target.is_dir():
            raise PromptValidationError("La ruta de exportación debe ser un directorio")
        if target.exists() and not overwrite:
            raise PromptValidationError("El directorio de destino ya existe")
        parent = target.parent
        if not parent.is_dir():
            raise PromptValidationError("El directorio padre no existe")
        temp_root = Path(tempfile.mkdtemp(prefix=".pse-skill-", dir=parent))
        backup: Path | None = None
        try:
            for file in files:
                path = temp_root / file.path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(file.content, encoding="utf-8", newline="\n")
                if not path.resolve().is_relative_to(temp_root.resolve()):
                    raise PromptValidationError("Ruta de recurso fuera del destino")
                if _sha256(path.read_text(encoding="utf-8")) != file.sha256:
                    raise PromptValidationError("Hash de archivo exportado no coincide")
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
