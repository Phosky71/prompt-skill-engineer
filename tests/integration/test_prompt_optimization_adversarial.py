from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import (
    PromptModelRequest,
    PromptModelResponse,
    PromptRepositories,
)
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.domain.errors import PromptArtifactEditedError, PromptModelError, PromptValidationError
from pse.domain.interview import InterviewSession
from pse.domain.models import (
    Project,
    Provenance,
    Session,
    SessionSpecification,
    SessionStatus,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.domain.prompt import (
    PromptGenerationStatus,
    PromptIteration,
    PromptProposal,
    ProposalStatus,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider


class ScriptedModel:
    def __init__(self, responses: Sequence[str | Exception]) -> None:
        self.responses = list(responses)
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return PromptModelResponse(content=response, provider="scripted", model="v1")

    async def aclose(self) -> None:
        return None


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
    model: ScriptedModel,
    config: PromptGenerationConfig | None = None,
) -> PromptService:
    return PromptService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_prompt_templates(),
        config=config
        or PromptGenerationConfig(
            language="es",
            max_repair_attempts=settings.prompt_max_repair_attempts,
            max_optimization_iterations=settings.prompt_max_optimization_iterations,
        ),
    )


async def _seed(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> Session:
    now = utc_now()
    project = Project(name=f"Project {uuid4().hex[:8]}")
    session = Session(
        project_id=project.id,
        title="Adversarial",
        status=SessionStatus.COMPLETED,
    )
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    dimensions = ("objective", "audience", "inputs", "outputs", "constraints", "quality")
    items = tuple(
        SpecificationItem(
            dimension=dimension,
            statement=f"{dimension} confirmado",
            status=SpecificationStatus.CONFIRMED,
            provenance=Provenance.USER,
            created_at=now,
            updated_at=now,
        )
        for dimension in dimensions
    )
    await repositories.specifications.save(
        SessionSpecification(
            session_id=session.id,
            state=SpecificationState(items=items),
            updated_at=now,
        )
    )
    await interview_repositories.sessions.add(
        InterviewSession(
            session_id=session.id,
            initial_idea="Idea",
            closure_reason="sufficient",
            last_turn_sequence=1,
            created_at=now,
            updated_at=now,
        )
    )
    return session


def _generation_output(items: Sequence[SpecificationItem]) -> str:
    by_dim = {item.dimension: item for item in items}
    sections = []
    for key, title, dimensions in (
        ("role", "Rol", ("objective",)),
        ("objective", "Objetivo", ("objective",)),
        ("instructions", "Instrucciones", ("objective", "constraints")),
        ("context", "Contexto", ("audience",)),
        ("inputs", "Entradas", ("inputs",)),
        ("output_format", "Formato de salida", ("outputs",)),
        ("constraints", "Restricciones", ("constraints",)),
        ("quality_criteria", "Criterios de calidad", ("quality",)),
    ):
        selected = [by_dim[dimension] for dimension in dimensions if dimension in by_dim]
        sections.append(
            {
                "key": key,
                "title": title,
                "content": f"Contenido de {title}.",
                "item_ids": [str(item.id) for item in selected],
            }
        )
    return json.dumps({"title": "Prompt", "sections": sections, "variables": []})


@pytest.mark.asyncio
async def test_review_proposal_and_export_guards(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
    tmp_path: Path,
) -> None:
    model = ScriptedModel(())
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    with pytest.raises(PromptValidationError):
        await service.review(uuid4())
    with pytest.raises(PromptValidationError):
        await service.create_proposals(uuid4())
    with pytest.raises(PromptValidationError):
        await service.decide_proposal(uuid4(), accept=True)
    with pytest.raises(PromptValidationError):
        await service.adopt_manual_edit(uuid4())
    with pytest.raises(PromptValidationError):
        await service.export_prompt(uuid4(), tmp_path / "x.md")

    session = await _seed(repositories, interview_repositories)
    with pytest.raises(PromptValidationError):
        await service.adopt_manual_edit(session.id)
    fake = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
    )
    generated = await fake.generate(session.id)
    assert generated.generation is not None
    assert generated.artifact is not None
    path = artifact_store.root / generated.artifact.relative_path
    path.write_bytes(b"\xff\xfeinvalid")
    with pytest.raises(PromptValidationError):
        await service.adopt_manual_edit(session.id)
    path.unlink()
    with pytest.raises(PromptValidationError):
        await service.adopt_manual_edit(session.id)


