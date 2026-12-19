"""Shared interview service state, construction and repository helpers."""

from __future__ import annotations

import json
import logging
from uuid import UUID

from pse.application.artifacts import ArtifactStore
from pse.application.context_gate import SessionContextGate
from pse.application.interview.config import MAX_TEXT_LENGTH, InterviewConfig
from pse.application.interview.models import InterviewSnapshot
from pse.application.interview.ports import InterviewModel, InterviewRepositories
from pse.application.interview.prompt_loader import (
    InterviewPromptTemplates,
    load_interview_prompts,
)
from pse.application.interview.prompting import InterviewPromptRenderer
from pse.application.interview.schemas import InterviewModelOutput
from pse.application.interview.validation import OutputValidator, Plan
from pse.application.pagination import Page
from pse.application.ports import (
    ProjectRepository,
    Repositories,
    SessionRepository,
    SpecificationRepository,
    TransactionManager,
)
from pse.application.sessions import SessionRecoveryService
from pse.domain.errors import (
    InterviewModelError,
    InterviewStateError,
    InterviewValidationError,
    PSEError,
)
from pse.domain.i18n import t
from pse.domain.interview import (
    Contradiction,
    InterviewQuestion,
    InterviewSession,
    InterviewTurn,
    TurnAction,
    TurnRole,
    TurnStatus,
)
from pse.domain.models import (
    Project,
    Session,
    SessionKind,
    SessionStatus,
    SpecificationState,
    utc_now,
)
from pse.domain.redaction import redact_text

logger = logging.getLogger(__name__)


class InterviewServiceBase:
    """State shared by the interview operation mixins."""

    _sessions: SessionRepository
    _projects: ProjectRepository
    _specifications: SpecificationRepository
    _interviews: InterviewRepositories
    _recovery: SessionRecoveryService
    _transactions: TransactionManager
    _artifact_store: ArtifactStore
    _model: InterviewModel | None
    _prompts: InterviewPromptTemplates
    _config: InterviewConfig
    _renderer: InterviewPromptRenderer
    _validator: OutputValidator
    _schema: str
    _context_gate: SessionContextGate | None

    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: InterviewModel | None,
        prompts: InterviewPromptTemplates | None = None,
        config: InterviewConfig | None = None,
        context_gate: SessionContextGate | None = None,
    ) -> None:
        self._sessions = repositories.sessions
        self._projects = repositories.projects
        self._specifications = repositories.specifications
        self._interviews = interview_repositories
        self._recovery = SessionRecoveryService(repositories.sessions, repositories.specifications)
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._prompts = prompts or load_interview_prompts()
        config = self._config = config or InterviewConfig()
        keys = [dimension.key for dimension in config.dimensions]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate interview dimension keys")
        if config.history_limit < 2 or config.history_limit > 50:
            raise ValueError("history_limit must be between 2 and 50")
        if config.max_repair_attempts < 0 or config.max_repair_attempts > 3:
            raise ValueError("max_repair_attempts must be between 0 and 3")
        self._validator = OutputValidator(
            config.dimensions,
            max_critical_pending=config.max_critical_pending,
        )
        self._schema = json.dumps(InterviewModelOutput.model_json_schema(), ensure_ascii=False)
        self._context_gate = context_gate
        self._renderer = InterviewPromptRenderer(
            prompts=self._prompts,
            config=config,
            schema=self._schema,
        )

    async def get_or_create_project(self, name: str) -> Project:
        clean = name.strip()
        if not clean:
            raise InterviewValidationError(
                t("application.interview.base.InterviewServiceBase.get_or_create_project.001")
            )
        if len(clean) > 200:
            raise InterviewValidationError(
                t("application.interview.base.InterviewServiceBase.get_or_create_project.002")
            )
        offset = 0
        while True:
            page = await self._projects.list(limit=200, offset=offset)
            for project in page.items:
                if project.name.casefold() == clean.casefold():
                    return project
            if not page.has_more:
                break
            offset = page.next_offset
        project = Project(name=clean)
        await self._projects.add(project)
        return project

    async def list_interviews(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        kind: SessionKind | None = None,
    ) -> Page[Session]:
        return await self._interviews.sessions.list_sessions(limit=limit, offset=offset, kind=kind)

    async def _load_open(
        self, session_id: UUID
    ) -> tuple[Session, InterviewSession, SpecificationState]:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise InterviewStateError(
                t("application.interview.base.InterviewServiceBase._load_open.001")
            )
        if session.status is SessionStatus.COMPLETED:
            raise InterviewStateError(
                t("application.interview.base.InterviewServiceBase._load_open.002")
            )
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        return session, interview, state

    async def _all_turns(self, session_id: UUID) -> tuple[InterviewTurn, ...]:
        page = await self._interviews.turns.list_for_session(session_id, limit=200, offset=0)
        return page.items

    async def _all_questions(self, session_id: UUID) -> tuple[InterviewQuestion, ...]:
        page = await self._interviews.questions.list_for_session(session_id, limit=200, offset=0)
        return page.items

    async def _all_contradictions(self, session_id: UUID) -> tuple[Contradiction, ...]:
        page = await self._interviews.contradictions.list_for_session(
            session_id, limit=200, offset=0
        )
        return page.items

    async def _persist_error_turn(
        self,
        *,
        interview: InterviewSession,
        user_turn: InterviewTurn,
        error: Exception,
    ) -> None:
        user_message = (
            error.user_message
            if isinstance(error, PSEError)
            else t("application.interview.base.InterviewServiceBase._persist_error_turn.001")
        )
        now = utc_now()
        turn = InterviewTurn(
            session_id=interview.session_id,
            sequence=interview.last_turn_sequence + 1,
            role=TurnRole.ASSISTANT,
            action=TurnAction.ERROR,
            status=TurnStatus.FAILED,
            content=user_message,
            error_message=redact_text(str(error))[:2_000],
            related_user_turn_id=user_turn.id,
            provider=getattr(error, "provider", None),
            request_id=getattr(error, "request_id", None),
            created_at=now,
        )
        updated = interview.model_copy(
            update={"last_turn_sequence": turn.sequence, "updated_at": now}
        )
        try:
            async with self._transactions.transaction():
                await self._interviews.turns.add(turn)
                await self._interviews.sessions.update(updated)
        except Exception:
            logger.exception("Could not persist failed interview turn")

    def _require_model(self) -> InterviewModel:
        if self._model is None:
            raise InterviewModelError(
                "No interview model is available because the provider is not configured."
            )
        return self._model

    def _require_length(self, value: str, label: str) -> None:
        if len(value) > MAX_TEXT_LENGTH:
            raise InterviewValidationError(
                t(
                    "application.interview.base.InterviewServiceBase._require_length.001",
                    p1=label,
                    p2=MAX_TEXT_LENGTH,
                )
            )

    def _default_dimension(self) -> str:
        return self._validator.default_dimension()

    async def resume(self, session_id: UUID, *, turn_limit: int = 100) -> InterviewSnapshot:
        raise NotImplementedError

    async def _finalize_if_sufficient(self, session_id: UUID) -> None:
        raise NotImplementedError

    def _validate_output(
        self,
        *,
        output: InterviewModelOutput,
        state: SpecificationState,
        questions: tuple[InterviewQuestion, ...],
        contradictions: tuple[Contradiction, ...],
        session_id: UUID,
        assistant_turn_id: UUID,
    ) -> Plan:
        return self._validator.validate(
            output=output,
            state=state,
            questions=questions,
            contradictions=contradictions,
            session_id=session_id,
            assistant_turn_id=assistant_turn_id,
        )
