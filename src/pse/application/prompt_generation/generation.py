"""Prompt generation from a closed living specification."""

from __future__ import annotations

import json
from string import Template
from uuid import UUID

from pydantic import ValidationError

from pse.application.artifacts import StoredVersion
from pse.application.prompt_generation.config import (
    PROMPT_SECTIONS,
    SECTION_KEYS_BY_DIMENSION,
    SECTIONS_BY_KEY,
)
from pse.application.prompt_generation.models import PromptWorkspace
from pse.application.prompt_generation.ports import PromptModelResponse
from pse.application.prompt_generation.rendering import render_prompt
from pse.application.prompt_generation.schemas import PromptGenerationOutput
from pse.application.prompt_generation.service_base import (
    PromptContext,
    PromptServiceBase,
)
from pse.domain.errors import (
    PromptArtifactEditedError,
    PromptModelError,
    PromptValidationError,
)
from pse.domain.i18n import t
from pse.domain.models import (
    Artifact,
    ArtifactKind,
    Provenance,
    SpecificationStatus,
    utc_now,
)
from pse.domain.prompt import (
    PromptGeneration,
    PromptGenerationStatus,
    PromptIteration,
    PromptProposal,
    PromptSection,
    PromptVariable,
)

GENERATION_MARKER = "PSE_PROMPT_GENERATOR"


