from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.ports import KnowledgeEntryFilters, KnowledgeRepositories
from pse.application.knowledge.prompt_loader import load_knowledge_templates
from pse.application.knowledge.service import ProjectKnowledgeService
from pse.application.ports import Repositories
from pse.application.prompt_generation.ports import (
    PromptModelRequest,
    PromptModelResponse,
)
from pse.application.suite.ports import SuiteRepositories
from pse.domain.errors import (
    KnowledgeError,
    KnowledgeImportError,
    KnowledgePrivacyError,
    KnowledgeValidationError,
)
from pse.domain.knowledge import (
    KnowledgeContextPolicy,
    KnowledgeContextStatus,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeFreshness,
    KnowledgeLinkKind,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProposalStatus,
    KnowledgeRelationKind,
)
from pse.domain.models import (
    ArtifactKind,
    Provenance,
    Session,
    SessionKind,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


def _metadata(
    title: str,
    *,
    type_key: str = "objective",
    state: KnowledgeEntryState = KnowledgeEntryState.INFERRED,
    tags: tuple[str, ...] = (),
    origin: KnowledgeOrigin = KnowledgeOrigin.USER,
    details: dict[str, str] | None = None,
    source_ref: str = "",
    source_hash: str | None = None,
) -> KnowledgeMetadata:
    return KnowledgeMetadata(
        type_key=type_key,
        title=title,
        tags=tags,
        state=state,
        origin=origin,
        details=details or {},
        source_ref=source_ref,
        source_hash=source_hash,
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
        templates=load_knowledge_templates(),
        provider_name="spy",
        model_name="spy-model",
        config=config or KnowledgeConfig(),
    )


class SpyModel:
    def __init__(self, content: str | tuple[str, ...] = '{"findings": []}') -> None:
        self.content = list(content) if isinstance(content, tuple) else [content]
        self.index = 0
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        content = self.content[self.index % len(self.content)]
        self.index += 1
        return PromptModelResponse(
            content=content, provider="spy", model="spy-model", total_tokens=10
        )

    async def aclose(self) -> None:
        return None


@pytest.mark.asyncio
async def test_knowledge_entries_are_versioned_diffable_and_reversible(
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Alpha", description="Proyecto")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="objective-alpha",
        metadata=_metadata("Objetivo"),
        content="Primera versión del objetivo.",
    )
    assert entry.artifact_version == 1
    updated = await knowledge_service.update_entry(
        entry.id,
        metadata=_metadata("Objetivo actualizado", state=KnowledgeEntryState.CONFIRMED),
        content="Segunda versión del objetivo.",
        confirm_state=True,
    )
    assert updated.artifact_version == 2
    assert updated.state is KnowledgeEntryState.CONFIRMED
    versions = await knowledge_service.entry_versions(entry.id)
    assert [item.version for item in versions] == [2, 1]
    diff = await knowledge_service.diff_versions(entry.id, 1, 2)
    assert "+Segunda versión" in diff
    reverted = await knowledge_service.revert_entry(entry.id, 1)
    assert reverted.artifact_version == 3
    assert "Primera versión" in await knowledge_service.entry_content(reverted)
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.update_entry(
            entry.id,
            metadata=_metadata("No permitido", state=KnowledgeEntryState.CONFIRMED),
            content="Cambio sin confirmación.",
        )
    confirmed = await knowledge_service.confirm_entry(entry.id)
    assert confirmed.state is KnowledgeEntryState.CONFIRMED
    analyzed = await knowledge_service.analyze(project.project.id)
    assert analyzed.project_id == project.project.id
    archived = await knowledge_service.archive_entry(entry.id)
    assert archived.status is KnowledgeEntryStatus.ARCHIVED
    with pytest.raises(KnowledgeError):
        await knowledge_service.delete_entry(entry.id)
    deleted = await knowledge_service.delete_entry(entry.id, confirm=True)
    assert deleted.status is KnowledgeEntryStatus.DELETED


@pytest.mark.asyncio
async def test_knowledge_project_lifecycle_links_and_relations(
    knowledge_service: ProjectKnowledgeService,
    artifact_store: ArtifactStore,
) -> None:
    project = await knowledge_service.create_project(name="Beta")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="constraint-beta",
        metadata=_metadata("Restricción", type_key="constraint"),
        content="No usar datos externos.",
    )
    other = await knowledge_service.create_entry(
        project.project.id,
        stable_key="risk-beta",
        metadata=_metadata("Riesgo", type_key="risk"),
        content="Riesgo de fuga de datos.",
    )
    artifact = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/test.md",
        content="Prompt",
    )
    link = await knowledge_service.link_entry(
        entry.id, kind=KnowledgeLinkKind.PROMPT, target_id=artifact.artifact.id
    )
    assert link.target_id == artifact.artifact.id
    relation = await knowledge_service.add_relation(
        project.project.id,
        from_entry_id=entry.id,
        to_entry_id=other.id,
        kind=KnowledgeRelationKind.CONTRADICTS,
    )
    assert relation.kind is KnowledgeRelationKind.CONTRADICTS
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.add_relation(
            project.project.id,
            from_entry_id=entry.id,
            to_entry_id=entry.id,
            kind=KnowledgeRelationKind.DEPENDS_ON,
        )
    await knowledge_service.associate_entity(
        project.project.id, kind="prompt", entity_id=artifact.artifact.id
    )
    assert (("prompt", artifact.artifact.id)) in await knowledge_service.entities_for_project(
        project.project.id
    )
    renamed = await knowledge_service.rename_project(
        project.project.id, name="Beta renamed", description="Nueva"
    )
    assert renamed.project.name == "Beta renamed"
    archived = await knowledge_service.archive_project(project.project.id)
    assert archived.profile.status.value == "archived"
    with pytest.raises(KnowledgeError):
        await knowledge_service.delete_project(project.project.id)
    count = await knowledge_service.delete_project(project.project.id, confirm=True)
    assert count >= 2
    entries = await knowledge_service.list_entries(project.project.id, include_archived=True)
    assert all(item.status is KnowledgeEntryStatus.DELETED for item in entries.items)


