from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from pse.application.artifacts import ArtifactStore, StoredVersion
from pse.application.interview.engine import InterviewService
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.config import (
    SkillArchitectConfig,
    required_skill_sections,
)
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_architect.schemas import SkillGenerationOutput
from pse.application.skill_architect.service import SkillArchitectService
from pse.application.skill_manifest import parse_skill_manifest
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptModelError,
    PromptStateError,
    PromptValidationError,
)
from pse.domain.models import ArtifactKind, SessionKind, SpecificationStatus
from pse.domain.prompt import (
    PromptIteration,
    PromptProposal,
    PromptReview,
    ProposalStatus,
)
from pse.domain.skill import SkillFileKind, SkillGenerationStatus
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


class ScriptedModel:
    def __init__(self, responses: tuple[str | Exception, ...]) -> None:
        self.responses = list(responses)
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return PromptModelResponse(content=item, provider="scripted", model="v1")

    async def aclose(self) -> None:
        return None


async def _complete(interview: InterviewService, title: str = "Skill adversarial"):
    project = await interview.get_or_create_project(f"Project {uuid4().hex[:8]}")
    result = await interview.start_interview(
        project_id=project.id,
        title=title,
        idea="Quiero una skill para revisar cambios",
        kind=SessionKind.SKILL,
    )
    result = await interview.submit_answer(
        result.snapshot.session.id, "Revisar cambios y señalar riesgos."
    )
    return await interview.confirm_inferences(result.snapshot.session.id)


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    model: PromptModel | None,
    config: SkillArchitectConfig | None = None,
) -> SkillArchitectService:
    return SkillArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_skill_templates(),
        config=config
        or SkillArchitectConfig(
            language=settings.interview_language,
            max_repair_attempts=settings.skill_max_repair_attempts,
            max_optimization_iterations=settings.skill_max_optimization_iterations,
        ),
    )


def _output(
    state: Any,
    *,
    skill_id: str = "review-changes",
    include_pending: bool = False,
    missing: str | None = None,
    unknown_key: bool = False,
    unknown_item: bool = False,
    uncovered: bool = False,
    resource: dict[str, object] | None = None,
) -> SkillGenerationOutput:
    dimensions = (
        ("purpose", "Purpose", ("purpose",)),
        ("responsibilities", "Responsibilities", ("responsibilities",)),
        ("scope", "Scope", ("scope",)),
        ("triggers", "When to use", ("triggers",)),
        ("instructions", "Instructions", ("responsibilities", "scope", "triggers")),
        ("inputs", "Inputs", ("inputs",)),
        ("outputs", "Outputs", ("outputs",)),
        ("tools", "Tools", ("tools",)),
        ("constraints", "Constraints", ("constraints",)),
        ("dependencies", "Dependencies", ("dependencies",)),
        ("quality_criteria", "Quality criteria", ("quality",)),
        ("risks", "Risks", ("risks",)),
    )
    by_dimension: dict[str, list[object]] = {}
    for item in state.items:
        if item.status is SpecificationStatus.CONFIRMED or (
            include_pending and item.status is SpecificationStatus.PENDING
        ):
            by_dimension.setdefault(item.dimension, []).append(item)
    sections = []
    for key, title, dims in dimensions:
        if key == missing:
            continue
        selected = [item for dim in dims for item in by_dimension.get(dim, [])]
        if uncovered and key == "instructions":
            continue
        if not selected:
            continue
        sections.append(
            {
                "key": key,
                "title": title,
                "content": f"{title}: contenido verificable.",
                "item_ids": [str(uuid4()) if unknown_item else str(item.id) for item in selected],
            }
        )
    if unknown_key:
        sections.append(
            {
                "key": "invented",
                "title": "Invented",
                "content": "No permitido.",
                "item_ids": [str(state.items[0].id)],
            }
        )
    resources = [resource] if resource is not None else []
    return SkillGenerationOutput.model_validate(
        {
            "skill_id": skill_id,
            "name": "Review changes",
            "description": "Review changes when the user asks for a code review.",
            "sections": sections,
            "resources": resources,
        }
    )


