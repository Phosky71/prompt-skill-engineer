"""Reviewable proposals, preservation guarantees and atomic application."""

from __future__ import annotations

import difflib
import re
from uuid import UUID

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_architect.replacements import apply_skill_replacements
from pse.application.skill_optimizer.frontmatter import parse_frontmatter
from pse.application.skill_optimizer.ports import (
    OptimizerApplyResult,
    OptimizerWorkspace,
)
from pse.application.skill_optimizer.quality import score_findings
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import (
    PromptArtifactEditedError,
    PromptValidationError,
    SkillImportError,
)
from pse.domain.models import Provenance, utc_now
from pse.domain.prompt import (
    FindingCategory,
    IterationStatus,
    PromptFinding,
    PromptIteration,
    PromptProposal,
    ProposalStatus,
)
from pse.domain.skill import SkillFile, SkillGeneration
from pse.domain.skill_optimizer import (
    SkillOptimizationPreview,
    SkillVersionComparison,
)

_SAFETY = re.compile(
    r"\b(no\s+(ejecutes|modifiques|borres|reveles|omit|ignores)|"
    r"nunca\s+(ejecutes|modifiques|borres|reveles)|prohibido|"
    r"do\s+not\s+(execute|modify|delete|reveal|ignore)|never\s+(execute|modify|delete|reveal))\b",
    re.IGNORECASE,
)


