from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from pse.application.ports import Repositories
from pse.application.skill_architect.ports import SkillRepositories
from pse.domain.models import Project, Session, SessionKind, SessionStatus
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    IterationStatus,
    PromptFinding,
    PromptIteration,
    PromptProposal,
    PromptReview,
    ProposalStatus,
)
from pse.domain.skill import SkillFile, SkillGeneration, SkillGenerationStatus, SkillSection

NOW = datetime(2024, 1, 1, tzinfo=UTC)
HASH = "a" * 64


async def _parent(repositories: Repositories) -> tuple[Project, Session]:
    project = Project(name=f"Skill tests {uuid4().hex[:8]}")
    session = Session(
        project_id=project.id,
        title="Skill",
        kind=SessionKind.SKILL,
        status=SessionStatus.COMPLETED,
    )
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    return project, session


def _generation(project: Project, session: Session) -> SkillGeneration:
    content = "# Skill\n"
    return SkillGeneration(
        session_id=session.id,
        project_id=project.id,
        status=SkillGenerationStatus.GENERATED,
        template_version="1",
        skill_id="review-changes",
        name="Review changes",
        description="Review changes when the user asks.",
        sections=(
            SkillSection(
                key="purpose",
                title="Purpose",
                content="Review changes.",
                item_ids=(uuid4(),),
            ),
        ),
        files=(
            SkillFile(
                path="SKILL.md",
                content=content,
                sha256=hashlib.sha256(content.encode()).hexdigest(),
            ),
        ),
        spec_snapshot_hash=HASH,
        content_hash=HASH,
        expected_content_hash=HASH,
        created_at=NOW,
        updated_at=NOW,
    )


@pytest.mark.asyncio
async def test_skill_repositories_round_trip(
    repositories: Repositories,
    skill_repositories: SkillRepositories,
) -> None:
    project, session = await _parent(repositories)
    generation = _generation(project, session)
    await skill_repositories.generations.add(generation)
    assert await skill_repositories.generations.get(generation.id) == generation
    assert await skill_repositories.generations.latest_for_session(session.id) == generation

    finding = PromptFinding(
        report_id=uuid4(),
        source=FindingSource.DETERMINISTIC,
        category=FindingCategory.STRUCTURE,
        severity=FindingSeverity.WARNING,
        section="SKILL.md",
        excerpt="",
        justification="Aviso",
        created_at=NOW,
    )
    review = PromptReview(generation_id=generation.id, findings=(finding,), created_at=NOW)
    await skill_repositories.reviews.add(review)
    assert await skill_repositories.reviews.get(review.id) == review

    proposal = PromptProposal(
        generation_id=generation.id,
        report_id=review.id,
        section="SKILL.md",
        original_text="Skill",
        proposed_text="Skill concreta",
        justification="Mejora",
        created_at=NOW,
        updated_at=NOW,
    )
    await skill_repositories.proposals.add(proposal)
    accepted = proposal.model_copy(update={"status": ProposalStatus.ACCEPTED, "updated_at": NOW})
    assert await skill_repositories.proposals.update(accepted) is True
    assert await skill_repositories.proposals.list_for_report(review.id) == (accepted,)

    iteration = PromptIteration(
        generation_id=generation.id,
        number=1,
        proposal_ids=(proposal.id,),
        expected_content_hash=HASH,
        created_at=NOW,
        updated_at=NOW,
    )
    await skill_repositories.iterations.add(iteration)
    assert await skill_repositories.iterations.list_for_generation(generation.id) == (iteration,)
    applied = iteration.model_copy(
        update={
            "status": IterationStatus.APPLIED,
            "applied_version": 2,
            "updated_at": NOW,
        }
    )
    assert await skill_repositories.iterations.update(applied) is True
    assert await skill_repositories.iterations.list_pending() == ()

    pending = generation.model_copy(update={"status": SkillGenerationStatus.PENDING})
    await skill_repositories.generations.update(pending)
    assert await skill_repositories.generations.list_pending() == (pending,)


@pytest.mark.asyncio
async def test_skill_delete_cascades(
    repositories: Repositories,
    skill_repositories: SkillRepositories,
) -> None:
    project, session = await _parent(repositories)
    generation = _generation(project, session)
    await skill_repositories.generations.add(generation)
    review = PromptReview(generation_id=generation.id, created_at=NOW)
    await skill_repositories.reviews.add(review)
    proposal = PromptProposal(
        generation_id=generation.id,
        report_id=review.id,
        section="SKILL.md",
        original_text="Skill",
        proposed_text="Otra",
        justification="Mejora",
        created_at=NOW,
        updated_at=NOW,
    )
    await skill_repositories.proposals.add(proposal)
    iteration = PromptIteration(
        generation_id=generation.id, number=1, created_at=NOW, updated_at=NOW
    )
    await skill_repositories.iterations.add(iteration)
    await repositories.projects.delete(project.id)
    assert await skill_repositories.generations.get(generation.id) is None
    assert await skill_repositories.reviews.get(review.id) is None
    assert await skill_repositories.proposals.get(proposal.id) is None
    assert await skill_repositories.iterations.get(iteration.id) is None
