from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteRepositories
from pse.application.suite.prompt_loader import load_suite_templates
from pse.application.suite.service import SuiteArchitectService
from pse.domain.errors import SuiteError
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteChangeStatus,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


class FailingModel:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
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
    model: PromptModel | None,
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


@pytest.mark.asyncio
async def test_suite_base_lookup_snapshot_and_model_errors(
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
    with pytest.raises(SuiteError):
        await suite_service.get_suite(uuid4())
    with pytest.raises(SuiteError):
        await suite_service.workspace(uuid4())
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="Base edges")
    added = await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    assert added.suite.members
    assert await suite_service.available_skills()
    assert await suite_service.suites_for_generation(imported.generation_id)
    graph = await suite_service.graph_lines(created.suite.id)
    assert "DEPENDENCIAS" in graph[0]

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
    with pytest.raises(SuiteError, match="No suite model"):
        await none_model._call_model("s", "u")
    transport = _service(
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
        await transport._call_model("s", "u")


@pytest.mark.asyncio
async def test_suite_export_guards_and_verify_errors(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    tmp_path: Path,
) -> None:
    with pytest.raises(SuiteError):
        await suite_service.export_suite(uuid4(), tmp_path / "missing")
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="Export edges")
    await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    target = tmp_path / "suite-target"
    await suite_service.export_suite(created.suite.id, target)
    with pytest.raises(SuiteError, match="already"):
        await suite_service.export_suite(created.suite.id, target)
    file_target = tmp_path / "suite-file"
    file_target.write_text("x", encoding="utf-8")
    with pytest.raises(SuiteError):
        await suite_service.export_suite(created.suite.id, file_target)
    (target / "pse-suite.json").write_text("{bad", encoding="utf-8")
    checked, mismatches = await suite_service.verify_export(created.suite.id, target)
    assert checked == 0
    assert mismatches


@pytest.mark.asyncio
async def test_suite_impact_rejections_and_reconcile(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    suite_repositories: SuiteRepositories,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="Impact errors")
    added = await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    with pytest.raises(SuiteError):
        await suite_service.create_change_set(created.suite.id, ())
    item = SuiteChangeItem(
        skill_id=added.suite.members[0].skill_id,
        generation_id=imported.generation_id,
        proposal_ids=(uuid4(),),
    )
    impact = await suite_service.analyze_impact(created.suite.id, (item,))
    assert impact.classification.value == "incompatible"
    change = await suite_service.create_change_set(created.suite.id, (item,))
    with pytest.raises(SuiteError, match="confirmation"):
        await suite_service.apply_change_set(change.id)
    stale_suite = created.suite.model_copy(update={"version": created.suite.version + 1})
    await suite_repositories.suites.update(stale_suite)
    await suite_service.reconcile()

    applying = change.model_copy(
        update={
            "status": SuiteChangeStatus.APPLYING,
            "items": (item.model_copy(update={"before_artifact_version": 1}),),
        }
    )
    await suite_repositories.changes.update(applying)
    await suite_service.reconcile()
    recovered = await suite_repositories.changes.get(change.id)
    assert recovered is not None
    assert recovered.status is SuiteChangeStatus.FAILED


@pytest.mark.asyncio
async def test_suite_export_verify_edge_cases(
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="Verify edges")
    await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    target = tmp_path / "verify-suite"
    await suite_service.export_suite(created.suite.id, target)
    manifest = json.loads((target / "pse-suite.json").read_text(encoding="utf-8"))
    member = manifest["members"][0]
    skill_file = target / member["skill_id"] / member["files"][0]["path"]
    skill_file.unlink()
    assert any(
        item.startswith("missing:")
        for item in (await suite_service.verify_export(created.suite.id, target))[1]
    )
    skill_file.write_text("cambiado", encoding="utf-8")
    assert any(
        item.startswith("hash:")
        for item in (await suite_service.verify_export(created.suite.id, target))[1]
    )
    skill_file.write_bytes(b"\xff\xfe")
    assert any(
        item.endswith("SKILL.md")
        for item in (await suite_service.verify_export(created.suite.id, target))[1]
    )
    manifest["suite_version"] = 999
    (target / "pse-suite.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert any(
        item == "version:suite"
        for item in (await suite_service.verify_export(created.suite.id, target))[1]
    )
    monkeypatch.chdir(tmp_path)
    relative = await suite_service.export_suite(created.suite.id, "relative-suite")
    assert Path(relative.destination).is_dir()
    with pytest.raises(SuiteError):
        await suite_service.export_suite(created.suite.id, tmp_path / "missing-parent" / "suite")
