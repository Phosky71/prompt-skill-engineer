"""Knowledge integration with interviews, flows and feedback proposals."""

from __future__ import annotations

import difflib
from datetime import datetime
from uuid import UUID

from pse.application.knowledge.selection import tokens_for
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.domain.errors import KnowledgeError, KnowledgeNotFoundError, KnowledgeValidationError
from pse.domain.i18n import t
from pse.domain.interview import Contradiction
from pse.domain.knowledge import (
    KnowledgeContextStatus,
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProposal,
    KnowledgeProposalKind,
    KnowledgeProposalStatus,
    KnowledgeUsage,
)
from pse.domain.models import (
    Provenance,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)

_DIMENSION_FOR_TYPE = {
    "objective": "objective",
    "requirement": "quality",
    "constraint": "constraints",
    "architecture-decision": "constraints",
    "risk": "risks",
}
_NEGATIONS = frozenset({"no", "nunca", "prohibido", "evitar", "sin"})


def _has_negation(value: str) -> bool:
    return bool(set(tokens_for(value)) & _NEGATIONS)


def _conflict(left: str, right: str) -> bool:
    left_tokens = set(tokens_for(left))
    right_tokens = set(tokens_for(right))
    overlap = left_tokens & right_tokens
    return len(overlap) >= 2 and (_has_negation(left) != _has_negation(right))


