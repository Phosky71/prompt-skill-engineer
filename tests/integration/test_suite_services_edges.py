from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.pagination import Page
from pse.application.ports import Repositories
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite import service_impact
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteRepositories
from pse.application.suite.prompt_loader import load_suite_templates
from pse.application.suite.service import SuiteArchitectService
from pse.application.suite.service_base import SuiteServiceBase
from pse.domain.errors import (
    ArtifactIntegrityError,
    PersistenceError,
    PromptValidationError,
    PSEError,
    SuiteError,
)
from pse.domain.models import ArtifactKind
from pse.domain.skill import SkillGeneration, SkillGenerationStatus
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteChangeSet,
    SuiteChangeStatus,
    SuiteMember,
    SuiteReview,
    SuiteStatus,
    SuiteVerdict,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


class FailingModel:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def complete(self, request: object) -> object:
        raise self.error

    async def aclose(self) -> None:
        return None


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    model: object,
) -> SuiteArchitectService:
    return SuiteArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
        suite_templates=load_suite_templates(),
        config=SuiteConfig(),
    )


async def _accepted_item(
    optimizer_service: SkillOptimizerService, imported: object, skill_id: str
) -> SuiteChangeItem:
    analysis = await optimizer_service.analyze(imported.session_id)
    assert analysis.review_id is not None
    proposals = await optimizer_service.create_proposals(analysis.review_id)
    assert proposals
    await optimizer_service.decide_proposal(proposals[0].id, accept=True, confirm_high_impact=True)
    return SuiteChangeItem(
        skill_id=skill_id,
        generation_id=imported.generation_id,
        proposal_ids=(proposals[0].id,),
    )


async def _suite_with_member(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    name: str = "Edges suite",
) -> tuple[object, object]:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    workspace = await suite_service.create_suite(name=name)
    added = await suite_service.add_member(
        workspace.suite.id,
        generation_id=imported.generation_id,
        responsibilities=("Revisar cambios",),
    )
    return imported, added


@pytest.mark.asyncio
async def test_suite_base_snapshot_manifest_and_management_errors(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    assert suite_service.ai_available is True
    with pytest.raises(NotImplementedError):
        await SuiteServiceBase.analyze_impact(suite_service, uuid4(), ())

    imported, added = await _suite_with_member(suite_service, optimizer_service)
    suite = added.suite
    assert await suite_service.list_suites() == ((suite,), 1)

    with pytest.raises(SuiteError):
        await suite_service.remove_member(suite.id, "missing-skill")
    with pytest.raises(SuiteError):
        await suite_service.revert_suite(suite.id, 99)
    with pytest.raises(SuiteError):
        await suite_service.versions(uuid4())

    pending = SkillGeneration(
        session_id=imported.session_id,
        project_id=imported.import_record.project_id,
        artifact_id=None,
        status=SkillGenerationStatus.PENDING,
        template_version="1",
        skill_id="pending-skill",
        name="Pending",
        description="Sin manifiesto.",
        spec_snapshot_hash="a" * 64,
    )
    await skill_repositories.generations.add(pending)
    fabricated = SuiteMember(
        generation_id=pending.id,
        artifact_id=uuid4(),
        skill_id="pending-skill",
    )
    await suite_service.save_definition(
        suite.id,
        name=suite.name,
        description=suite.description,
        status=SuiteStatus.ACTIVE,
        members=(*suite.members, fabricated),
        dependencies=suite.dependencies,
        contracts=suite.contracts,
        interfaces=suite.interfaces,
        conventions=suite.conventions,
    )
    assert len(await SuiteServiceBase.snapshots(suite_service, suite)) == 1

    pinned = await suite_service.add_member(
        suite.id, generation_id=imported.generation_id, pinned_version=99
    )
    assert pinned.suite.members[-1].pinned_version == 99
    review = await suite_service.validate_suite(suite.id)
    assert any("sin artefacto" in item.justification for item in review.findings)

    original = artifact_store.list_versions

    async def paged(artifact_id: object, *, limit: int = 200, offset: int = 0) -> Page:
        page = await original(artifact_id, limit=limit, offset=0)
        return Page(items=page.items, total=2, limit=limit, offset=offset)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(artifact_store, "list_versions", paged)
    try:
        snapshots = await SuiteServiceBase.snapshots(suite_service, suite)
    finally:
        monkeypatch.undo()
    assert snapshots["good-skill"].available_versions == (1, 1)

    fake_page = Page(
        items=(
            SimpleNamespace(kind=ArtifactKind.PROMPT, session_id=uuid4()),
            SimpleNamespace(kind=ArtifactKind.SKILL, session_id=None),
            SimpleNamespace(kind=ArtifactKind.SKILL, session_id=uuid4()),
        ),
        total=3,
        limit=200,
        offset=0,
    )

    async def fake_list(*, limit: int = 200, offset: int = 0) -> Page:
        return fake_page

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(suite_service._repositories.artifacts, "list", fake_list)
    try:
        assert await suite_service.available_skills() == ()
    finally:
        monkeypatch.undo()

    raise_error_service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=FailingModel(SuiteError("model rejected")),
    )
    with pytest.raises(SuiteError, match="model rejected"):
        await SuiteServiceBase._call_model(raise_error_service, "system", "user")


