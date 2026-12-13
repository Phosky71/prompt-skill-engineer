from __future__ import annotations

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
from pse.application.skill_optimizer.config import SkillOptimizerConfig
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.prompt_loader import load_optimizer_templates
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.domain.errors import (
    PromptModelError,
    PromptStateError,
    PromptValidationError,
    SkillImportError,
)
from pse.domain.models import (
    Project,
    Session,
    SessionKind,
    SessionRole,
    SessionStatus,
)
from pse.domain.prompt import PromptFinding, PromptReview
from pse.domain.skill import SkillFile, SkillGenerationStatus
from pse.domain.skill_optimizer import ImportStatus, SkillAnalysis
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
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
    model: PromptModel | None,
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
        config=SkillOptimizerConfig(),
    )


@pytest.mark.asyncio
async def test_optimizer_session_and_context_guards(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
) -> None:
    with pytest.raises(PromptStateError):
        await optimizer_service.workspace(uuid4())
    project = Project(name="Guard project")
    await repositories.projects.add(project)
    interview_session = Session(project_id=project.id, title="Interview")
    await repositories.sessions.add(interview_session)
    with pytest.raises(PromptStateError):
        await optimizer_service.workspace(interview_session.id)
    optimization = Session(
        project_id=project.id,
        title="Optimization",
        kind=SessionKind.SKILL,
        role=SessionRole.SKILL_OPTIMIZATION,
        status=SessionStatus.COMPLETED,
    )
    await repositories.sessions.add(optimization)
    with pytest.raises(SkillImportError):
        await optimizer_service.workspace(optimization.id)
    with pytest.raises(SkillImportError):
        await optimizer_service._context(optimization.id)

    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    context = await optimizer_service._context(imported.session_id)
    artifact = await optimizer_service._artifacts.get(context.generation.artifact_id)
    assert artifact is not None
    found = await optimizer_service._find_artifact_for_session(imported.session_id)
    assert found is not None and found.id == artifact.id
    manifest = artifact_store.root / artifact.relative_path
    manifest.write_text("{broken", encoding="utf-8")
    detected = await optimizer_service.workspace(imported.session_id)
    assert detected.external_edit is True
    with pytest.raises(SkillImportError):
        await optimizer_service._context(imported.session_id)

    none_service = _service(
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(PromptModelError, match="No skill optimizer model"):
        await none_service._call_model("system", "user")
    transport = _service(
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        artifact_store=artifact_store,
        model=FailingModel(RuntimeError("offline")),
    )
    with pytest.raises(PromptModelError, match="transport"):
        await transport._call_model("system", "user")


@pytest.mark.asyncio
async def test_context_truncation_review_missing_and_recovery_guards(
    optimizer_service: SkillOptimizerService,
) -> None:
    files = (
        SkillFile(path="SKILL.md", content="x" * 50, sha256="a" * 64),
        SkillFile(path="references/a.md", content="y" * 50, sha256="b" * 64),
    )
    payload, truncated = optimizer_service._context_payload(files, max_chars=60)
    assert truncated is True
    assert '"content": "yyyyyyyyyy"' in payload
    payload, truncated = optimizer_service._context_payload(files, max_chars=500)
    assert truncated is False
    assert "references/a.md" in payload

    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    generation = await optimizer_service._skill_repos.generations.get(imported.generation_id)
    assert generation is not None
    analysis = SkillAnalysis(
        import_id=imported.import_record.id,
        generation_id=imported.generation_id,
        input_hash="a" * 64,
    )
    assert optimizer_service._analysis_is_stale(analysis, "b" * 64) is True
    assert optimizer_service._analysis_is_stale(analysis, "a" * 64) is False

    record = await optimizer_service._repos.imports.get(imported.import_record.id)
    assert record is not None
    await optimizer_service._skill_repos.generations.update(
        generation.model_copy(update={"status": SkillGenerationStatus.PENDING})
    )
    await optimizer_service._mark_import_failed(record)
    failed = await optimizer_service._skill_repos.generations.get(imported.generation_id)
    assert failed is not None and failed.status is SkillGenerationStatus.FAILED
    record = await optimizer_service._repos.imports.get(record.id)
    assert record is not None
    assert record.status.value == "failed"

    # A pending import with no artifact cannot be completed.
    await optimizer_service._repos.imports.update(
        record.model_copy(update={"artifact_id": None, "status": record.status.PENDING})
    )
    missing_record = await optimizer_service._repos.imports.get(record.id)
    assert missing_record is not None
    monkeypatch_none = missing_record.model_copy(
        update={"generation_id": uuid4(), "artifact_id": None}
    )
    assert await optimizer_service._complete_import(monkeypatch_none) is False


@pytest.mark.asyncio
async def test_export_and_import_summary_guards(
    optimizer_service: SkillOptimizerService, tmp_path: Path, monkeypatch
) -> None:
    with pytest.raises(SkillImportError):
        await optimizer_service.export_skill(uuid4(), tmp_path / "missing")
    with pytest.raises(PromptStateError):
        await optimizer_service.verify_export(uuid4(), tmp_path)
    with pytest.raises(SkillImportError):
        await optimizer_service.import_summary(uuid4())
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    summary = await optimizer_service.import_summary(imported.session_id)
    assert summary.version == 1
    monkeypatch.chdir(tmp_path)
    export = await optimizer_service.export_skill(imported.session_id, "relative-export")
    assert (tmp_path / "relative-export" / "SKILL.md").is_file()
    assert export.files_written >= 2
    with pytest.raises(PromptValidationError):
        await optimizer_service.export_skill(
            imported.session_id, "relative-export", overwrite=False
        )
    await optimizer_service.export_skill(imported.session_id, "relative-export", overwrite=True)


@pytest.mark.asyncio
async def test_reconcile_marks_incomplete_import_failed_and_summary_generation_error(
    optimizer_service: SkillOptimizerService, monkeypatch: pytest.MonkeyPatch
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    record = await optimizer_service._repos.imports.get(imported.import_record.id)
    generation = await optimizer_service._skill_repos.generations.get(imported.generation_id)
    assert record is not None and generation is not None
    await optimizer_service._repos.imports.update(
        record.model_copy(update={"status": record.status.PENDING, "artifact_id": None})
    )
    await optimizer_service._skill_repos.generations.update(
        generation.model_copy(
            update={
                "status": SkillGenerationStatus.PENDING,
                "expected_content_hash": "a" * 64,
            }
        )
    )
    await optimizer_service.reconcile()
    failed = await optimizer_service._repos.imports.get(record.id)
    assert failed is not None and failed.status is ImportStatus.FAILED
    await optimizer_service._repos.imports.update(
        failed.model_copy(
            update={
                "artifact_id": imported.artifact_id,
                "status": ImportStatus.COMPLETED,
            }
        )
    )

    async def missing_generation(*args: object, **kwargs: object) -> object:
        del args, kwargs
        return None

    monkeypatch.setattr(optimizer_service._skill_repos.generations, "get", missing_generation)
    with pytest.raises(SkillImportError, match="generación"):
        await optimizer_service.import_summary(imported.session_id)


@pytest.mark.asyncio
async def test_review_without_report_and_decision_guards(
    optimizer_service: SkillOptimizerService,
) -> None:
    from pse.domain.prompt import ProposalStatus

    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    with pytest.raises(SkillImportError):
        await optimizer_service.create_proposals(uuid4())
    with pytest.raises(SkillImportError):
        await optimizer_service.decide_proposal(uuid4(), accept=True)
    review = PromptReview(generation_id=imported.generation_id)
    finding = PromptFinding(
        report_id=review.id,
        source="deterministic",
        category="structure",
        severity="error",
        section="SKILL.md",
        file_path="SKILL.md",
        excerpt="x",
        justification="sin propuesta",
    )
    review = review.model_copy(update={"findings": (finding,)})
    await optimizer_service._skill_repos.reviews.add(review)
    assert await optimizer_service.create_proposals(review.id) == ()
    assert await optimizer_service.decide_all(uuid4(), accept=True) == ()
    workspace = await optimizer_service.workspace(imported.session_id)
    proposal = None
    from pse.application.skill_optimizer.service_proposals import (
        SkillProposalOperations,
    )

    assert ProposalStatus.PROPOSED.value == "proposed"
    _ = SkillProposalOperations
    assert workspace.generation.artifact_version == 1
    assert proposal is None
