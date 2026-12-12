from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import PromptRepositories
from pse.domain.models import Project, Session, SessionStatus
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    IterationStatus,
    PromptFinding,
    PromptGeneration,
    PromptGenerationStatus,
    PromptIteration,
    PromptProposal,
    PromptReview,
    PromptSection,
    PromptVariable,
    ProposalStatus,
)

NOW = datetime(2024, 1, 1, tzinfo=UTC)
HASH = "a" * 64


async def _parent(repositories: Repositories) -> tuple[Project, Session]:
    project = Project(name="Prompt tests")
    session = Session(project_id=project.id, title="Prompt", status=SessionStatus.COMPLETED)
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    return project, session


def _generation(project: Project, session: Session) -> PromptGeneration:
    return PromptGeneration(
        session_id=session.id,
        project_id=project.id,
        status=PromptGenerationStatus.GENERATED,
        template_version="1",
        provider="fake",
        model="fake",
        spec_snapshot_hash=HASH,
        sections=(
            PromptSection(
                key="role",
                title="Rol",
                content="Actúa como revisor.",
                item_ids=(uuid4(),),
            ),
        ),
        variables=(PromptVariable(name="documento", description="Texto de entrada"),),
        expected_content_hash=HASH,
        content_hash=HASH,
        created_at=NOW,
        updated_at=NOW,
    )


@pytest.mark.asyncio
async def test_prompt_repositories_round_trip(
    repositories: Repositories,
    prompt_repositories: PromptRepositories,
) -> None:
    project, session = await _parent(repositories)
    generation = _generation(project, session)
    await prompt_repositories.generations.add(generation)
    assert await prompt_repositories.generations.get(generation.id) == generation
    latest = await prompt_repositories.generations.latest_for_session(session.id)
    assert latest == generation

    finding = PromptFinding(
        report_id=uuid4(),
        source=FindingSource.AI,
        category=FindingCategory.AMBIGUITY,
        severity=FindingSeverity.WARNING,
        section="role",
        excerpt="Actúa",
        justification="Demasiado genérico",
        proposed_text="Actúa como revisor técnico",
        created_at=NOW,
    )
    review = PromptReview(
        generation_id=generation.id,
        findings=(finding,),
        created_at=NOW,
    )
    await prompt_repositories.reviews.add(review)
    assert await prompt_repositories.reviews.get(review.id) == review
    assert await prompt_repositories.reviews.latest_for_generation(generation.id) == review

    proposal = PromptProposal(
        generation_id=generation.id,
        report_id=review.id,
        finding_ids=(finding.id,),
        section="role",
        original_text="Actúa",
        proposed_text="Actúa como revisor técnico",
        justification="Demasiado genérico",
        created_at=NOW,
        updated_at=NOW,
    )
    await prompt_repositories.proposals.add(proposal)
    assert await prompt_repositories.proposals.get(proposal.id) == proposal
    assert await prompt_repositories.proposals.list_for_generation(generation.id) == (proposal,)
    accepted = proposal.model_copy(update={"status": ProposalStatus.ACCEPTED, "updated_at": NOW})
    assert await prompt_repositories.proposals.update(accepted) is True

    iteration = PromptIteration(
        generation_id=generation.id,
        number=1,
        proposal_ids=(proposal.id,),
        expected_content_hash=HASH,
        created_at=NOW,
        updated_at=NOW,
    )
    await prompt_repositories.iterations.add(iteration)
    assert await prompt_repositories.iterations.get(iteration.id) == iteration
    assert await prompt_repositories.iterations.list_for_generation(generation.id) == (iteration,)
    applied = iteration.model_copy(
        update={
            "status": IterationStatus.APPLIED,
            "applied_version": 2,
            "updated_at": NOW,
        }
    )
    assert await prompt_repositories.iterations.update(applied) is True
    assert await prompt_repositories.iterations.list_pending() == ()

    pending = generation.model_copy(update={"status": PromptGenerationStatus.PENDING})
    assert await prompt_repositories.generations.update(pending) is True
    assert await prompt_repositories.generations.list_pending() == (pending,)


@pytest.mark.asyncio
async def test_prompt_delete_cascades(
    repositories: Repositories,
    prompt_repositories: PromptRepositories,
) -> None:
    project, session = await _parent(repositories)
    generation = _generation(project, session)
    await prompt_repositories.generations.add(generation)
    review = PromptReview(generation_id=generation.id, created_at=NOW)
    await prompt_repositories.reviews.add(review)
    proposal = PromptProposal(
        generation_id=generation.id,
        report_id=review.id,
        section="role",
        original_text="Actúa",
        proposed_text="Revisa",
        justification="Mejora",
        created_at=NOW,
        updated_at=NOW,
    )
    await prompt_repositories.proposals.add(proposal)
    iteration = PromptIteration(
        generation_id=generation.id,
        number=1,
        created_at=NOW,
        updated_at=NOW,
    )
    await prompt_repositories.iterations.add(iteration)

    await repositories.projects.delete(project.id)
    assert await prompt_repositories.generations.get(generation.id) is None
    assert await prompt_repositories.reviews.get(review.id) is None
    assert await prompt_repositories.proposals.get(proposal.id) is None
    assert await prompt_repositories.iterations.get(iteration.id) is None