@pytest.mark.asyncio
async def test_ai_review_repair_and_exhaustion(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session = await _seed(repositories, interview_repositories)
    specification = await repositories.specifications.get(session.id)
    assert specification is not None
    generation = _generation_output(specification.state.items)
    review = json.dumps(
        {
            "findings": [
                {
                    "category": "ambiguity",
                    "severity": "warning",
                    "section": "role",
                    "excerpt": "Contenido de Rol.",
                    "justification": "Ambigüedad",
                    "proposed_text": "Contenido de Rol concreto.",
                }
            ]
        }
    )
    model = ScriptedModel((generation, "{bad", review))
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    workspace = await service.generate(session.id)
    assert workspace.generation is not None
    report = await service.review(workspace.generation.id)
    assert any(finding.source.value == "ai" for finding in report.findings)

    failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ScriptedModel(("{bad", "{bad")),
    )
    with pytest.raises(PromptModelError):
        await failing.review(workspace.generation.id)


@pytest.mark.asyncio
async def test_apply_rejects_invalid_states_and_failures(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = await _seed(repositories, interview_repositories)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
    )
    workspace = await service.generate(session.id)
    assert workspace.generation is not None
    generation_id = workspace.generation.id
    review = await service.review(generation_id)
    with pytest.raises(PromptValidationError, match="aceptadas"):
        await service.apply_accepted(generation_id)

    proposals = await service.create_proposals(review.id)
    assert proposals
    for proposal in proposals:
        await service.decide_proposal(proposal.id, accept=True)
    await service.decide_proposal(proposals[0].id, accept=False)
    with pytest.raises(PromptValidationError):
        await service.decide_proposal(proposals[0].id, accept=True)

    overlap = PromptProposal(
        generation_id=generation_id,
        report_id=review.id,
        section="instructions",
        original_text=next(
            section.content
            for section in workspace.generation.sections
            if section.key == "instructions"
        ),
        proposed_text="Uno.",
        justification="Solapada A",
    )
    overlap_b = overlap.model_copy(
        update={
            "id": uuid4(),
            "proposed_text": "Dos.",
            "justification": "Solapada B",
        }
    )
    for proposal in (overlap, overlap_b):
        await prompt_repositories.proposals.add(proposal)
        await service.decide_proposal(proposal.id, accept=True)
    with pytest.raises(PromptValidationError, match="solapadas"):
        await service.apply_accepted(generation_id)

    missing = overlap.model_copy(
        update={
            "id": uuid4(),
            "section": "no_existe",
            "original_text": "x",
            "status": ProposalStatus.ACCEPTED,
        }
    )
    await prompt_repositories.proposals.add(missing)
    with pytest.raises(PromptValidationError, match="sección"):
        await service.apply_accepted(generation_id, proposal_ids=(missing.id,))

    async def fail_save(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("disk full")

    monkeypatch.setattr(artifact_store, "save_version", fail_save)
    with pytest.raises(PromptValidationError, match="guardar"):
        await service.apply_accepted(generation_id, proposal_ids=(overlap.id,))


@pytest.mark.asyncio
async def test_optimization_limit_and_reconciliation_failures(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session = await _seed(repositories, interview_repositories)
    limited = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
        config=PromptGenerationConfig(max_optimization_iterations=0),
    )
    workspace = await limited.generate(session.id)
    assert workspace.generation is not None
    review = await limited.review(workspace.generation.id)
    proposals = await limited.create_proposals(review.id)
    assert proposals
    await limited.decide_proposal(proposals[0].id, accept=True)
    with pytest.raises(PromptValidationError, match="límite"):
        await limited.apply_accepted(workspace.generation.id)

    mismatched = PromptIteration(
        generation_id=workspace.generation.id,
        number=2,
        expected_content_hash="b" * 64,
    )
    await prompt_repositories.iterations.add(mismatched)
    await limited._reconcile_iterations()
    failed = await prompt_repositories.iterations.get(mismatched.id)
    assert failed is not None and failed.status.value == "failed"

    pending = workspace.generation.model_copy(
        update={
            "id": uuid4(),
            "status": PromptGenerationStatus.PENDING,
            "artifact_id": None,
            "expected_content_hash": "c" * 64,
        }
    )
    await prompt_repositories.generations.add(pending)
    await limited.reconcile()
    failed = await prompt_repositories.generations.get(pending.id)
    assert failed is not None and failed.status.value == "failed"


@pytest.mark.asyncio
async def test_review_rejects_edited_artifact(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session = await _seed(repositories, interview_repositories)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
    )
    workspace = await service.generate(session.id)
    assert workspace.generation is not None and workspace.artifact is not None
    path = artifact_store.root / workspace.artifact.relative_path
    path.write_text("editado", encoding="utf-8")
    with pytest.raises(PromptArtifactEditedError):
        await service.review(workspace.generation.id)