class PromptGenerationOperations(PromptServiceBase):
    """Generate, persist and resume prompt artifacts."""

    async def generate(self, session_id: UUID, *, allow_pending: bool = False) -> PromptWorkspace:
        context = await self._require_generation_context(session_id)
        closed_pending = context.interview.closure_reason == "closed_with_pending"
        if not context.sufficiency.sufficient and not (allow_pending or closed_pending):
            raise PromptValidationError(
                t(
                    "application.prompt_generation.generation.PromptGenerationOperations.generate.001"
                )
            )
        artifact = await self._find_artifact(session_id)
        if artifact is not None:
            await self._current(artifact.id)
        response, sections, variables = await self._generate_with_repairs(context)
        content = render_prompt(self._output_title(context), sections)
        generation = PromptGeneration(
            session_id=session_id,
            project_id=context.session.project_id,
            artifact_id=artifact.id if artifact is not None else None,
            status=PromptGenerationStatus.PENDING,
            template_version=self._templates.version,
            spec_snapshot_hash=self._spec_hash(context.state),
            sections=sections,
            variables=variables,
            expected_content_hash=self._content_hash(content),
        )
        await self._prompt_repos.generations.add(generation)
        try:
            stored = await self._persist_artifact(
                generation=generation,
                context=context,
                content=content,
                artifact=artifact,
            )
        except Exception as error:
            failed = generation.model_copy(
                update={
                    "status": PromptGenerationStatus.FAILED,
                    "error_message": str(error)[:20_000],
                    "updated_at": utc_now(),
                }
            )
            await self._prompt_repos.generations.update(failed)
            raise
        updated = generation.model_copy(
            update={
                "status": PromptGenerationStatus.GENERATED,
                "artifact_id": stored.artifact.id,
                "artifact_version": stored.version.version_number,
                "provider": response.provider,
                "model": response.model,
                "request_id": response.request_id,
                "prompt_tokens": response.prompt_tokens,
                "completion_tokens": response.completion_tokens,
                "total_tokens": response.total_tokens,
                "content_hash": stored.version.content_hash,
                "updated_at": utc_now(),
            }
        )
        await self._prompt_repos.generations.update(updated)
        findings = self._lint(generation=updated, content=content, state=context.state)
        await self._save_review(updated, content, findings)
        return await self.workspace(session_id)

    async def workspace(self, session_id: UUID) -> PromptWorkspace:
        context = await self._load_context(session_id)
        generation = await self._latest_generation(session_id)
        artifact: Artifact | None = None
        content: str | None = None
        external_edit = False
        if generation is not None and generation.artifact_id is not None:
            artifact = await self._artifacts.get(generation.artifact_id)
        if artifact is None:
            artifact = await self._find_artifact(session_id)
        if artifact is not None:
            try:
                current = await self._current(artifact.id)
            except PromptArtifactEditedError:
                external_edit = True
            else:
                content = current.content
                if generation is not None and generation.content_hash is not None:
                    if current.version.content_hash != generation.content_hash:
                        external_edit = True
        review = None
        proposals: tuple[PromptProposal, ...] = ()
        iterations: tuple[PromptIteration, ...] = ()
        if generation is not None:
            review = await self._prompt_repos.reviews.latest_for_generation(generation.id)
            proposals = await self._prompt_repos.proposals.list_for_generation(generation.id)
            iterations = await self._prompt_repos.iterations.list_for_generation(generation.id)
        return PromptWorkspace(
            session=context.session,
            specification=context.state,
            generation=generation,
            artifact=artifact,
            content=content,
            review=review,
            proposals=proposals,
            iterations=iterations,
            external_edit=external_edit,
        )

    async def _generate_with_repairs(
        self, context: PromptContext
    ) -> tuple[PromptModelResponse, tuple[PromptSection, ...], tuple[PromptVariable, ...]]:
        schema = json.dumps(PromptGenerationOutput.model_json_schema(), ensure_ascii=False)
        system = Template(self._templates.generation_system).safe_substitute(
            language=self._config.language,
            schema=schema,
        )
        feedback = ""
        last_error = ""
        for _ in range(self._config.max_repair_attempts + 1):
            user = Template(self._templates.generation_user).safe_substitute(
                title=self._escape(context.session.title),
                closed_with_pending=(
                    "yes" if context.interview.closure_reason == "closed_with_pending" else "no"
                ),
                specification=self._escape(
                    json.dumps(context.state.model_dump(mode="json"), ensure_ascii=False)
                ),
                sections=json.dumps(
                    [
                        {
                            "key": section.key,
                            "title": section.title,
                            "required": section.key in self._required_sections(context.state),
                        }
                        for section in PROMPT_SECTIONS
                    ],
                    ensure_ascii=False,
                ),
                required_sections=json.dumps(
                    self._required_sections(context.state), ensure_ascii=False
                ),
                repair_note=(
                    "\nPREVIOUS ATTEMPT WAS REJECTED. Fix it and return valid JSON:\n"
                    f"{self._escape(feedback)}"
                    if feedback
                    else ""
                ),
            )
            response = await self._call_model(
                system_prompt=system,
                user_prompt=user,
                session_id=context.session.id,
                purpose="prompt_generation",
            )
            try:
                output = PromptGenerationOutput.model_validate_json(response.content)
                sections, variables = self._validate_generation_output(output, context)
                return response, sections, variables
            except (ValidationError, ValueError, PromptValidationError) as error:
                last_error = self._feedback(error)
                feedback = last_error
        raise PromptModelError(f"Prompt generation output failed validation: {last_error[:500]}")

    def _validate_generation_output(
        self, output: PromptGenerationOutput, context: PromptContext
    ) -> tuple[tuple[PromptSection, ...], tuple[PromptVariable, ...]]:
        allowed = {section.key for section in PROMPT_SECTIONS}
        keys = [section.key for section in output.sections]
        required = set(self._required_sections(context.state))
        missing = required - set(keys)
        if missing:
            raise PromptValidationError(
                t(
                    "extra5.application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.001",
                    p1=", ".join(sorted(missing)),
                )
            )
        valid_ids = {item.id: item for item in context.state.items}
        covered: set[UUID] = set()
        sections: list[PromptSection] = []
        for draft in output.sections:
            if draft.key not in allowed:
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.001",
                        p1=draft.key,
                    )
                )
            unknown = [item_id for item_id in draft.item_ids if item_id not in valid_ids]
            if unknown:
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.002"
                    )
                )
            pending = [
                item_id
                for item_id in draft.item_ids
                if valid_ids[item_id].status is SpecificationStatus.PENDING
            ]
            if pending:
                raise PromptValidationError(
                    t(
                        "application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.003"
                    )
                )
            definition = SECTIONS_BY_KEY.get(draft.key)
            title = definition.title if definition is not None else draft.title
            sections.append(
                PromptSection(
                    key=draft.key,
                    title=draft.title or title,
                    content=draft.content.strip(),
                    item_ids=draft.item_ids,
                )
            )
            covered.update(draft.item_ids)
        for item in context.state.items:
            if item.status is not SpecificationStatus.CONFIRMED:
                continue
            if item.dimension not in SECTION_KEYS_BY_DIMENSION:
                continue
            if item.id not in covered:
                raise PromptValidationError(
                    t(
                        "extra3.application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.001",
                        p1=item.statement[:120],
                    )
                )
        names = [variable.name for variable in output.variables]
        if len(names) != len(set(names)):
            raise PromptValidationError(
                t(
                    "extra4.application.prompt_generation.generation.PromptGenerationOperations._validate_generation_output.001"
                )
            )
        variables = tuple(
            PromptVariable(name=variable.name, description=variable.description)
            for variable in output.variables
        )
        return tuple(sections), variables

    async def _persist_artifact(
        self,
        *,
        generation: PromptGeneration,
        context: PromptContext,
        content: str,
        artifact: Artifact | None,
    ) -> StoredVersion:
        if artifact is None:
            return await self._artifact_store.create_artifact(
                project_id=context.session.project_id,
                session_id=context.session.id,
                kind=ArtifactKind.PROMPT,
                title=f"Prompt: {context.session.title}"[:200],
                relative_path=f"prompts/{context.session.id}.md",
                content=content,
                author="PSE",
                origin=Provenance.MODEL,
                note=t(
                    "extra3.application.prompt_generation.generation.PromptGenerationOperations._persist_artifact.001",
                    p1=self._templates.version,
                ),
            )
        await self._artifact_store.save_version(
            artifact.id,
            content,
            author="PSE",
            origin=Provenance.MODEL,
            note=t(
                "extra3.application.prompt_generation.generation.PromptGenerationOperations._persist_artifact.002",
                p1=self._templates.version,
            ),
        )
        return await self._artifact_store.get_current(artifact.id)

    async def _reconcile_generations(self) -> None:
        pending = await self._prompt_repos.generations.list_pending()
        for generation in pending:
            artifact_id = generation.artifact_id
            artifact = (
                await self._artifacts.get(artifact_id)
                if artifact_id is not None
                else await self._find_artifact(generation.session_id)
            )
            if artifact is None or generation.expected_content_hash is None:
                await self._mark_failed(generation)
                continue
            try:
                current = await self._artifact_store.get_current(artifact.id)
            except Exception:
                await self._mark_failed(generation)
                continue
            if current.version.content_hash != generation.expected_content_hash:
                await self._mark_failed(generation)
                continue
            await self._prompt_repos.generations.update(
                generation.model_copy(
                    update={
                        "status": PromptGenerationStatus.GENERATED,
                        "artifact_id": artifact.id,
                        "artifact_version": current.version.version_number,
                        "content_hash": current.version.content_hash,
                        "updated_at": utc_now(),
                    }
                )
            )

    async def _mark_failed(self, generation: PromptGeneration) -> None:
        await self._prompt_repos.generations.update(
            generation.model_copy(
                update={
                    "status": PromptGenerationStatus.FAILED,
                    "error_message": "Interrupted generation was not completed",
                    "updated_at": utc_now(),
                }
            )
        )

    def _output_title(self, context: PromptContext) -> str:
        return f"Prompt: {context.session.title}"[:200]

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
