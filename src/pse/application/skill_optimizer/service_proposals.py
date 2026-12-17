"""Reviewable proposals, preservation guarantees and atomic application."""

from __future__ import annotations

import re
from uuid import UUID

from pse.application.skill_architect.replacements import apply_skill_replacements
from pse.application.skill_manifest import (
    build_skill_manifest,
    parse_skill_manifest,
)
from pse.application.skill_optimizer.frontmatter import parse_frontmatter
from pse.application.skill_optimizer.ports import (
    OptimizerApplyResult,
)
from pse.application.skill_optimizer.quality import score_findings
from pse.application.skill_optimizer.service_base import SkillOptimizerBase
from pse.domain.errors import (
    PromptArtifactEditedError,
    PromptValidationError,
    SkillImportError,
)
from pse.domain.i18n import t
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
        files, _ = parse_skill_manifest(current.content)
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
            reasons.append(
                t(
                    "extra3.application.skill_optimizer.service_proposals.SkillProposalOperations._assess.001"
                )
            )
        if old_frontmatter.description != new_frontmatter.description:
            behavior = True
            reasons.append(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations._assess.001"
                )
            )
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
            reasons.append(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations._assess.002"
                )
            )
        for path, content in before.items():
            if path == "SKILL.md" or path not in after:
                continue
            old_lines = {line for line in content.splitlines() if _SAFETY.search(line)}
            new_lines = {line for line in after[path].splitlines() if _SAFETY.search(line)}
            if old_lines - new_lines:
                behavior = True
                reasons.append(
                    t(
                        "application.skill_optimizer.service_proposals.SkillProposalOperations._assess.003",
                        p1=path,
                    )
                )
        if finding.category is FindingCategory.SECURITY:
            behavior = True
            reasons.append(
                t(
                    "extra.application.skill_optimizer.service_proposals.SkillProposalOperations._assess.001"
                )
            )
        impact = finding.impact or (
            "Alto: " + "; ".join(reasons)
            if reasons
            else t(
                "extra4.application.skill_optimizer.service_proposals.SkillProposalOperations._assess.001"
            )
        )
        risk = finding.risk or (
            t("application.skill_optimizer.service_proposals.SkillProposalOperations._assess.004")
            if behavior
            else t(
                "extra.application.skill_optimizer.service_proposals.SkillProposalOperations._assess.002"
            )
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
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.decide_proposal.001"
                )
            )
        if proposal.status not in {ProposalStatus.PROPOSED, ProposalStatus.ACCEPTED}:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.decide_proposal.002"
                )
            )
        if accept and proposal.requires_confirmation and not confirm_high_impact:
            raise SkillImportError(
                "High-impact proposal requires explicit confirmation",
                user_message=(
                    t(
                        "application.skill_optimizer.service_proposals.SkillProposalOperations.decide_proposal.003"
                    )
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
                    t(
                        "application.skill_optimizer.service_proposals.SkillProposalOperations.decide_all.001"
                    )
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
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.preview_apply.001"
                )
            )
        current = await self._current(generation)
        files, _ = parse_skill_manifest(current.content)
        generation = generation.model_copy(update={"files": files})
        accepted = [
            proposal
            for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
            if proposal.status is ProposalStatus.ACCEPTED
        ]
        if not accepted:
            raise SkillImportError(
                t(
                    "extra.application.skill_optimizer.service_proposals.SkillProposalOperations.preview_apply.001"
                )
            )
        for proposal in accepted:
            if proposal.requires_confirmation and not proposal.decision_confirmed:
                raise SkillImportError(
                    "A high-impact proposal was not explicitly confirmed",
                    user_message=(
                        t(
                            "application.skill_optimizer.service_proposals.SkillProposalOperations.preview_apply.002"
                        )
                    ),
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
                        t(
                            "application.skill_optimizer.service_proposals.SkillProposalOperations.preview_apply.003"
                        )
                    ),
                )
        self._ensure_no_overlap(accepted)
        try:
            files, sections = apply_skill_replacements(generation, accepted)
        except Exception as error:
            raise SkillImportError(
                f"Could not apply proposals: {type(error).__name__}",
                user_message=t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.preview_apply.004"
                ),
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
                            t(
                                "extra.application.skill_optimizer.service_proposals.SkillProposalOperations._ensure_no_overlap.001"
                            )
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
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.001"
                )
            )
        artifact_id = generation.artifact_id
        current = await self._current(generation)
        files, _ = parse_skill_manifest(current.content)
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
                raise SkillImportError(
                    t(
                        "extra3.application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.001"
                    )
                )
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
                    t(
                        "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.002"
                    )
                ),
            )
        for proposal in accepted:
            if proposal.requires_confirmation and not proposal.decision_confirmed:
                raise SkillImportError(
                    "Unconfirmed high-impact proposal",
                    user_message=t(
                        "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.003"
                    ),
                )
        iterations = await self._skill_repos.iterations.list_for_generation(generation.id)
        if len(iterations) >= self._config.max_optimization_iterations:
            raise SkillImportError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.004"
                )
            )
        manifest = build_skill_manifest(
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
                note=t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.005"
                ),
            )
        except Exception as error:
            await self._skill_repos.iterations.update(
                iteration.model_copy(
                    update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                )
            )
            raise PromptArtifactEditedError(
                t(
                    "application.skill_optimizer.service_proposals.SkillProposalOperations.apply_accepted.006"
                )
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