@pytest.mark.asyncio
async def test_suite_impact_missing_inputs_and_replacements(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    skill_repositories: SkillRepositories,
    suite_repositories: SuiteRepositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service)
    suite_id = added.suite.id
    skill_id = added.suite.members[0].skill_id

    missing_item = SuiteChangeItem(skill_id="missing", generation_id=uuid4())
    impact = await suite_service.analyze_impact(suite_id, (missing_item,))
    assert any("no existe" in item.justification for item in impact.findings)

    pending = SkillGeneration(
        session_id=imported.session_id,
        project_id=imported.import_record.project_id,
        artifact_id=None,
        status=SkillGenerationStatus.PENDING,
        template_version="1",
        skill_id="pending-skill",
        name="Pending",
        description="Sin manifiesto.",
        spec_snapshot_hash="a" * 64,
    )
    await skill_repositories.generations.add(pending)
    impact = await suite_service.analyze_impact(
        suite_id,
        (SuiteChangeItem(skill_id="pending-skill", generation_id=pending.id),),
    )
    assert any("no tiene manifiesto" in item.justification for item in impact.findings)

    item = await _accepted_item(optimizer_service, imported, skill_id)
    original = service_impact.apply_skill_replacements

    def broken(generation: object, proposals: object) -> object:
        raise PromptValidationError("replacement failed")

    monkeypatch.setattr(service_impact, "apply_skill_replacements", broken)
    try:
        impact = await suite_service.analyze_impact(suite_id, (item,))
    finally:
        monkeypatch.setattr(service_impact, "apply_skill_replacements", original)
    assert any("no se puede aplicar" in finding.justification for finding in impact.findings)

    change = await suite_service.create_change_set(suite_id, (item,))
    with pytest.raises(SuiteError, match="does not exist"):
        await suite_service.apply_change_set(uuid4())
    applied = change.model_copy(update={"status": SuiteChangeStatus.APPLIED})
    await suite_repositories.changes.update(applied)
    with pytest.raises(SuiteError, match="not applicable"):
        await suite_service.apply_change_set(change.id)

    stale = await suite_service.save_definition(
        suite_id,
        name=added.suite.name,
        description=added.suite.description,
        status=SuiteStatus.ACTIVE,
        members=added.suite.members,
        dependencies=added.suite.dependencies,
        contracts=added.suite.contracts,
        interfaces=added.suite.interfaces,
        conventions=added.suite.conventions,
    )
    stale_change = await suite_service.create_change_set(suite_id, (item,))
    await suite_service.save_definition(
        suite_id,
        name=stale.suite.name,
        description=stale.suite.description,
        status=SuiteStatus.ACTIVE,
        members=stale.suite.members,
        dependencies=stale.suite.dependencies,
        contracts=stale.suite.contracts,
        interfaces=stale.suite.interfaces,
        conventions=stale.suite.conventions,
    )
    with pytest.raises(SuiteError, match="changed"):
        await suite_service.apply_change_set(
            stale_change.id, confirm_impact=True, confirm_regression=True
        )

    without_proposals = await suite_service.create_change_set(
        suite_id,
        (SuiteChangeItem(skill_id=skill_id, generation_id=imported.generation_id),),
    )
    with pytest.raises(SuiteError, match="accepted proposals"):
        await suite_service.apply_change_set(
            without_proposals.id, confirm_impact=True, confirm_regression=True
        )

    missing_generation = await suite_service.create_change_set(
        suite_id,
        (SuiteChangeItem(skill_id="ghost", generation_id=uuid4()),),
    )
    with pytest.raises(SuiteError, match="missing"):
        await suite_service.apply_change_set(
            missing_generation.id, confirm_impact=True, confirm_regression=True
        )