@pytest.mark.asyncio
async def test_skill_generation_validation_edges(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
) -> None:
    completed = await _complete(skill_interview_service)
    session_id = completed.snapshot.session.id
    state = await skill_service._state(session_id)
    required = required_skill_sections(state)
    for output in (
        _output(state, missing="instructions"),
        _output(state, unknown_key=True),
        _output(state, unknown_item=True),
        _output(state, missing="inputs"),
        _output(
            state,
            resource={
                "path": "../escape.md",
                "content": "x",
                "kind": "reference",
            },
        ),
        _output(
            state,
            resource={"path": "other/x.md", "content": "x", "kind": "reference"},
        ),
        _output(
            state,
            resource={"path": "references/x.md", "content": " ", "kind": "reference"},
        ),
    ):
        with pytest.raises(PromptValidationError):
            skill_service._validate_output(output, state, required)


@pytest.mark.asyncio
async def test_skill_generation_guards_and_artifact_failure(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    completed = await _complete(skill_interview_service, "Failure")
    session_id = completed.snapshot.session.id
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(PromptModelError, match="No skill model"):
        await service.generate(session_id)

    async def fail_create(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("disk full")

    model = ScriptedModel((_output(completed.snapshot.specification).model_dump_json(),))
    failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    monkeypatch.setattr(artifact_store, "create_artifact", fail_create)
    with pytest.raises(RuntimeError):
        await failing.generate(session_id)


@pytest.mark.asyncio
async def test_skill_read_review_and_export_guards(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    tmp_path: Path,
) -> None:
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel(()),
    )
    with pytest.raises(PromptStateError):
        await service.workspace(uuid4())
    with pytest.raises(PromptValidationError):
        await service.review(uuid4())
    with pytest.raises(PromptValidationError):
        await service.create_proposals(uuid4())
    with pytest.raises(PromptValidationError):
        await service.decide_proposal(uuid4(), accept=True)
    with pytest.raises(PromptValidationError):
        await service.adopt_manual_edit(uuid4())
    with pytest.raises(PromptValidationError):
        await service.export_skill(uuid4(), tmp_path / "missing")

    completed = await _complete(skill_interview_service, "Guards")
    workspace = await skill_service.generate(completed.snapshot.session.id)
    assert workspace.generation is not None and workspace.artifact is not None
    manifest = artifact_store.root / workspace.artifact.relative_path
    manifest.write_text("{}", encoding="utf-8")
    detected = await skill_service.workspace(completed.snapshot.session.id)
    assert detected.external_edit is True
    with pytest.raises(PromptArtifactEditedError):
        await skill_service.review(workspace.generation.id)
    with pytest.raises(PromptValidationError):
        await skill_service.adopt_manual_edit(completed.snapshot.session.id)


@pytest.mark.asyncio
async def test_skill_apply_and_export_guards(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    tmp_path: Path,
) -> None:
    completed = await _complete(skill_interview_service, "Apply guards")
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None
    with pytest.raises(PromptValidationError, match="aceptadas"):
        await skill_service.apply_accepted(workspace.generation.id)
    review = await skill_service.review(workspace.generation.id)
    proposals = await skill_service.create_proposals(review.id)
    assert proposals
    await skill_service.decide_proposal(proposals[0].id, accept=True)
    await skill_service.decide_proposal(proposals[0].id, accept=False)
    with pytest.raises(PromptValidationError):
        await skill_service.decide_proposal(proposals[0].id, accept=True)

    stale = PromptProposal(
        generation_id=workspace.generation.id,
        report_id=review.id,
        section="SKILL.md",
        original_text="texto inexistente",
        proposed_text="x",
        justification="obsoleta",
        status=ProposalStatus.ACCEPTED,
    )
    await skill_repositories.proposals.add(stale)
    with pytest.raises(PromptValidationError, match="obsoleta"):
        await skill_service.apply_accepted(workspace.generation.id, proposal_ids=(stale.id,))

    target = tmp_path / "target"
    target.write_text("file", encoding="utf-8")
    with pytest.raises(PromptValidationError, match="directorio"):
        await skill_service.export_skill(session_id, target)
    target.unlink()
    target.mkdir()
    with pytest.raises(PromptValidationError, match="existe"):
        await skill_service.export_skill(session_id, target)
    fresh = tmp_path / "fresh"
    exported = await skill_service.export_skill(session_id, fresh)
    assert exported.files_written
    with pytest.raises(PromptValidationError, match="existe"):
        await skill_service.export_skill(session_id, fresh)


@pytest.mark.asyncio
async def test_skill_recovery_reconciles_generations_and_iterations(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    completed = await _complete(skill_interview_service, "Recovery")
    workspace = await skill_service.generate(completed.snapshot.session.id)
    assert workspace.generation is not None and workspace.artifact is not None
    current = await artifact_store.get_current(workspace.artifact.id)

    pending = workspace.generation.model_copy(
        update={
            "id": uuid4(),
            "status": SkillGenerationStatus.PENDING,
            "artifact_id": workspace.artifact.id,
            "artifact_version": None,
            "content_hash": None,
            "expected_content_hash": current.version.content_hash,
        }
    )
    await skill_repositories.generations.add(pending)
    mismatched = pending.model_copy(update={"id": uuid4(), "expected_content_hash": "f" * 64})
    await skill_repositories.generations.add(mismatched)
    no_artifact = pending.model_copy(update={"id": uuid4(), "artifact_id": None})
    await skill_repositories.generations.add(no_artifact)
    await skill_service.reconcile()
    recovered = await skill_repositories.generations.get(pending.id)
    assert recovered is not None and recovered.status is SkillGenerationStatus.GENERATED
    failed_generation = await skill_repositories.generations.get(mismatched.id)
    assert failed_generation is not None
    assert failed_generation.status is SkillGenerationStatus.FAILED

    report = PromptReview(generation_id=workspace.generation.id)
    await skill_repositories.reviews.add(report)
    proposal = PromptProposal(
        generation_id=workspace.generation.id,
        report_id=report.id,
        section="SKILL.md",
        original_text="x",
        proposed_text="y",
        justification="recuperación",
    )
    await skill_repositories.proposals.add(proposal)
    iteration = PromptIteration(
        generation_id=workspace.generation.id,
        number=1,
        expected_content_hash=current.version.content_hash,
        proposal_ids=(proposal.id,),
    )
    await skill_repositories.iterations.add(iteration)
    bad_iteration = PromptIteration(
        generation_id=workspace.generation.id,
        number=2,
        expected_content_hash="e" * 64,
    )
    await skill_repositories.iterations.add(bad_iteration)
    orphan_stored = await artifact_store.create_artifact(
        project_id=workspace.generation.project_id,
        session_id=workspace.generation.session_id,
        kind=ArtifactKind.SKILL,
        title="Orphan skill",
        relative_path=f"skills/{workspace.generation.session_id}/orphan.json",
        content="{}",
        author="PSE",
    )
    orphan_generation = workspace.generation.model_copy(
        update={"id": uuid4(), "artifact_id": orphan_stored.artifact.id}
    )
    await skill_repositories.generations.add(orphan_generation)
    orphan_iteration = PromptIteration(
        generation_id=orphan_generation.id,
        number=3,
        expected_content_hash=current.version.content_hash,
    )
    await skill_repositories.iterations.add(orphan_iteration)
    missing_generation_iteration = PromptIteration(
        generation_id=no_artifact.id,
        number=4,
        expected_content_hash=current.version.content_hash,
    )
    await skill_repositories.iterations.add(missing_generation_iteration)
    original_get_current = artifact_store.get_current

    async def selective_get_current(artifact_id: UUID) -> StoredVersion:
        if artifact_id == orphan_stored.artifact.id:
            raise ArtifactIntegrityError("orphan artifact")
        return await original_get_current(artifact_id)

    monkeypatch.setattr(artifact_store, "get_current", selective_get_current)
    await skill_service.reconcile()
    applied = await skill_repositories.iterations.get(iteration.id)
    assert applied is not None and applied.status.value == "applied"
    applied_proposal = await skill_repositories.proposals.get(proposal.id)
    assert applied_proposal is not None and applied_proposal.status is ProposalStatus.APPLIED
    failed_iteration = await skill_repositories.iterations.get(bad_iteration.id)
    assert failed_iteration is not None and failed_iteration.status.value == "failed"
    orphan_failed = await skill_repositories.iterations.get(orphan_iteration.id)
    assert orphan_failed is not None and orphan_failed.status.value == "failed"
    missing_failed = await skill_repositories.iterations.get(missing_generation_iteration.id)
    assert missing_failed is not None and missing_failed.status.value == "failed"


@pytest.mark.asyncio
async def test_skill_regeneration_and_insufficient_spec(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    repositories: Repositories,
) -> None:
    completed = await _complete(skill_interview_service, "Regenerate")
    session_id = completed.snapshot.session.id
    first = await skill_service.generate(session_id)
    second = await skill_service.generate(session_id)
    assert first.artifact is not None and second.artifact is not None
    assert second.artifact.current_version == 2

    state = first.specification.model_copy(update={"items": (first.specification.items[0],)})
    specification = await repositories.specifications.get(session_id)
    assert specification is not None
    await repositories.specifications.save(specification.model_copy(update={"state": state}))
    with pytest.raises(PromptValidationError, match="suficiente"):
        await skill_service.generate(session_id)


@pytest.mark.asyncio
async def test_skill_review_ai_repair_and_apply_failures(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    completed = await _complete(skill_interview_service, "Review failure")
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None
    failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel(("{bad", "{bad")),
    )
    with pytest.raises(PromptModelError):
        await failing.review(workspace.generation.id)

    review_json = json.dumps(
        {
            "findings": [
                {
                    "category": "ambiguity",
                    "severity": "warning",
                    "section": "missing-section",
                    "excerpt": "x",
                    "justification": "Ubicación inválida",
                }
            ]
        }
    )
    discarded = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel((review_json,)),
    )
    report = await discarded.review(workspace.generation.id)
    assert any("descartados" in finding.justification for finding in report.findings)

    accepted = (await skill_service.review(workspace.generation.id)).findings
    del accepted
    review = await skill_service.review(workspace.generation.id)
    proposals = await skill_service.create_proposals(review.id)
    if proposals:
        await skill_service.decide_proposal(proposals[0].id, accept=True)

        async def fail_save(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("disk full")

        monkeypatch.setattr(artifact_store, "save_version", fail_save)
        with pytest.raises(PromptValidationError, match="guardar"):
            await skill_service.apply_accepted(
                workspace.generation.id, proposal_ids=(proposals[0].id,)
            )


@pytest.mark.asyncio
async def test_skill_load_model_and_manifest_errors(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    interview_service: InterviewService,
    skill_service: SkillArchitectService,
) -> None:
    project = await interview_service.get_or_create_project("Prompt kind")
    prompt = await interview_service.start_interview(
        project_id=project.id, title="Prompt", idea="Idea"
    )
    with pytest.raises(PromptStateError, match="skill"):
        await skill_service.workspace(prompt.snapshot.session.id)

    none_model = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(PromptModelError, match="No skill model"):
        await none_model._call_model("system", "user")

    transport = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel((RuntimeError("offline"),)),
    )
    with pytest.raises(PromptModelError, match="transport"):
        await transport._call_model("system", "user")
    with pytest.raises(PromptValidationError, match="manifiesto"):
        parse_skill_manifest("{}")


@pytest.mark.asyncio
async def test_skill_service_container_errors(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    interview_service: InterviewService,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    prompt_project = await interview_service.get_or_create_project("Prompt errors")
    prompt = await interview_service.start_interview(
        project_id=prompt_project.id, title="Prompt", idea="Idea"
    )
    with pytest.raises(PromptStateError):
        await skill_service.generate(prompt.snapshot.session.id)

    completed = await _complete(skill_interview_service, "Container")
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None and workspace.artifact is not None
    valid = json.loads(
        (artifact_store.root / workspace.artifact.relative_path).read_text(encoding="utf-8")
    )
    valid["files"][0]["content"] = "# Cambiado\n"
    import hashlib

    valid["files"][0]["sha256"] = hashlib.sha256(b"# Cambiado\n").hexdigest()
    (artifact_store.root / workspace.artifact.relative_path).write_text(
        json.dumps(valid, ensure_ascii=False), encoding="utf-8"
    )
    detected = await skill_service.workspace(session_id)
    assert detected.external_edit is True
    with pytest.raises(PromptArtifactEditedError):
        await skill_service._current(workspace.artifact.id, workspace.generation)

    pending = workspace.generation.model_copy(
        update={
            "id": uuid4(),
            "status": SkillGenerationStatus.PENDING,
            "artifact_id": None,
            "created_at": datetime(2000, 1, 1, tzinfo=UTC),
            "updated_at": datetime(2000, 1, 1, tzinfo=UTC),
        }
    )
    await skill_repositories.generations.add(pending)
    with pytest.raises(PromptValidationError):
        await skill_service.review(pending.id)
    with pytest.raises(PromptValidationError):
        await skill_service.create_proposals(uuid4())
    with pytest.raises(PromptValidationError):
        await skill_service.apply_accepted(uuid4())
    with pytest.raises(PromptValidationError):
        await skill_service.export_skill(uuid4(), tmp_path / "none")

    with pytest.raises(PromptValidationError):
        parse_skill_manifest("not json")
    with pytest.raises(PromptValidationError):
        parse_skill_manifest('{"format":"bad"}')

    transport = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel((RuntimeError("offline"),)),
    )
    with pytest.raises(PromptModelError, match="transport"):
        await transport._call_model("system", "user")


@pytest.mark.asyncio
async def test_skill_service_direct_error_branches(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    completed = await _complete(skill_interview_service, "Direct errors")
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None and workspace.artifact is not None
    bad_hash = workspace.generation.model_copy(update={"content_hash": "a" * 64})
    with pytest.raises(PromptArtifactEditedError):
        await skill_service._current(workspace.artifact.id, bad_hash)
    with pytest.raises(PromptStateError):
        await skill_service._load_closed(uuid4())

    pending = workspace.generation.model_copy(
        update={
            "id": uuid4(),
            "status": SkillGenerationStatus.PENDING,
            "artifact_id": None,
            "created_at": datetime(2000, 1, 1, tzinfo=UTC),
            "updated_at": datetime(2000, 1, 1, tzinfo=UTC),
        }
    )
    await skill_repositories.generations.add(pending)
    with pytest.raises(PromptValidationError):
        await skill_service.review(pending.id)

    review = await skill_service.review(workspace.generation.id)
    with pytest.raises(PromptValidationError):
        await skill_service.create_proposals(uuid4())
    await skill_service.decide_all(review.id, accept=True)

    missing_section = PromptProposal(
        generation_id=workspace.generation.id,
        report_id=review.id,
        section="missing",
        original_text="x",
        proposed_text="y",
        justification="destino inexistente",
    )
    with pytest.raises(PromptValidationError, match="destino"):
        skill_service._apply_replacements(workspace.generation, [missing_section])

    parentless = tmp_path / "missing" / "skill"
    with pytest.raises(PromptValidationError, match="padre"):
        await skill_service.export_skill(session_id, parentless)
    file_target = tmp_path / "file"
    file_target.write_text("x", encoding="utf-8")
    with pytest.raises(PromptValidationError, match="directorio"):
        await skill_service.export_skill(session_id, file_target)

    with pytest.raises(PromptValidationError):
        await skill_service.adopt_manual_edit(uuid4())


@pytest.mark.asyncio
async def test_skill_validation_pending_uncovered_scripts_and_manifest_edges(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
) -> None:
    completed = await _complete(skill_interview_service, "Validation edges")
    state = await skill_service._state(completed.snapshot.session.id)
    base = state.items[0]
    pending = base.model_copy(update={"id": uuid4(), "status": SpecificationStatus.PENDING})
    pending_state = state.model_copy(update={"items": (*state.items, pending)})
    with pytest.raises(PromptValidationError, match="pendientes"):
        skill_service._validate_output(
            _output(pending_state, include_pending=True),
            pending_state,
            required_skill_sections(pending_state),
        )

    unknown = base.model_copy(
        update={
            "id": uuid4(),
            "dimension": "unmapped",
            "status": SpecificationStatus.INFERRED,
        }
    )
    unknown_state = state.model_copy(update={"items": (*state.items, unknown)})
    skill_service._validate_output(
        _output(unknown_state),
        unknown_state,
        required_skill_sections(unknown_state),
    )

    risk = base.model_copy(
        update={"id": uuid4(), "dimension": "risks", "status": SpecificationStatus.CONFIRMED}
    )
    risk_state = state.model_copy(update={"items": (*state.items, risk)})
    with pytest.raises(PromptValidationError, match="sin cobertura"):
        skill_service._validate_output(
            _output(risk_state, missing="risks"),
            risk_state,
            tuple(key for key in required_skill_sections(risk_state) if key != "risks"),
        )

    script = _output(
        state,
        resource={
            "path": "scripts/run.py",
            "content": "print('ok')",
            "kind": "reference",
        },
    )
    files, _ = skill_service._validate_output(script, state, required_skill_sections(state))
    script_file = next(file for file in files if file.path == "scripts/run.py")
    assert script_file.kind is SkillFileKind.SCRIPT

    content = "x"
    payload = {
        "format": "pse-skill-manifest",
        "files": [
            {
                "path": "references/x.md",
                "content": content,
                "sha256": __import__("hashlib").sha256(content.encode()).hexdigest(),
                "kind": "reference",
            }
        ],
    }
    with pytest.raises(PromptValidationError, match="SKILL.md"):
        parse_skill_manifest(json.dumps(payload))
    payload["files"][0]["path"] = "SKILL.md"
    payload["files"][0]["sha256"] = "a" * 64
    with pytest.raises(PromptValidationError, match="hash"):
        parse_skill_manifest(json.dumps(payload))
    assert skill_service._feedback(RuntimeError("boom")) == "boom"


@pytest.mark.asyncio
async def test_skill_apply_export_and_ai_filter_branches(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    completed = await _complete(skill_interview_service, "Apply branches")
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None
    generation = workspace.generation
    section = generation.sections[0]
    report = PromptReview(generation_id=generation.id)
    await skill_repositories.reviews.add(report)
    proposal = PromptProposal(
        generation_id=generation.id,
        report_id=report.id,
        section=section.key,
        original_text=section.content[:12],
        proposed_text="nuevo contenido",
        justification="mejora",
    )
    files, sections = skill_service._apply_replacements(generation, [proposal])
    assert "nuevo contenido" in next(file.content for file in files if file.path == "SKILL.md")
    assert any(item.key == section.key for item in sections)

    ambiguous = generation.model_copy(
        update={
            "sections": (
                section.model_copy(update={"content": "x x"}),
                *generation.sections[1:],
            )
        }
    )
    with pytest.raises(PromptValidationError, match="ambigua"):
        skill_service._apply_replacements(
            ambiguous,
            [proposal.model_copy(update={"section": section.key, "original_text": "x"})],
        )

    limited = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=None,
        config=SkillArchitectConfig(max_optimization_iterations=0),
    )
    accepted = proposal.model_copy(update={"status": ProposalStatus.ACCEPTED})
    await skill_repositories.proposals.add(accepted)
    with pytest.raises(PromptValidationError, match="límite"):
        await limited.apply_accepted(generation.id)

    stale = accepted.model_copy(
        update={"id": uuid4(), "status": ProposalStatus.ACCEPTED, "original_text": "no-existe"}
    )
    await skill_repositories.proposals.add(stale)
    with pytest.raises(PromptValidationError, match="obsoleta"):
        await skill_service.apply_accepted(generation.id, proposal_ids=(stale.id,))
    await skill_repositories.proposals.update(
        stale.model_copy(update={"status": ProposalStatus.REJECTED})
    )

    async def fail_save(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise ArtifactIntegrityError("edited")

    monkeypatch.setattr(artifact_store, "save_version", fail_save)
    with pytest.raises(PromptArtifactEditedError):
        await skill_service.apply_accepted(generation.id)
    monkeypatch.undo()
    iterations = await skill_repositories.iterations.list_for_generation(generation.id)
    assert any(iteration.status.value == "failed" for iteration in iterations)

    async def fail_adopt(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("adopt failed")

    monkeypatch.setattr(artifact_store, "adopt_external_changes", fail_adopt)
    with pytest.raises(PromptValidationError, match="adoptar"):
        await skill_service.adopt_manual_edit(session_id)
    monkeypatch.undo()

    monkeypatch.chdir(tmp_path)
    relative = await skill_service.export_skill(session_id, "relative-skill")
    assert (tmp_path / "relative-skill" / "SKILL.md").is_file()
    overwritten = await skill_service.export_skill(session_id, relative.destination, overwrite=True)
    assert overwritten.files_written == relative.files_written
