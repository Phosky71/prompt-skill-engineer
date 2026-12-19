"""Shared state and read helpers for the imported-skill optimizer."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from pse.application.artifacts import ArtifactStore, StoredVersion
from pse.application.context_gate import SessionContextGate, send_prompt_with_context
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories, TransactionManager
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.config import SkillArchitectConfig
from pse.application.skill_architect.linter import parse_skill_sections
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import SkillTemplates
from pse.application.skill_architect.service import SkillArchitectService
from pse.application.skill_manifest import (
    parse_skill_manifest,
)
from pse.application.skill_optimizer.config import SkillOptimizerConfig
from pse.application.skill_optimizer.ports import (
    OptimizerRepositories,
    OptimizerWorkspace,
    SkillImportSummary,
)
from pse.application.skill_optimizer.prompt_loader import OptimizerTemplates
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptModelError,
    PromptStateError,
    PSEError,
    SkillImportError,
)
from pse.domain.i18n import t
from pse.domain.models import (
    Artifact,
    Session,
    SessionRole,
    utc_now,
)
from pse.domain.prompt import PromptFinding
from pse.domain.redaction import redact_text
from pse.domain.skill import SkillFile, SkillGeneration, SkillGenerationStatus, SkillSection
from pse.domain.skill_optimizer import (
    ImportStatus,
    SkillAnalysis,
    SkillImport,
)


@dataclass(frozen=True, slots=True)
class OptimizerContext:
    record: SkillImport
    generation: SkillGeneration
    current: StoredVersion
    files: tuple[SkillFile, ...]
    sections: tuple[SkillSection, ...]


class SkillOptimizerBase:
    """Dependencies and read-only queries shared by optimizer operations."""

    def __init__(
        self,
        *,
        repositories: Repositories,
        interview_repositories: InterviewRepositories,
        skill_repositories: SkillRepositories,
        optimizer_repositories: OptimizerRepositories,
        transactions: TransactionManager,
        artifact_store: ArtifactStore,
        model: PromptModel | None,
        skill_templates: SkillTemplates,
        optimizer_templates: OptimizerTemplates,
        config: SkillOptimizerConfig | None = None,
        context_gate: SessionContextGate | None = None,
    ) -> None:
        self._sessions = repositories.sessions
        self._projects = repositories.projects
        self._artifacts = repositories.artifacts
        self._interviews = interview_repositories
        self._skill_repos = skill_repositories
        self._repos = optimizer_repositories
        self._transactions = transactions
        self._artifact_store = artifact_store
        self._model = model
        self._templates = optimizer_templates
        self._config = config or SkillOptimizerConfig()
        self._context_gate = context_gate
        self._skill_service = SkillArchitectService(
            repositories=repositories,
            interview_repositories=interview_repositories,
            skill_repositories=skill_repositories,
            transactions=transactions,
            artifact_store=artifact_store,
            model=model,
            templates=skill_templates,
            config=SkillArchitectConfig(
                language=self._config.language,
                max_description_chars=self._config.max_description_chars,
                max_repair_attempts=self._config.max_repair_attempts,
                max_optimization_iterations=self._config.max_optimization_iterations,
            ),
            context_gate=context_gate,
        )

    @property
    def ai_available(self) -> bool:
        return self._model is not None

    async def list_imports(
        self, *, limit: int = 50, offset: int = 0
    ) -> tuple[tuple[SkillImportSummary, ...], int]:
        records = await self._repos.imports.list(limit=limit, offset=offset)
        summaries: list[SkillImportSummary] = []
        for record in records:
            generation = await self._skill_repos.generations.get(record.generation_id)
            if generation is None:
                continue
            summaries.append(
                SkillImportSummary(
                    import_id=record.id,
                    session_id=record.session_id,
                    generation_id=record.generation_id,
                    skill_id=generation.skill_id,
                    name=generation.name,
                    source_label=record.source_label,
                    format=record.format,
                    status=record.status.value,
                    file_count=len(generation.files),
                    created_at=record.created_at,
                )
            )
        return tuple(summaries), await self._repos.imports.count()

    async def workspace(self, session_id: UUID) -> OptimizerWorkspace:
        session = await self._require_optimization_session(session_id)
        record = await self._repos.imports.latest_for_session(session_id)
        if record is None:
            raise SkillImportError(
                "No imported skill exists for this session",
                user_message=t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase.workspace.001"
                ),
            )
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None:
            raise SkillImportError(
                "Imported generation is missing",
                user_message=t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase.workspace.002"
                ),
            )
        content = ""
        files: tuple[SkillFile, ...] = ()
        external_edit = False
        artifact: Artifact | None = None
        if generation.artifact_id is not None:
            artifact = await self._artifacts.get(generation.artifact_id)
        if artifact is not None:
            try:
                current = await self._artifact_store.get_current(artifact.id)
            except ArtifactIntegrityError:
                external_edit = True
            else:
                if (
                    generation.content_hash is not None
                    and current.version.content_hash != generation.content_hash
                ):
                    external_edit = True
                if not external_edit:
                    files, _ = parse_skill_manifest(current.content)
                    generation = generation.model_copy(update={"files": files})
                    skill_md = next(
                        (file.content for file in files if file.path == "SKILL.md"),
                        "",
                    )
                    content = redact_text(skill_md)
        analysis = await self._repos.analyses.latest_for_import(record.id)
        review = await self._skill_repos.reviews.latest_for_generation(generation.id)
        proposals = await self._skill_repos.proposals.list_for_generation(generation.id)
        iterations = await self._skill_repos.iterations.list_for_generation(generation.id)
        return OptimizerWorkspace(
            session_id=session.id,
            import_record=record,
            generation=generation,
            content=content,
            files=files,
            sections=generation.sections,
            analysis=analysis,
            review=review,
            findings=review.findings if review is not None else (),
            proposals=proposals,
            iterations=iterations,
            external_edit=external_edit,
        )

    async def _require_optimization_session(self, session_id: UUID) -> Session:
        session = await self._sessions.get(session_id)
        if session is None:
            raise PromptStateError(
                t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase._require_optimization_session.001"
                )
            )
        if session.role is not SessionRole.SKILL_OPTIMIZATION:
            raise PromptStateError(
                t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase._require_optimization_session.002"
                )
            )
        return session

    async def _context(self, session_id: UUID) -> OptimizerContext:
        session = await self._require_optimization_session(session_id)
        record = await self._repos.imports.latest_for_session(session.id)
        if record is None or record.artifact_id is None:
            raise SkillImportError(
                "Import is incomplete",
                user_message=t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase._context.001"
                ),
            )
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None or generation.artifact_id is None:
            raise SkillImportError(
                "Imported generation is incomplete",
                user_message=t(
                    "application.skill_optimizer.service_base.SkillOptimizerBase._context.002"
                ),
            )
        current = await self._current(generation)
        files, _ = parse_skill_manifest(current.content)
        skill_md = next(
            (file.content for file in files if file.path == "SKILL.md"),
            "",
        )
        parsed = parse_skill_sections(skill_md)
        sections = tuple(
            section.model_copy(update={"content": parsed[section.key]})
            if section.key in parsed
            else section
            for section in generation.sections
        )
        return OptimizerContext(
            record=record,
            generation=generation.model_copy(update={"files": files, "sections": sections}),
            current=current,
            files=files,
            sections=sections,
        )

    async def _current(self, generation: SkillGeneration) -> StoredVersion:
        if generation.artifact_id is None:
            raise SkillImportError("Imported generation has no artifact")
        try:
            current = await self._artifact_store.get_current(generation.artifact_id)
        except ArtifactIntegrityError as error:
            raise SkillImportError(
                "Imported artifact was edited outside the application",
                user_message=(
                    t("application.skill_optimizer.service_base.SkillOptimizerBase._current.001")
                ),
            ) from error
        if (
            generation.content_hash is not None
            and current.version.content_hash != generation.content_hash
        ):
            raise SkillImportError(
                "Imported artifact hash does not match the generation",
                user_message=(
                    t("application.skill_optimizer.service_base.SkillOptimizerBase._current.002")
                ),
            )
        return current

    def _lint(self, generation: SkillGeneration) -> tuple[PromptFinding, ...]:
        from pse.application.skill_optimizer.quality import analyze_skill_files

        return analyze_skill_files(
            generation.files,
            limits=self._config.analysis_limits,
            skill_id=generation.skill_id,
            name=generation.name,
            description=generation.description,
        )

    async def _call_model(
        self,
        system: str,
        user: str,
        *,
        session_id: UUID | None = None,
        purpose: str = "skill_optimization",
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
            raise PromptModelError("No skill optimizer model is available")
        try:
            return await self._model.complete(
                PromptModelRequest(system_prompt=system, user_prompt=user)
            )
        except PSEError:
            raise
        except Exception as error:
            raise PromptModelError(
                f"Skill optimizer transport failed: {type(error).__name__}"
            ) from error

    @staticmethod
    def _escape(value: str) -> str:
        return value.replace("<<<", "< < <").replace(">>>", "> > >")

    @staticmethod
    def _hash(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    @staticmethod
    def _masked_files(files: tuple[SkillFile, ...]) -> tuple[SkillFile, ...]:
        """Never persist raw secret-like text in SQLite; artifacts keep the copy."""
        return tuple(
            file.model_copy(update={"content": redact_text(file.content)}) for file in files
        )

    @staticmethod
    def _masked_sections(sections: tuple[SkillSection, ...]) -> tuple[SkillSection, ...]:
        return tuple(
            section.model_copy(update={"content": redact_text(section.content)})
            for section in sections
        )

    def _context_payload(self, files: tuple[SkillFile, ...], *, max_chars: int) -> tuple[str, bool]:
        remaining = max_chars
        payload: list[dict[str, str]] = []
        truncated = False
        for file in files:
            content = redact_text(file.content)
            if remaining <= 0:
                truncated = True
                break
            if len(content) > remaining:
                content = content[:remaining]
                truncated = True
            remaining -= len(content)
            payload.append(
                {
                    "path": file.path,
                    "sha256": file.sha256,
                    "content": content,
                }
            )
        return json.dumps(payload, ensure_ascii=False), truncated

    async def _find_artifact_for_session(self, session_id: UUID) -> Artifact | None:
        relative = f"skills/{session_id}/manifest.json"
        offset = 0
        while True:
            page = await self._artifacts.list(limit=200, offset=offset)
            for artifact in page.items:
                if artifact.relative_path == relative:
                    return artifact
            if not page.has_more:
                return None
            offset = page.next_offset

    async def _mark_import_failed(self, record: SkillImport) -> None:
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is not None and generation.status is SkillGenerationStatus.PENDING:
            await self._skill_repos.generations.update(
                generation.model_copy(
                    update={
                        "status": SkillGenerationStatus.FAILED,
                        "error_message": "Interrupted import was not completed",
                        "updated_at": utc_now(),
                    }
                )
            )
        await self._repos.imports.update(
            record.model_copy(update={"status": ImportStatus.FAILED, "updated_at": utc_now()})
        )

    async def _complete_import(self, record: SkillImport) -> bool:
        generation = await self._skill_repos.generations.get(record.generation_id)
        if generation is None:
            return False
        artifact = (
            await self._artifacts.get(record.artifact_id)
            if record.artifact_id is not None
            else await self._find_artifact_for_session(record.session_id)
        )
        if artifact is None:
            return False
        try:
            current = await self._artifact_store.get_current(artifact.id)
        except ArtifactIntegrityError:
            return False
        if (
            generation.expected_content_hash is not None
            and current.version.content_hash != generation.expected_content_hash
        ):
            return False
        files, _ = parse_skill_manifest(current.content)
        await self._skill_repos.generations.update(
            generation.model_copy(
                update={
                    "status": SkillGenerationStatus.GENERATED,
                    "artifact_id": artifact.id,
                    "artifact_version": current.version.version_number,
                    "content_hash": current.version.content_hash,
                    "files": self._masked_files(files),
                    "updated_at": utc_now(),
                }
            )
        )
        await self._repos.imports.update(
            record.model_copy(
                update={
                    "artifact_id": artifact.id,
                    "status": ImportStatus.COMPLETED,
                    "updated_at": utc_now(),
                }
            )
        )
        return True

    def _analysis_is_stale(self, analysis: SkillAnalysis, input_hash: str) -> bool:
        return analysis.input_hash != input_hash
