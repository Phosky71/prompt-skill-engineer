from __future__ import annotations

import json
from pathlib import Path

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import (
    PromptModel,
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.application.suite.config import SuiteConfig
from pse.application.suite.ports import SuiteRepositories
from pse.application.suite.prompt_loader import load_suite_templates
from pse.application.suite.service import SuiteArchitectService
from pse.domain.errors import SuiteError
from pse.domain.redaction import MASK
from pse.domain.suite import SuiteChangeItem
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


class ScriptedModel:
    def __init__(self, responses: tuple[str, ...]) -> None:
        self.responses = list(responses)
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        return PromptModelResponse(content=self.responses.pop(0), provider="scripted", model="v1")

    async def aclose(self) -> None:
        return None


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    model: PromptModel,
) -> SuiteArchitectService:
    return SuiteArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
        suite_templates=load_suite_templates(),
        config=SuiteConfig(),
    )


@pytest.mark.asyncio
async def test_suite_ai_filters_invalid_references_and_rejects_bad_json(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="AI invalid suite")
    added = await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    assert added.suite.members
    model = ScriptedModel(
        (
            json.dumps(
                {
                    "dependencies": [
                        {
                            "from_skill_id": "missing",
                            "to_skill_id": "also-missing",
                            "kind": "required",
                            "version_constraint": "",
                            "reason": "x",
                        }
                    ],
                    "contracts": [],
                    "interfaces": [],
                }
            ),
            json.dumps(
                {
                    "findings": [
                        {
                            "category": "suite",
                            "severity": "warning",
                            "member_skill_id": "missing",
                            "contract_name": "",
                            "section": "",
                            "excerpt": "",
                            "justification": "miembro inventado",
                        }
                    ]
                }
            ),
            json.dumps(
                {
                    "findings": [
                        {
                            "category": "impact",
                            "severity": "warning",
                            "member_skill_id": "missing",
                            "contract_name": "missing-contract",
                            "section": "",
                            "excerpt": "",
                            "justification": "referencia inventada",
                        }
                    ],
                    "summary": "",
                }
            ),
            "{bad",
        )
    )
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    suggestion = await service.suggest_structure(created.suite.id)
    assert suggestion.dependencies == ()
    review = await service.review_suite(created.suite.id)
    assert all(finding.member_skill_id != "missing" for finding in review.findings)
    analysis = await service.analyze_impact(
        created.suite.id,
        (_item(added.suite.members[0].skill_id, imported.generation_id, ()),),
    )
    assert analysis
    with pytest.raises(SuiteError):
        await service.review_suite(created.suite.id)


def _item(skill_id: str, generation_id, proposal_ids: tuple = ()):
    from pse.domain.suite import SuiteChangeItem

    return SuiteChangeItem(
        skill_id=skill_id,
        generation_id=generation_id,
        proposal_ids=proposal_ids,
    )


@pytest.mark.asyncio
async def test_suite_ai_invalid_outputs_raise(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
) -> None:
    imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
    created = await suite_service.create_suite(name="AI invalid outputs")
    added = await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    model = ScriptedModel(("{bad", "{bad", "{bad"))
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    with pytest.raises(SuiteError):
        await service.suggest_structure(created.suite.id)
    with pytest.raises(SuiteError):
        await service.review_suite(created.suite.id)
    with pytest.raises(SuiteError):
        await service.semantic_impact(
            created.suite.id,
            (_item(added.suite.members[0].skill_id, imported.generation_id, ()),),
        )


@pytest.mark.asyncio
async def test_suite_ai_redacts_secrets_in_context_and_findings(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
    optimizer_service: SkillOptimizerService,
    suite_service: SuiteArchitectService,
    tmp_path: Path,
) -> None:
    secret = "sk-ABCDEFGHIJKLMNOP"
    source = tmp_path / "secret-skill"
    source.mkdir()
    (source / "SKILL.md").write_text(
        "---\nname: Secret skill\ndescription: Skill con secreto.\n---\n\n"
        f"## Purpose\n\nRevisa datos con la clave {secret}.\n",
        encoding="utf-8",
    )
    imported = await optimizer_service.import_skill(source)
    created = await suite_service.create_suite(name="Secret suite")
    added = await suite_service.add_member(created.suite.id, generation_id=imported.generation_id)
    model = ScriptedModel(
        (
            json.dumps(
                {
                    "findings": [
                        {
                            "category": "security",
                            "severity": "warning",
                            "member_skill_id": added.suite.members[0].skill_id,
                            "contract_name": "",
                            "section": "purpose",
                            "excerpt": f"clave {secret}",
                            "justification": f"La skill expone {secret}.",
                        }
                    ]
                }
            ),
            json.dumps({"findings": [], "summary": "Sin impacto adicional."}),
        )
    )
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        suite_repositories=suite_repositories,
        artifact_store=artifact_store,
        model=model,
    )
    review = await service.review_suite(created.suite.id)
    assert all(secret not in request.user_prompt for request in model.requests)
    assert all(secret not in finding.excerpt for finding in review.findings)
    assert all(secret not in finding.justification for finding in review.findings)
    assert any(MASK in finding.excerpt for finding in review.findings)
    item = SuiteChangeItem(
        skill_id=added.suite.members[0].skill_id,
        generation_id=imported.generation_id,
    )
    semantic = await service.semantic_impact(created.suite.id, (item,))
    assert semantic.summary == "Sin impacto adicional."
    assert secret not in model.requests[-1].user_prompt
