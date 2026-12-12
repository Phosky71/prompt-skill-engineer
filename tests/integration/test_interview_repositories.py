from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.domain.interview import (
    ChangeKind,
    Contradiction,
    ContradictionStatus,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    QuestionStatus,
    SpecificationChange,
    TurnAction,
    TurnRole,
    TurnStatus,
)
from pse.domain.models import Project, Session, SpecificationStatus


async def _parent(repositories: Repositories) -> tuple[Project, Session]:
    project = Project(name="Interview tests")
    session = Session(project_id=project.id, title="Interview")
    await repositories.projects.add(project)
    await repositories.sessions.add(session)
    return project, session


@pytest.mark.asyncio
async def test_interview_repositories_round_trip(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> None:
    _, session = await _parent(repositories)
    now = datetime(2024, 1, 1, tzinfo=UTC)
    interview = InterviewSession(
        session_id=session.id,
        initial_idea="Idea",
        last_turn_sequence=2,
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.sessions.add(interview)
    assert await interview_repositories.sessions.get(session.id) == interview

    user_turn = InterviewTurn(
        session_id=session.id,
        sequence=1,
        role=TurnRole.USER,
        action=TurnAction.USER_MESSAGE,
        content="Hola",
        created_at=now,
    )
    await interview_repositories.turns.add(user_turn)
    assistant_turn = InterviewTurn(
        session_id=session.id,
        sequence=2,
        role=TurnRole.ASSISTANT,
        action=TurnAction.ANALYSIS,
        content="Analizado",
        provider="fake",
        model="fake",
        changes=(
            SpecificationChange(
                item_id=uuid4(),
                kind=ChangeKind.ADDED,
                dimension="objective",
                to_status=SpecificationStatus.INFERRED,
            ),
        ),
        related_user_turn_id=user_turn.id,
        created_at=now,
    )
    await interview_repositories.turns.add(assistant_turn)
    page = await interview_repositories.turns.list_for_session(session.id)
    assert page.total == 2
    assert [turn.sequence for turn in page.items] == [1, 2]
    assert await interview_repositories.turns.get(assistant_turn.id) == assistant_turn
    assert await interview_repositories.turns.last_for_session(session.id) == assistant_turn

    question = InterviewQuestion(
        session_id=session.id,
        dimension="audience",
        text="¿Quién?",
        status=QuestionStatus.ASKED,
        source_turn_id=assistant_turn.id,
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.questions.add(question)
    answered = question.model_copy(
        update={
            "status": QuestionStatus.ANSWERED,
            "answered_turn_id": user_turn.id,
            "updated_at": now,
        }
    )
    assert await interview_repositories.questions.update(answered) is True
    assert await interview_repositories.questions.get(question.id) == answered
    questions = await interview_repositories.questions.list_for_session(session.id)
    assert questions.items == (answered,)

    contradiction = Contradiction(
        session_id=session.id,
        dimension="outputs",
        item_ids=(uuid4(), uuid4()),
        description="Dos formatos incompatibles",
        source_turn_id=assistant_turn.id,
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.contradictions.add(contradiction)
    assert await interview_repositories.contradictions.get(contradiction.id) == contradiction
    resolved = contradiction.model_copy(
        update={
            "status": ContradictionStatus.RESOLVED,
            "resolution": "Se elige Markdown",
            "updated_at": now,
        }
    )
    assert await interview_repositories.contradictions.update(resolved) is True
    contradictions = await interview_repositories.contradictions.list_for_session(session.id)
    assert contradictions.items == (resolved,)

    updated_interview = interview.model_copy(
        update={"closure_reason": "sufficient", "updated_at": now}
    )
    assert await interview_repositories.sessions.update(updated_interview) is True
    assert await interview_repositories.sessions.get(session.id) == updated_interview


@pytest.mark.asyncio
async def test_list_sessions_returns_only_interviews(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> None:
    project, interview_session = await _parent(repositories)
    plain_session = Session(project_id=project.id, title="Plain")
    await repositories.sessions.add(plain_session)
    now = datetime(2024, 1, 1, tzinfo=UTC)
    interview = InterviewSession(
        session_id=interview_session.id,
        initial_idea="Idea",
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.sessions.add(interview)
    page = await interview_repositories.sessions.list_sessions()
    assert page.total == 1
    assert page.items == (interview_session,)


@pytest.mark.asyncio
async def test_interview_delete_cascades(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> None:
    project, session = await _parent(repositories)
    now = datetime(2024, 1, 1, tzinfo=UTC)
    interview = InterviewSession(
        session_id=session.id,
        initial_idea="Idea",
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.sessions.add(interview)
    turn = InterviewTurn(
        session_id=session.id,
        sequence=1,
        role=TurnRole.USER,
        action=TurnAction.USER_MESSAGE,
        content="Hola",
        status=TurnStatus.COMPLETED,
        created_at=now,
    )
    await interview_repositories.turns.add(turn)
    question = InterviewQuestion(
        session_id=session.id,
        dimension="audience",
        text="¿Quién?",
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.questions.add(question)
    contradiction = Contradiction(
        session_id=session.id,
        dimension="outputs",
        item_ids=(uuid4(), uuid4()),
        description="Conflicto",
        created_at=now,
        updated_at=now,
    )
    await interview_repositories.contradictions.add(contradiction)

    await repositories.projects.delete(project.id)
    assert await interview_repositories.sessions.get(session.id) is None
    assert await interview_repositories.turns.get(turn.id) is None
    assert await interview_repositories.questions.get(question.id) is None
    assert await interview_repositories.contradictions.get(contradiction.id) is None
