"""Shared prompt service construction, loading and provider calls."""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from uuid import UUID, uuid4

from pse.application.artifacts import ArtifactStore, StoredVersion
from pse.application.context_gate import SessionContextGate, send_prompt_with_context
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import (
    ArtifactRepository,
    ProjectRepository,
    Repositories,
    SessionRepository,
    SpecificationRepository,
    TransactionManager,
)
from pse.application.prompt_generation.config import (
    PromptGenerationConfig,
    supported_required_sections,
)
from pse.application.prompt_generation.linter import lint_prompt
from pse.application.prompt_generation.models import PromptWorkspace
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
    PromptRepositories,
)
from pse.application.prompt_generation.prompt_loader import PromptTemplates
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptModelError,
    PromptStateError,
    PSEError,
)
from pse.domain.i18n import t
from pse.domain.interview import InterviewSession
from pse.domain.models import (
    Artifact,
    Session,
    SessionSpecification,
    SessionStatus,
    SpecificationState,
)
from pse.domain.prompt import PromptFinding, PromptGeneration, PromptReview
from pse.domain.specification import (
    DEFAULT_DIMENSIONS,
    DimensionDefinition,
    SufficiencyResult,
    evaluate_sufficiency,
)

logger = logging.getLogger(__name__)

PROMPT_ARTIFACT_PREFIX = "prompts"


@dataclass(frozen=True, slots=True)
class PromptContext:
    session: Session
    interview: InterviewSession
    specification: SessionSpecification | None
    state: SpecificationState
    sufficiency: SufficiencyResult


class PromptServiceBase:
    """Shared state and I/O helpers for prompt generation and optimization."""

    _sessions: SessionRepository
    _projects: ProjectRepository
    _artifacts: ArtifactRepository
    _specifications: SpecificationRepository
    _interviews: InterviewRepositories
    _prompt_repos: PromptRepositories
    _transactions: TransactionManager
    _artifact_store: ArtifactStore
    _model: PromptModel | None
    _templates: PromptTemplates
    _config: PromptGenerationConfig
    _dimensions: tuple[DimensionDefinition, ...]
    _context_gate: SessionContextGate | None

    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        prompt_repositories: PromptRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: PromptModel | None,
        templates: PromptTemplates,
        config: PromptGenerationConfig | None = None,
        dimensions: tuple[DimensionDefinition, ...] = DEFAULT_DIMENSIONS,
        context_gate: SessionContextGate | None = None,
    ) -> None:
        self._sessions = repositories.sessions
        self._projects = repositories.projects
        self._artifacts = repositories.artifacts
        self._specifications = repositories.specifications
        self._interviews = interview_repositories
        self._prompt_repos = prompt_repositories
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._templates = templates
        self._config = config or PromptGenerationConfig()
        self._dimensions = dimensions
        self._context_gate = context_gate

    async def _load_context(self, session_id: UUID) -> PromptContext:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise PromptStateError(
                t("application.prompt_generation.service_base.PromptServiceBase._load_context.001")
            )
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        contradictions = await self._interviews.contradictions.list_for_session(
            session_id, limit=200, offset=0
        )
        open_count = sum(
            1 for contradiction in contradictions.items if contradiction.status.value == "open"
        )
        sufficiency = evaluate_sufficiency(
            state,
            self._dimensions,
            open_contradictions=open_count,
            max_critical_pending=0,
        )
        return PromptContext(
            session=session,
            interview=interview,
            specification=specification,
            state=state,
            sufficiency=sufficiency,
        )

    async def _require_generation_context(self, session_id: UUID) -> PromptContext:
        context = await self._load_context(session_id)
        if context.session.status is not SessionStatus.COMPLETED:
            raise PromptStateError(
                t(
                    "application.prompt_generation.service_base.PromptServiceBase._require_generation_context.001"
                )
            )
        return context

    async def _find_artifact(self, session_id: UUID) -> Artifact | None:
        relative_path = f"{PROMPT_ARTIFACT_PREFIX}/{session_id}.md"
        offset = 0
        while True:
            page = await self._artifacts.list(limit=200, offset=offset)
            for artifact in page.items:
                if artifact.relative_path == relative_path:
                    return artifact
            if not page.has_more:
                return None
            offset = page.next_offset

    async def _current(self, artifact_id: UUID) -> StoredVersion:
        try:
            return await self._artifact_store.get_current(artifact_id)
        except ArtifactIntegrityError as error:
            raise PromptArtifactEditedError(
                t("application.prompt_generation.service_base.PromptServiceBase._current.001")
            ) from error

    async def _call_model(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        session_id: UUID | None = None,
        purpose: str = "prompt",
    ) -> PromptModelResponse:
        if self._context_gate is not None and session_id is not None:
            provider_hint = str(getattr(self._model, "provider_id", "") or "configured")

            async def complete(prompt: str) -> PromptModelResponse:
                return await self._invoke_model(system_prompt=system_prompt, user_prompt=prompt)

            return await send_prompt_with_context(
                self._context_gate,
                session_id=session_id,
                purpose=purpose,
                user_prompt=user_prompt,
                complete=complete,
                provider_hint=provider_hint,
            )
        return await self._invoke_model(system_prompt=system_prompt, user_prompt=user_prompt)

    async def _invoke_model(self, *, system_prompt: str, user_prompt: str) -> PromptModelResponse:
        if self._model is None:
            raise PromptModelError(
                "No prompt model is available because the provider is not configured."
            )
        try:
            return await self._model.complete(
                PromptModelRequest(system_prompt=system_prompt, user_prompt=user_prompt)
            )
        except PSEError:
            raise
        except Exception as exc:
            raise PromptModelError(f"Prompt model transport failed: {type(exc).__name__}") from exc

    async def _save_review(
        self,
        generation: PromptGeneration,
        content: str,
        findings: tuple[PromptFinding, ...],
    ) -> PromptReview:
        report_id = uuid4()
        normalized = tuple(
            finding.model_copy(update={"report_id": report_id}) for finding in findings
        )
        review = PromptReview(
            id=report_id,
            generation_id=generation.id,
            findings=normalized,
        )
        await self._prompt_repos.reviews.add(review)
        return review

    def _required_sections(self, state: SpecificationState) -> tuple[str, ...]:
        required = list(self._config.required_sections)
        for key in supported_required_sections(state):
            if key not in required:
                required.append(key)
        return tuple(required)

    def _lint(
        self,
        *,
        generation: PromptGeneration,
        content: str,
        state: SpecificationState,
    ) -> tuple[PromptFinding, ...]:
        return lint_prompt(
            content=content,
            state=state,
            sections=generation.sections,
            variables=generation.variables,
            required_sections=self._required_sections(state),
            max_chars=self._config.max_chars,
            max_section_chars=self._config.max_section_chars,
        )

    @staticmethod
    def _spec_hash(state: SpecificationState) -> str:
        return hashlib.sha256(
            json.dumps(state.model_dump(mode="json"), ensure_ascii=False).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _content_hash(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    async def _latest_generation(self, session_id: UUID) -> PromptGeneration | None:
        return await self._prompt_repos.generations.latest_for_session(session_id)

    async def workspace(self, session_id: UUID) -> PromptWorkspace:
        raise NotImplementedError