@pytest.mark.asyncio
async def test_suite_impact_regression_recompute_and_two_members(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    suite_repositories: SuiteRepositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "Regression")
    second = await optimizer_service.import_skill(FIXTURES / "ambiguous-skill")
    added = await suite_service.add_member(added.suite.id, generation_id=second.generation_id)
    suite = added.suite
    item = await _accepted_item(optimizer_service, imported, suite.members[0].skill_id)

    ready = SuiteReview(
        suite_id=suite.id,
        suite_version=suite.version,
        verdict=SuiteVerdict.READY,
    )
    blocked = SuiteReview(
        suite_id=suite.id,
        suite_version=suite.version,
        verdict=SuiteVerdict.BLOCKED,
    )
    calls = iter((ready, blocked))

    def fake_analyze(*args: object, **kwargs: object) -> SuiteReview:
        return next(calls)

    monkeypatch.setattr(service_impact, "analyze_suite", fake_analyze)
    impact = await suite_service.analyze_impact(suite.id, (item,))
    assert impact.regression is True
    assert impact.classification.value == "incompatible"
    assert any("empeora el veredicto" in finding.justification for finding in impact.findings)
    monkeypatch.undo()

    change = SuiteChangeSet(
        suite_id=suite.id,
        base_suite_version=suite.version,
        items=(item,),
        impact=None,
    )
    await suite_repositories.changes.add(change)
    applied = await suite_service.apply_change_set(
        change.id, confirm_impact=True, confirm_regression=True
    )
    assert applied.suite.version == suite.version + 1
    assert applied.suite.members[1].pinned_version == 1


@pytest.mark.asyncio
async def test_suite_impact_rollback_and_reconcile_failure(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "Rollback")
    item = await _accepted_item(optimizer_service, imported, added.suite.members[0].skill_id)
    change = await suite_service.create_change_set(added.suite.id, (item,))

    async def broken_update(suite: object) -> bool:
        raise PersistenceError("transaction failed")

    monkeypatch.setattr(suite_repositories.suites, "update", broken_update)
    with pytest.raises(SuiteError, match="rolled back"):
        await suite_service.apply_change_set(
            change.id, confirm_impact=True, confirm_regression=True
        )
    monkeypatch.undo()
    failed = await suite_repositories.changes.get(change.id)
    assert failed is not None
    assert failed.status is SuiteChangeStatus.FAILED
    assert "transaction failed" in (failed.error_message or "")

    applying = change.model_copy(
        update={
            "status": SuiteChangeStatus.APPLYING,
            "items": (item.model_copy(update={"before_artifact_version": 1}),),
        }
    )
    await suite_repositories.changes.update(applying)

    async def broken_revert(*args: object, **kwargs: object) -> object:
        raise ArtifactIntegrityError("revert failed")

    monkeypatch.setattr(artifact_store, "revert_version", broken_revert)
    await suite_service.reconcile()
    recovered = await suite_repositories.changes.get(change.id)
    assert recovered is not None
    assert recovered.status is SuiteChangeStatus.FAILED
    assert "Interrupted" in (recovered.error_message or "")


@pytest.mark.asyncio
async def test_suite_export_overwrite_symlink_failure_and_unresolved(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "Export")
    suite = added.suite
    target = tmp_path / "export-target"
    await suite_service.export_suite(suite.id, target)
    (target / "stale.txt").write_text("stale", encoding="utf-8")
    result = await suite_service.export_suite(suite.id, target, overwrite=True)
    assert result.files_written >= 2
    assert not (target / "stale.txt").exists()

    (target / "marker.txt").write_text("keep", encoding="utf-8")
    original_rename = Path.rename

    def failing_rename(self: Path, destination: Path) -> Path:
        if self.name.startswith(".pse-suite-") and not self.name.startswith(".pse-suite-backup-"):
            raise OSError("rename failed")
        return original_rename(self, destination)

    monkeypatch.setattr(Path, "rename", failing_rename)
    with pytest.raises(OSError):
        await suite_service.export_suite(suite.id, target, overwrite=True)
    monkeypatch.undo()
    assert (target / "marker.txt").read_text(encoding="utf-8") == "keep"

    monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    with pytest.raises(SuiteError, match="symlink"):
        await suite_service.export_suite(suite.id, tmp_path / "other")
    monkeypatch.undo()

    fabricated = SuiteMember(
        generation_id=uuid4(),
        artifact_id=uuid4(),
        skill_id="ghost-member",
    )
    await suite_service.save_definition(
        suite.id,
        name=suite.name,
        description=suite.description,
        status=SuiteStatus.ACTIVE,
        members=(*suite.members, fabricated),
        dependencies=suite.dependencies,
        contracts=suite.contracts,
        interfaces=suite.interfaces,
        conventions=suite.conventions,
    )
    with pytest.raises(SuiteError, match="resolvable"):
        await suite_service.export_suite(suite.id, tmp_path / "unresolved")