class SkillProposalOperations(SkillOptimizerBase):
    """Create, approve and apply changes without weakening protections."""

    async def create_proposals(self, review_id: UUID) -> tuple[PromptProposal, ...]:
        review = await self._skill_repos.reviews.get(review_id)
        if review is None:
            raise SkillImportError("The analysis report does not exist")
        generation = await self._skill_repos.generations.get(review.generation_id)
        if generation is None:
            raise SkillImportError("The imported generation does not exist")
        current = await self._current(generation)
        files, _ = self._skill_service._parse_manifest(current.content)
        generation = generation.model_copy(update={"files": files})
        existing = await self._skill_repos.proposals.list_for_report(review.id)
        known = {
            (proposal.section, proposal.original_text, proposal.proposed_text)
            for proposal in existing
        }
        created: list[PromptProposal] = []
        for finding in review.findings:
            if finding.proposed_text is None:
                continue
            target = self._target_for(generation, finding.section, finding.file_path)
            if target is None:
                continue
            proposal = PromptProposal(
                generation_id=generation.id,
                report_id=review.id,
                finding_ids=(finding.id,),
                section=target,
                original_text=finding.excerpt,
                proposed_text=finding.proposed_text,
                justification=finding.justification,
                category=finding.category,
                impact=finding.impact,
                risk=finding.risk,
                behavior_change=finding.behavior_change,
                base_content_hash=generation.content_hash,
            )
            if (proposal.section, proposal.original_text, proposal.proposed_text) in known:
                continue
            try:
                after_files, _ = apply_skill_replacements(generation, [proposal])
            except PromptValidationError:
                continue
            flagged, behavior, impact, risk = self._assess(generation, after_files, finding)
            proposal = proposal.model_copy(
                update={
                    "requires_confirmation": flagged or behavior,
                    "behavior_change": behavior,
                    "impact": impact,
                    "risk": risk,
                }
            )
            await self._skill_repos.proposals.add(proposal)
            known.add((proposal.section, proposal.original_text, proposal.proposed_text))
            created.append(proposal)
        return tuple(created)

    def _target_for(self, generation: SkillGeneration, section: str, file_path: str) -> str | None:
        contents = {file.path for file in generation.files}
        section_keys = {item.key for item in generation.sections}
        if section in contents:
            return section
        if section in section_keys:
            return section
        if file_path in contents:
            return file_path
        return None

    def _assess(
        self,
        generation: SkillGeneration,
        after_files: tuple[SkillFile, ...],
        finding: PromptFinding,
    ) -> tuple[bool, bool, str, str]:
        before = {file.path: file.content for file in generation.files}
        after = {file.path: file.content for file in after_files}
        behavior = finding.behavior_change
        reasons: list[str] = []
        before_skill = before.get("SKILL.md", "")
        after_skill = after.get("SKILL.md", "")
        old_frontmatter = parse_frontmatter(before_skill)
        new_frontmatter = parse_frontmatter(after_skill)
        if old_frontmatter.name and old_frontmatter.name != new_frontmatter.name:
            behavior = True
            reasons.append("cambia el nombre visible")
        if old_frontmatter.description != new_frontmatter.description:
            behavior = True
            reasons.append("cambia la descripción de activación")
        old_safety = {
            line.strip()
            for line in before_skill.splitlines()
            if _SAFETY.search(line) and line.strip()
        }
        new_safety = {
            line.strip()
            for line in after_skill.splitlines()
            if _SAFETY.search(line) and line.strip()
        }
        if old_safety - new_safety:
            behavior = True
            reasons.append("elimina o debilita una restricción de seguridad")
        for path, content in before.items():
            if path == "SKILL.md" or path not in after:
                continue
            old_lines = {line for line in content.splitlines() if _SAFETY.search(line)}
            new_lines = {line for line in after[path].splitlines() if _SAFETY.search(line)}
            if old_lines - new_lines:
                behavior = True
                reasons.append(f"debilita una restricción en {path}")
        if finding.category is FindingCategory.SECURITY:
            behavior = True
            reasons.append("propuesta originada por un riesgo de seguridad")
        impact = finding.impact or (
            "Alto: " + "; ".join(reasons)
            if reasons
            else "Medio: modifica instrucciones existentes."
        )
        risk = finding.risk or (
            "Cambio de comportamiento que requiere revisión explícita."
            if behavior
            else "Riesgo bajo si se revisa el diff."
        )
        return (
            behavior or bool(finding.category is FindingCategory.SECURITY),
            behavior,
            impact,
            risk,
        )

    async def decide_proposal(
        self,
        proposal_id: UUID,
        *,
        accept: bool,
        confirm_high_impact: bool = False,
    ) -> PromptProposal:
        proposal = await self._skill_repos.proposals.get(proposal_id)
        if proposal is None:
            raise SkillImportError("La propuesta de optimización no existe")
        if proposal.status not in {ProposalStatus.PROPOSED, ProposalStatus.ACCEPTED}:
            raise SkillImportError("La propuesta ya no admite decisión")
        if accept and proposal.requires_confirmation and not confirm_high_impact:
            raise SkillImportError(
                "High-impact proposal requires explicit confirmation",
                user_message=(
                    "La propuesta cambia comportamiento o seguridad. "
                    "Pulsa Ctrl+G para confirmarla explícitamente."
                ),
            )
        updated = proposal.model_copy(
            update={
                "status": ProposalStatus.ACCEPTED if accept else ProposalStatus.REJECTED,
                "decision_confirmed": (
                    confirm_high_impact if accept else proposal.decision_confirmed
                ),
                "updated_at": utc_now(),
            }
        )
        await self._skill_repos.proposals.update(updated)
        return updated

    async def decide_all(
        self,
        review_id: UUID,
        *,
        accept: bool,
        confirm_high_impact: bool = False,
    ) -> tuple[PromptProposal, ...]:
        proposals = await self._skill_repos.proposals.list_for_report(review_id)
        pending = [item for item in proposals if item.status is ProposalStatus.PROPOSED]
        if (
            accept
            and any(item.requires_confirmation for item in pending)
            and not (confirm_high_impact)
        ):
            raise SkillImportError(
                "Some proposals require explicit confirmation",
                user_message=(
                    "Hay propuestas de alto impacto. Confírmalas individualmente con Ctrl+G."
                ),
            )
        return tuple(
            [
                await self.decide_proposal(
                    proposal.id,
                    accept=accept,
                    confirm_high_impact=confirm_high_impact,
                )
                for proposal in pending
            ]
        )

    async def preview_apply(self, generation_id: UUID) -> SkillOptimizationPreview:
        generation = await self._skill_repos.generations.get(generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError("La skill importada no tiene manifiesto")
        current = await self._current(generation)
        files, _ = self._skill_service._parse_manifest(current.content)
        generation = generation.model_copy(update={"files": files})
        accepted = [
            proposal
            for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
            if proposal.status is ProposalStatus.ACCEPTED
        ]
        if not accepted:
            raise SkillImportError("No hay propuestas aceptadas para aplicar")
        for proposal in accepted:
            if proposal.requires_confirmation and not proposal.decision_confirmed:
                raise SkillImportError(
                    "A high-impact proposal was not explicitly confirmed",
                    user_message=("Hay una propuesta de alto impacto sin confirmación explícita."),
                )
            if (
                proposal.base_content_hash is not None
                and generation.content_hash is not None
                and proposal.base_content_hash != generation.content_hash
            ):
                await self._skill_repos.proposals.update(
                    proposal.model_copy(
                        update={"status": ProposalStatus.OBSOLETE, "updated_at": utc_now()}
                    )
                )
                raise SkillImportError(
                    "A proposal was created against an older version",
                    user_message=(
                        "Una propuesta quedó obsoleta porque la skill cambió. "
                        "Ejecuta de nuevo la revisión."
                    ),
                )
        self._ensure_no_overlap(accepted)
        try:
            files, sections = apply_skill_replacements(generation, accepted)
        except Exception as error:
            raise SkillImportError(
                f"Could not apply proposals: {type(error).__name__}",
                user_message="Una propuesta quedó obsoleta o es ambigua.",
            ) from error
        updated = generation.model_copy(update={"files": files, "sections": sections})
        current_findings = self._lint(generation)
        proposed_findings = self._lint(updated)
        current_score = score_findings(current_findings)
        proposed_score = score_findings(proposed_findings)
        high_impact = tuple(proposal.id for proposal in accepted if proposal.requires_confirmation)
        return SkillOptimizationPreview(
            generation_id=generation.id,
            files=files,
            sections=sections,
            findings=proposed_findings,
            current_score=current_score,
            proposed_score=proposed_score,
            regression=proposed_score > current_score,
            high_impact_proposal_ids=high_impact,
        )

    @staticmethod
    def _ensure_no_overlap(proposals: list[PromptProposal]) -> None:
        for index, first in enumerate(proposals):
            for second in proposals[index + 1 :]:
                if first.section != second.section:
                    continue
                if (
                    first.original_text in second.original_text
                    or second.original_text in first.original_text
                ):
                    raise SkillImportError(
                        "Overlapping proposals target the same text",
                        user_message=(
                            "Dos propuestas aceptadas se solapan; rechaza una antes de aplicar."
                        ),
                    )

    async def apply_accepted(
        self,
        generation_id: UUID,
        *,
        confirm_regression: bool = False,
        proposal_ids: tuple[UUID, ...] | None = None,
    ) -> OptimizerApplyResult:
        generation = await self._skill_repos.generations.get(generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError("La skill importada no tiene manifiesto")
        artifact_id = generation.artifact_id
        current = await self._current(generation)
        files, _ = self._skill_service._parse_manifest(current.content)
        generation = generation.model_copy(update={"files": files})
        preview = await self.preview_apply(generation.id)
        if proposal_ids is not None:
            selected = set(proposal_ids)
            accepted = [
                proposal
                for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
                if proposal.status is ProposalStatus.ACCEPTED and proposal.id in selected
            ]
            if not accepted:
                raise SkillImportError("No hay propuestas aceptadas seleccionadas")
            try:
                files, sections = apply_skill_replacements(generation, accepted)
            except Exception as error:
                raise SkillImportError("A selected proposal is obsolete or ambiguous") from error
            updated = generation.model_copy(update={"files": files, "sections": sections})
            preview = SkillOptimizationPreview(
                generation_id=generation.id,
                files=files,
                sections=sections,
                findings=self._lint(updated),
                current_score=score_findings(self._lint(generation)),
                proposed_score=score_findings(self._lint(updated)),
                high_impact_proposal_ids=tuple(
                    proposal.id for proposal in accepted if proposal.requires_confirmation
                ),
            )
            preview = preview.model_copy(
                update={"regression": preview.proposed_score > preview.current_score}
            )
        else:
            accepted = [
                proposal
                for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
                if proposal.status is ProposalStatus.ACCEPTED
            ]
        if preview.regression and not confirm_regression:
            raise SkillImportError(
                "Revalidation would worsen the skill",
                user_message=(
                    "La revalidación detecta más problemas que antes. "
                    "Pulsa Ctrl+Shift+S para confirmar y aplicar igualmente."
                ),
            )
        for proposal in accepted:
            if proposal.requires_confirmation and not proposal.decision_confirmed:
                raise SkillImportError(
                    "Unconfirmed high-impact proposal",
                    user_message="Confirma las propuestas de alto impacto antes de aplicar.",
                )
        iterations = await self._skill_repos.iterations.list_for_generation(generation.id)
        if len(iterations) >= self._config.max_optimization_iterations:
            raise SkillImportError("Se alcanzó el límite de iteraciones")
        manifest = self._skill_service._manifest(
            generation.skill_id, generation.name, generation.description, preview.files
        )
        iteration = PromptIteration(
            generation_id=generation.id,
            number=max((item.number for item in iterations), default=0) + 1,
            proposal_ids=tuple(proposal.id for proposal in accepted),
            expected_content_hash=self._hash(manifest),
        )
        await self._skill_repos.iterations.add(iteration)
        try:
            version = await self._artifact_store.save_version(
                artifact_id,
                manifest,
                author="PSE",
                origin=Provenance.MODEL,
                note="Optimización de skill importada.",
            )
        except Exception as error:
            await self._skill_repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptArtifactEditedError(
                "No se pudo guardar la nueva versión importada"
            ) from error
        updated_generation = generation.model_copy(
            update={
                "files": self._masked_files(preview.files),
                "sections": self._masked_sections(preview.sections),
                "artifact_version": version.version_number,
                "content_hash": version.content_hash,
                "updated_at": utc_now(),
            }
        )
        async with self._transactions.transaction():
            await self._skill_repos.generations.update(updated_generation)
            for proposal in accepted:
                await self._skill_repos.proposals.update(
                    proposal.model_copy(
                        update={"status": ProposalStatus.APPLIED, "updated_at": utc_now()}
                    )
                )
            await self._skill_repos.iterations.update(
                iteration.model_copy(
                    update={
                        "status": IterationStatus.APPLIED,
                        "applied_version": version.version_number,
                        "updated_at": utc_now(),
                    }
                )
            )
        review = await self._skill_service._save_review(updated_generation, preview.findings)
        return OptimizerApplyResult(
            workspace=await self.workspace(updated_generation.session_id),
            applied_version=version.version_number,
            applied_proposals=tuple(accepted),
            review=review,
        )

    async def compare_with_original(self, session_id: UUID) -> SkillVersionComparison:
        context = await self._context(session_id)
        artifact_id = context.generation.artifact_id
        if artifact_id is None:
            raise SkillImportError("The imported artifact is missing")
        original = await self._artifact_store.read_version(artifact_id, 1)
        before, before_payload = self._skill_service._parse_manifest(original.content)
        after, after_payload = self._skill_service._parse_manifest(context.current.content)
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
            raise SkillImportError("La skill importada no tiene manifiesto")
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError("La generación importada está incompleta")
        try:
            version = await self._artifact_store.adopt_external_changes(
                generation.artifact_id,
                author="user",
                note="Edición manual de la skill importada adoptada.",
            )
        except Exception as error:
            raise SkillImportError(
                "No se pudo adoptar la edición manual",
                user_message="No se pudo adoptar la edición manual del manifiesto.",
            ) from error
        files, payload = self._skill_service._parse_manifest(version.content)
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


__all__ = ["SkillProposalOperations"]