@pytest.mark.asyncio
async def test_knowledge_search_fts_and_fallback_have_same_contract(
    knowledge_service: ProjectKnowledgeService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await knowledge_service.create_project(name="Gamma")
    for index, title in enumerate(("Seguridad de datos", "Formato de salida", "Riesgo de fuga")):
        await knowledge_service.create_entry(
            project.project.id,
            stable_key=f"entry-{index}",
            metadata=_metadata(title, tags=("seguridad",) if index == 0 else ()),
            content=f"{title}. " + ("Protege los datos del usuario." if index == 0 else "Detalle."),
        )
    page = await knowledge_service.search(project.project.id, "seguridad datos")
    assert page.total == 1
    assert page.items[0].stable_key == "entry-0"
    filtered = await knowledge_service.search(
        project.project.id,
        "datos",
        filters=KnowledgeEntryFilters(tag="seguridad"),
    )
    assert filtered.total == 1
    ranked = await knowledge_service.preview_rank(project.project.id, "formato")
    assert ranked[0][0].stable_key == "entry-1"
    monkeypatch.setattr(knowledge_service._repos.search, "_fts_available", False)
    fallback = await knowledge_service.search(project.project.id, "seguridad datos")
    assert fallback.total == page.total
    assert fallback.items[0].stable_key == page.items[0].stable_key


@pytest.mark.asyncio
async def test_context_package_privacy_gate_and_send_log(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Privacy")
    await knowledge_service.create_entry(
        project.project.id,
        stable_key="public",
        metadata=_metadata("Objetivo público", state=KnowledgeEntryState.CONFIRMED),
        content="El objetivo es revisar cambios.",
        confirm_state=True,
    )
    secret_entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="secret",
        metadata=_metadata("Secreto", type_key="constraint"),
        content="API_KEY=sk-ABCDEFGHIJKLMNOP",
    )
    package = await knowledge_service.create_package(project.project.id, task="revisar cambios")
    assert package.items
    assert any(item.stable_key == "public" for item in package.items)
    assert all(item.stable_key != "secret" for item in package.items)
    secret_package = await knowledge_service.create_package(
        project.project.id,
        task="revisar cambios",
        policy=KnowledgeContextPolicy(
            allowed_types=("objective", "constraint"),
            include_secrets=True,
            budget_chars=12_000,
            budget_tokens=3_000,
        ),
        entry_ids=(secret_entry.id,),
    )
    assert secret_package.items
    assert secret_package.items[0].has_secrets is True
    assert "sk-" not in secret_package.rendered_text
    assert "***" in secret_package.rendered_text
    spy = SpyModel('{"findings": []}')
    service = _service(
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
        await service.send_package(
            package.id, system_prompt="system", instruction="task", confirm=True
        )
    assert spy.requests == []
    approved = await service.approve_package(package.id)
    assert approved.status.value == "approved"
    sent = await service.send_package(
        package.id, system_prompt="system", instruction="task", confirm=True
    )
    assert len(spy.requests) == 1
    assert approved.rendered_text in spy.requests[0].user_prompt
    assert "sk-ABCDEFGHIJKLMNOP" not in spy.requests[0].user_prompt
    log = sent.log
    assert log.status.value == "sent"
    assert log.package_hash == approved.rendered_hash
    logs = await service.send_logs(project.project.id)
    assert logs.total == 1
    tampered = approved.model_copy(
        update={
            "rendered_text": approved.rendered_text + "\nTAMPER",
            "status": KnowledgeContextStatus.APPROVED,
        }
    )
    await service._repos.packages.update(tampered)
    with pytest.raises(KnowledgePrivacyError):
        await service.send_package(
            package.id, system_prompt="system", instruction="task", confirm=True
        )
    await service.set_never_send(project.project.id, True)
    assert (await service.profile(project.project.id)).policy.never_send is True
    await service.update_policy(
        project.project.id,
        KnowledgeContextPolicy(
            allowed_types=("objective", "constraint"),
            include_secrets=True,
            budget_chars=12_000,
            budget_tokens=3_000,
        ),
    )
    with pytest.raises(KnowledgePrivacyError):
        await service.send_package(
            package.id, system_prompt="system", instruction="task", confirm=True
        )


@pytest.mark.asyncio
async def test_document_import_is_safe_reports_duplicates_and_preserves_source(
    knowledge_service: ProjectKnowledgeService,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Docs")
    source = tmp_path / "docs"
    source.mkdir()
    (source / "a.md").write_text("# Alpha\n\nContenido de prueba.", encoding="utf-8")
    (source / "b.txt").write_text("Texto válido.", encoding="utf-8")
    (source / "binary.md").write_bytes(b"abc\x00def")
    (source / "bad.md").write_bytes(b"\xff\xfe")
    (source / "ignore.json").write_text("{}", encoding="utf-8")
    preview = await knowledge_service.preview_documents(project.project.id, source)
    assert {item.label for item in preview.accepted} == {"a.md", "b.txt"}
    assert len(preview.skipped) == 3
    original = (source / "a.md").read_bytes()
    report = await knowledge_service.import_documents(project.project.id, source)
    assert len(report.created_entry_ids) == 2
    assert (source / "a.md").read_bytes() == original
    duplicate = await knowledge_service.import_documents(project.project.id, source)
    assert all(item.status == "skipped" for item in duplicate.skipped)
    jobs = await knowledge_service._repos.imports.list_applying()
    assert jobs == ()


@pytest.mark.asyncio
async def test_import_failure_is_compensated_and_reconciled(
    knowledge_service: ProjectKnowledgeService,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await knowledge_service.create_project(name="Import failure")
    source = tmp_path / "docs"
    source.mkdir()
    (source / "a.md").write_text("Alpha content", encoding="utf-8")
    (source / "b.md").write_text("Beta content", encoding="utf-8")
    original = knowledge_service.create_entry
    calls = 0

    async def failing(*args: object, **kwargs: object) -> object:
        nonlocal calls
        calls += 1
        if calls > 1:
            raise KnowledgeError("forced import failure")
        return await original(*args, **kwargs)

    monkeypatch.setattr(knowledge_service, "create_entry", failing)
    with pytest.raises(KnowledgeImportError):
        await knowledge_service.import_documents(project.project.id, source)
    entries = await knowledge_service.list_entries(project.project.id, include_archived=True)
    assert all(item.status is KnowledgeEntryStatus.DELETED for item in entries.items)
    job = await knowledge_service._repos.imports.list_applying()
    assert job == ()


@pytest.mark.asyncio
async def test_freshness_marks_possible_obsolete_and_never_rewrites(
    knowledge_service: ProjectKnowledgeService,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Freshness")
    source = tmp_path / "source.md"
    source.write_text("Versión uno", encoding="utf-8")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="doc",
        metadata=_metadata(
            "Documento",
            type_key="documentation",
            origin=KnowledgeOrigin.IMPORTED,
            source_ref=f"file:{source}",
            source_hash=digest,
        ),
        content="Versión uno",
    )
    source.write_text("Versión dos", encoding="utf-8")
    changed = await knowledge_service.check_freshness(project.project.id)
    assert changed and changed[0].freshness is KnowledgeFreshness.POSSIBLY_OBSOLETE
    assert (await knowledge_service.entry_content(entry)).startswith("Versión uno")
    reviewed = await knowledge_service.confirm_freshness(entry.id)
    assert reviewed.freshness is KnowledgeFreshness.CURRENT


@pytest.mark.asyncio
async def test_knowledge_export_roundtrip(
    knowledge_service: ProjectKnowledgeService,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Export")
    await knowledge_service.create_entry(
        project.project.id,
        stable_key="one",
        metadata=_metadata("Uno", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido uno",
        confirm_state=True,
    )
    target = tmp_path / "export"
    result = await knowledge_service.export_project(project.project.id, target)
    assert result.entries_exported == 1
    checked, mismatches = await knowledge_service.verify_export(project.project.id, target)
    assert mismatches == ()
    assert checked >= 3
    with pytest.raises(KnowledgeError):
        await knowledge_service.export_project(project.project.id, target)
    await knowledge_service.export_project(project.project.id, target, overwrite=True)


def _new_session(project_id: UUID, kind: SessionKind = SessionKind.PROMPT) -> Session:
    return Session(project_id=project_id, title="Sesión", kind=kind)


@pytest.mark.asyncio
async def test_specification_prefill_is_inferred_and_contradictions_are_recorded(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
) -> None:
    project = await knowledge_service.create_project(name="Integration")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="constraint",
        metadata=_metadata("Restricción", type_key="constraint"),
        content="No usar datos externos.",
    )
    package = await knowledge_service.create_package(
        project.project.id, task="revisión", entry_ids=(entry.id,)
    )
    await knowledge_service.approve_package(package.id)
    session = _new_session(project.project.id)
    await repositories.sessions.add(session)
    confirmed = SpecificationItem(
        dimension="constraints",
        statement="Usar datos externos para la revisión.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    await repositories.specifications.save(
        SessionSpecification(
            session_id=session.id,
            state=SpecificationState(items=(confirmed,)),
        )
    )
    added = await knowledge_service.prefill_specification(session.id, package.id)
    assert added and added[0].status is SpecificationStatus.INFERRED
    assert added[0].knowledge_entry_id == entry.id
    specification = await repositories.specifications.get(session.id)
    assert specification is not None
    assert len(specification.state.inferred) == 1
    contradictions = await knowledge_service.detect_contradictions(session.id)
    assert contradictions
    assert contradictions[0].knowledge_entry_id == entry.id
    usage = await knowledge_service.usages_for_target("session", session.id)
    assert usage


@pytest.mark.asyncio
async def test_feedback_proposals_require_acceptance(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
) -> None:
    project = await knowledge_service.create_project(name="Feedback")
    session = _new_session(project.project.id)
    await repositories.sessions.add(session)
    item = SpecificationItem(
        dimension="objective",
        statement="Entregar una revisión trazable.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    await repositories.specifications.save(
        SessionSpecification(session_id=session.id, state=SpecificationState(items=(item,)))
    )
    proposals = await knowledge_service.propose_from_session(session.id)
    assert proposals
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.decide_proposal(proposals[0].id, accept=True)
    before = await knowledge_service.list_entries(project.project.id)
    assert before.total == 0
    applied = await knowledge_service.decide_proposal(proposals[0].id, accept=True, confirm=True)
    assert applied.status is KnowledgeProposalStatus.APPLIED
    after = await knowledge_service.list_entries(project.project.id)
    assert after.total == 1
    rejected = await knowledge_service.propose_from_session(session.id)
    if rejected:
        result = await knowledge_service.decide_proposal(rejected[0].id, accept=False)
        assert result.status is KnowledgeProposalStatus.REJECTED


@pytest.mark.asyncio
async def test_ai_analysis_and_proposals_use_approved_packages(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="AI Knowledge")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="objective-ai",
        metadata=_metadata("Objetivo IA", state=KnowledgeEntryState.CONFIRMED),
        content="Analizar el conocimiento del proyecto.",
        confirm_state=True,
    )
    package = await knowledge_service.create_package(
        project.project.id, task="analizar", entry_ids=(entry.id,)
    )
    await knowledge_service.approve_package(package.id)
    finding = (
        '{"findings":[{"category":"gap","severity":"warning","entry_ids":["'
        + str(entry.id)
        + '"],"justification":"Falta un criterio.","excerpt":""}]}'
    )
    spy = SpyModel((finding, '{"proposals": []}'))
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=spy,
    )
    result = await service.analyze(
        project.project.id, package_id=package.id, use_ai=True, confirm_ai=True
    )
    assert any(item.source.value == "ai" for item in result.findings)
    assert spy.requests
    proposal_package = await service.create_package(
        project.project.id, task="proponer", entry_ids=(entry.id,)
    )
    await service.approve_package(proposal_package.id)
    proposals = await service.generate_proposals(
        project.project.id, package_id=proposal_package.id, confirm=True
    )
    assert proposals == ()
    bad = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        artifact_store=artifact_store,
        model=SpyModel("{bad"),
    )
    with pytest.raises(KnowledgeError):
        await bad.analyze(project.project.id, package_id=package.id, use_ai=True, confirm_ai=True)


@pytest.mark.asyncio
async def test_search_fallback_without_fts_index(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    artifact_store: ArtifactStore,
) -> None:
    from pse.infrastructure.repositories.knowledge_sqlite import build_knowledge_repositories

    fallback_repositories = build_knowledge_repositories(database, use_fts=False)
    service = _service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=fallback_repositories,
        artifact_store=artifact_store,
        model=None,
    )
    project = await service.create_project(name="Fallback")
    await service.create_entry(
        project.project.id,
        stable_key="fallback-entry",
        metadata=_metadata("Búsqueda sin FTS", state=KnowledgeEntryState.CONFIRMED),
        content="contenido indexado por la tabla normal",
        confirm_state=True,
    )
    assert fallback_repositories.search.fts_available is False
    page = await service.search(project.project.id, "contenido")
    assert page.total == 1
