from __future__ import annotations

from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.engine import (
    InterviewConfig,
    InterviewService,
    _OutputError,
    _Plan,
)
from pse.application.interview.ports import InterviewRepositories
from pse.application.interview.prompt_loader import load_interview_prompts
from pse.application.interview.schemas import InterviewModelOutput
from pse.application.ports import Repositories
from pse.domain.interview import (
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
)
from pse.domain.models import (
    Provenance,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.domain.specification import DEFAULT_DIMENSIONS
from pse.infrastructure.database import Database


def _item(
    dimension: str,
    statement: str,
    *,
    status: SpecificationStatus = SpecificationStatus.INFERRED,
    provenance: Provenance = Provenance.MODEL,
) -> SpecificationItem:
    now = utc_now()
    return SpecificationItem(
        dimension=dimension,
        statement=statement,
        status=status,
        provenance=provenance,
        created_at=now,
        updated_at=now,
    )


def _output(**values: object) -> InterviewModelOutput:
    return InterviewModelOutput.model_validate(values)


def _validate(
    service: InterviewService,
    output: InterviewModelOutput,
    state: SpecificationState,
    *,
    questions: tuple[InterviewQuestion, ...] = (),
    contradictions: tuple[Contradiction, ...] = (),
) -> _Plan:
    return service._validate_output(
        output=output,
        state=state,
        questions=questions,
        contradictions=contradictions,
        session_id=uuid4(),
        assistant_turn_id=uuid4(),
    )


def _build_service(
    *,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    artifact_store: ArtifactStore,
    config: InterviewConfig,
) -> InterviewService:
    return InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=None,
        prompts=load_interview_prompts(),
        config=config,
    )


@pytest.mark.asyncio
async def test_output_updates_are_defensively_rejected(
    interview_service: InterviewService,
) -> None:
    inferred = _item("audience", "Audiencia inicial")
    confirmed = _item(
        "objective",
        "Objetivo confirmado",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    state = SpecificationState(items=(inferred, confirmed))
    duplicate = {
        "item_id": str(inferred.id),
        "dimension": "audience",
        "statement": "Audiencia actualizada",
        "status": "inferred",
    }
    with pytest.raises(_OutputError, match="duplicate update target"):
        _validate(interview_service, _output(updates=[duplicate, duplicate]), state)
    with pytest.raises(_OutputError, match="changes dimension"):
        _validate(
            interview_service,
            _output(
                updates=[
                    {
                        **duplicate,
                        "dimension": "objective",
                    }
                ]
            ),
            state,
        )
    with pytest.raises(_OutputError, match="rewrite confirmed"):
        _validate(
            interview_service,
            _output(
                updates=[
                    {
                        "item_id": str(confirmed.id),
                        "dimension": "objective",
                        "statement": "Otro objetivo",
                        "status": "confirmed",
                    }
                ]
            ),
            state,
        )
    with pytest.raises(_OutputError, match="illegal transition"):
        _validate(
            interview_service,
            _output(
                updates=[
                    {
                        "item_id": str(inferred.id),
                        "dimension": "audience",
                        "statement": "Audiencia inicial",
                        "status": "confirmed",
                    }
                ]
            ),
            state,
        )
    with pytest.raises(_OutputError, match="add confirmed"):
        _validate(
            interview_service,
            _output(
                updates=[
                    {
                        "dimension": "audience",
                        "statement": "Nueva audiencia",
                        "status": "confirmed",
                    }
                ]
            ),
            state,
        )
    with pytest.raises(_OutputError, match="unknown dimension"):
        _validate(
            interview_service,
            _output(
                updates=[
                    {
                        "dimension": "desconocida",
                        "statement": "Contenido",
                        "status": "inferred",
                    }
                ]
            ),
            state,
        )


@pytest.mark.asyncio
async def test_output_contradictions_are_validated_and_deduplicated(
    interview_service: InterviewService,
) -> None:
    first = _item("outputs", "Formato A")
    second = _item("outputs", "Formato B")
    state = SpecificationState(items=(first, second))
    for proposal in (
        {
            "item_ids": [str(first.id), str(uuid4())],
            "dimension": "outputs",
            "description": "Referencia rota",
        },
        {
            "item_ids": [str(first.id), str(first.id)],
            "dimension": "outputs",
            "description": "Repetida",
        },
    ):
        with pytest.raises(_OutputError):
            _validate(
                interview_service,
                _output(contradictions=[proposal]),
                state,
            )
    existing = Contradiction(
        session_id=uuid4(),
        dimension="outputs",
        item_ids=(first.id, second.id),
        description="Ya registrada",
        status=ContradictionStatus.OPEN,
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    plan = _validate(
        interview_service,
        _output(
            contradictions=[
                {
                    "item_ids": [str(second.id), str(first.id)],
                    "dimension": "outputs",
                    "description": "Duplicada en otro orden",
                }
            ]
        ),
        state,
        contradictions=(existing,),
    )
    assert plan.contradictions == ()


@pytest.mark.asyncio
async def test_sufficient_state_clears_the_selected_question(
    interview_service: InterviewService,
) -> None:
    items = tuple(
        _item(
            dimension.key,
            f"Contenido de {dimension.label}",
            status=SpecificationStatus.CONFIRMED,
            provenance=Provenance.USER,
        )
        for dimension in DEFAULT_DIMENSIONS
        if dimension.required
    )
    state = SpecificationState(items=items)
    plan = _validate(
        interview_service,
        _output(
            questions=[
                {
                    "dimension": "audience",
                    "text": "¿Pregunta innecesaria?",
                }
            ],
            sufficiency_suggested=True,
        ),
        state,
    )
    assert plan.sufficiency.sufficient is True
    assert plan.next_question is None


@pytest.mark.asyncio
async def test_configuration_bounds_are_enforced(
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    artifact_store: ArtifactStore,
) -> None:
    common = {
        "database": database,
        "repositories": repositories,
        "interview_repositories": interview_repositories,
        "artifact_store": artifact_store,
    }
    with pytest.raises(ValueError, match="duplicate interview dimension"):
        _build_service(
            config=InterviewConfig(dimensions=(DEFAULT_DIMENSIONS[0], DEFAULT_DIMENSIONS[0])),
            **common,
        )
    with pytest.raises(ValueError, match="history_limit"):
        _build_service(config=InterviewConfig(history_limit=1), **common)
    with pytest.raises(ValueError, match="max_repair_attempts"):
        _build_service(config=InterviewConfig(max_repair_attempts=4), **common)
    service = _build_service(config=InterviewConfig(dimensions=()), **common)
    assert service._default_dimension() == "general"
