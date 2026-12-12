from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.engine import InterviewService
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.config import SkillArchitectConfig
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_architect.service import SkillArchitectService
from pse.domain.errors import PromptStateError, PromptValidationError
from pse.domain.models import SessionKind, SpecificationStatus
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


class ScriptedModel:
    def __init__(self, responses: Sequence[str]) -> None:
        self.responses = list(responses)

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        del request
        return PromptModelResponse(content=self.responses.pop(0), provider="scripted", model="v1")

    async def aclose(self) -> None:
        return None


async def _complete_interview(service: InterviewService, title: str, idea: str) -> object:
    project = await service.get_or_create_project(f"Skill {uuid4().hex[:8]}")
    result = await service.start_interview(
        project_id=project.id,
        title=title,
        idea=idea,
        kind=SessionKind.SKILL,
    )
    result = await service.submit_answer(
        result.snapshot.session.id,
        "Revisar cambios y señalar riesgos concretos.",
    )
    return await service.confirm_inferences(result.snapshot.session.id)


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    model: PromptModel,
    config: SkillArchitectConfig | None = None,
) -> SkillArchitectService:
    return SkillArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_skill_templates(),
        config=config
        or SkillArchitectConfig(
            language=settings.interview_language,
            max_repair_attempts=settings.skill_max_repair_attempts,
            max_optimization_iterations=settings.skill_max_optimization_iterations,
        ),
    )


@pytest.mark.asyncio
async def test_skill_reference_scenarios_generate_files(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
) -> None:
    for title in (
        "Revisión de seguridad",
        "Documentación de API",
        "Análisis de datos",
    ):
        completed = await _complete_interview(
            skill_interview_service, title, f"Quiero una skill para {title}"
        )
        session_id = completed.snapshot.session.id
        workspace = await skill_service.generate(session_id)
        assert workspace.generation is not None
        assert workspace.generation.status.value == "generated"
        assert workspace.content is not None
        assert workspace.content.startswith("---\n")
        assert "name:" in workspace.content
        assert "description:" in workspace.content
        assert "## Purpose" in workspace.content
        assert "references/notes.md" in {file.path for file in workspace.files}
        assert workspace.specification.items[0].status is SpecificationStatus.CONFIRMED
        traced = {
            item_id for section in workspace.generation.sections for item_id in section.item_ids
        }
        assert traced
        assert workspace.review is not None
        assert not [
            finding for finding in workspace.review.findings if finding.severity.value == "error"
        ]


@pytest.mark.asyncio
async def test_skill_generation_rejects_prompt_sessions(
    skill_service: SkillArchitectService,
    interview_service: InterviewService,
) -> None:
    project = await interview_service.get_or_create_project("Prompt only")
    prompt = await interview_service.start_interview(
        project_id=project.id, title="Prompt", idea="Idea"
    )
    with pytest.raises(PromptStateError):
        await skill_service.generate(prompt.snapshot.session.id)


@pytest.mark.asyncio
async def test_skill_export_round_trip_and_overwrite(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
    tmp_path: Path,
) -> None:
    completed = await _complete_interview(
        skill_interview_service, "Export skill", "Exportar una skill"
    )
    session_id = completed.snapshot.session.id
    await skill_service.generate(session_id)
    target = tmp_path / "exported-skill"
    result = await skill_service.export_skill(session_id, target)
    assert result.files_written >= 2
    skill_md = target / "SKILL.md"
    assert skill_md.is_file()
    assert (
        "references/notes.md" in skill_md.read_text(encoding="utf-8")
        or (target / "references" / "notes.md").is_file()
    )
    with pytest.raises(PromptValidationError, match="existe"):
        await skill_service.export_skill(session_id, target)
    overwritten = await skill_service.export_skill(session_id, target, overwrite=True)
    assert overwritten.files_written == result.files_written


@pytest.mark.asyncio
async def test_skill_proposals_apply_and_manual_adopt(
    skill_interview_service: InterviewService,
    skill_service: SkillArchitectService,
) -> None:
    completed = await _complete_interview(
        skill_interview_service, "Optimize skill", "Optimizar una skill"
    )
    session_id = completed.snapshot.session.id
    workspace = await skill_service.generate(session_id)
    assert workspace.generation is not None and workspace.artifact is not None
    review = await skill_service.review(workspace.generation.id)
    proposals = await skill_service.create_proposals(review.id)
    assert proposals
    for proposal in proposals:
        await skill_service.decide_proposal(proposal.id, accept=True)
    applied = await skill_service.apply_accepted(workspace.generation.id)
    assert applied.applied_version == 2
    assert applied.workspace.files
    assert applied.workspace.generation is not None
    assert applied.workspace.content is not None
    for section in applied.workspace.generation.sections:
        assert section.content in applied.workspace.content

    manifest_path = skill_service._artifact_store.root / workspace.artifact.relative_path
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][0]["content"] = "# Manual\n"
    import hashlib

    manifest["files"][0]["sha256"] = hashlib.sha256(b"# Manual\n").hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    adopted = await skill_service.adopt_manual_edit(session_id)
    assert adopted.external_edit is False
    assert adopted.content is not None and adopted.content.startswith("# Manual")


@pytest.mark.asyncio
async def test_skill_generation_repairs_invalid_output(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    skill_interview_service: InterviewService,
) -> None:
    completed = await _complete_interview(
        skill_interview_service, "Repair skill", "Reparar una skill"
    )
    session_id = completed.snapshot.session.id
    model = ScriptedModel(("{not json", "{not json"))
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    with pytest.raises(Exception, match="failed validation"):
        await service.generate(session_id)
