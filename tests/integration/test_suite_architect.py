from __future__ import annotations

from pathlib import Path

import pytest

from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite.service import SuiteArchitectService
from pse.domain.suite import (
    DependencyKind,
    SuiteChangeItem,
    SuiteImpactClassification,
    SuiteStatus,
    SuiteVerdict,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


@pytest.mark.asyncio
async def test_suite_create_add_validate_and_export(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    tmp_path: Path,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await suite_service.create_suite(
        name="Review suite", description="Suite de revisión"
    )
    assert workspace.suite.version == 1
    added = await suite_service.add_member(
        workspace.suite.id,
        generation_id=imported.generation_id,
        responsibilities=("Revisar cambios",),
    )
    assert len(added.suite.members) == 1
    assert added.suite.version == 2
    review = await suite_service.validate_suite(workspace.suite.id)
    assert review.verdict in {SuiteVerdict.READY, SuiteVerdict.WARNINGS}
    assert not review.blockers
    versions = await suite_service.versions(workspace.suite.id)
    assert [version.version for version in versions] == [2, 1]
    exported = await suite_service.export_suite(workspace.suite.id, tmp_path / "suite-export")
    assert exported.skills_exported == 1
    checked, mismatches = await suite_service.verify_export(
        workspace.suite.id, tmp_path / "suite-export"
    )
    assert checked >= 2
    assert mismatches == ()


@pytest.mark.asyncio
async def test_suite_missing_dependency_collision_and_revert(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await suite_service.create_suite(name="Broken suite")
    added = await suite_service.add_member(workspace.suite.id, generation_id=imported.generation_id)
    suite = added.suite
    from pse.domain.suite import SuiteDependency

    broken = suite.model_copy(
        update={
            "version": suite.version + 1,
            "members": (
                *suite.members,
                suite.members[0].model_copy(update={"generation_id": imported.generation_id}),
            ),
            "dependencies": (
                SuiteDependency(
                    from_skill_id=suite.members[0].skill_id,
                    to_skill_id="missing-skill",
                    kind=DependencyKind.REQUIRED,
                ),
            ),
        }
    )
    saved = await suite_service.save_definition(
        suite.id,
        name=broken.name,
        description=broken.description,
        status=SuiteStatus.ACTIVE,
        members=broken.members,
        dependencies=broken.dependencies,
        contracts=broken.contracts,
        interfaces=broken.interfaces,
        conventions=broken.conventions,
    )
    review = await suite_service.validate_suite(suite.id)
    assert review.verdict is SuiteVerdict.BLOCKED
    assert any("duplicado" in item.justification for item in review.findings)
    assert any("inexistente" in item.justification for item in review.findings)
    reverted = await suite_service.revert_suite(suite.id, 2)
    assert reverted.suite.version > saved.suite.version
    assert len(reverted.suite.members) == 1


@pytest.mark.asyncio
async def test_suite_ai_suggestion_review_and_semantic_impact(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await suite_service.create_suite(name="AI suite")
    added = await suite_service.add_member(workspace.suite.id, generation_id=imported.generation_id)
    suggestion = await suite_service.suggest_structure(workspace.suite.id)
    assert suggestion.dependencies == ()
    review = await suite_service.review_suite(workspace.suite.id)
    assert review.verdict in {SuiteVerdict.READY, SuiteVerdict.WARNINGS}
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    item = SuiteChangeItem(
        skill_id=added.suite.members[0].skill_id,
        generation_id=imported.generation_id,
        proposal_ids=(proposals[0].id,),
    )
    impact = await suite_service.semantic_impact(workspace.suite.id, (item,))
    assert impact.classification in {
        SuiteImpactClassification.COMPATIBLE,
        SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE,
    }
    assert impact.summary


@pytest.mark.asyncio
async def test_suite_impact_and_coordinated_apply(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    tmp_path: Path,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await suite_service.create_suite(name="Impact suite")
    added = await suite_service.add_member(
        workspace.suite.id,
        generation_id=imported.generation_id,
        responsibilities=("Revisar cambios",),
    )
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    assert proposals
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    item = SuiteChangeItem(
        skill_id=added.suite.members[0].skill_id,
        generation_id=imported.generation_id,
        proposal_ids=(proposals[0].id,),
        description="Mejora de instrucción",
    )
    impact = await suite_service.analyze_impact(added.suite.id, (item,))
    assert impact.classification in {
        SuiteImpactClassification.COMPATIBLE,
        SuiteImpactClassification.POTENTIALLY_INCOMPATIBLE,
    }
    change = await suite_service.create_change_set(added.suite.id, (item,))
    applied = await suite_service.apply_change_set(
        change.id,
        confirm_impact=True,
        confirm_regression=True,
    )
    assert applied.suite.version == added.suite.version + 1
    assert applied.suite.members[0].pinned_version is not None
    config = applied.suite
    target = tmp_path / "suite-impact-export"
    await suite_service.export_suite(config.id, target)
    checked, mismatches = await suite_service.verify_export(config.id, target)
    assert checked >= 2
    assert mismatches == ()
