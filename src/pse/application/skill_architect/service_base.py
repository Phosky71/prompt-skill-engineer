"""Skill Architect application service."""

from __future__ import annotations

import json
from collections.abc import Sequence
from uuid import UUID, uuid4

from pydantic import TypeAdapter, ValidationError

from pse.application.artifacts import ArtifactStore, StoredVersion
from pse.application.context_gate import SessionContextGate, send_prompt_with_context
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories, TransactionManager
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.config import (
    SkillArchitectConfig,
    required_skill_sections,
)
from pse.application.skill_architect.linter import lint_skill
from pse.application.skill_architect.ports import (
    SkillRepositories,
    SkillWorkspace,
)
from pse.application.skill_architect.prompt_loader import SkillTemplates
from pse.application.skill_manifest import (
    parse_skill_manifest,
)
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
    Provenance,
    Session,
    SessionKind,
    SessionStatus,
    SpecificationState,
)
from pse.domain.paths import ArtifactPath
from pse.domain.prompt import (
    PromptFinding,
    PromptIteration,
    PromptProposal,
    PromptReview,
)
from pse.domain.skill import (
    SkillFile,
    SkillGeneration,
    SkillSection,
)

_ARTIFACT_PATH = TypeAdapter(ArtifactPath)


class SkillServiceBase:
    """Shared state, reads and deterministic helpers for Skill Architect."""

    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        skill_repositories: SkillRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: PromptModel | None,
        templates: SkillTemplates,
        config: SkillArchitectConfig | None = None,
        context_gate: SessionContextGate | None = None,
    ) -> None:
        self._sessions = repositories.sessions
        self._projects = repositories.projects
        self._artifacts = repositories.artifacts
        self._specifications = repositories.specifications
        self._interviews = interview_repositories
        self._repos = skill_repositories
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._templates = templates
        self._config = config or SkillArchitectConfig()
        self._context_gate = context_gate

    # ------------------------------------------------------------------ reads

    async def workspace(self, session_id: UUID) -> SkillWorkspace:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise PromptStateError(
                t("application.skill_architect.service_base.SkillServiceBase.workspace.001")
            )
        if session.kind is not SessionKind.SKILL:
            raise PromptStateError(
                t("application.skill_architect.service_base.SkillServiceBase.workspace.002")
            )
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        generation = await self._repos.generations.latest_for_session(session_id)
        artifact: Artifact | None = None
        content: str | None = None
        files: tuple[SkillFile, ...] = ()
        external_edit = False
        if generation is not None and generation.artifact_id is not None:
            artifact = await self._artifacts.get(generation.artifact_id)
        if artifact is not None:
            try:
                current = await self._artifact_store.get_current(artifact.id)
            except ArtifactIntegrityError:
                external_edit = True
            else:
                if generation is not None and generation.content_hash is not None:
                    if current.version.content_hash != generation.content_hash:
                        external_edit = True
                if not external_edit:
                    files, _ = parse_skill_manifest(current.content)
                    content = next(
                        (file.content for file in files if file.path == "SKILL.md"),
                        "",
                    )
                    generation = (
                        generation.model_copy(update={"files": files})
                        if generation is not None
                        else generation
                    )
        review = None
        proposals: tuple[PromptProposal, ...] = ()
        iterations: tuple[PromptIteration, ...] = ()
        if generation is not None:
            review = await self._repos.reviews.latest_for_generation(generation.id)
            proposals = await self._repos.proposals.list_for_generation(generation.id)
            iterations = await self._repos.iterations.list_for_generation(generation.id)
        return SkillWorkspace(
            session=session,
            specification=state,
            generation=generation,
            artifact=artifact,
            content=content,
            files=files,
            review=review,
            proposals=proposals,
            iterations=iterations,
            external_edit=external_edit,
        )

    # -------------------------------------------------------------- generation

    async def _load_closed(
        self, session_id: UUID
    ) -> tuple[Session, InterviewSession, SpecificationState]:
        session = await self._sessions.get(session_id)
        interview = await self._interviews.sessions.get(session_id)
        if session is None or interview is None:
            raise PromptStateError(
                t("application.skill_architect.service_base.SkillServiceBase._load_closed.001")
            )
        if session.kind is not SessionKind.SKILL:
            raise PromptStateError(
                t("application.skill_architect.service_base.SkillServiceBase._load_closed.002")
            )
        if session.status is not SessionStatus.COMPLETED:
            raise PromptStateError(
                t("application.skill_architect.service_base.SkillServiceBase._load_closed.003")
            )
        specification = await self._specifications.get(session_id)
        state = specification.state if specification is not None else SpecificationState()
        return session, interview, state

    async def _state(self, session_id: UUID) -> SpecificationState:
        specification = await self._specifications.get(session_id)
        return specification.state if specification is not None else SpecificationState()

    async def _current(self, artifact_id: UUID, generation: SkillGeneration) -> StoredVersion:
        try:
            current = await self._artifact_store.get_current(artifact_id)
        except ArtifactIntegrityError as error:
            raise PromptArtifactEditedError(
                t("application.skill_architect.service_base.SkillServiceBase._current.001")
            ) from error
        if (
            generation.content_hash is not None
            and current.version.content_hash != generation.content_hash
        ):
            raise PromptArtifactEditedError(
                t("application.skill_architect.service_base.SkillServiceBase._current.002")
            )
        return current

    async def _call_model(
        self,
        system: str,
        user: str,
        *,
        session_id: UUID | None = None,
        purpose: str = "skill",
    ) -> PromptModelResponse:
        if self._context_gate is not None and session_id is not None:
            provider_hint = str(getattr(self._model, "provider_id", "") or "configured")

            async def complete(prompt: str) -> PromptModelResponse:
                return await self._invoke_model(system, prompt)

            return await send_prompt_with_context(
                self._context_gate,
                session_id=session_id,
                purpose=purpose,
                user_prompt=user,
                complete=complete,
                provider_hint=provider_hint,
            )
        return await self._invoke_model(system, user)

    async def _invoke_model(self, system: str, user: str) -> PromptModelResponse:
        if self._model is None:
            raise PromptModelError("No skill model is available")
        try:
            return await self._model.complete(
                PromptModelRequest(system_prompt=system, user_prompt=user)
            )
        except PSEError:
            raise
        except Exception as error:
            raise PromptModelError(
                f"Skill model transport failed: {type(error).__name__}"
            ) from error

    def _feedback(self, error: Exception) -> str:
        if isinstance(error, ValidationError):
            return "\n".join(
                f"{'.'.join(map(str, detail['loc']))}: {detail['msg']}"
                for detail in error.errors(include_url=False)
            )[:4_000]
        return str(error)[:4_000]

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    @staticmethod
    def _origin() -> Provenance:
        return Provenance.MODEL

    def _lint(
        self, generation: SkillGeneration, state: SpecificationState
    ) -> tuple[PromptFinding, ...]:
        return lint_skill(
            generation=generation,
            state=state,
            required_sections=required_skill_sections(state),
            max_chars=self._config.max_chars,
            max_section_chars=self._config.max_section_chars,
            max_description_chars=self._config.max_description_chars,
        )

    async def _save_review(
        self, generation: SkillGeneration, findings: tuple[PromptFinding, ...]
    ) -> PromptReview:
        report_id = uuid4()
        normalized = tuple(
            finding.model_copy(update={"report_id": report_id}) for finding in findings
        )
        review = PromptReview(id=report_id, generation_id=generation.id, findings=normalized)
        await self._repos.reviews.add(review)
        return review

    def _render_skill_markdown(
        self, name: str, description: str, sections: Sequence[SkillSection]
    ) -> str:
        lines = [
            "---",
            f"name: {json.dumps(name, ensure_ascii=False)}",
            f"description: {json.dumps(description, ensure_ascii=False)}",
            "---",
            "",
            f"# {name}",
            "",
        ]
        for section in sections:
            lines.extend([f"## {section.title}", "", section.content.strip(), ""])
        return "\n".join(lines).rstrip() + "\n"
