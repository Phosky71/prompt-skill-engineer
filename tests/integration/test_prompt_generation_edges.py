from __future__ import annotations

import json
from collections.abc import Sequence
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
    PromptRepositories,
)
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.domain.errors import PromptModelError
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
from pse.domain.prompt import PromptGenerationStatus
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider


class ScriptedModel:
    def __init__(self, responses: Sequence[str]) -> None:
        self.responses = list(responses)

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        del request
        return PromptModelResponse(content=self.responses.pop(0), provider="scripted", model="v1")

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
    model: PromptModel | None,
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
            max_repair_attempts=5,
        ),
    )


async def _seed(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> tuple[Session, tuple[SpecificationItem, ...]]:
    now = utc_now()
    project = Project(name=f"Project {uuid4().hex[:8]}")
    session = Session(
        project_id=project.id,
        title="Generation edges",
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
    return session, items


def _valid(items: Sequence[SpecificationItem], *, variables: Sequence[dict[str, str]] = ()) -> str:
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
    return json.dumps({"title": "Prompt", "sections": sections, "variables": list(variables)})


def _invalid(
    items: Sequence[SpecificationItem],
    *,
    missing_required: bool = False,
    unknown_item: bool = False,
    pending_item: bool = False,
    uncovered: bool = False,
    duplicate_variables: bool = False,
) -> str:
    payload = json.loads(_valid(items))
    sections = payload["sections"]
    if missing_required:
        payload["sections"] = [section for section in sections if section["key"] == "role"]
    if unknown_item:
        sections[0]["item_ids"] = [str(uuid4())]
    if pending_item:
        sections[0]["item_ids"] = [str(uuid4())]
    if uncovered:
        payload["sections"] = [section for section in sections if section["key"] == "role"]
    if duplicate_variables:
        payload["variables"] = [
            {"name": "variable", "description": "Uno"},
            {"name": "variable", "description": "Dos"},
        ]
    return json.dumps(payload)


@pytest.mark.asyncio
async def test_generation_validator_repairs_each_semantic_error(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session, items = await _seed(repositories, interview_repositories)
    model = ScriptedModel(
        (
            _invalid(items, missing_required=True),
            _invalid(items, unknown_item=True),
            _invalid(items, uncovered=True),
            _invalid(items, duplicate_variables=True),
            _valid(items),
        )
    )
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
    assert workspace.generation.status is PromptGenerationStatus.GENERATED


@pytest.mark.asyncio
async def test_generation_repairs_pending_reference(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session, items = await _seed(repositories, interview_repositories)
    now = utc_now()
    pending = SpecificationItem(
        dimension="audience",
        statement="Pendiente",
        status=SpecificationStatus.PENDING,
        provenance=Provenance.USER,
        created_at=now,
        updated_at=now,
    )
    specification = await repositories.specifications.get(session.id)
    assert specification is not None
    await repositories.specifications.save(
        specification.model_copy(update={"state": SpecificationState(items=(*items, pending))})
    )
    bad = json.loads(_valid(items))
    bad["sections"][0]["item_ids"] = [str(pending.id)]
    model = ScriptedModel((json.dumps(bad), _valid(items)))
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    workspace = await service.generate(session.id, allow_pending=True)
    assert workspace.generation is not None


@pytest.mark.asyncio
async def test_regeneration_versions_existing_artifact(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session, _ = await _seed(repositories, interview_repositories)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
    )
    first = await service.generate(session.id)
    assert first.artifact is not None
    second = await service.generate(session.id)
    assert second.artifact is not None
    assert second.artifact.current_version == 2


@pytest.mark.asyncio
async def test_artifact_failure_marks_generation_failed(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = await _seed(repositories, interview_repositories)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=ProviderPromptModel(FakeProvider(ProviderConfig(name="fake"))),
    )

    async def fail_create(*args: object, **kwargs: object) -> object:
        del args, kwargs
        raise RuntimeError("disk full")

    monkeypatch.setattr(artifact_store, "create_artifact", fail_create)
    with pytest.raises(RuntimeError):
        await service.generate(session.id)
    latest = await prompt_repositories.generations.latest_for_session(session.id)
    assert latest is not None
    assert latest.status is PromptGenerationStatus.FAILED
    assert latest.error_message


@pytest.mark.asyncio
async def test_generation_rejects_missing_model(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
) -> None:
    session, _ = await _seed(repositories, interview_repositories)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(PromptModelError, match="No prompt model"):
        await service.generate(session.id)