@pytest.mark.asyncio
async def test_suite_ai_none_model_and_filtered_findings(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "AI edges")
    second = await optimizer_service.import_skill(FIXTURES / "ambiguous-skill")
    added = await suite_service.add_member(added.suite.id, generation_id=second.generation_id)
    suite = added.suite
    item = SuiteChangeItem(
        skill_id=suite.members[0].skill_id,
        generation_id=imported.generation_id,
    )
    none_model = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    deterministic = await none_model.review_suite(suite.id)
    assert deterministic.findings is not None
    impact = await none_model.semantic_impact(suite.id, (item,))
    assert impact.suite_id == suite.id

    class Scripted:
        def __init__(self, responses: tuple[str, ...]) -> None:
            self.responses = list(responses)
            self.requests: list[object] = []

        async def complete(self, request: object) -> object:
            from pse.application.prompt_generation.ports import PromptModelResponse

            self.requests.append(request)
            return PromptModelResponse(
                content=self.responses.pop(0), provider="scripted", model="v1"
            )

        async def aclose(self) -> None:
            return None

    review_output = json.dumps(
        {
            "findings": [
                {
                    "category": "suite",
                    "severity": "warning",
                    "member_skill_id": suite.members[0].skill_id,
                    "contract_name": "",
                    "section": "purpose",
                    "excerpt": "",
                    "justification": "Hallazgo nuevo de la IA.",
                },
                {
                    "category": "suite",
                    "severity": "warning",
                    "member_skill_id": suite.members[0].skill_id,
                    "contract_name": "",
                    "section": "purpose",
                    "excerpt": "",
                    "justification": "Hallazgo nuevo de la IA.",
                },
                {
                    "category": "invalid",
                    "severity": "warning",
                    "member_skill_id": suite.members[0].skill_id,
                    "contract_name": "",
                    "section": "",
                    "excerpt": "",
                    "justification": "Categoría inválida.",
                },
                {
                    "category": "suite",
                    "severity": "warning",
                    "member_skill_id": "",
                    "contract_name": "missing-contract",
                    "section": "",
                    "excerpt": "",
                    "justification": "Contrato inválido.",
                },
            ]
        }
    )
    impact_output = json.dumps(
        {
            "findings": [
                {
                    "category": "impact",
                    "severity": "warning",
                    "member_skill_id": suite.members[0].skill_id,
                    "contract_name": "",
                    "section": "",
                    "excerpt": "",
                    "justification": "Impacto semántico de la IA.",
                },
                {
                    "category": "impact",
                    "severity": "invalid",
                    "member_skill_id": suite.members[0].skill_id,
                    "contract_name": "",
                    "section": "",
                    "excerpt": "",
                    "justification": "Severidad inválida.",
                },
                {
                    "category": "impact",
                    "severity": "warning",
                    "member_skill_id": "missing",
                    "contract_name": "",
                    "section": "",
                    "excerpt": "",
                    "justification": "Miembro inválido.",
                },
                {
                    "category": "impact",
                    "severity": "warning",
                    "member_skill_id": "",
                    "contract_name": "missing-contract",
                    "section": "",
                    "excerpt": "",
                    "justification": "Contrato inválido.",
                },
            ],
            "summary": "Resumen semántico.",
        }
    )
    suggestion_output = json.dumps(
        {
            "dependencies": [
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": suite.members[1].skill_id,
                    "kind": "required",
                    "version_constraint": "",
                    "reason": "dependencia válida",
                },
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": suite.members[0].skill_id,
                    "kind": "required",
                    "version_constraint": "",
                    "reason": "autodependencia inválida",
                },
            ],
            "contracts": [
                {
                    "name": "suggested",
                    "description": "",
                    "input_fields": [],
                    "output_fields": ["risk"],
                    "producers": [suite.members[0].skill_id],
                    "consumers": [suite.members[1].skill_id],
                },
                {
                    "name": "invalid",
                    "description": "",
                    "input_fields": [],
                    "output_fields": [],
                    "producers": ["missing"],
                    "consumers": [],
                },
            ],
            "interfaces": [
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": suite.members[1].skill_id,
                    "kind": "output",
                    "contract_name": "suggested",
                    "description": "",
                },
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": "missing",
                    "kind": "output",
                    "contract_name": "",
                    "description": "",
                },
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": suite.members[1].skill_id,
                    "kind": "output",
                    "contract_name": "missing",
                    "description": "",
                },
                {
                    "from_skill_id": suite.members[0].skill_id,
                    "to_skill_id": suite.members[0].skill_id,
                    "kind": "output",
                    "contract_name": "",
                    "description": "autointerfaz inválida",
                },
            ],
        }
    )
    model = Scripted((suggestion_output, review_output, impact_output))
    scripted = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    scripted._config = SuiteConfig(max_context_chars=300)
    suggestion = await scripted.suggest_structure(suite.id)
    assert len(str(getattr(model.requests[-1], "user_prompt", ""))) < 1_000
    assert len(suggestion.dependencies) == 1
    assert len(suggestion.contracts) == 1
    assert len(suggestion.interfaces) == 1
    review = await scripted.review_suite(suite.id)
    ai_findings = [item for item in review.findings if item.source.value == "ai"]
    assert len(ai_findings) == 1
    semantic = await scripted.semantic_impact(suite.id, (item,))
    assert semantic.summary == "Resumen semántico."
    assert sum(1 for finding in semantic.findings if finding.source.value == "ai") == 1


