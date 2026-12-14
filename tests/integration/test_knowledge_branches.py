from __future__ import annotations

import hashlib
import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.ports import KnowledgeRepositories
from pse.application.knowledge.prompt_loader import load_knowledge_templates
from pse.application.knowledge.service import ProjectKnowledgeService
from pse.application.knowledge.service_base import KnowledgeServiceBase
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import PromptModelRequest, PromptModelResponse
from pse.application.suite.ports import SuiteRepositories
from pse.domain.errors import (
    KnowledgeError,
    KnowledgeNotFoundError,
    KnowledgePrivacyError,
    KnowledgeValidationError,
    PersistenceError,
)
from pse.domain.knowledge import (
    KnowledgeContextStatus,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeFreshness,
    KnowledgeLinkKind,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProjectStatus,
    KnowledgeProposal,
    KnowledgeProposalKind,
    KnowledgeProposalStatus,
    KnowledgeRelationKind,
)
from pse.domain.models import (
    ArtifactKind,
    Provenance,
    Session,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


class FailingModel:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        raise self.error

    async def aclose(self) -> None:
        return None


class ScriptedModel:
    def __init__(self, content: str) -> None:
        self.content = content
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        return PromptModelResponse(content=self.content, provider="spy", model="spy")

    async def aclose(self) -> None:
        return None


def _meta(
    title: str = "Entrada",
    type_key: str = "objective",
    state: KnowledgeEntryState = KnowledgeEntryState.INFERRED,
    *,
    source_ref: str = "",
    source_hash: str | None = None,
    tags: tuple[str, ...] = (),
) -> KnowledgeMetadata:
    return KnowledgeMetadata(
        type_key=type_key,
        title=title,
        state=state,
        origin=KnowledgeOrigin.USER,
        source_ref=source_ref,
        source_hash=source_hash,
        tags=tags,
    )


def _service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    model: object,
    templates: object = True,
    config: KnowledgeConfig | None = None,
) -> ProjectKnowledgeService:
    return ProjectKnowledgeService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_knowledge_templates() if templates is True else None,
        provider_name="spy",
        model_name="spy",
        config=config or KnowledgeConfig(),
    )


