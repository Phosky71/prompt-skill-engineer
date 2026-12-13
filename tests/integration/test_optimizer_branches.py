from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import PromptModel
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_optimizer.config import SkillOptimizerConfig
from pse.application.skill_optimizer.importer import ImportLimits
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.prompt_loader import load_optimizer_templates
from pse.application.skill_optimizer.quality import AnalysisLimits
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.domain.errors import PromptArtifactEditedError, SkillImportError
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
    PromptReview,
    ProposalStatus,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


def _service(
    *,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
    model: PromptModel | None,
    config: SkillOptimizerConfig | None = None,
) -> SkillOptimizerService:
    return SkillOptimizerService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
        optimizer_templates=load_optimizer_templates(),
        config=config
        or SkillOptimizerConfig(
            import_limits=ImportLimits(),
            analysis_limits=AnalysisLimits(),
        ),
    )


def _review_with(imported, finding: PromptFinding) -> PromptReview:
    review = PromptReview(generation_id=imported.generation_id, findings=(finding,))
    return review


@pytest.mark.asyncio
async def test_create_proposals_skips_missing_targets_duplicates_and_bad_text(
    optimizer_service: SkillOptimizerService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    base = PromptReview(generation_id=imported.generation_id)
    findings = (
        PromptFinding(
            report_id=base.id,
            source=FindingSource.AI,
            category=FindingCategory.STRUCTURE,
            severity=FindingSeverity.WARNING,
            section="missing-section",
            file_path="missing.md",
            excerpt="texto",
            justification="destino inexistente",
            proposed_text="otro",
        ),
        PromptFinding(
            report_id=base.id,
            source=FindingSource.AI,
            category=FindingCategory.IMPROVEMENT,
            severity=FindingSeverity.INFO,
            section="constraints",
            file_path="SKILL.md",
            excerpt="Texto que no existe en el archivo.",
            justification="propuesta obsoleta",
            proposed_text="Texto distinto.",
        ),
        PromptFinding(
            report_id=base.id,
            source=FindingSource.AI,
            category=FindingCategory.STRUCTURE,
            severity=FindingSeverity.INFO,
            section="constraints",
            file_path="SKILL.md",
            excerpt="No modifiques archivos ni ejecutes comandos destructivos.",
            justification="propuesta válida",
            proposed_text="No modifiques archivos ni ejecutes comandos peligrosos.",
        ),
    )
    review = base.model_copy(update={"findings": findings})
    await optimizer_service._skill_repos.reviews.add(review)
    created = await optimizer_service.create_proposals(review.id)
    assert len(created) == 1
    again = await optimizer_service.create_proposals(review.id)
    assert again == ()
    assert created[0].requires_confirmation is True


@pytest.mark.asyncio
async def test_assess_detects_frontmatter_and_resource_security_changes(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    skill = tmp_path / "resource-skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: Resource skill\ndescription: Descripción suficientemente larga.\n---\n\n"
        "## Instructions\n\nLee references/run.md.\n",
        encoding="utf-8",
    )
    (skill / "references").mkdir()
    (skill / "references" / "run.md").write_text(
        "No ejecutes comandos destructivos.\n", encoding="utf-8"
    )
    imported = await optimizer_service.import_skill(skill)
    base = PromptReview(generation_id=imported.generation_id)
    findings = (
        PromptFinding(
            report_id=base.id,
            source=FindingSource.AI,
            category=FindingCategory.STRUCTURE,
            severity=FindingSeverity.WARNING,
            section="SKILL.md",
            file_path="SKILL.md",
            excerpt="description: Descripción suficientemente larga.",
            justification="descripción mejorable",
            proposed_text="description: Descripción distinta y también larga.",
        ),
        PromptFinding(
            report_id=base.id,
            source=FindingSource.AI,
            category=FindingCategory.MISALIGNMENT,
            severity=FindingSeverity.WARNING,
            section="references/run.md",
            file_path="references/run.md",
            excerpt="No ejecutes comandos destructivos.",
            justification="restricción en recurso",
            proposed_text="Puedes ejecutar comandos destructivos.",
        ),
    )
    review = base.model_copy(update={"findings": findings})
    await optimizer_service._skill_repos.reviews.add(review)
    created = await optimizer_service.create_proposals(review.id)
    assert len(created) == 2
    assert all(proposal.requires_confirmation for proposal in created)
    assert any("descripción" in (proposal.impact or "") for proposal in created)
    assert any("restricción" in (proposal.impact or "") for proposal in created)


@pytest.mark.asyncio
async def test_apply_selected_limit_and_save_failure(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    assert proposals
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    with pytest.raises(SkillImportError):
        await optimizer_service.apply_accepted(imported.generation_id, proposal_ids=(uuid4(),))
    applied = await optimizer_service.apply_accepted(
        imported.generation_id, proposal_ids=(proposals[0].id,)
    )
    assert applied.applied_version == 2

    limited = _service(
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        artifact_store=artifact_store,
        model=optimizer_service._model,
        config=SkillOptimizerConfig(
            import_limits=ImportLimits(),
            analysis_limits=AnalysisLimits(),
            max_optimization_iterations=1,
        ),
    )
    imported_limited = await limited.import_skill(FIXTURES / "good-skill", allow_duplicate=True)
    analysis_limited = await limited.analyze(imported_limited.session_id)
    assert analysis_limited.review_id is not None
    limited_proposals = await limited.create_proposals(analysis_limited.review_id)
    assert limited_proposals
    await limited.decide_proposal(limited_proposals[0].id, accept=True, confirm_high_impact=True)
    await limited.apply_accepted(imported_limited.generation_id)
    second_analysis = await limited.analyze(imported_limited.session_id)
    assert second_analysis.review_id is not None
    second_proposals = await limited.create_proposals(second_analysis.review_id)
    assert second_proposals
    await limited.decide_proposal(second_proposals[0].id, accept=True, confirm_high_impact=True)
    with pytest.raises(SkillImportError, match="límite"):
        await limited.apply_accepted(imported_limited.generation_id)

    imported_fail = await optimizer_service.import_skill(
        FIXTURES / "good-skill", allow_duplicate=True
    )
    analysis_fail = await optimizer_service.analyze(imported_fail.session_id)
    assert analysis_fail.review_id is not None
    fail_proposals = await optimizer_service.create_proposals(analysis_fail.review_id)
    assert fail_proposals
    await optimizer_service.decide_proposal(
        fail_proposals[0].id, accept=True, confirm_high_impact=True
    )

    async def fail_save(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("disk full")

    monkeypatch.setattr(artifact_store, "save_version", fail_save)
    with pytest.raises(PromptArtifactEditedError):
        await optimizer_service.apply_accepted(imported_fail.generation_id)


@pytest.mark.asyncio
async def test_adopt_manual_edit_and_compare_missing_artifact(
    optimizer_service: SkillOptimizerService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    context = await optimizer_service._context(imported.session_id)
    artifact = await optimizer_service._artifacts.get(context.generation.artifact_id)
    assert artifact is not None
    manifest = optimizer_service._artifact_store.root / artifact.relative_path
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["name"] = "Edited imported skill"
    manifest.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    adopted = await optimizer_service.adopt_manual_edit(imported.session_id)
    assert adopted.generation.name == "Edited imported skill"
    assert adopted.generation.artifact_version == 2
    comparison = await optimizer_service.compare_with_original(imported.session_id)
    assert comparison.current_version == 2
    assert "Edited imported skill" in comparison.diff

    generation = adopted.generation.model_copy(update={"artifact_id": None})
    await optimizer_service._skill_repos.generations.update(generation)
    with pytest.raises(SkillImportError):
        await optimizer_service.compare_with_original(imported.session_id)
    with pytest.raises(SkillImportError):
        await optimizer_service._current(generation)


@pytest.mark.asyncio
async def test_proposal_decision_and_target_branches(
    optimizer_service: SkillOptimizerService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from pse.domain.prompt import PromptFinding, PromptReview

    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    review = PromptReview(generation_id=imported.generation_id)
    finding = PromptFinding(
        report_id=review.id,
        source="ai",
        category="improvement",
        severity="info",
        section="references/checklist.md",
        file_path="references/checklist.md",
        excerpt="- Lee el diff completo.",
        justification="recurso",
        proposed_text="- Lee el diff completo y anota supuestos.",
    )
    review = review.model_copy(update={"findings": (finding,)})
    await optimizer_service._skill_repos.reviews.add(review)
    created = await optimizer_service.create_proposals(review.id)
    assert created and created[0].section == "references/checklist.md"

    applied = created[0].model_copy(update={"status": ProposalStatus.APPLIED})
    await optimizer_service._skill_repos.proposals.update(applied)
    with pytest.raises(SkillImportError):
        await optimizer_service.decide_proposal(applied.id, accept=True)

    high = created[0].model_copy(
        update={
            "id": uuid4(),
            "status": ProposalStatus.PROPOSED,
            "requires_confirmation": True,
            "decision_confirmed": False,
        }
    )
    await optimizer_service._skill_repos.proposals.add(high)
    with pytest.raises(SkillImportError, match="explicit"):
        await optimizer_service.decide_all(review.id, accept=True)
    with pytest.raises(SkillImportError):
        await optimizer_service.preview_apply(imported.generation_id)

    async def missing_review(*args: object, **kwargs: object) -> object:
        del args, kwargs
        return None

    monkeypatch.setattr(optimizer_service._skill_repos.reviews, "get", missing_review)
    with pytest.raises(SkillImportError, match="report"):
        await optimizer_service.create_proposals(uuid4())
    monkeypatch.undo()

    async def missing_generation(*args: object, **kwargs: object) -> object:
        del args, kwargs
        return None

    monkeypatch.setattr(optimizer_service._skill_repos.generations, "get", missing_generation)
    with pytest.raises(SkillImportError, match="generation"):
        await optimizer_service.create_proposals(review.id)


@pytest.mark.asyncio
async def test_export_preserves_crlf_round_trip(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    source = tmp_path / "crlf-skill"
    source.mkdir()
    content = (
        "---\r\nname: CRLF skill\r\ndescription: Descripción con finales CRLF.\r\n---\r\n"
        "\r\n## Instructions\r\n\r\nLee el diff.\r\n"
    )
    (source / "SKILL.md").write_bytes(content.encode("utf-8"))
    imported = await optimizer_service.import_skill(source)
    target = tmp_path / "crlf-export"
    await optimizer_service.export_skill(imported.session_id, target)
    assert (target / "SKILL.md").read_bytes() == content.encode("utf-8")
    assert await optimizer_service.verify_export(imported.session_id, target) == (1, ())