@pytest.mark.asyncio
async def test_suite_ai_transport_errors_are_wrapped(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    _, added = await _suite_with_member(suite_service, optimizer_service, "Transport")
    broken = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=FailingModel(RuntimeError("offline")),
    )
    with pytest.raises(SuiteError, match="transport"):
        await broken.suggest_structure(added.suite.id)

    class PSEFailing:
        async def complete(self, request: object) -> object:
            raise SuiteError("provider rejected")

        async def aclose(self) -> None:
            return None

    propagated = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=PSEFailing(),
    )
    with pytest.raises(PSEError, match="provider rejected"):
        await propagated.suggest_structure(added.suite.id)


@pytest.mark.asyncio
async def test_suite_impact_rolls_back_suite_and_proposals_after_late_failure(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    suite_repositories: SuiteRepositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "Late rollback")
    suite = added.suite
    item = await _accepted_item(optimizer_service, imported, suite.members[0].skill_id)
    change = await suite_service.create_change_set(suite.id, (item,))
    original_update = suite_repositories.changes.update

    async def failing_update(candidate: SuiteChangeSet) -> bool:
        if candidate.status is SuiteChangeStatus.APPLIED:
            raise RuntimeError("commit failed")
        return await original_update(candidate)

    monkeypatch.setattr(suite_repositories.changes, "update", failing_update)
    with pytest.raises(SuiteError, match="rolled back"):
        await suite_service.apply_change_set(
            change.id, confirm_impact=True, confirm_regression=True
        )
    restored = await suite_service.get_suite(suite.id)
    assert restored.version == suite.version
    assert restored.members[0].pinned_version == suite.members[0].pinned_version
    assert await suite_repositories.versions.get(suite.id, suite.version + 1) is None
    failed = await suite_repositories.changes.get(change.id)
    assert failed is not None
    assert failed.status is SuiteChangeStatus.FAILED
    proposal = await suite_service._skill_repos.proposals.get(item.proposal_ids[0])
    assert proposal is not None
    from pse.domain.prompt import ProposalStatus

    assert proposal.status is ProposalStatus.ACCEPTED


@pytest.mark.asyncio
async def test_suite_narrowed_catches_propagate_unexpected_errors(
    suite_service: SuiteArchitectService,
    optimizer_service: SkillOptimizerService,
    artifact_store: ArtifactStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported, added = await _suite_with_member(suite_service, optimizer_service, "Unexpected")
    item = await _accepted_item(optimizer_service, imported, added.suite.members[0].skill_id)

    def unexpected(generation: object, proposals: object) -> object:
        raise RuntimeError("unexpected bug")

    monkeypatch.setattr(service_impact, "apply_skill_replacements", unexpected)
    with pytest.raises(RuntimeError, match="unexpected bug"):
        await suite_service.analyze_impact(added.suite.id, (item,))
    monkeypatch.undo()

    async def unexpected_read(*args: object, **kwargs: object) -> object:
        raise RuntimeError("unexpected read")

    monkeypatch.setattr(artifact_store, "get_current", unexpected_read)
    with pytest.raises(RuntimeError, match="unexpected read"):
        await SuiteServiceBase.snapshots(suite_service, added.suite)
    monkeypatch.undo()