@pytest.mark.asyncio
async def test_knowledge_service_base_errors_and_stubs(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    none_service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=None,
        templates=False,
    )
    assert none_service.ai_available is False
    assert none_service.config.default_budget_chars > 0
    with pytest.raises(KnowledgeError):
        _ = none_service.templates
    with pytest.raises(KnowledgeError):
        await none_service._call_model("s", "u")
    with pytest.raises(KnowledgeError):
        await none_service._call_model("s", "u")
    failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=FailingModel(RuntimeError("offline")),
    )
    with pytest.raises(KnowledgeError, match="transport"):
        await failing._call_model("s", "u")
    pse_failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=FailingModel(KnowledgeError("known")),
    )
    with pytest.raises(KnowledgeError, match="known"):
        await pse_failing._call_model("s", "u")
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service._project(uuid4())
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service._get_entry(uuid4())
    with pytest.raises(KnowledgeError):
        await knowledge_service._validate_type("missing-type")
    direct = repositories.projects
    from pse.domain.models import Project

    project = Project(name="Sin perfil")
    await direct.add(project)
    profile = await knowledge_service.profile(project.id)
    assert profile.project_id == project.id
    archived = profile.model_copy(update={"status": KnowledgeProjectStatus.ARCHIVED})
    await knowledge_repositories.projects.update(archived)
    assert await knowledge_service._project_is_active(project.id) is False
    await knowledge_service._archive_created_entries((uuid4(),))

    base = KnowledgeServiceBase(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(NotImplementedError):
        await base.create_entry(uuid4(), stable_key="x", metadata=_meta(), content="x")
    with pytest.raises(NotImplementedError):
        await base.update_entry(uuid4(), metadata=_meta(), content="x")
    with pytest.raises(NotImplementedError):
        await base.select_context(uuid4(), "x")
    with pytest.raises(NotImplementedError):
        await base.ranked_candidates(uuid4(), "x")
    with pytest.raises(NotImplementedError):
        await base.get_package(uuid4())
    with pytest.raises(NotImplementedError):
        await base.send_package(uuid4(), system_prompt="s", instruction="i")
    with pytest.raises(NotImplementedError):
        await base.record_usage(uuid4(), target_kind="artifact", target_id=uuid4())
    with pytest.raises(NotImplementedError):
        await base.usages_for_target("artifact", uuid4())


@pytest.mark.asyncio
async def test_knowledge_entry_validation_links_rollback_and_freshness(
    knowledge_service: ProjectKnowledgeService,
    knowledge_repositories: KnowledgeRepositories,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Branches")
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.create_entry(
            project.project.id, stable_key="empty", metadata=_meta(), content=" "
        )
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.create_entry(
            project.project.id,
            stable_key="too-large",
            metadata=_meta(),
            content="x" * 200_001,
        )
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.create_entry(
            project.project.id,
            stable_key="confirm",
            metadata=_meta(state=KnowledgeEntryState.CONFIRMED),
            content="contenido",
        )
    entry = await knowledge_service.create_entry(
        project.project.id, stable_key="one", metadata=_meta(), content="contenido uno"
    )
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.create_entry(
            project.project.id, stable_key="one", metadata=_meta(), content="otro"
        )
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.update_entry(entry.id, metadata=_meta(), content=" ")
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.update_entry(entry.id, metadata=_meta(), content="x" * 200_001)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.revert_entry(entry.id, 99)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.diff_versions(entry.id, 1, 99)
    assert await knowledge_service.links_for_entry(entry.id) == ()
    other_project = await knowledge_service.create_project(name="Other")
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.add_relation(
            other_project.project.id,
            from_entry_id=entry.id,
            to_entry_id=entry.id,
            kind=KnowledgeRelationKind.DEPENDS_ON,
        )
    assert await knowledge_service.relations_for_project(project.project.id) == ()
    assert await knowledge_service.relations_for_entry(entry.id) == ()

    artifact = await knowledge_service._artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/branch.md",
        content="contenido",
    )
    with pytest.raises(KnowledgeError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.PROMPT, uuid4()
        )
    with pytest.raises(KnowledgeError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.SKILL, artifact.artifact.id
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.SKILL_SUITE, uuid4()
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.SESSION, uuid4()
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.KNOWLEDGE_ENTRY, uuid4()
        )

    for source_ref in ("artifact:not-a-uuid", f"artifact:{uuid4()}", "file:/missing"):
        stale = await knowledge_service.create_entry(
            project.project.id,
            stable_key=f"stale-{source_ref[-6:]}",
            metadata=_meta(source_ref=source_ref, source_hash="a" * 64),
            content="fuente",
        )
        assert stale.freshness is KnowledgeFreshness.CURRENT
    await knowledge_service.check_freshness(project.project.id)

    original_add = knowledge_repositories.versions.add

    async def broken_add(version: object) -> None:
        raise PersistenceError("version failed")

    monkeypatch.setattr(knowledge_repositories.versions, "add", broken_add)
    current = await knowledge_service.get_entry(entry.id)
    with pytest.raises(PersistenceError):
        await knowledge_service.update_entry(
            entry.id, metadata=_meta("Fallida"), content="no debe persistir"
        )
    restored = await knowledge_service.get_entry(entry.id)
    assert restored.artifact_version == current.artifact_version
    assert (await knowledge_service.entry_content(restored)) == "contenido uno"
    monkeypatch.setattr(knowledge_repositories.versions, "add", original_add)
    archived = await knowledge_service.archive_entry(entry.id)
    assert archived.status is KnowledgeEntryStatus.ARCHIVED


@pytest.mark.asyncio
async def test_context_privacy_branches_and_failures(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Context branches")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="context-entry",
        metadata=_meta("Entrada", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido de contexto.",
        confirm_state=True,
    )
    with pytest.raises(KnowledgeError):
        await knowledge_service.create_package(project.project.id, task=" ")
    package = await knowledge_service.create_package(
        project.project.id, task="tarea", entry_ids=(entry.id,)
    )
    approved = await knowledge_service.approve_package(package.id)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.approve_package(package.id)
    await knowledge_service._repos.packages.update(
        approved.model_copy(update={"status": KnowledgeContextStatus.SENT})
    )
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.discard_package(package.id)
    await knowledge_service._repos.packages.update(approved)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.send_package(package.id, system_prompt="s", instruction="i")
    await knowledge_service._repos.packages.update(
        approved.model_copy(update={"approved_hash": None})
    )
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.send_package(
            package.id, system_prompt="s", instruction="i", confirm=True
        )
    await knowledge_service._repos.packages.update(
        approved.model_copy(
            update={
                "status": KnowledgeContextStatus.DRAFT,
                "rendered_hash": hashlib.sha256(b"bad").hexdigest(),
            }
        )
    )
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.approve_package(package.id)
    await knowledge_service._repos.packages.update(approved)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.attach_to_session(uuid4(), package.id)
    session = Session(project_id=project.project.id, title="Sesión")
    await repositories.sessions.add(session)
    other_project = await knowledge_service.create_project(name="Other")
    other_session = Session(project_id=other_project.project.id, title="Otra")
    await repositories.sessions.add(other_session)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.attach_to_session(other_session.id, package.id)
    draft = await knowledge_service.create_package(
        project.project.id, task="borrador", entry_ids=(entry.id,)
    )
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.attach_to_session(session.id, draft.id)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.record_usage(package.id, target_kind="artifact", target_id=uuid4())
    with pytest.raises(KnowledgeError):
        await knowledge_service.record_usage(package.id, target_kind="unknown", target_id=uuid4())
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.get_package(uuid4())
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.entries_for_package(uuid4())
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.assumptions_for_prefill(draft.id)
    assert await knowledge_service.entries_for_package(package.id) == (entry.id,)
    assert await knowledge_service.assumptions_for_prefill(approved.id)
    await knowledge_service.packages_for_project(project.project.id)
    await knowledge_service.send_logs(project.project.id)

    failing_spy = FailingModel(KnowledgeError("provider down"))
    failing = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=failing_spy,
    )
    sent_package = await failing.create_package(
        project.project.id, task="fallo", entry_ids=(entry.id,)
    )
    await failing.approve_package(sent_package.id)
    with pytest.raises(KnowledgeError, match="provider down"):
        await failing.send_package(
            sent_package.id, system_prompt="s", instruction="i", confirm=True
        )
    failed_package = await failing.get_package(sent_package.id)
    assert failed_package.status is KnowledgeContextStatus.FAILED
    failed_logs = await failing.send_logs(project.project.id)
    assert any(log.status.value == "failed" for log in failed_logs.items)
    archived = await knowledge_service.archive_project(project.project.id)
    assert archived.profile.status.value == "archived"
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.create_package(project.project.id, task="archivado")


@pytest.mark.asyncio
async def test_search_filters_ai_branches_and_integration_edges(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Search branches")
    for index, type_key in enumerate(("objective", "constraint", "risk")):
        await knowledge_service.create_entry(
            project.project.id,
            stable_key=f"entry-{index}",
            metadata=_meta(
                f"Entrada {index}",
                type_key,
                state=(
                    KnowledgeEntryState.CONFIRMED if index == 0 else KnowledgeEntryState.PENDING
                ),
                tags=("alpha",) if index == 0 else (),
            ),
            content="texto de búsqueda " + type_key,
            confirm_state=index == 0,
        )
    assert (await knowledge_service.search(project.project.id, "")).total == 3
    assert (await knowledge_service.search(project.project.id, "texto", filters=None)).total == 3
    from pse.application.knowledge.ports import KnowledgeEntryFilters

    assert (
        await knowledge_service.search(
            project.project.id,
            "",
            filters=KnowledgeEntryFilters(type_key="constraint"),
        )
    ).total == 1
    assert (
        await knowledge_service.search(
            project.project.id, "", filters=KnowledgeEntryFilters(tag="alpha")
        )
    ).total == 1
    assert (
        await knowledge_service.search(
            project.project.id,
            "",
            filters=KnowledgeEntryFilters(state="pending", freshness="current"),
        )
    ).total == 2
    assert (
        await knowledge_service.search(
            project.project.id, "", filters=KnowledgeEntryFilters(origin="user")
        )
    ).total == 3
    assert await knowledge_service.search(project.project.id, "inexistente") == type(
        await knowledge_service.search(project.project.id, "")
    )(items=(), total=0, limit=50, offset=0)

    spy = ScriptedModel(
        '{"findings":[{"category":"invalid","severity":"warning",'
        '"entry_ids":["not-a-uuid"],"justification":"x","excerpt":""}]}'
    )
    ai_service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=spy,
    )
    with pytest.raises(KnowledgePrivacyError):
        await ai_service.analyze(project.project.id, use_ai=True, confirm_ai=True)
    package = await ai_service.create_package(project.project.id, task="ia")
    with pytest.raises(KnowledgePrivacyError):
        await ai_service.analyze(project.project.id, package_id=package.id, use_ai=True)
    with pytest.raises(KnowledgePrivacyError):
        await ai_service.generate_proposals(
            project.project.id, package_id=package.id, confirm=False
        )
    with pytest.raises(KnowledgePrivacyError):
        await ai_service.generate_proposals(project.project.id, package_id=package.id, confirm=True)
    await ai_service.approve_package(package.id)
    result = await ai_service.analyze(
        project.project.id, package_id=package.id, use_ai=True, confirm_ai=True
    )
    assert result.findings
    no_model = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    with pytest.raises(KnowledgeError):
        await no_model.analyze(project.project.id, use_ai=True, confirm_ai=True)

    session = Session(project_id=project.project.id, title="Integración")
    await repositories.sessions.add(session)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.prefill_specification(uuid4(), package.id)
    assert await knowledge_service.detect_contradictions(session.id) == ()
    assert await knowledge_service.record_session_artifact(uuid4(), uuid4()) is None
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.propose_from_session(uuid4())


@pytest.mark.asyncio
async def test_ai_proposals_and_integration_proposal_branches(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Proposal branches")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="base",
        metadata=_meta("Base", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido base.",
        confirm_state=True,
    )
    package = await knowledge_service.create_package(
        project.project.id, task="propuestas", entry_ids=(entry.id,)
    )
    await knowledge_service.approve_package(package.id)
    spy = ScriptedModel(
        json.dumps(
            {
                "proposals": [
                    {
                        "type_key": "objective",
                        "title": "Nueva propuesta",
                        "content": "Contenido propuesto.",
                        "justification": "Justificación.",
                        "entry_id": "",
                        "details": {},
                    },
                    {
                        "type_key": "missing-type",
                        "title": "Inválida",
                        "content": "x",
                        "justification": "x",
                        "entry_id": "",
                        "details": {},
                    },
                    {
                        "type_key": "objective",
                        "title": "UUID inválido",
                        "content": "x",
                        "justification": "x",
                        "entry_id": "not-a-uuid",
                        "details": {},
                    },
                ]
            }
        )
    )
    ai_service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=spy,
    )
    proposals = await ai_service.generate_proposals(
        project.project.id, package_id=package.id, confirm=True
    )
    assert len(proposals) == 1
    applied = await ai_service.decide_proposal(proposals[0].id, accept=True, confirm=True)
    assert applied.status is KnowledgeProposalStatus.APPLIED
    with pytest.raises(KnowledgeValidationError):
        await ai_service.decide_proposal(proposals[0].id, accept=True, confirm=True)
    with pytest.raises(KnowledgeNotFoundError):
        await ai_service.decide_proposal(uuid4(), accept=True, confirm=True)
    rejected_proposal = KnowledgeProposal(
        project_id=project.project.id,
        kind=KnowledgeProposalKind.CREATE,
        type_key="objective",
        title="Rechazada",
        content="No aceptar.",
        justification="Rechazo.",
    )
    await knowledge_repositories.proposals.add(rejected_proposal)
    rejected = await ai_service.decide_proposal(rejected_proposal.id, accept=False)
    assert rejected.status is KnowledgeProposalStatus.REJECTED

    update_proposal = KnowledgeProposal(
        project_id=project.project.id,
        entry_id=entry.id,
        kind=KnowledgeProposalKind.UPDATE,
        type_key="objective",
        title="Base actualizada",
        content="Contenido actualizado.",
        justification="Actualizar.",
        base_version=entry.artifact_version,
    )
    await knowledge_repositories.proposals.add(update_proposal)
    updated = await ai_service.decide_proposal(update_proposal.id, accept=True, confirm=True)
    assert updated.status is KnowledgeProposalStatus.APPLIED
    assert (await ai_service.get_entry(entry.id)).title == "Base actualizada"

    failed_proposal = KnowledgeProposal(
        project_id=project.project.id,
        kind=KnowledgeProposalKind.CREATE,
        type_key="objective",
        title="Falla",
        content="No debe crearse.",
        justification="Falla.",
    )
    await knowledge_repositories.proposals.add(failed_proposal)
    monkeypatch = pytest.MonkeyPatch()
    try:

        async def failing_create(*args: object, **kwargs: object) -> object:
            raise KnowledgeError("create failed")

        monkeypatch.setattr(ai_service, "create_entry", failing_create)
        with pytest.raises(KnowledgeError):
            await ai_service.decide_proposal(failed_proposal.id, accept=True, confirm=True)
    finally:
        monkeypatch.undo()
    failed = await knowledge_repositories.proposals.get(failed_proposal.id)
    assert failed is not None and failed.status is KnowledgeProposalStatus.FAILED

    session = await _session_for(project.project.id, repositories)
    confirmed = SpecificationItem(
        dimension="objective",
        statement="Entregar una revisión trazable.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    await repositories.specifications.save(
        SessionSpecification(session_id=session.id, state=SpecificationState(items=(confirmed,)))
    )
    # Cross-project prefill uses an existing session from another project.
    other_project = await ai_service.create_project(name="Proposal other")
    other_session = await _session_for(other_project.project.id, repositories)
    draft = await ai_service.create_package(project.project.id, task="draft")
    with pytest.raises(KnowledgeError):
        await ai_service.prefill_specification(other_session.id, package.id)
    with pytest.raises(KnowledgeError):
        await ai_service.prefill_specification(session.id, draft.id)
    empty_package = await ai_service.create_package(project.project.id, task="vacío", entry_ids=())
    await ai_service.approve_package(empty_package.id)
    assert await ai_service.prefill_specification(session.id, empty_package.id) == ()
    with pytest.raises(KnowledgeNotFoundError):
        await ai_service.detect_contradictions(uuid4())
    generated = await ai_service.propose_from_session(session.id)
    assert generated
    assert await ai_service.list_proposals_for_session(session.id)
    assert await ai_service.usages_for_package(empty_package.id) == ()


async def _session_for(
    project_id: UUID, repositories: Repositories, *, create_project: bool = False
) -> Session:
    if create_project:
        from pse.domain.models import Project

        await repositories.projects.add(Project(id=project_id, name="Owner"))
    session = Session(project_id=project_id, title="Sesión")
    await repositories.sessions.add(session)
    return session
