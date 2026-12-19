"""Skill review, AI findings and proposal decisions."""

from __future__ import annotations

import json
from string import Template
from uuid import UUID, uuid4

from pydantic import TypeAdapter, ValidationError

from pse.application.prompt_generation.schemas import PromptReviewOutput
from pse.application.skill_architect.config import (
    required_skill_sections,
)
from pse.application.skill_architect.service_base import (
    SkillServiceBase,
)
from pse.application.skill_manifest import (
    canonical_json,
)
from pse.domain.errors import (
    PromptModelError,
    PromptValidationError,
)
from pse.domain.i18n import t
from pse.domain.models import (
    SpecificationState,
    utc_now,
)
from pse.domain.paths import ArtifactPath
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
    PromptProposal,
    PromptReview,
    ProposalStatus,
)
from pse.domain.skill import (
    SkillGeneration,
    SkillGenerationStatus,
)

_ARTIFACT_PATH = TypeAdapter(ArtifactPath)


class SkillReviewOperations(SkillServiceBase):
    """Skill review, AI findings and proposal decisions."""

    async def review(self, generation_id: UUID, *, include_ai: bool = True) -> PromptReview:
        generation = await self._repos.generations.get(generation_id)
        if generation is None or generation.status is not SkillGenerationStatus.GENERATED:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.review.001")
            )
        if generation.artifact_id is None:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.review.002")
            )
        current = await self._current(generation.artifact_id, generation)
        state = await self._state(generation.session_id)
        findings = list(self._lint(generation, state))
        if include_ai:
            findings.extend(await self._ai_review(generation, current.content, state))
        return await self._save_review(generation, tuple(findings))

    async def _ai_review(
        self, generation: SkillGeneration, manifest: str, state: SpecificationState
    ) -> tuple[PromptFinding, ...]:
        schema = json.dumps(PromptReviewOutput.model_json_schema(), ensure_ascii=False)
        system = Template(self._templates.review_system).safe_substitute(schema=schema)
        files = [
            {
                "path": file.path,
                "content": file.content,
                "sha256": file.sha256,
            }
            for file in generation.files
        ]
        feedback = ""
        last_error = ""
        for _ in range(self._config.max_repair_attempts + 1):
            user = Template(self._templates.review_user).safe_substitute(
                specification=self._escape(canonical_json(state.model_dump(mode="json"))),
                files=self._escape(json.dumps(files, ensure_ascii=False)),
                required_sections=json.dumps(required_skill_sections(state), ensure_ascii=False),
                repair_note=(
                    "\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
                    f"{self._escape(feedback)}"
                    if feedback
                    else ""
                ),
            )
            response = await self._call_model(
                system,
                user,
                session_id=generation.session_id,
                purpose="skill_review",
            )
            try:
                output = PromptReviewOutput.model_validate_json(response.content)
                findings, discarded = self._validate_ai_findings(output, generation)
                if discarded:
                    findings = findings + (
                        PromptFinding(
                            report_id=findings[0].report_id if findings else uuid4(),
                            source=FindingSource.AI,
                            category=FindingCategory.STRUCTURE,
                            severity=FindingSeverity.INFO,
                            section="",
                            excerpt="",
                            justification=(
                                t(
                                    "application.skill_architect.review.SkillReviewOperations._ai_review.001",
                                    p1=discarded,
                                )
                            ),
                        ),
                    )
                return findings
            except (ValidationError, ValueError, PromptValidationError) as error:
                last_error = self._feedback(error)
                feedback = last_error
        raise PromptModelError(f"Skill review output failed validation: {last_error[:500]}")

    def _validate_ai_findings(
        self, output: PromptReviewOutput, generation: SkillGeneration
    ) -> tuple[tuple[PromptFinding, ...], int]:
        targets = {section.key: section.content for section in generation.sections}
        targets.update({file.path: file.content for file in generation.files})
        report_id = uuid4()
        findings: list[PromptFinding] = []
        discarded = 0
        for draft in output.findings:
            content = targets.get(draft.section)
            if content is None or draft.excerpt not in content:
                discarded += 1
                continue
            proposed = draft.proposed_text
            if proposed is not None and proposed.strip() == draft.excerpt.strip():
                proposed = None
            findings.append(
                PromptFinding(
                    report_id=report_id,
                    source=FindingSource.AI,
                    category=draft.category,
                    severity=draft.severity,
                    section=draft.section[:80],
                    excerpt=draft.excerpt,
                    justification=draft.justification,
                    proposed_text=proposed,
                )
            )
        return tuple(findings), discarded

    async def create_proposals(self, review_id: UUID) -> tuple[PromptProposal, ...]:
        review = await self._repos.reviews.get(review_id)
        if review is None:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.create_proposals.001")
            )
        generation = await self._repos.generations.get(review.generation_id)
        if generation is None:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.create_proposals.002")
            )
        targets = {section.key: section.content for section in generation.sections}
        targets.update({file.path: file.content for file in generation.files})
        existing = await self._repos.proposals.list_for_report(review.id)
        known = {
            (proposal.section, proposal.original_text, proposal.proposed_text)
            for proposal in existing
        }
        created: list[PromptProposal] = []
        for finding in review.findings:
            if finding.source is not FindingSource.AI or finding.proposed_text is None:
                continue
            content = targets.get(finding.section)
            if content is None or content.count(finding.excerpt) != 1:
                continue
            key = (finding.section, finding.excerpt, finding.proposed_text)
            if key in known:
                continue
            known.add(key)
            proposal = PromptProposal(
                generation_id=generation.id,
                report_id=review.id,
                finding_ids=(finding.id,),
                section=finding.section,
                original_text=finding.excerpt,
                proposed_text=finding.proposed_text,
                justification=finding.justification,
            )
            await self._repos.proposals.add(proposal)
            created.append(proposal)
        return tuple(created)

    async def decide_proposal(self, proposal_id: UUID, *, accept: bool) -> PromptProposal:
        proposal = await self._repos.proposals.get(proposal_id)
        if proposal is None:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.decide_proposal.001")
            )
        if proposal.status not in {ProposalStatus.PROPOSED, ProposalStatus.ACCEPTED}:
            raise PromptValidationError(
                t("application.skill_architect.review.SkillReviewOperations.decide_proposal.002")
            )
        updated = proposal.model_copy(
            update={
                "status": ProposalStatus.ACCEPTED if accept else ProposalStatus.REJECTED,
                "updated_at": utc_now(),
            }
        )
        await self._repos.proposals.update(updated)
        return updated

    async def decide_all(self, review_id: UUID, *, accept: bool) -> tuple[PromptProposal, ...]:
        proposals = await self._repos.proposals.list_for_report(review_id)
        return tuple(
            [
                await self.decide_proposal(proposal.id, accept=accept)
                for proposal in proposals
                if proposal.status is ProposalStatus.PROPOSED
            ]
        )
