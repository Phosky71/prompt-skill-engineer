"""Impact analysis and atomic coordinated change sets for suites."""

from __future__ import annotations

import logging
from uuid import UUID

from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_architect.replacements import apply_skill_replacements
from pse.application.skill_manifest import (
    build_skill_manifest,
    parse_skill_manifest,
)
from pse.application.suite.analysis import analyze_suite, impact_classification
from pse.application.suite.graph import build_graph, direct, transitive
from pse.application.suite.service_base import SuiteServiceBase
from pse.domain.errors import PromptValidationError, PSEError, SuiteError
from pse.domain.i18n import t
from pse.domain.models import Provenance, utc_now
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    ProposalStatus,
)
from pse.domain.redaction import redact_text
from pse.domain.skill import SkillFile, SkillGeneration
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteChangeSet,
    SuiteChangeStatus,
    SuiteDefinition,
    SuiteFinding,
    SuiteImpactClassification,
    SuiteImpactReport,
    SuiteMember,
    SuiteVerdict,
    SuiteWorkspace,
)

logger = logging.getLogger(__name__)


class SuiteImpactOperations(SuiteServiceBase):
    async def create_change_set(
        self,
        suite_id: UUID,
        items: tuple[SuiteChangeItem, ...],
        *,
        description: str = "",
    ) -> SuiteChangeSet:
        suite = await self.get_suite(suite_id)
        if not items:
            raise SuiteError("A suite change set needs at least one item")
        impact, overrides = await self._impact_for(suite, items)
        change = SuiteChangeSet(
            suite_id=suite.id,
            base_suite_version=suite.version,
            items=items,
            impact=impact,
            status=SuiteChangeStatus.PROPOSED,
        )
        await self._repos.impacts.add(impact)
        await self._repos.changes.add(change)
        return change

    async def analyze_impact(
        self, suite_id: UUID, items: tuple[SuiteChangeItem, ...]
    ) -> SuiteImpactReport:
        suite = await self.get_suite(suite_id)
        impact, _ = await self._impact_for(suite, items)
        await self._repos.impacts.add(impact)
        return impact

    async def accepted_items(self, suite_id: UUID) -> tuple[SuiteChangeItem, ...]:
        suite = await self.get_suite(suite_id)
        items: list[SuiteChangeItem] = []
        for member in suite.members:
            proposals = await self._skill_repos.proposals.list_for_generation(member.generation_id)
            accepted = tuple(
                proposal.id for proposal in proposals if proposal.status is ProposalStatus.ACCEPTED
            )
            if accepted:
                items.append(
                    SuiteChangeItem(
                        skill_id=member.skill_id,
                        generation_id=member.generation_id,
                        proposal_ids=accepted,
                        description=t(
                            "extra4.application.suite.service_impact.SuiteImpactOperations.accepted_items.001"
                        ),
                    )
                )
        return tuple(items)

    async def _impact_for(
        self, suite: SuiteDefinition, items: tuple[SuiteChangeItem, ...]
    ) -> tuple[SuiteImpactReport, dict[str, tuple[SkillFile, ...]]]:
        snapshots = await self.snapshots(suite)
        base_review = analyze_suite(suite, snapshots, config=self._config)
        overrides: dict[str, tuple[SkillFile, ...]] = {}
        classifications: list[SuiteImpactClassification] = []
        changed: set[str] = set()
        findings: list[SuiteFinding] = []
        contracts: set[str] = set()
        conventions: set[str] = set()
        for item in items:
            generation = await self._skill_repos.generations.get(item.generation_id)
            if generation is None or generation.artifact_id is None:
                findings.append(
                    SuiteFinding(
                        category=FindingCategory.IMPACT,
                        severity=FindingSeverity.ERROR,
                        member_skill_id=item.skill_id,
                        justification=t(
                            "application.suite.service_impact.SuiteImpactOperations._impact_for.001"
                        ),
                    )
                )
                continue
            current = await self._artifact_store.get_current(generation.artifact_id)
            files, _ = parse_skill_manifest(current.content)
            proposals = [
                proposal
                for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
                if proposal.id in item.proposal_ids and proposal.status is ProposalStatus.ACCEPTED
            ]
            if not proposals:
                findings.append(
                    SuiteFinding(
                        category=FindingCategory.IMPACT,
                        severity=FindingSeverity.ERROR,
                        member_skill_id=item.skill_id,
                        justification=t(
                            "extra.application.suite.service_impact.SuiteImpactOperations._impact_for.001"
                        ),
                    )
                )
                continue
            try:
                new_files, _ = apply_skill_replacements(generation, proposals)
            except PromptValidationError as error:
                findings.append(
                    SuiteFinding(
                        category=FindingCategory.IMPACT,
                        severity=FindingSeverity.ERROR,
                        member_skill_id=item.skill_id,
                        justification=t(
                            "application.suite.service_impact.SuiteImpactOperations._impact_for.002",
                            p1=type(error).__name__,
                        ),
                    )
                )
                continue
            overrides[item.skill_id] = new_files
            changed.add(item.skill_id)
            classification, touched, touched_conventions, impact_findings = impact_classification(
                files, new_files, suite, item.skill_id
            )
            classifications.append(SuiteImpactClassification(classification))
            findings.extend(impact_findings)
            contracts.update(touched)
            conventions.update(touched_conventions)
        graph = build_graph([member.skill_id for member in suite.members], suite.dependencies)
        direct_members: set[str] = set()
        indirect_members: set[str] = set()
        for skill_id in changed:
            direct_members.update(direct(graph, skill_id, reverse=True))
            indirect_members.update(transitive(graph, skill_id, reverse=True))
        indirect_members -= direct_members
        proposed_review = analyze_suite(suite, snapshots, config=self._config, overrides=overrides)
        base_rank = _rank(base_review.verdict)
        proposed_rank = _rank(proposed_review.verdict)
        classification = max(
            classifications,
            key=lambda item: {
                SuiteImpactClassification.COMPATIBLE: 0,
                SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE: 1,
                SuiteImpactClassification.INCOMPATIBLE: 2,
            }[item],
            default=SuiteImpactClassification.COMPATIBLE,
        )
        if proposed_rank > base_rank:
            findings.append(
                SuiteFinding(
                    category=FindingCategory.IMPACT,
                    severity=(
                        FindingSeverity.ERROR if proposed_rank == 2 else FindingSeverity.WARNING
                    ),
                    justification=t(
                        "application.suite.service_impact.SuiteImpactOperations._impact_for.003"
                    ),
                )
            )
        if any(item.severity is FindingSeverity.ERROR for item in findings):
            classification = SuiteImpactClassification.INCOMPATIBLE
        summary = t(
            "extra5.application.suite.service_impact.SuiteImpactOperations._impact_for.001",
            p1=classification.value,
            p2=len(changed),
            p3=len(direct_members),
            p4=len(indirect_members),
        )
        impact = SuiteImpactReport(
            suite_id=suite.id,
            suite_version=suite.version,
            classification=classification,
            affected_direct=tuple(sorted(direct_members)),
            affected_indirect=tuple(sorted(indirect_members)),
            contracts_touched=tuple(sorted(contracts)),
            conventions_touched=tuple(sorted(conventions)),
            findings=tuple(findings),
            base_verdict=base_review.verdict,
            proposed_verdict=proposed_review.verdict,
            regression=proposed_rank > base_rank,
            summary=summary,
        )
        return impact, overrides

    async def apply_change_set(
        self,
        change_id: UUID,
        *,
        confirm_impact: bool = False,
        confirm_regression: bool = False,
    ) -> SuiteWorkspace:
        change = await self._repos.changes.get(change_id)
        if change is None:
            raise SuiteError("The suite change set does not exist")
        if change.status not in {SuiteChangeStatus.PROPOSED, SuiteChangeStatus.ACCEPTED}:
            raise SuiteError("The suite change set is not applicable")
        suite = await self.get_suite(change.suite_id)
        if suite.version != change.base_suite_version:
            raise SuiteError("The suite changed after the impact analysis")
        impact = change.impact
        if impact is None:
            impact, _ = await self._impact_for(suite, change.items)
        if impact.requires_confirmation and not confirm_impact:
            raise SuiteError(
                "The suite impact requires confirmation",
                user_message=(
                    t("application.suite.service_impact.SuiteImpactOperations.apply_change_set.001")
                ),
            )
        if impact.regression and not confirm_regression:
            raise SuiteError(
                "Suite revalidation regresses",
                user_message=(
                    t("application.suite.service_impact.SuiteImpactOperations.apply_change_set.002")
                ),
            )
        snapshots = await self.snapshots(suite)
        prepared: list[
            tuple[SuiteChangeItem, SkillGeneration, tuple[SkillFile, ...], int, str]
        ] = []
        for item in change.items:
            generation = await self._skill_repos.generations.get(item.generation_id)
            if generation is None or generation.artifact_id is None:
                raise SuiteError("A changed skill is missing")
            current = await self._artifact_store.get_current(generation.artifact_id)
            proposals = [
                proposal
                for proposal in await self._skill_repos.proposals.list_for_generation(generation.id)
                if proposal.id in item.proposal_ids and proposal.status is ProposalStatus.ACCEPTED
            ]
            if not proposals:
                raise SuiteError("A coordinated change has no accepted proposals")
            files, _ = apply_skill_replacements(generation, proposals)
            manifest = build_skill_manifest(
                generation.skill_id,
                generation.name,
                generation.description,
                files,
            )
            prepared.append((item, generation, files, current.version.version_number, manifest))
        applying = change.model_copy(
            update={
                "status": SuiteChangeStatus.APPLYING,
                "items": tuple(
                    item.model_copy(update={"before_artifact_version": before_version})
                    for item, _generation, _files, before_version, _manifest in prepared
                ),
                "updated_at": utc_now(),
            }
        )
        await self._repos.changes.update(applying)
        saved: list[tuple[SkillGeneration, int]] = []
        applied_proposals: list[UUID] = []
        suite_saved = False
        suite_version_added = False
        try:
            prepared_items: list[SuiteChangeItem] = []
            for item, generation, files, before_version, manifest in prepared:
                if generation.artifact_id is None:
                    raise SuiteError("A prepared skill lost its artifact")
                version = await self._artifact_store.save_version(
                    generation.artifact_id,
                    manifest,
                    author="PSE",
                    origin=Provenance.MODEL,
                    note="Suite coordinated change.",
                )
                saved.append((generation, before_version))
                prepared_items.append(
                    item.model_copy(
                        update={
                            "before_artifact_version": before_version,
                            "new_artifact_version": version.version_number,
                        }
                    )
                )
                generation = generation.model_copy(
                    update={
                        "files": tuple(
                            file.model_copy(update={"content": redact_text(file.content)})
                            for file in files
                        ),
                        "sections": tuple(
                            section.model_copy(
                                update={
                                    "content": redact_text(
                                        parse_skill_sections(
                                            next(
                                                (
                                                    file.content
                                                    for file in files
                                                    if file.path == "SKILL.md"
                                                ),
                                                "",
                                            )
                                        ).get(section.key, section.content)
                                    )
                                }
                            )
                            for section in generation.sections
                        ),
                        "artifact_version": version.version_number,
                        "content_hash": version.content_hash,
                        "updated_at": utc_now(),
                    }
                )
                await self._skill_repos.generations.update(generation)
            members: list[SuiteMember] = []
            by_skill = {item.skill_id: item for item in prepared_items}
            for member in suite.members:
                if member.skill_id in by_skill:
                    item = by_skill[member.skill_id]
                    members.append(
                        member.model_copy(
                            update={
                                "pinned_version": item.new_artifact_version,
                                "artifact_id": member.artifact_id,
                            }
                        )
                    )
                else:
                    snap = snapshots.get(member.skill_id)
                    members.append(
                        member.model_copy(
                            update={
                                "pinned_version": (
                                    snap.artifact_version
                                    if snap is not None
                                    else member.pinned_version
                                )
                            }
                        )
                    )
            new_suite = suite.model_copy(
                update={
                    "version": suite.version + 1,
                    "members": tuple(members),
                    "updated_at": utc_now(),
                }
            )
            await self._repos.suites.update(new_suite)
            suite_saved = True
            suite_version = await self._repos.versions.get(suite.id, suite.version + 1)
            if suite_version is None:
                from pse.domain.suite import SuiteVersion

                suite_version = SuiteVersion(
                    suite_id=suite.id,
                    version=new_suite.version,
                    definition=new_suite,
                    note="Suite coordinated change.",
                )
                await self._repos.versions.add(suite_version)
                suite_version_added = True
            target = change.model_copy(
                update={
                    "status": SuiteChangeStatus.APPLIED,
                    "items": tuple(prepared_items),
                    "target_suite_version": new_suite.version,
                    "updated_at": utc_now(),
                }
            )
            await self._repos.changes.update(target)
            for item in prepared_items:
                for proposal_id in item.proposal_ids:
                    proposal = await self._skill_repos.proposals.get(proposal_id)
                    if proposal is not None:
                        await self._skill_repos.proposals.update(
                            proposal.model_copy(
                                update={
                                    "status": ProposalStatus.APPLIED,
                                    "updated_at": utc_now(),
                                }
                            )
                        )
                        applied_proposals.append(proposal.id)
            return await self.workspace(suite.id)
        except Exception as error:
            # Any failure after the first immutable write must be compensated;
            # the original exception is re-raised as a normalized SuiteError.
            for generation, before_version in reversed(saved):
                if generation.artifact_id is not None:
                    try:
                        await self._artifact_store.revert_version(
                            generation.artifact_id,
                            before_version,
                            author="PSE",
                            note="Rollback of interrupted suite change.",
                        )
                    except (PSEError, OSError):
                        logger.exception(
                            "Could not roll back suite artifact version during failure"
                        )
            if suite_saved:
                try:
                    async with self._transactions.transaction():
                        await self._repos.suites.update(suite)
                        if suite_version_added:
                            await self._repos.versions.delete(suite.id, suite.version + 1)
                except (PSEError, OSError):
                    logger.exception("Could not roll back the suite definition during failure")
            for proposal_id in applied_proposals:
                try:
                    proposal = await self._skill_repos.proposals.get(proposal_id)
                    if proposal is not None:
                        await self._skill_repos.proposals.update(
                            proposal.model_copy(
                                update={
                                    "status": ProposalStatus.ACCEPTED,
                                    "updated_at": utc_now(),
                                }
                            )
                        )
                except (PSEError, OSError):
                    logger.exception(
                        "Could not restore proposal %s after failed suite change",
                        proposal_id,
                    )
            await self._repos.changes.update(
                change.model_copy(
                    update={
                        "status": SuiteChangeStatus.FAILED,
                        "error_message": str(error)[:20_000],
                        "updated_at": utc_now(),
                    }
                )
            )
            raise SuiteError("The coordinated suite change failed and was rolled back") from error

    async def reconcile(self) -> None:
        for change in await self._repos.changes.list_pending():
            if change.status is not SuiteChangeStatus.APPLYING:
                continue
            for item in change.items:
                generation = await self._skill_repos.generations.get(item.generation_id)
                if (
                    generation is not None
                    and generation.artifact_id is not None
                    and item.before_artifact_version is not None
                ):
                    try:
                        await self._artifact_store.revert_version(
                            generation.artifact_id,
                            item.before_artifact_version,
                            author="PSE",
                            note="Recovery rollback of suite change.",
                        )
                    except (PSEError, OSError):
                        logger.exception(
                            "Could not roll back interrupted suite change during recovery"
                        )
            await self._repos.changes.update(
                change.model_copy(
                    update={
                        "status": SuiteChangeStatus.FAILED,
                        "error_message": "Interrupted suite change rolled back.",
                        "updated_at": utc_now(),
                    }
                )
            )


def _rank(verdict: SuiteVerdict) -> int:
    return {SuiteVerdict.READY: 0, SuiteVerdict.WARNINGS: 1, SuiteVerdict.BLOCKED: 2}[verdict]


__all__ = ["SuiteImpactOperations"]
