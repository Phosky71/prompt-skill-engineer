"""Optional AI-assisted knowledge analysis through an approved package."""

from __future__ import annotations

from string import Template
from uuid import UUID

from pydantic import ValidationError

from pse.application.knowledge.analyzer import analyze_knowledge
from pse.application.knowledge.schemas import (
    KnowledgeAnalysisOutput,
    KnowledgeProposalsOutput,
)
from pse.application.knowledge.security import redact_knowledge
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.domain.errors import KnowledgeError, KnowledgePrivacyError
from pse.domain.knowledge import (
    KnowledgeAnalysis,
    KnowledgeAnalysisCategory,
    KnowledgeAnalysisFinding,
    KnowledgeAnalysisSeverity,
    KnowledgeContextStatus,
    KnowledgeEntryStatus,
    KnowledgeFindingSource,
    KnowledgeProposal,
    KnowledgeProposalKind,
    KnowledgeProposalStatus,
)
from pse.domain.models import utc_now


class KnowledgeAIOperations(KnowledgeServiceBase):
    async def analyze(
        self,
        project_id: UUID,
        *,
        package_id: UUID | None = None,
        use_ai: bool = False,
        confirm_ai: bool = False,
    ) -> KnowledgeAnalysis:
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        visible = tuple(entry for entry in entries if entry.status is KnowledgeEntryStatus.ACTIVE)
        contents = {entry.id: await self._content(entry) for entry in visible}
        relations = await self._repos.relations.list_for_project(project_id)
        broken: list[UUID] = []
        for entry in visible:
            for link in await self._repos.links.list_for_entry(entry.id):
                try:
                    await self._validate_link_target(project_id, link.target_kind, link.target_id)
                except KnowledgeError:
                    broken.append(entry.id)
        findings, score = analyze_knowledge(
            visible,
            contents,
            relations,
            self._config,
            broken_link_entry_ids=tuple(broken),
        )
        package_items: set[UUID] = set()
        if use_ai:
            if package_id is None:
                raise KnowledgePrivacyError("AI analysis requires an approved package")
            if not confirm_ai:
                raise KnowledgePrivacyError("AI analysis requires explicit confirmation")
            package = await self.get_package(package_id)
            if package.status is not KnowledgeContextStatus.APPROVED:
                raise KnowledgePrivacyError("The context package is not approved")
            package_items = {item.entry_id for item in package.items}
            instruction = Template(self.templates.analysis_user).safe_substitute(
                instruction=(
                    "Analiza el conocimiento aprobado y devuelve solo hallazgos "
                    "semánticos que el análisis determinista no cubra."
                )
            )
            result = await self.send_package(
                package_id,
                system_prompt=self.templates.analysis_system,
                instruction=instruction,
                confirm=True,
                purpose="knowledge_analysis",
            )
            try:
                output = KnowledgeAnalysisOutput.model_validate_json(result.content)
            except (ValidationError, ValueError) as error:
                raise KnowledgeError("Knowledge analysis output was invalid") from error
            extra: list[KnowledgeAnalysisFinding] = []
            for draft in output.findings:
                try:
                    entry_ids = tuple(UUID(item) for item in draft.entry_ids)
                    category = KnowledgeAnalysisCategory(draft.category)
                    severity = KnowledgeAnalysisSeverity(draft.severity)
                except ValueError:
                    continue
                if any(item not in package_items for item in entry_ids):
                    continue
                extra.append(
                    KnowledgeAnalysisFinding(
                        category=category,
                        severity=severity,
                        source=KnowledgeFindingSource.AI,
                        entry_ids=entry_ids,
                        justification=redact_knowledge(draft.justification),
                        excerpt=redact_knowledge(draft.excerpt),
                    )
                )
            findings = (*findings, *extra)
            score = max(0, score - sum(_penalty(item) for item in extra))
        analysis = KnowledgeAnalysis(
            project_id=project_id,
            package_id=package_id if use_ai else None,
            findings=findings,
            score=score,
        )
        await self._repos.analyses.add(analysis)
        return analysis

    async def generate_proposals(
        self,
        project_id: UUID,
        *,
        package_id: UUID,
        confirm: bool = False,
    ) -> tuple[KnowledgeProposal, ...]:
        if not confirm:
            raise KnowledgePrivacyError("AI proposals require explicit confirmation")
        package = await self.get_package(package_id)
        if package.status is not KnowledgeContextStatus.APPROVED:
            raise KnowledgePrivacyError("The context package is not approved")
        result = await self.send_package(
            package_id,
            system_prompt=self.templates.proposal_system,
            instruction=(
                "Propón entradas nuevas o actualizaciones justificadas. "
                "No escribas nada directamente."
            ),
            confirm=True,
            purpose="knowledge_proposals",
        )
        try:
            output = KnowledgeProposalsOutput.model_validate_json(result.content)
        except (ValidationError, ValueError) as error:
            raise KnowledgeError("Knowledge proposal output was invalid") from error
        entries = await self._repos.entries.list_all(
            project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        by_id = {entry.id: entry for entry in entries}
        proposals: list[KnowledgeProposal] = []
        now = utc_now()
        for draft in output.proposals:
            try:
                draft_entry_id = UUID(draft.entry_id) if draft.entry_id else None
            except ValueError:
                continue
            entry = by_id.get(draft_entry_id) if draft_entry_id is not None else None
            kind = (
                KnowledgeProposalKind.UPDATE if entry is not None else KnowledgeProposalKind.CREATE
            )
            try:
                await self._validate_type(draft.type_key)
            except KnowledgeError:
                continue
            proposal = KnowledgeProposal(
                project_id=project_id,
                session_id=None,
                entry_id=entry.id if entry is not None else None,
                kind=kind,
                type_key=draft.type_key,
                title=redact_knowledge(draft.title),
                content=redact_knowledge(draft.content),
                details={key: redact_knowledge(value) for key, value in draft.details.items()},
                justification=redact_knowledge(draft.justification),
                base_version=entry.artifact_version if entry is not None else None,
                status=KnowledgeProposalStatus.PROPOSED,
                created_at=now,
                updated_at=now,
            )
            await self._repos.proposals.add(proposal)
            proposals.append(proposal)
        return tuple(proposals)


def _penalty(finding: KnowledgeAnalysisFinding) -> int:
    return (
        20
        if finding.severity is KnowledgeAnalysisSeverity.ERROR
        else 8
        if finding.severity is KnowledgeAnalysisSeverity.WARNING
        else 1
    )


__all__ = ["KnowledgeAIOperations"]
