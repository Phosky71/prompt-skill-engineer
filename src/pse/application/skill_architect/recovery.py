"""Reconciliation of interrupted skill generations and iterations."""

from __future__ import annotations

from pydantic import TypeAdapter

from pse.application.artifacts import StoredVersion
from pse.application.skill_architect.service_base import SkillServiceBase
from pse.application.skill_manifest import (
    parse_skill_manifest,
)
from pse.domain.models import (
    utc_now,
)
from pse.domain.paths import ArtifactPath
from pse.domain.prompt import (
    IterationStatus,
    ProposalStatus,
)
from pse.domain.skill import (
    SkillGeneration,
    SkillGenerationStatus,
)

_ARTIFACT_PATH = TypeAdapter(ArtifactPath)


class SkillRecoveryOperations(SkillServiceBase):
    """Reconciliation of interrupted skill generations and iterations."""

    async def reconcile(self) -> None:
        for generation in await self._repos.generations.list_pending():
            artifact = (
                await self._artifacts.get(generation.artifact_id)
                if generation.artifact_id is not None
                else None
            )
            if artifact is None or generation.expected_content_hash is None:
                await self._mark_failed(generation)
                continue
            try:
                current = await self._artifact_store.get_current(artifact.id)
            except Exception:
                await self._mark_failed(generation)
                continue
            if current.version.content_hash != generation.expected_content_hash:
                await self._mark_failed(generation)
                continue
            files, _ = parse_skill_manifest(current.content)
            await self._repos.generations.update(
                generation.model_copy(
                    update={
                        "status": SkillGenerationStatus.GENERATED,
                        "artifact_id": artifact.id,
                        "artifact_version": current.version.version_number,
                        "content_hash": current.version.content_hash,
                        "files": files,
                        "updated_at": utc_now(),
                    }
                )
            )
        for iteration in await self._repos.iterations.list_pending():
            iteration_generation = await self._repos.generations.get(iteration.generation_id)
            if (
                iteration_generation is None
                or iteration_generation.artifact_id is None
                or iteration.expected_content_hash is None
            ):
                await self._repos.iterations.update(
                    iteration.model_copy(
                        update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                    )
                )
                continue
            iteration_current: StoredVersion | None
            try:
                iteration_current = await self._artifact_store.get_current(
                    iteration_generation.artifact_id
                )
            except Exception:
                iteration_current = None
            if (
                iteration_current is None
                or iteration_current.version.content_hash != iteration.expected_content_hash
            ):
                await self._repos.iterations.update(
                    iteration.model_copy(
                        update={"status": IterationStatus.FAILED, "updated_at": utc_now()}
                    )
                )
                continue
            assert iteration_current is not None
            files, _ = parse_skill_manifest(iteration_current.content)
            async with self._transactions.transaction():
                await self._repos.iterations.update(
                    iteration.model_copy(
                        update={
                            "status": IterationStatus.APPLIED,
                            "applied_version": iteration_current.version.version_number,
                            "updated_at": utc_now(),
                        }
                    )
                )
                for proposal_id in iteration.proposal_ids:
                    proposal = await self._repos.proposals.get(proposal_id)
                    if proposal is not None:
                        await self._repos.proposals.update(
                            proposal.model_copy(
                                update={
                                    "status": ProposalStatus.APPLIED,
                                    "updated_at": utc_now(),
                                }
                            )
                        )
                await self._repos.generations.update(
                    iteration_generation.model_copy(
                        update={
                            "artifact_version": iteration_current.version.version_number,
                            "content_hash": iteration_current.version.content_hash,
                            "files": files,
                            "updated_at": utc_now(),
                        }
                    )
                )

    async def _mark_failed(self, generation: SkillGeneration) -> None:
        await self._repos.generations.update(
            generation.model_copy(
                update={
                    "status": SkillGenerationStatus.FAILED,
                    "error_message": "Interrupted skill generation was not completed",
                    "updated_at": utc_now(),
                }
            )
        )

    # ------------------------------------------------------------------ helpers
