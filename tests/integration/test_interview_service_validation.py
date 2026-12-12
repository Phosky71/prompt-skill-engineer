from __future__ import annotations

from uuid import uuid4

import pytest

from pse.application.interview.engine import InterviewService
from pse.domain.errors import (
    InterviewModelError,
    InterviewStateError,
    InterviewValidationError,
)
from pse.domain.models import Project, SpecificationStatus


async def _project(service: InterviewService, name: str = "Validation") -> Project:
    return await service.get_or_create_project(name)


@pytest.mark.asyncio
async def test_project_lookup_is_case_insensitive_and_validation_fails_closed(
    interview_service: InterviewService,
) -> None:
    project = await interview_service.get_or_create_project("  Equipo Producto  ")
    assert project.name == "Equipo Producto"
    assert (await interview_service.get_or_create_project("equipo producto")).id == project.id
    with pytest.raises(InterviewValidationError):
        await interview_service.get_or_create_project("   ")
    with pytest.raises(InterviewValidationError):
        await interview_service.get_or_create_project("x" * 201)
    with pytest.raises(InterviewValidationError):
        await interview_service.start_interview(project_id=project.id, title="  ", idea="Idea")
    with pytest.raises(InterviewValidationError):
        await interview_service.start_interview(project_id=project.id, title="Título", idea="   ")
    with pytest.raises(InterviewValidationError):
        await interview_service.start_interview(
            project_id=project.id, title="Título", idea="x" * 20_001
        )
    with pytest.raises(InterviewValidationError):
        await interview_service.start_interview(project_id=uuid4(), title="Título", idea="Idea")


@pytest.mark.asyncio
async def test_reject_inferences_is_targeted_and_confirm_validates_targets(
    interview_service: InterviewService,
) -> None:
    project = await _project(interview_service)
    started = await interview_service.start_interview(
        project_id=project.id, title="Reject", idea="Idea"
    )
    result = await interview_service.submit_answer(
        started.snapshot.session.id, "Equipo de producto"
    )
    inferred = [
        item
        for item in result.snapshot.specification.items
        if item.status is SpecificationStatus.INFERRED
    ]
    assert len(inferred) >= 2
    rejected = await interview_service.reject_inferences(
        result.snapshot.session.id, [inferred[0].id]
    )
    rejected_item = next(
        item for item in rejected.snapshot.specification.items if item.id == inferred[0].id
    )
    assert rejected_item.status is SpecificationStatus.PENDING
    kept = next(item for item in rejected.snapshot.specification.items if item.id == inferred[1].id)
    assert kept.status is SpecificationStatus.INFERRED

    with pytest.raises(InterviewValidationError, match="no existen"):
        await interview_service.confirm_inferences(
            result.snapshot.session.id, [inferred[1].id, uuid4()]
        )
    confirmed = await interview_service.confirm_inferences(result.snapshot.session.id)
    confirmed_item = next(
        item for item in confirmed.snapshot.specification.items if item.id == inferred[1].id
    )
    assert confirmed_item.status is SpecificationStatus.CONFIRMED
    assert confirmed.snapshot.session.status.value == "active"

    with pytest.raises(InterviewValidationError, match="No hay inferencias"):
        await interview_service.reject_inferences(result.snapshot.session.id, [inferred[0].id])


@pytest.mark.asyncio
async def test_closed_sessions_and_invalid_operations_are_rejected(
    interview_service: InterviewService,
) -> None:
    project = await _project(interview_service, "Closed")
    started = await interview_service.start_interview(
        project_id=project.id, title="Closed", idea="Idea"
    )
    session_id = started.snapshot.session.id
    with pytest.raises(InterviewValidationError):
        await interview_service.submit_answer(session_id, "   ")
    with pytest.raises(InterviewValidationError):
        await interview_service.submit_answer(session_id, "x" * 20_001)
    with pytest.raises(InterviewStateError, match="pendiente de reintento"):
        await interview_service.retry_last(session_id)
    with pytest.raises(InterviewStateError, match="no existe en esta sesión"):
        await interview_service.resolve_contradiction(session_id, uuid4(), "Resolución válida")

    closed = await interview_service.force_close(session_id, reason="Fin")
    assert closed.session.status.value == "completed"
    assert closed.interview.closure_reason == "closed_with_pending"
    with pytest.raises(InterviewStateError, match="ya está cerrada"):
        await interview_service.force_close(session_id)
    with pytest.raises(InterviewStateError, match="ya está cerrada"):
        await interview_service.submit_answer(session_id, "Tarde")
    with pytest.raises(InterviewStateError, match="ya está cerrada"):
        await interview_service.retry_last(session_id)
    with pytest.raises(InterviewStateError, match="no existe"):
        await interview_service.resume(uuid4())
    with pytest.raises(InterviewStateError, match="ya está cerrada"):
        await interview_service.confirm_inferences(session_id)


@pytest.mark.asyncio
async def test_missing_model_is_reported_without_mutation(
    interview_service: InterviewService,
) -> None:
    project = await _project(interview_service, "No model")
    interview_service._model = None
    with pytest.raises(InterviewModelError, match="No interview model"):
        await interview_service.start_interview(
            project_id=project.id, title="Sin modelo", idea="Idea"
        )
