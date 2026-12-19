"""Prompt review, revisable optimizations, manual edits and export."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from string import Template
from uuid import UUID

from pydantic import ValidationError

from pse.application.prompt_generation.config import PROMPT_SECTIONS
from pse.application.prompt_generation.models import (
    PromptOptimizationResult,
    PromptWorkspace,
)
from pse.application.prompt_generation.rendering import (
    ParsedSection,
    parse_sections,
    replace_in_section,
)
from pse.application.prompt_generation.schemas import PromptReviewOutput
from pse.application.prompt_generation.service_base import PromptServiceBase
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptModelError,
    PromptValidationError,
)
from pse.domain.i18n import t
from pse.domain.models import Provenance, SpecificationState, utc_now
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    IterationStatus,
    PromptExportResult,
    PromptFinding,
    PromptGeneration,
    PromptGenerationStatus,
    PromptIteration,
    PromptProposal,
    PromptReview,
    ProposalStatus,
)


class PromptOptimizationOperations(PromptServiceBase):
    """Review, propose, apply, recover and export prompt versions."""

    async def review(self, generation_id: UUID, *, include_ai: bool = True) -> PromptReview:
        generation = await self._prompt_repos.generations.get(generation_id)
        if generation is None or generation.status is not PromptGenerationStatus.GENERATED:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.review.001"
                )
            )
        if generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.review.002"
                )
            )
        current = await self._current(generation.artifact_id)
        if (
            generation.content_hash is not None
            and current.version.content_hash != generation.content_hash
        ):
            raise PromptArtifactEditedError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.review.003"
                )
            )
        context = await self._load_context(generation.session_id)
        findings = list(
            self._lint(generation=generation, content=current.content, state=context.state)
        )
        if include_ai:
            findings.extend(await self._ai_review(generation, current.content, context.state))
        return await self._save_review(generation, current.content, tuple(findings))

    async def _ai_review(
        self, generation: PromptGeneration, content: str, state: SpecificationState
    ) -> tuple[PromptFinding, ...]:
        schema = json.dumps(PromptReviewOutput.model_json_schema(), ensure_ascii=False)
        system = Template(self._templates.review_system).safe_substitute(schema=schema)
        parsed = {section.key: section for section in parse_sections(content, PROMPT_SECTIONS)}
        sections = [
            {
                "key": section.key,
                "title": section.title,
                "content": section.content,
                "item_ids": [str(item) for item in section.item_ids],
            }
            for section in generation.sections
        ]
        feedback = ""
        last_error = ""
        for _ in range(self._config.max_repair_attempts + 1):
            user = Template(self._templates.review_user).safe_substitute(
                specification=self._escape(
                    json.dumps(state.model_dump(mode="json"), ensure_ascii=False)
                ),
                sections=self._escape(json.dumps(sections, ensure_ascii=False)),
                required_sections=json.dumps(self._required_sections(state), ensure_ascii=False),
                repair_note=(
                    "\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
                    f"{self._escape(feedback)}"
                    if feedback
                    else ""
                ),
            )
            response = await self._call_model(
                system_prompt=system,
                user_prompt=user,
                session_id=generation.session_id,
                purpose="prompt_review",
            )
            try:
                output = PromptReviewOutput.model_validate_json(response.content)
                findings, discarded = self._validate_review_output(output, parsed, self._new_id())
                result = list(findings)
                if discarded:
                    result.append(
                        PromptFinding(
                            report_id=findings[0].report_id if findings else self._new_id(),
                            source=FindingSource.AI,
                            category=FindingCategory.STRUCTURE,
                            severity=FindingSeverity.INFO,
                            section="",
                            excerpt="",
                            justification=(
                                t(
                                    "extra3.application.prompt_generation.optimization.PromptOptimizationOperations._ai_review.001",
                                    p1=discarded,
                                )
                            ),
                        )
                    )
                return tuple(result)
            except (ValidationError, ValueError, PromptValidationError) as error:
                last_error = self._feedback(error)
                feedback = last_error
        raise PromptModelError(f"Prompt review output failed validation: {last_error[:500]}")

    def _validate_review_output(
        self,
        output: PromptReviewOutput,
        parsed: dict[str, ParsedSection],
        report_id: UUID,
    ) -> tuple[tuple[PromptFinding, ...], int]:
        findings: list[PromptFinding] = []
        discarded = 0
        for draft in output.findings:
            section = parsed.get(draft.section)
            if section is None or draft.excerpt not in section.content:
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
                    section=draft.section,
                    excerpt=draft.excerpt,
                    justification=draft.justification,
                    proposed_text=proposed,
                )
            )
        if findings:
            report_id = findings[0].report_id
            findings = [finding.model_copy(update={"report_id": report_id}) for finding in findings]
        return tuple(findings), discarded

    async def create_proposals(self, review_id: UUID) -> tuple[PromptProposal, ...]:
        review = await self._prompt_repos.reviews.get(review_id)
        if review is None:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.create_proposals.001"
                )
            )
        generation = await self._prompt_repos.generations.get(review.generation_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.create_proposals.002"
                )
            )
        current = await self._current(generation.artifact_id)
        parsed = {
            section.key: section for section in parse_sections(current.content, PROMPT_SECTIONS)
        }
        existing = await self._prompt_repos.proposals.list_for_report(review.id)
        known = {
            (proposal.section, proposal.original_text, proposal.proposed_text)
            for proposal in existing
        }
        created: list[PromptProposal] = []
        for finding in review.findings:
            if finding.source is not FindingSource.AI or finding.proposed_text is None:
                continue
            section = parsed.get(finding.section)
            if section is None or section.content.count(finding.excerpt) != 1:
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
            await self._prompt_repos.proposals.add(proposal)
            created.append(proposal)
        return tuple(created)

    async def decide_proposal(self, proposal_id: UUID, *, accept: bool) -> PromptProposal:
        proposal = await self._prompt_repos.proposals.get(proposal_id)
        if proposal is None:
            raise PromptValidationError(
                t(
                    "extra.application.prompt_generation.optimization.PromptOptimizationOperations.decide_proposal.001"
                )
            )
        if proposal.status not in {ProposalStatus.PROPOSED, ProposalStatus.ACCEPTED}:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.decide_proposal.001"
                )
            )
        updated = proposal.model_copy(
            update={
                "status": ProposalStatus.ACCEPTED if accept else ProposalStatus.REJECTED,
                "updated_at": utc_now(),
            }
        )
        await self._prompt_repos.proposals.update(updated)
        return updated

    async def decide_all(self, review_id: UUID, *, accept: bool) -> tuple[PromptProposal, ...]:
        proposals = await self._prompt_repos.proposals.list_for_report(review_id)
        changed: list[PromptProposal] = []
        for proposal in proposals:
            if proposal.status is ProposalStatus.PROPOSED:
                changed.append(await self.decide_proposal(proposal.id, accept=accept))
        return tuple(changed)

    async def apply_accepted(
        self, generation_id: UUID, *, proposal_ids: tuple[UUID, ...] | None = None
    ) -> PromptOptimizationResult:
        generation = await self._prompt_repos.generations.get(generation_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.001"
                )
            )
        current = await self._current(generation.artifact_id)
        if (
            generation.content_hash is not None
            and current.version.content_hash != generation.content_hash
        ):
            raise PromptArtifactEditedError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.002"
                )
            )
        accepted = [
            proposal
            for proposal in await self._prompt_repos.proposals.list_for_generation(generation.id)
            if proposal.status is ProposalStatus.ACCEPTED
            and (proposal_ids is None or proposal.id in proposal_ids)
        ]
        if not accepted:
            raise PromptValidationError(
                t(
                    "extra.application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.001"
                )
            )
        iterations = await self._prompt_repos.iterations.list_for_generation(generation.id)
        if len(iterations) >= self._config.max_optimization_iterations:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.003"
                )
            )
        new_content = self._apply_replacements(current.content, accepted)
        expected_hash = self._content_hash(new_content)
        iteration = PromptIteration(
            generation_id=generation.id,
            number=max((item.number for item in iterations), default=0) + 1,
            proposal_ids=tuple(proposal.id for proposal in accepted),
            expected_content_hash=expected_hash,
        )
        await self._prompt_repos.iterations.add(iteration)
        try:
            version = await self._artifact_store.save_version(
                generation.artifact_id,
                new_content,
                author="PSE",
                origin=Provenance.MODEL,
                note=(
                    t(
                        "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.004"
                    )
                    + ", ".join(str(proposal.id) for proposal in accepted)
                ),
            )
        except ArtifactIntegrityError as error:
            await self._prompt_repos.iterations.update(
                iteration.model_copy(
                    update={
                        "status": IterationStatus.FAILED,
                        "updated_at": utc_now(),
                    }
                )
            )
            raise PromptArtifactEditedError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.005"
                )
            ) from error
        except Exception as error:
            await self._prompt_repos.iterations.update(
                iteration.model_copy(
                    update={
                        "status": IterationStatus.FAILED,
                        "updated_at": utc_now(),
                    }
                )
            )
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.apply_accepted.006"
                )
            ) from error
        parsed = {section.key: section for section in parse_sections(new_content, PROMPT_SECTIONS)}
        sections = tuple(
            section.model_copy(update={"content": parsed[section.key].content})
            if section.key in parsed
            else section
            for section in generation.sections
        )
        updated_generation = generation.model_copy(
            update={
                "artifact_version": version.version_number,
                "content_hash": version.content_hash,
                "sections": sections,
                "updated_at": utc_now(),
            }
        )
        updated_iteration = iteration.model_copy(
            update={
                "status": IterationStatus.APPLIED,
                "applied_version": version.version_number,
                "updated_at": utc_now(),
            }
        )
        async with self._transactions.transaction():
            await self._prompt_repos.generations.update(updated_generation)
            for proposal in accepted:
                await self._prompt_repos.proposals.update(
                    proposal.model_copy(
                        update={
                            "status": ProposalStatus.APPLIED,
                            "updated_at": utc_now(),
                        }
                    )
                )
            await self._prompt_repos.iterations.update(updated_iteration)
        findings = tuple(
            self._lint(
                generation=updated_generation,
                content=new_content,
                state=(await self._load_context(generation.session_id)).state,
            )
        )
        review = await self._save_review(updated_generation, new_content, findings)
        return PromptOptimizationResult(
            workspace=await self.workspace(generation.session_id),
            applied_version=version.version_number,
            applied_proposals=tuple(accepted),
            review=review,
        )

    def _apply_replacements(self, content: str, proposals: list[PromptProposal]) -> str:
        parsed = {section.key: section for section in parse_sections(content, PROMPT_SECTIONS)}
        positions: dict[str, list[tuple[int, int, PromptProposal]]] = {}
        for proposal in proposals:
            section = parsed.get(proposal.section)
            if section is None:
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.optimization.PromptOptimizationOperations._apply_replacements.001",
                        p1=proposal.section,
                    )
                )
            count = section.content.count(proposal.original_text)
            if count == 0:
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.optimization.PromptOptimizationOperations._apply_replacements.002"
                    )
                )
            if count > 1:
                raise PromptValidationError(
                    t(
                        "extra3.application.prompt_generation.optimization.PromptOptimizationOperations._apply_replacements.001"
                    )
                )
            start = section.content.index(proposal.original_text)
            positions.setdefault(proposal.section, []).append(
                (start, start + len(proposal.original_text), proposal)
            )
        for spans in positions.values():
            spans.sort(key=lambda item: item[0])
            for previous, current in zip(spans, spans[1:], strict=False):
                if current[0] < previous[1]:
                    raise PromptValidationError(
                        t(
                            "application.prompt_generation.optimization.PromptOptimizationOperations._apply_replacements.003"
                        )
                    )
        new_content = content
        for proposal in proposals:
            section = parsed[proposal.section]
            try:
                new_content = replace_in_section(
                    new_content,
                    title=section.title,
                    original=proposal.original_text,
                    replacement=proposal.proposed_text,
                )
            except ValueError as error:
                raise PromptValidationError(str(error)) from error
        return new_content

    async def adopt_manual_edit(self, session_id: UUID) -> PromptWorkspace:
        generation = await self._latest_generation(session_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "extra.application.prompt_generation.optimization.PromptOptimizationOperations.adopt_manual_edit.001"
                )
            )
        try:
            version = await self._artifact_store.adopt_external_changes(
                generation.artifact_id,
                author="user",
                note=t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.adopt_manual_edit.001"
                ),
            )
        except Exception as error:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.adopt_manual_edit.002"
                )
            ) from error
        parsed_by_key = {
            parsed.key: parsed for parsed in parse_sections(version.content, PROMPT_SECTIONS)
        }
        sections = tuple(
            section.model_copy(update={"content": parsed_by_key[section.key].content})
            if section.key in parsed_by_key
            else section
            for section in generation.sections
        )
        await self._prompt_repos.generations.update(
            generation.model_copy(
                update={
                    "artifact_version": version.version.version_number,
                    "content_hash": version.version.content_hash,
                    "sections": sections,
                    "updated_at": utc_now(),
                }
            )
        )
        return await self.workspace(session_id)

    async def export_prompt(
        self,
        session_id: UUID,
        destination: str | Path,
        *,
        overwrite: bool = False,
    ) -> PromptExportResult:
        generation = await self._latest_generation(session_id)
        if generation is None or generation.artifact_id is None:
            raise PromptValidationError(
                t(
                    "extra.application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.001"
                )
            )
        current = await self._current(generation.artifact_id)
        target = Path(destination).expanduser()
        if not target.is_absolute():
            target = Path.cwd() / target
        if target.exists() and target.is_dir():
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.001"
                )
            )
        if target.is_symlink():
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.002"
                )
            )
        if target.exists() and not overwrite:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.003"
                )
            )
        parent = target.parent
        if not parent.is_dir():
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.004"
                )
            )
        try:
            if current.content == "":
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.005"
                    )
                )
            fd, temp_name = tempfile.mkstemp(
                prefix=".pse-export-",
                suffix=".md",
                dir=parent,
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(current.content)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, target)
            except BaseException:
                Path(temp_name).unlink(missing_ok=True)
                raise
        except OSError as error:
            raise PromptValidationError(
                t(
                    "application.prompt_generation.optimization.PromptOptimizationOperations.export_prompt.006"
                )
            ) from error
        return PromptExportResult(
            artifact_id=current.artifact.id,
            destination=str(target),
            size_bytes=len(current.content.encode("utf-8")),
            content_hash=current.version.content_hash,
        )

    async def _reconcile_iterations(self) -> None:
        pending = await self._prompt_repos.iterations.list_pending()
        for iteration in pending:
            generation = await self._prompt_repos.generations.get(iteration.generation_id)
            if generation is None or generation.artifact_id is None:
                await self._prompt_repos.iterations.update(
                    iteration.model_copy(
                        update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                    )
                )
                continue
            try:
                current = await self._artifact_store.get_current(generation.artifact_id)
            except Exception:
                await self._prompt_repos.iterations.update(
                    iteration.model_copy(
                        update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                    )
                )
                continue
            if (
                iteration.expected_content_hash is None
                or current.version.content_hash != iteration.expected_content_hash
            ):
                await self._prompt_repos.iterations.update(
                    iteration.model_copy(
                        update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                    )
                )
                continue
            async with self._transactions.transaction():
                await self._prompt_repos.iterations.update(
                    iteration.model_copy(
                        update={
                            "status": IterationStatus.APPLIED,
                            "applied_version": current.version.version_number,
                            "updated_at": utc_now(),
                        }
                    )
                )
                for proposal_id in iteration.proposal_ids:
                    proposal = await self._prompt_repos.proposals.get(proposal_id)
                    if proposal is not None:
                        await self._prompt_repos.proposals.update(
                            proposal.model_copy(
                                update={
                                    "status": ProposalStatus.APPLIED,
                                    "updated_at": utc_now(),
                                }
                            )
                        )
                parsed = {
                    section.key: section
                    for section in parse_sections(current.content, PROMPT_SECTIONS)
                }
                sections = tuple(
                    section.model_copy(update={"content": parsed[section.key].content})
                    if section.key in parsed
                    else section
                    for section in generation.sections
                )
                await self._prompt_repos.generations.update(
                    generation.model_copy(
                        update={
                            "artifact_version": current.version.version_number,
                            "content_hash": current.version.content_hash,
                            "sections": sections,
                            "updated_at": utc_now(),
                        }
                    )
                )

    def _feedback(self, error: Exception) -> str:
        if isinstance(error, ValidationError):
            return "\n".join(
                f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}"
                for detail in error.errors(include_url=False)
            )[:4_000]
        return str(error)[:4_000]

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    @staticmethod
    def _new_id() -> UUID:
        from uuid import uuid4

        return uuid4()
