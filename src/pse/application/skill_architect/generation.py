"""Structured skill generation, validation and manifest persistence."""

from __future__ import annotations

import json
from collections.abc import Sequence
from string import Template
from uuid import UUID

from pydantic import TypeAdapter, ValidationError

from pse.application.artifacts import StoredVersion
from pse.application.prompt_generation.ports import (
    PromptModelResponse,
)
from pse.application.skill_architect.config import (
    SKILL_DIMENSIONS,
    SKILL_SECTION_BY_KEY,
    SKILL_SECTIONS,
    required_skill_sections,
)
from pse.application.skill_architect.ports import (
    SkillWorkspace,
)
from pse.application.skill_architect.schemas import SkillGenerationOutput
from pse.application.skill_architect.service_base import (
    SkillServiceBase,
)
from pse.application.skill_manifest import (
    build_skill_manifest,
    canonical_json,
    sha256_text,
)
from pse.domain.errors import (
    ArtifactIntegrityError,
    PromptArtifactEditedError,
    PromptModelError,
    PromptValidationError,
)
from pse.domain.i18n import t
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    Session,
    SpecificationState,
    utc_now,
)
from pse.domain.paths import ArtifactPath
from pse.domain.skill import (
    SkillFile,
    SkillFileKind,
    SkillGeneration,
    SkillGenerationStatus,
    SkillSection,
)
from pse.domain.specification import evaluate_sufficiency

_ARTIFACT_PATH = TypeAdapter(ArtifactPath)


