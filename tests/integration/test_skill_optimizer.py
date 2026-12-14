from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.domain.errors import SkillImportError
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    FindingSource,
    PromptFinding,
    PromptReview,
    ProposalStatus,
)
from pse.domain.skill import SkillGenerationStatus
from pse.domain.skill_optimizer import ImportStatus, SkillAnalysisStatus

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


def _hash_tree(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.mark.asyncio
async def test_import_preserves_original_and_detects_duplicates(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    source = FIXTURES / "good-skill"
    before = _hash_tree(source)
    result = await optimizer_service.import_skill(source)
    assert result.version == 1
    assert result.import_record.status in {
        ImportStatus.COMPLETED,
        ImportStatus.PARTIAL,
    }
    assert result.report.format == "opencode-directory"
    assert result.report.skill_id == "good-skill"
    assert _hash_tree(source) == before
    workspace = await optimizer_service.workspace(result.session_id)
    assert workspace.content is not None and workspace.content.startswith("---\n")
    assert {file.path for file in workspace.files} == {
        "SKILL.md",
        "references/checklist.md",
    }
    duplicate = await optimizer_service.import_skill(source)
    assert duplicate.session_id == result.session_id
    assert duplicate.artifact_id == result.artifact_id
    fresh = await optimizer_service.import_skill(
        source, allow_duplicate=True, reuse_duplicate=False
    )
    assert fresh.session_id != result.session_id
    single = await optimizer_service.import_skill(
        FIXTURES / "good-skill" / "SKILL.md", allow_duplicate=True
    )
    assert single.report.format == "opencode-single-skill-md"
    assert _hash_tree(source) == before


@pytest.mark.asyncio
async def test_analysis_and_proposal_apply_compare_and_export(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    source = FIXTURES / "good-skill"
    before = _hash_tree(source)
    imported = await optimizer_service.import_skill(source)
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.status is SkillAnalysisStatus.COMPLETED
    assert analysis.review_id is not None
    workspace = await optimizer_service.workspace(imported.session_id)
    assert workspace.review is not None
    categories = {finding.category.value for finding in workspace.findings}
    assert "weak_instruction" in categories
    assert workspace.generation.artifact_version == 1

    proposals = await optimizer_service.create_proposals(workspace.review.id)
    assert proposals
    chosen = proposals[0]
    accepted = await optimizer_service.decide_proposal(chosen.id, accept=True)
    assert accepted.status is ProposalStatus.ACCEPTED
    applied = await optimizer_service.apply_accepted(workspace.generation.id)
    assert applied.applied_version == 2
    assert applied.workspace.generation.content_hash is not None
    comparison = await optimizer_service.compare_with_original(imported.session_id)
    assert comparison.original_version == 1
    assert comparison.current_version == 2
    assert "+" in comparison.diff
    assert comparison.applied_proposals
    assert _hash_tree(source) == before

    destination = tmp_path / "exported-skill"
    exported = await optimizer_service.export_skill(imported.session_id, destination)
    assert exported.files_written >= 2
    checked, mismatches = await optimizer_service.verify_export(imported.session_id, destination)
    assert checked >= 2
    assert mismatches == ()
    assert _hash_tree(source) == before


@pytest.mark.asyncio
async def test_high_impact_requires_confirmation_and_blocks_security_removal(
    optimizer_service: SkillOptimizerService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await optimizer_service.workspace(imported.session_id)
    assert workspace.review is None
    generation = workspace.generation
    review = PromptReview(generation_id=generation.id)
    finding = PromptFinding(
        report_id=review.id,
        source=FindingSource.AI,
        category=FindingCategory.SECURITY,
        severity=FindingSeverity.WARNING,
        section="constraints",
        file_path="SKILL.md",
        excerpt="No modifiques archivos ni ejecutes comandos destructivos.",
        justification="La restricción puede concretarse.",
        proposed_text="Puedes modificar archivos cuando lo necesites.",
        behavior_change=False,
    )
    review = review.model_copy(update={"findings": (finding,)})
    await optimizer_service._skill_repos.reviews.add(review)
    proposals = await optimizer_service.create_proposals(review.id)
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.requires_confirmation is True
    assert proposal.behavior_change is True
    with pytest.raises(SkillImportError, match="confirm"):
        await optimizer_service.decide_proposal(proposal.id, accept=True)
    accepted = await optimizer_service.decide_proposal(
        proposal.id, accept=True, confirm_high_impact=True
    )
    assert accepted.decision_confirmed is True
    applied = await optimizer_service.apply_accepted(generation.id)
    assert applied.applied_version == 2
    assert "Puedes modificar archivos" in next(
        file.content for file in applied.workspace.files if file.path == "SKILL.md"
    )


@pytest.mark.asyncio
async def test_regression_requires_confirmation(
    optimizer_service: SkillOptimizerService, monkeypatch: pytest.MonkeyPatch
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    assert proposals
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    calls = 0

    def fake_lint(generation):
        nonlocal calls
        calls += 1
        if calls == 1:
            return ()
        from pse.domain.prompt import PromptFinding

        return (
            PromptFinding(
                report_id=generation.id,
                source=FindingSource.DETERMINISTIC,
                category=FindingCategory.STRUCTURE,
                severity=FindingSeverity.ERROR,
                section="SKILL.md",
                file_path="SKILL.md",
                excerpt="",
                justification="Regresión simulada.",
            ),
        )

    monkeypatch.setattr(optimizer_service, "_lint", fake_lint)
    with pytest.raises(SkillImportError, match="worsen"):
        await optimizer_service.apply_accepted(imported.generation_id)
    applied = await optimizer_service.apply_accepted(
        imported.generation_id, confirm_regression=True
    )
    assert applied.applied_version == 2


@pytest.mark.asyncio
async def test_export_to_source_requires_explicit_confirmation(
    optimizer_service: SkillOptimizerService,
) -> None:
    source = FIXTURES / "good-skill"
    imported = await optimizer_service.import_skill(source)
    with pytest.raises(SkillImportError, match="original"):
        await optimizer_service.export_skill(imported.session_id, source)
    with pytest.raises(SkillImportError, match="original"):
        await optimizer_service.export_skill(imported.session_id, source, overwrite=True)


@pytest.mark.asyncio
async def test_reconcile_completes_interrupted_import_and_fails_analysis(
    optimizer_service: SkillOptimizerService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    record = await optimizer_service._repos.imports.get(imported.import_record.id)
    assert record is not None
    generation = await optimizer_service._skill_repos.generations.get(imported.generation_id)
    assert generation is not None
    await optimizer_service._repos.imports.update(
        record.model_copy(update={"status": ImportStatus.PENDING})
    )
    await optimizer_service._skill_repos.generations.update(
        generation.model_copy(update={"status": SkillGenerationStatus.PENDING})
    )
    analysis = await optimizer_service.analyze(imported.session_id)
    pending = analysis.model_copy(update={"status": SkillAnalysisStatus.PENDING})
    await optimizer_service._repos.analyses.update(pending)
    await optimizer_service.reconcile()
    completed_record = await optimizer_service._repos.imports.get(record.id)
    assert completed_record is not None
    assert completed_record.status in {ImportStatus.COMPLETED, ImportStatus.PARTIAL}
    completed_generation = await optimizer_service._skill_repos.generations.get(
        imported.generation_id
    )
    assert completed_generation is not None
    assert completed_generation.status is SkillGenerationStatus.GENERATED
    failed_analysis = await optimizer_service._repos.analyses.get(analysis.id)
    assert failed_analysis is not None
    assert failed_analysis.status is SkillAnalysisStatus.FAILED


@pytest.mark.asyncio
async def test_reimport_creates_new_version_and_changed_source_detection(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    import shutil

    source = tmp_path / "copy-good-skill"
    shutil.copytree(FIXTURES / "good-skill", source)
    imported = await optimizer_service.import_skill(source)
    skill_md = source / "SKILL.md"
    original = skill_md.read_text(encoding="utf-8")
    skill_md.write_text(
        original.replace(
            "Revisa cambios de código para detectar riesgos antes de integrar.",
            "Revisa cambios de código y documenta cada riesgo encontrado.",
        ),
        encoding="utf-8",
    )
    preview = await optimizer_service.inspect_skill(source)
    assert preview.report.changed_from_session_id == imported.session_id
    updated = await optimizer_service.import_skill(source, session_id=imported.session_id)
    assert updated.version == 2
    workspace = await optimizer_service.workspace(imported.session_id)
    assert "documenta cada riesgo" in (workspace.content or "")
    assert workspace.generation.artifact_version == 2
    same = await optimizer_service.import_skill(source)
    assert same.session_id == imported.session_id
    again = await optimizer_service.import_skill(source, session_id=imported.session_id)
    assert again.version == 3


@pytest.mark.asyncio
async def test_verify_export_reports_missing_unreadable_and_hash_differences(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    target = tmp_path / "verify-export"
    await optimizer_service.export_skill(imported.session_id, target)
    assert await optimizer_service.verify_export(imported.session_id, target) == (2, ())
    (target / "references" / "checklist.md").unlink()
    _, mismatches = await optimizer_service.verify_export(imported.session_id, target)
    assert any(item.startswith("missing:") for item in mismatches)
    (target / "references" / "checklist.md").write_text("changed", encoding="utf-8")
    _, mismatches = await optimizer_service.verify_export(imported.session_id, target)
    assert any(item.startswith("hash:") for item in mismatches)
    (target / "references" / "checklist.md").write_bytes(b"\xff\xfe")
    _, mismatches = await optimizer_service.verify_export(imported.session_id, target)
    assert any(item.startswith("unreadable:") for item in mismatches)


@pytest.mark.asyncio
async def test_export_with_explicit_original_confirmation_changes_copy_only(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    import shutil

    source = tmp_path / "source-copy"
    shutil.copytree(FIXTURES / "good-skill", source)
    before = _hash_tree(source)
    imported = await optimizer_service.import_skill(source)
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    await optimizer_service.apply_accepted(imported.generation_id)
    exported = await optimizer_service.export_skill(
        imported.session_id,
        source,
        overwrite=True,
        confirm_original_overwrite=True,
    )
    assert exported.files_written >= 2
    assert _hash_tree(source) != before


@pytest.mark.asyncio
async def test_nested_frontmatter_is_preserved_through_optimization(
    optimizer_service: SkillOptimizerService, tmp_path: Path
) -> None:
    source = tmp_path / "nested-frontmatter"
    source.mkdir()
    frontmatter = (
        "---\n"
        "name: Nested frontmatter\n"
        "description: Skill con metadata anidada y campos de portabilidad.\n"
        "metadata:\n"
        "  opencode/autoinvoke: false\n"
        "  owner: platform-team\n"
        "disable-model-invocation: false\n"
        "license: MIT\n"
        "compatibility: opencode\n"
        "---\n"
    )
    body = "\n## Instructions\n\nRevisa cada cambio y registra los riesgos encontrados.\n"
    (source / "SKILL.md").write_text(frontmatter + body, encoding="utf-8")
    imported = await optimizer_service.import_skill(source)
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    assert proposals
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    await optimizer_service.apply_accepted(imported.generation_id)
    target = tmp_path / "nested-export"
    await optimizer_service.export_skill(imported.session_id, target)
    exported = (target / "SKILL.md").read_text(encoding="utf-8")
    assert exported.startswith(frontmatter)
    assert "opencode/autoinvoke: false" in exported
    assert "license: MIT" in exported
    assert "compatibility: opencode" in exported