class KnowledgeIntegrationOperations(KnowledgeServiceBase):
    async def prefill_specification(
        self, session_id: UUID, package_id: UUID
    ) -> tuple[SpecificationItem, ...]:
        session = await self._repositories.sessions.get(session_id)
        if session is None:
            raise KnowledgeNotFoundError("The session does not exist")
        package = await self.get_package(package_id)
        if session.project_id != package.project_id:
            raise KnowledgeError("The session and package belong to different projects")
        if package.status not in {
            KnowledgeContextStatus.APPROVED,
            KnowledgeContextStatus.SENT,
        }:
            raise KnowledgeError("The package must be approved before prefill")
        specification = await self._repositories.specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        existing_entries = {
            item.knowledge_entry_id for item in state.items if item.knowledge_entry_id
        }
        added: list[SpecificationItem] = []
        now = utc_now()
        for context_item in package.items:
            entry = await self._repos.entries.get(context_item.entry_id)
            if entry is None or entry.status is not KnowledgeEntryStatus.ACTIVE:
                continue
            dimension = _DIMENSION_FOR_TYPE.get(entry.type_key)
            if dimension is None or entry.id in existing_entries:
                continue
            statement = f"{entry.title}: {context_item.masked_content.strip()[:500]}"
            item = SpecificationItem(
                dimension=dimension,
                statement=statement,
                status=SpecificationStatus.INFERRED,
                provenance=Provenance.IMPORTED,
                confidence=0.5,
                knowledge_entry_id=entry.id,
                rationale=(
                    t(
                        "application.knowledge.service_integration.KnowledgeIntegrationOperations.prefill_specification.001",
                        p1=entry.stable_key,
                    )
                ),
                created_at=now,
                updated_at=now,
            )
            added.append(item)
        if not added:
            await self._repos.session_contexts.attach(session_id, package_id)
            return ()
        new_state = SpecificationState(items=(*state.items, *added))
        async with self._transactions.transaction():
            await self._repositories.specifications.save(
                specification.model_copy(update={"state": new_state, "updated_at": now})
                if specification is not None
                else _new_specification(session_id, new_state, now)
            )
            await self._repos.session_contexts.attach(session_id, package_id)
        await self.record_usage(
            package_id, target_kind="session", target_id=session_id, purpose="interview_prefill"
        )
        return tuple(added)

    async def detect_contradictions(self, session_id: UUID) -> tuple[Contradiction, ...]:
        session = await self._repositories.sessions.get(session_id)
        if session is None:
            raise KnowledgeNotFoundError("The session does not exist")
        specification = await self._repositories.specifications.get(session_id)
        if specification is None:
            return ()
        existing = (
            await self._interview_repositories.contradictions.list_for_session(
                session_id, limit=200
            )
        ).items
        existing_pairs = {tuple(sorted(item.item_ids)) for item in existing}
        created: list[Contradiction] = []
        confirmed = [
            item
            for item in specification.state.items
            if item.status is SpecificationStatus.CONFIRMED
        ]
        inferred = [
            item
            for item in specification.state.items
            if item.status is SpecificationStatus.INFERRED and item.knowledge_entry_id is not None
        ]
        for left in confirmed:
            for right in inferred:
                if left.dimension != right.dimension:
                    continue
                if left.id == right.id or not _conflict(left.statement, right.statement):
                    continue
                pair = tuple(sorted((left.id, right.id)))
                if pair in existing_pairs:
                    continue
                contradiction = Contradiction(
                    session_id=session_id,
                    dimension=left.dimension,
                    item_ids=pair,
                    knowledge_entry_id=right.knowledge_entry_id,
                    description=(
                        t(
                            "application.knowledge.service_integration.KnowledgeIntegrationOperations.detect_contradictions.001"
                        )
                    ),
                )
                await self._interview_repositories.contradictions.add(contradiction)
                existing_pairs.add(pair)
                created.append(contradiction)
        return tuple(created)

    async def record_session_artifact(
        self, session_id: UUID, artifact_id: UUID, *, kind: str = "artifact"
    ) -> KnowledgeUsage | None:
        context = await self._repos.session_contexts.get(session_id)
        if context is None or context.package_id is None:
            return None
        return await self.record_usage(
            context.package_id,
            target_kind=kind,
            target_id=artifact_id,
            purpose="generated_artifact",
        )

    async def record_artifact_usage(
        self, package_id: UUID, artifact_id: UUID, *, kind: str = "artifact"
    ) -> KnowledgeUsage:
        return await self.record_usage(
            package_id, target_kind=kind, target_id=artifact_id, purpose="generated_artifact"
        )

    async def usage_for_artifact(
        self, artifact_id: UUID, *, kind: str = "artifact"
    ) -> tuple[KnowledgeUsage, ...]:
        return await self.usages_for_target(kind, artifact_id)

    async def propose_from_session(self, session_id: UUID) -> tuple[KnowledgeProposal, ...]:
        session = await self._repositories.sessions.get(session_id)
        if session is None:
            raise KnowledgeNotFoundError("The session does not exist")
        specification = await self._repositories.specifications.get(session_id)
        if specification is None:
            return ()
        existing = await self._repos.entries.list_all(
            session.project_id, include_deleted=False, limit=self._config.max_entries_per_project
        )
        proposals: list[KnowledgeProposal] = []
        for item in specification.state.items:
            if item.status is not SpecificationStatus.CONFIRMED:
                continue
            type_key = {
                "objective": "objective",
                "constraints": "constraint",
                "quality": "requirement",
                "outputs": "requirement",
                "risks": "risk",
            }.get(item.dimension)
            if type_key is None:
                continue
            stable_key = f"session-{type_key}-{item.id.hex[:8]}"
            matching = next((entry for entry in existing if entry.stable_key == stable_key), None)
            proposal = KnowledgeProposal(
                project_id=session.project_id,
                session_id=session_id,
                entry_id=matching.id if matching is not None else None,
                kind=(
                    KnowledgeProposalKind.UPDATE
                    if matching is not None
                    else KnowledgeProposalKind.CREATE
                ),
                type_key=type_key,
                title=item.statement[:80],
                content=item.statement,
                details={"source_dimension": item.dimension},
                justification=(
                    t(
                        "application.knowledge.service_integration.KnowledgeIntegrationOperations.propose_from_session.001"
                    )
                ),
                diff=(
                    await self._diff_for_proposal(matching, item.statement)
                    if matching is not None
                    else ""
                ),
                base_version=matching.artifact_version if matching is not None else None,
            )
            await self._repos.proposals.add(proposal)
            proposals.append(proposal)
        return tuple(proposals)

    async def _diff_for_proposal(self, entry: KnowledgeEntry, content: str) -> str:
        current = await self._content(entry)
        return "".join(
            difflib.unified_diff(
                current.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile="current",
                tofile="proposed",
            )
        )

    async def decide_proposal(
        self, proposal_id: UUID, *, accept: bool, confirm: bool = False
    ) -> KnowledgeProposal:
        proposal = await self._repos.proposals.get(proposal_id)
        if proposal is None:
            raise KnowledgeNotFoundError("The knowledge proposal does not exist")
        if proposal.status is not KnowledgeProposalStatus.PROPOSED:
            raise KnowledgeValidationError("The knowledge proposal is not pending")
        if not accept:
            rejected = proposal.model_copy(
                update={
                    "status": KnowledgeProposalStatus.REJECTED,
                    "updated_at": utc_now(),
                }
            )
            await self._repos.proposals.update(rejected)
            return rejected
        if not confirm:
            raise KnowledgeValidationError("Accepting a knowledge proposal requires confirmation")
        try:
            if proposal.kind is KnowledgeProposalKind.CREATE:
                entry = await self.create_entry(
                    proposal.project_id,
                    stable_key=f"proposal-{proposal.id.hex[:12]}",
                    metadata=KnowledgeMetadata(
                        type_key=proposal.type_key,
                        title=proposal.title,
                        state=KnowledgeEntryState.INFERRED,
                        origin=KnowledgeOrigin.SESSION,
                        source_ref=f"session:{proposal.session_id}" if proposal.session_id else "",
                        details=proposal.details,
                    ),
                    content=proposal.content,
                    note="Accepted knowledge proposal.",
                    confirm_state=False,
                )
                applied_entry_id = entry.id
            else:
                if proposal.entry_id is None:
                    raise KnowledgeValidationError("The update proposal has no target entry")
                current = await self._get_entry(proposal.entry_id)
                updated = await self.update_entry(
                    current.id,
                    metadata=KnowledgeMetadata(
                        type_key=proposal.type_key,
                        title=proposal.title,
                        tags=current.tags,
                        state=current.state,
                        origin=current.origin,
                        source_ref=current.source_ref,
                        source_hash=current.source_hash,
                        details=proposal.details,
                    ),
                    content=proposal.content,
                    note="Accepted knowledge update proposal.",
                    confirm_state=True,
                )
                applied_entry_id = updated.id
        except Exception as error:
            # Proposal application is compensated by marking it failed; the
            # entry operation itself is atomic or has its own rollback.
            failed = proposal.model_copy(
                update={"status": KnowledgeProposalStatus.FAILED, "updated_at": utc_now()}
            )
            await self._repos.proposals.update(failed)
            raise KnowledgeError("The knowledge proposal could not be applied") from error
        applied = proposal.model_copy(
            update={
                "status": KnowledgeProposalStatus.APPLIED,
                "applied_entry_id": applied_entry_id,
                "updated_at": utc_now(),
            }
        )
        await self._repos.proposals.update(applied)
        return applied

    async def list_proposals(self, project_id: UUID) -> tuple[KnowledgeProposal, ...]:
        await self._project(project_id)
        return await self._repos.proposals.list_for_project(project_id)

    async def list_proposals_for_session(self, session_id: UUID) -> tuple[KnowledgeProposal, ...]:
        return await self._repos.proposals.list_for_session(session_id)


def _new_specification(
    session_id: UUID, state: SpecificationState, now: datetime
) -> SessionSpecification:
    return SessionSpecification(session_id=session_id, state=state, updated_at=now)


__all__ = ["KnowledgeIntegrationOperations"]