class SkillGenerationOperations(SkillServiceBase):
    """Structured skill generation, validation and manifest persistence."""

    async def generate(self, session_id: UUID, *, allow_pending: bool = False) -> SkillWorkspace:
        session, interview, state = await self._load_closed(session_id)
        contradictions = await self._interviews.contradictions.list_for_session(
            session_id, limit=200, offset=0
        )
        open_count = sum(1 for item in contradictions.items if item.status.value == "open")
        sufficiency = evaluate_sufficiency(
            state,
            SKILL_DIMENSIONS,
            open_contradictions=open_count,
        )
        pending_closure = interview.closure_reason == "closed_with_pending"
        if not sufficiency.sufficient and not (allow_pending or pending_closure):
            raise PromptValidationError(
                t("application.skill_architect.generation.SkillGenerationOperations.generate.001")
            )
        existing = await self._repos.generations.latest_for_session(session_id)
        artifact: Artifact | None = None
        if existing is not None and existing.artifact_id is not None:
            artifact = await self._artifacts.get(existing.artifact_id)
        if artifact is not None:
            try:
                await self._artifact_store.get_current(artifact.id)
            except ArtifactIntegrityError as error:
                raise PromptArtifactEditedError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations.generate.002"
                    )
                ) from error
        response, output, files, sections = await self._generate_with_repairs(
            session=session,
            state=state,
            pending_closure=pending_closure,
        )
        manifest = build_skill_manifest(output.skill_id, output.name, output.description, files)
        generation = SkillGeneration(
            session_id=session.id,
            project_id=session.project_id,
            artifact_id=artifact.id if artifact is not None else None,
            status=SkillGenerationStatus.PENDING,
            template_version=self._templates.version,
            skill_id=output.skill_id,
            name=output.name,
            description=output.description,
            sections=sections,
            files=files,
            spec_snapshot_hash=sha256_text(canonical_json(state.model_dump(mode="json"))),
            expected_content_hash=sha256_text(manifest),
        )
        await self._repos.generations.add(generation)
        try:
            stored = await self._persist_manifest(
                session=session, generation=generation, manifest=manifest, artifact=artifact
            )
        except Exception as error:
            await self._repos.generations.update(
                generation.model_copy(
                    update={
                        "status": SkillGenerationStatus.FAILED,
                        "error_message": str(error)[:20_000],
                        "updated_at": utc_now(),
                    }
                )
            )
            raise
        updated = generation.model_copy(
            update={
                "status": SkillGenerationStatus.GENERATED,
                "artifact_id": stored.artifact.id,
                "artifact_version": stored.version.version_number,
                "content_hash": stored.version.content_hash,
                "provider": response.provider,
                "model": response.model,
                "request_id": response.request_id,
                "prompt_tokens": response.prompt_tokens,
                "completion_tokens": response.completion_tokens,
                "total_tokens": response.total_tokens,
                "updated_at": utc_now(),
            }
        )
        await self._repos.generations.update(updated)
        await self._save_review(
            updated,
            self._lint(updated, state),
        )
        return await self.workspace(session_id)

    async def _generate_with_repairs(
        self, *, session: Session, state: SpecificationState, pending_closure: bool
    ) -> tuple[
        PromptModelResponse,
        SkillGenerationOutput,
        tuple[SkillFile, ...],
        tuple[SkillSection, ...],
    ]:
        schema = json.dumps(SkillGenerationOutput.model_json_schema(), ensure_ascii=False)
        system = Template(self._templates.generation_system).safe_substitute(
            language=self._config.language, schema=schema
        )
        required = required_skill_sections(state)
        feedback = ""
        last_error = ""
        for _ in range(self._config.max_repair_attempts + 1):
            user = Template(self._templates.generation_user).safe_substitute(
                title=self._escape(session.title),
                closed_with_pending="yes" if pending_closure else "no",
                specification=self._escape(canonical_json(state.model_dump(mode="json"))),
                sections=json.dumps(
                    [
                        {
                            "key": section.key,
                            "title": section.title,
                            "required": section.key in required,
                        }
                        for section in SKILL_SECTIONS
                    ],
                    ensure_ascii=False,
                ),
                required_sections=json.dumps(required, ensure_ascii=False),
                repair_note=(
                    "\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
                    f"{self._escape(feedback)}"
                    if feedback
                    else ""
                ),
            )
            response = await self._call_model(
                system,
                user,
                session_id=session.id,
                purpose="skill_generation",
            )
            try:
                output = SkillGenerationOutput.model_validate_json(response.content)
                files, sections = self._validate_output(output, state, required)
                return response, output, files, sections
            except (ValidationError, ValueError, PromptValidationError) as error:
                last_error = self._feedback(error)
                feedback = last_error
        raise PromptModelError(f"Skill generation output failed validation: {last_error[:500]}")

    def _validate_output(
        self,
        output: SkillGenerationOutput,
        state: SpecificationState,
        required: Sequence[str],
    ) -> tuple[tuple[SkillFile, ...], tuple[SkillSection, ...]]:
        keys = {section.key for section in output.sections}
        missing = set(required) - keys
        if missing:
            raise PromptValidationError(
                t(
                    "extra5.application.skill_architect.generation.SkillGenerationOperations._validate_output.001",
                    p1=", ".join(sorted(missing)),
                )
            )
        items = {item.id: item for item in state.items}
        covered: set[UUID] = set()
        sections: list[SkillSection] = []
        for draft in output.sections:
            if draft.key not in SKILL_SECTION_BY_KEY:
                raise PromptValidationError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations._validate_output.001",
                        p1=draft.key,
                    )
                )
            if any(item_id not in items for item_id in draft.item_ids):
                raise PromptValidationError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations._validate_output.002"
                    )
                )
            if any(items[item_id].status.value == "pending" for item_id in draft.item_ids):
                raise PromptValidationError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations._validate_output.003"
                    )
                )
            covered.update(draft.item_ids)
            definition = SKILL_SECTION_BY_KEY[draft.key]
            sections.append(
                SkillSection(
                    key=draft.key,
                    title=definition.title,
                    content=draft.content.strip(),
                    item_ids=draft.item_ids,
                )
            )
        for item in state.items:
            if item.status.value != "confirmed":
                continue
            if item.dimension not in {
                dimension for section in SKILL_SECTIONS for dimension in section.dimensions
            }:
                continue
            if item.id not in covered:
                raise PromptValidationError(
                    t(
                        "extra3.application.skill_architect.generation.SkillGenerationOperations._validate_output.001",
                        p1=item.statement[:120],
                    )
                )
        files: list[SkillFile] = [
            SkillFile(
                path="SKILL.md",
                content=self._render_skill_markdown(output.name, output.description, sections),
                sha256=sha256_text(
                    self._render_skill_markdown(output.name, output.description, sections)
                ),
                kind=SkillFileKind.DOCUMENT,
            )
        ]
        for resource in output.resources:
            try:
                safe_path = _ARTIFACT_PATH.validate_python(resource.path)
            except ValidationError as error:
                raise PromptValidationError(
                    t(
                        "extra3.application.skill_architect.generation.SkillGenerationOperations._validate_output.002"
                    )
                ) from error
            if not safe_path.startswith(("references/", "templates/", "scripts/")):
                raise PromptValidationError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations._validate_output.004"
                    )
                )
            if resource.content.strip() == "":
                raise PromptValidationError(
                    t(
                        "application.skill_architect.generation.SkillGenerationOperations._validate_output.005"
                    )
                )
            kind = resource.kind
            if safe_path.startswith("scripts/") and kind is not SkillFileKind.SCRIPT:
                kind = SkillFileKind.SCRIPT
            files.append(
                SkillFile(
                    path=safe_path,
                    content=resource.content,
                    sha256=sha256_text(resource.content),
                    kind=kind,
                )
            )
        return tuple(files), tuple(sections)

    async def _persist_manifest(
        self,
        *,
        session: Session,
        generation: SkillGeneration,
        manifest: str,
        artifact: Artifact | None,
    ) -> StoredVersion:
        if artifact is None:
            return await self._artifact_store.create_artifact(
                project_id=session.project_id,
                session_id=session.id,
                kind=ArtifactKind.SKILL,
                title=f"Skill: {generation.name}"[:200],
                relative_path=f"skills/{session.id}/manifest.json",
                content=manifest,
                author="PSE",
                origin=self._origin(),
                note=t(
                    "extra3.application.skill_architect.generation.SkillGenerationOperations._persist_manifest.001",
                    p1=self._templates.version,
                ),
            )
        await self._artifact_store.save_version(
            artifact.id,
            manifest,
            author="PSE",
            origin=self._origin(),
            note=t(
                "application.skill_architect.generation.SkillGenerationOperations._persist_manifest.001"
            ),
        )
        return await self._artifact_store.get_current(artifact.id)

    # ------------------------------------------------------------------ review
