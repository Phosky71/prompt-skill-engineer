from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.interview.ports import InterviewRepositories
from pse.application.knowledge.config import KnowledgeConfig
from pse.application.knowledge.ports import KnowledgeRepositories
from pse.application.knowledge.prompt_loader import load_knowledge_templates
from pse.application.knowledge.service import ProjectKnowledgeService
from pse.application.knowledge.service_entries import stable_key_for
from pse.application.ports import Repositories
from pse.application.suite.ports import SuiteRepositories
from pse.domain.errors import (
    KnowledgeError,
    KnowledgeExportError,
    KnowledgeImportError,
    KnowledgeNotFoundError,
    KnowledgePrivacyError,
    KnowledgeValidationError,
)
from pse.domain.knowledge import (
    KnowledgeContextStatus,
    KnowledgeEntryState,
    KnowledgeEntryStatus,
    KnowledgeFreshness,
    KnowledgeLinkKind,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProposal,
    KnowledgeProposalKind,
)
from pse.domain.models import (
    ArtifactKind,
    Provenance,
    Session,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings


def _meta(
    title: str = "Entrada",
    type_key: str = "objective",
    *,
    state: KnowledgeEntryState = KnowledgeEntryState.INFERRED,
    origin: KnowledgeOrigin = KnowledgeOrigin.USER,
    details: dict[str, str] | None = None,
    tags: tuple[str, ...] = (),
    source_ref: str = "",
    source_hash: str | None = None,
) -> KnowledgeMetadata:
    return KnowledgeMetadata(
        type_key=type_key,
        title=title,
        state=state,
        origin=origin,
        details=details or {},
        tags=tags,
        source_ref=source_ref,
        source_hash=source_hash,
    )


@pytest.mark.asyncio
async def test_export_and_verify_branches(
    knowledge_service: ProjectKnowledgeService,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Export branches")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="one",
        metadata=_meta("Uno", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido uno",
        confirm_state=True,
    )
    target = tmp_path / "export"
    result = await knowledge_service.export_project(project.project.id, target)
    assert result.entries_exported == 1
    assert (await knowledge_service.verify_export(project.project.id, tmp_path / "missing"))[1]
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "knowledge-manifest.json").write_text("{bad", encoding="utf-8")
    assert (await knowledge_service.verify_export(project.project.id, broken))[1]
    manifest_path = target / "knowledge-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["project_id"] = str(uuid4())
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert (await knowledge_service.verify_export(project.project.id, target))[1] == (
        "project:mismatch",
    )
    await knowledge_service.export_project(project.project.id, target, overwrite=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_name = str(manifest["entries"][0]["file"])
    (target / file_name).unlink()
    assert any(
        item.startswith("missing:")
        for item in (await knowledge_service.verify_export(project.project.id, target))[1]
    )
    (target / file_name).write_bytes(b"\xff\xfe")
    assert any(
        item.startswith("unreadable:")
        for item in (await knowledge_service.verify_export(project.project.id, target))[1]
    )
    (target / file_name).write_text("cambiado", encoding="utf-8")
    assert any(
        item.startswith("hash:")
        for item in (await knowledge_service.verify_export(project.project.id, target))[1]
    )
    (target / "INDEX.md").unlink()
    assert (
        "missing:INDEX.md" in (await knowledge_service.verify_export(project.project.id, target))[1]
    )
    file_target = tmp_path / "file-target"
    file_target.write_text("x", encoding="utf-8")
    with pytest.raises(KnowledgeExportError):
        await knowledge_service.export_project(project.project.id, file_target)
    with pytest.raises(KnowledgeExportError):
        await knowledge_service.export_project(
            project.project.id, tmp_path / "missing-parent" / "out"
        )
    monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    with pytest.raises(KnowledgeExportError):
        await knowledge_service.export_project(project.project.id, tmp_path / "symlink")
    monkeypatch.undo()

    await knowledge_service.archive_entry(entry.id)
    archived_target = tmp_path / "active-only"
    result = await knowledge_service.export_project(
        project.project.id, archived_target, include_archived=False
    )
    assert result.entries_exported == 0

    overwrite_target = tmp_path / "overwrite"
    await knowledge_service.export_project(project.project.id, overwrite_target)
    (overwrite_target / "stale.txt").write_text("stale", encoding="utf-8")
    await knowledge_service.export_project(project.project.id, overwrite_target, overwrite=True)
    assert not (overwrite_target / "stale.txt").exists()

    failure_target = tmp_path / "failure"
    await knowledge_service.export_project(project.project.id, failure_target)
    (failure_target / "marker.txt").write_text("keep", encoding="utf-8")
    original_rename = Path.rename

    def failing_rename(self: Path, destination: Path) -> Path:
        if self.name.startswith(".pse-knowledge-") and not self.name.startswith(
            ".pse-knowledge-backup-"
        ):
            raise OSError("rename failed")
        return original_rename(self, destination)

    monkeypatch.setattr(Path, "rename", failing_rename)
    with pytest.raises(OSError):
        await knowledge_service.export_project(project.project.id, failure_target, overwrite=True)
    monkeypatch.undo()
    assert (failure_target / "marker.txt").read_text(encoding="utf-8") == "keep"


@pytest.mark.asyncio
async def test_import_scan_recovery_and_limits(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Import branches")
    with pytest.raises(KnowledgeImportError):
        await knowledge_service.preview_documents(project.project.id, tmp_path / "missing")
    root = tmp_path / "docs"
    root.mkdir()
    (root / "a.md").write_text("contenido", encoding="utf-8")
    await knowledge_service.create_entry(
        project.project.id,
        stable_key="duplicate",
        metadata=_meta("Duplicado", type_key="documentation"),
        content="contenido",
    )
    preview = await knowledge_service.preview_documents(project.project.id, root)
    assert preview.skipped and preview.warnings
    await knowledge_service.import_documents(project.project.id, root)
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.import_job(uuid4())

    nested = tmp_path / "nested"
    current = nested
    for index in range(6):
        current = current / f"level-{index}"
        current.mkdir(parents=True)
    (current / "deep.md").write_text("profundo", encoding="utf-8")
    deep = await knowledge_service.preview_documents(project.project.id, nested)
    assert deep.warnings

    many = tmp_path / "many"
    many.mkdir()
    for index in range(55):
        (many / f"file-{index}.md").write_text(f"contenido {index}", encoding="utf-8")
    many_preview = await knowledge_service.preview_documents(project.project.id, many)
    assert many_preview.warnings

    sized = tmp_path / "sized"
    sized.mkdir()
    (sized / "large.md").write_bytes(b"x" * 1_100_000)
    (sized / "empty.md").write_text("", encoding="utf-8")
    sized_preview = await knowledge_service.preview_documents(project.project.id, sized)
    assert any("large" in item.reason for item in sized_preview.skipped)

    tiny_config = KnowledgeConfig(
        max_import_files=2,
        max_import_file_bytes=5,
        max_import_total_bytes=6,
        max_import_depth=1,
    )
    tiny_service = ProjectKnowledgeService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=None,
        templates=None,
        config=tiny_config,
    )
    tiny = tmp_path / "tiny"
    tiny.mkdir()
    (tiny / "a.md").write_text("123", encoding="utf-8")
    (tiny / "b.md").write_text("456", encoding="utf-8")
    (tiny / "c.md").write_text("789", encoding="utf-8")
    tiny_preview = await tiny_service.preview_documents(project.project.id, tiny)
    assert any("límite" in warning for warning in tiny_preview.warnings)

    from pse.domain.knowledge import KnowledgeImportJob

    applying = KnowledgeImportJob(
        project_id=project.project.id,
        source_label="interrupted",
        source_hash="a" * 64,
    )
    await knowledge_service._repos.imports.add(applying)
    interrupted = await knowledge_service.create_entry(
        project.project.id,
        stable_key="interrupted-entry",
        metadata=_meta("Interrumpida"),
        content="contenido interrumpido",
        import_job_id=applying.id,
    )
    await knowledge_service.reconcile_imports()
    recovered = await knowledge_service.get_entry(interrupted.id)
    assert recovered.status is KnowledgeEntryStatus.DELETED


@pytest.mark.asyncio
async def test_projects_entities_policy_and_missing_paths(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    artifact_store: ArtifactStore,
    knowledge_repositories: KnowledgeRepositories,
) -> None:
    with pytest.raises(KnowledgeError):
        await knowledge_service.create_project(name=" ")
    with pytest.raises(KnowledgeError):
        await knowledge_service.create_project(name="x" * 201)
    project = await knowledge_service.create_project(name="Entities")
    with pytest.raises(KnowledgeError):
        await knowledge_service.rename_project(project.project.id, name=" ")
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.rename_project(uuid4(), name="Nuevo")
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.archive_project(uuid4())
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.delete_project(uuid4(), confirm=True)
    with pytest.raises(KnowledgeError):
        await knowledge_service.delete_project(project.project.id)
    with pytest.raises(KnowledgeError):
        await knowledge_service.associate_entity(
            project.project.id, kind="unknown", entity_id=uuid4()
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.associate_entity(
            project.project.id, kind="artifact", entity_id=uuid4()
        )
    prompt = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/entities.md",
        content="x",
    )
    skill = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.SKILL,
        title="Skill",
        relative_path="skills/entities/SKILL.md",
        content="x",
    )
    with pytest.raises(KnowledgeError):
        await knowledge_service.associate_entity(
            project.project.id, kind="prompt", entity_id=skill.artifact.id
        )
    with pytest.raises(KnowledgeError):
        await knowledge_service.associate_entity(
            project.project.id, kind="skill", entity_id=prompt.artifact.id
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.associate_entity(
            project.project.id, kind="session", entity_id=uuid4()
        )
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.associate_entity(
            project.project.id, kind="skill_suite", entity_id=uuid4()
        )
    await knowledge_service.associate_entity(
        project.project.id, kind="prompt", entity_id=prompt.artifact.id
    )
    assert await knowledge_service.projects_for_entity("prompt", prompt.artifact.id) == (
        project.project.id,
    )
    profile = await knowledge_service.set_never_send(project.project.id, True)
    assert profile.policy.never_send is True
    updated = await knowledge_service.update_policy(
        project.project.id,
        profile.policy.model_copy(update={"never_send": False}),
    )
    assert updated.policy.never_send is False
    assert await knowledge_service.entry_count(project.project.id) == 0


def test_stable_key_for_slug() -> None:
    assert stable_key_for("Hola Mundo") == "hola-mundo"
    assert stable_key_for("!!!") == "entry"


@pytest.mark.asyncio
async def test_selection_excludes_and_budgets(
    knowledge_service: ProjectKnowledgeService,
) -> None:
    from pse.application.knowledge.config import KnowledgeConfig
    from pse.application.knowledge.selection import KnowledgeCandidate, build_context_items
    from pse.domain.knowledge import KnowledgeContextPolicy, KnowledgeEntry

    now = utc_now()

    def entry(index: int, **overrides: object) -> KnowledgeEntry:
        values: dict[str, object] = {
            "project_id": uuid4(),
            "stable_key": f"entry-{index}",
            "type_key": "objective",
            "title": f"Entrada {index}",
            "state": KnowledgeEntryState.CONFIRMED,
            "content_hash": f"{index:064x}",
            "artifact_id": uuid4(),
            "created_at": now,
            "updated_at": now,
        }
        values.update(overrides)
        return KnowledgeEntry.model_validate(values)

    candidates = (
        KnowledgeCandidate(entry(1, status=KnowledgeEntryStatus.ARCHIVED), "texto"),
        KnowledgeCandidate(entry(2, type_key="risk"), "texto"),
        KnowledgeCandidate(entry(3, state=KnowledgeEntryState.INFERRED), "texto"),
        KnowledgeCandidate(entry(4, freshness=KnowledgeFreshness.OBSOLETE), "texto"),
        KnowledgeCandidate(entry(5, has_secrets=True), "texto"),
        KnowledgeCandidate(entry(6), "x" * 1_000),
        KnowledgeCandidate(entry(7), "contenido siete"),
    )
    policy = KnowledgeContextPolicy(
        allowed_types=("objective",),
        include_inferred=False,
        budget_chars=2_000,
        budget_tokens=1_000,
    )
    items, omitted, _ = build_context_items(
        task="contenido",
        candidates=candidates,
        policy=policy,
        config=KnowledgeConfig(max_context_entries=1, max_context_item_chars=100),
    )
    assert len(items) == 1
    assert "archivada" in omitted
    assert "tipo excluido" in omitted
    assert "inferida excluida" in omitted
    assert "obsoleta" in omitted
    assert "secretos" in omitted
    assert "límite de entradas" in omitted or "excede presupuesto" in omitted
    truncation_items, _, _ = build_context_items(
        task="contenido",
        candidates=(KnowledgeCandidate(entry(8), "x" * 200),),
        policy=policy,
        config=KnowledgeConfig(max_context_item_chars=50),
    )
    assert "recortado" in truncation_items[0].masked_content


@pytest.mark.asyncio
async def test_ai_invalid_outputs_broken_links_and_proposal_filtering(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    from pse.application.knowledge.service import ProjectKnowledgeService as Service
    from pse.application.prompt_generation.ports import PromptModelRequest, PromptModelResponse

    class Model:
        def __init__(self, content: str) -> None:
            self.content = content
            self.requests: list[PromptModelRequest] = []

        async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
            self.requests.append(request)
            return PromptModelResponse(content=self.content, provider="spy", model="spy")

        async def aclose(self) -> None:
            return None

    project = await knowledge_service.create_project(name="AI branches")
    first = await knowledge_service.create_entry(
        project.project.id,
        stable_key="first",
        metadata=_meta("Primera", state=KnowledgeEntryState.CONFIRMED),
        content="Primera entrada.",
        confirm_state=True,
    )
    second = await knowledge_service.create_entry(
        project.project.id,
        stable_key="second",
        metadata=_meta("Segunda", state=KnowledgeEntryState.CONFIRMED),
        content="Segunda entrada.",
        confirm_state=True,
    )
    package = await knowledge_service.create_package(
        project.project.id, task="primera", entry_ids=(first.id,)
    )
    await knowledge_service.approve_package(package.id)
    invalid_ai = Service(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=Model("{bad"),
        templates=load_knowledge_templates(),
        provider_name="spy",
        model_name="spy",
    )
    with pytest.raises(KnowledgeError):
        await invalid_ai.analyze(
            project.project.id, package_id=package.id, use_ai=True, confirm_ai=True
        )
    second_package = await knowledge_service.create_package(
        project.project.id, task="segunda", entry_ids=(second.id,)
    )
    await knowledge_service.approve_package(second_package.id)
    foreign = json.dumps(
        {
            "findings": [
                {
                    "category": "gap",
                    "severity": "warning",
                    "entry_ids": [str(first.id)],
                    "justification": "Fuera del paquete.",
                    "excerpt": "",
                }
            ]
        }
    )
    foreign_ai = Service(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=Model(foreign),
        templates=load_knowledge_templates(),
    )
    result = await foreign_ai.analyze(
        project.project.id, package_id=second_package.id, use_ai=True, confirm_ai=True
    )
    assert not any(item.source.value == "ai" for item in result.findings)
    artifact = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/ai-branch.md",
        content="x",
    )
    await knowledge_service.link_entry(
        first.id, kind=KnowledgeLinkKind.PROMPT, target_id=artifact.artifact.id
    )
    await repositories.artifacts.delete(artifact.artifact.id)
    broken = await knowledge_service.analyze(project.project.id)
    assert any(item.category.value == "broken_link" for item in broken.findings)

    proposal_package = await knowledge_service.create_package(
        project.project.id, task="propuestas", entry_ids=(first.id,)
    )
    await knowledge_service.approve_package(proposal_package.id)
    bad_proposals = Service(
        repositories=repositories,
        interview_repositories=interview_repositories,
        suite_repositories=suite_repositories,
        knowledge_repositories=knowledge_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=Model("{bad"),
        templates=load_knowledge_templates(),
    )
    with pytest.raises(KnowledgeError):
        await bad_proposals.generate_proposals(
            project.project.id, package_id=proposal_package.id, confirm=True
        )


@pytest.mark.asyncio
async def test_context_discard_never_send_usage_and_assumptions(
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    suite_repositories: SuiteRepositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Context more")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="ctx",
        metadata=_meta("Contexto", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido de contexto.",
        confirm_state=True,
    )
    draft = await knowledge_service.create_package(
        project.project.id, task="borrador", entry_ids=(entry.id,)
    )
    discarded = await knowledge_service.discard_package(draft.id)
    assert discarded.status is KnowledgeContextStatus.DISCARDED
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.record_usage(draft.id, target_kind="artifact", target_id=uuid4())
    empty = await knowledge_service.create_package(project.project.id, task="vacío", entry_ids=())
    await knowledge_service.approve_package(empty.id)
    assert await knowledge_service.candidates_for_task(project.project.id, "contexto")
    await knowledge_service.archive_entry(entry.id)
    assert await knowledge_service.assumptions_for_prefill(empty.id) == ()

    archived_project = await knowledge_service.create_project(name="Archived send")
    archived_entry = await knowledge_service.create_entry(
        archived_project.project.id,
        stable_key="archived",
        metadata=_meta("Archivada", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido archivado.",
        confirm_state=True,
    )
    archived_package = await knowledge_service.create_package(
        archived_project.project.id, task="archivado", entry_ids=(archived_entry.id,)
    )
    await knowledge_service.approve_package(archived_package.id)
    await knowledge_service.archive_project(archived_project.project.id)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.send_package(
            archived_package.id, system_prompt="s", instruction="i", confirm=True
        )

    never_project = await knowledge_service.create_project(name="Never send")
    never_entry = await knowledge_service.create_entry(
        never_project.project.id,
        stable_key="never",
        metadata=_meta("Nunca", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido nunca.",
        confirm_state=True,
    )
    never_package = await knowledge_service.create_package(
        never_project.project.id, task="nunca", entry_ids=(never_entry.id,)
    )
    await knowledge_service.approve_package(never_package.id)
    await knowledge_service.set_never_send(never_project.project.id, True)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.send_package(
            never_package.id, system_prompt="s", instruction="i", confirm=True
        )


@pytest.mark.asyncio
async def test_integration_usage_and_proposal_edges(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    knowledge_repositories: KnowledgeRepositories,
    artifact_store: ArtifactStore,
) -> None:
    project = await knowledge_service.create_project(name="Integration more")
    session = Session(project_id=project.project.id, title="Sesión")
    await repositories.sessions.add(session)
    assert await knowledge_service.propose_from_session(session.id) == ()
    package = await knowledge_service.create_package(
        project.project.id, task="sin spec", entry_ids=()
    )
    await knowledge_service.approve_package(package.id)
    spec_item = SpecificationItem(
        dimension="tone",
        statement="Tono cercano.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    await repositories.specifications.save(
        SessionSpecification(session_id=session.id, state=SpecificationState(items=(spec_item,)))
    )
    assert await knowledge_service.propose_from_session(session.id) == ()
    artifact = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/usage.md",
        content="x",
    )
    await knowledge_service.attach_to_session(session.id, package.id)
    usage = await knowledge_service.record_session_artifact(
        session.id, artifact.artifact.id, kind="prompt"
    )
    assert usage is not None
    assert await knowledge_service.usage_for_artifact(artifact.artifact.id, kind="prompt")
    with pytest.raises(KnowledgeNotFoundError):
        await knowledge_service.record_artifact_usage(uuid4(), artifact.artifact.id)
    draft_package = await knowledge_service.create_package(
        project.project.id, task="draft", entry_ids=()
    )
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.record_artifact_usage(draft_package.id, artifact.artifact.id)
    update_without_target = KnowledgeProposal(
        project_id=project.project.id,
        kind=KnowledgeProposalKind.UPDATE,
        type_key="objective",
        title="Sin destino",
        content="x",
        justification="x",
    )
    await knowledge_repositories.proposals.add(update_without_target)
    with pytest.raises(KnowledgeError):
        await knowledge_service.decide_proposal(update_without_target.id, accept=True, confirm=True)


@pytest.mark.asyncio
async def test_import_guard_paths_and_repository_helpers(
    knowledge_service: ProjectKnowledgeService,
    knowledge_repositories: KnowledgeRepositories,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from pse.application.knowledge import service_imports

    project = await knowledge_service.create_project(name="Import guards")
    with pytest.raises(KnowledgeImportError):
        service_imports._safe_label("../escape")
    root = tmp_path / "guards"
    root.mkdir()
    empty = root / "empty.md"
    empty.write_text("", encoding="utf-8")
    (root / "ok.md").write_text("ok", encoding="utf-8")
    preview = await knowledge_service.preview_documents(project.project.id, root)
    assert any(item.reason == "empty document" for item in preview.skipped)
    monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    with pytest.raises(KnowledgeImportError):
        await knowledge_service.preview_documents(project.project.id, root)
    monkeypatch.undo()
    original_scandir = service_imports.os.scandir

    def failing_scandir(path: object) -> object:
        raise OSError("scan failed")

    monkeypatch.setattr(service_imports.os, "scandir", failing_scandir)
    error_preview = await knowledge_service.preview_documents(project.project.id, root)
    assert error_preview.warnings
    monkeypatch.setattr(service_imports.os, "scandir", original_scandir)

    class SymlinkEntry:
        name = "link.md"
        path = str(root / "link.md")

        def is_symlink(self) -> bool:
            return True

        def is_dir(self, *, follow_symlinks: bool = True) -> bool:
            return False

    monkeypatch.setattr(service_imports.os, "scandir", lambda path: [SymlinkEntry()])
    link_preview = await knowledge_service.preview_documents(project.project.id, root)
    assert any(item.reason == "symlink" for item in link_preview.skipped)
    monkeypatch.setattr(service_imports.os, "scandir", original_scandir)

    original_read = Path.read_bytes

    def failing_read(self: Path) -> bytes:
        if self.name == "ok.md":
            raise OSError("read failed")
        return original_read(self)

    monkeypatch.setattr(Path, "read_bytes", failing_read)
    read_preview = await knowledge_service.preview_documents(project.project.id, root)
    assert any("read error" in item.reason for item in read_preview.skipped)
    monkeypatch.undo()

    report = await knowledge_service.import_documents(project.project.id, root)
    assert await knowledge_service.import_job(report.job_id)
    assert await knowledge_service.list_entries(project.project.id)


@pytest.mark.asyncio
async def test_search_missing_filters_and_repository_queries(
    knowledge_service: ProjectKnowledgeService,
    knowledge_repositories: KnowledgeRepositories,
) -> None:
    project = await knowledge_service.create_project(name="Search misses")
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="one",
        metadata=_meta("Uno", tags=("alpha",), state=KnowledgeEntryState.CONFIRMED),
        content="contenido",
        confirm_state=True,
    )
    from pse.application.knowledge.ports import KnowledgeEntryFilters

    for filters in (
        KnowledgeEntryFilters(type_key="risk"),
        KnowledgeEntryFilters(tag="beta"),
        KnowledgeEntryFilters(state="pending"),
        KnowledgeEntryFilters(freshness="obsolete"),
        KnowledgeEntryFilters(origin="imported"),
    ):
        assert (
            await knowledge_service.search(project.project.id, "contenido", filters=filters)
        ).total == 0
    archived = await knowledge_service.archive_entry(entry.id)
    assert archived.status is KnowledgeEntryStatus.ARCHIVED
    assert (await knowledge_service.search(project.project.id, "contenido")).total == 0
    assert await knowledge_repositories.types.list()
    assert await knowledge_repositories.entries.count(project.project.id) == 1
    await knowledge_repositories.links.list_for_target(
        project.project.id,
        KnowledgeLinkKind.KNOWLEDGE_ENTRY,
        entry.id,
    )
    assert service_imports_loads(None) is None


def service_imports_loads(value: str | None) -> object:
    from pse.infrastructure.repositories.knowledge_sqlite import _loads

    return _loads(value)


@pytest.mark.asyncio
async def test_remaining_service_edges(
    knowledge_service: ProjectKnowledgeService,
    knowledge_repositories: KnowledgeRepositories,
    repositories: Repositories,
    artifact_store: ArtifactStore,
    suite_repositories: SuiteRepositories,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from pse.domain.suite import SuiteDefinition

    project = await knowledge_service.create_project(name="Remaining")
    assert project.title == "Remaining"
    entry = await knowledge_service.create_entry(
        project.project.id,
        stable_key="remaining",
        metadata=_meta("Restante", state=KnowledgeEntryState.CONFIRMED),
        content="contenido",
        confirm_state=True,
    )
    assert await knowledge_service._visible_entries(project.project.id)
    skill = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.SKILL,
        title="Skill",
        relative_path="skills/remaining/SKILL.md",
        content="x",
    )
    with pytest.raises(KnowledgeError):
        await knowledge_service._validate_link_target(
            project.project.id, KnowledgeLinkKind.PROMPT, skill.artifact.id
        )
    suite = SuiteDefinition(name="Suite")
    await suite_repositories.suites.add(suite)
    await knowledge_service._validate_link_target(
        project.project.id, KnowledgeLinkKind.SKILL_SUITE, suite.id
    )
    await knowledge_service._validate_link_target(
        project.project.id, KnowledgeLinkKind.KNOWLEDGE_ENTRY, entry.id
    )
    await knowledge_service._validate_link_target(
        project.project.id,
        KnowledgeLinkKind.PROMPT,
        await _prompt_artifact(project.project.id, artifact_store),
    )

    package = await knowledge_service.create_package(
        project.project.id, task="assumptions", entry_ids=(entry.id,)
    )
    await knowledge_service.approve_package(package.id)
    await knowledge_service.archive_entry(entry.id)
    assert await knowledge_service.assumptions_for_prefill(package.id) == ()

    source_artifact = await artifact_store.create_artifact(
        project_id=project.project.id,
        kind=ArtifactKind.PROMPT,
        title="Source",
        relative_path="prompts/source-branch.md",
        content="versión uno",
    )
    derived = await knowledge_service.create_entry(
        project.project.id,
        stable_key="derived",
        metadata=_meta(
            source_ref=f"artifact:{source_artifact.artifact.id}",
            source_hash=source_artifact.version.content_hash,
        ),
        content="versión uno",
    )
    await artifact_store.save_version(source_artifact.artifact.id, "versión dos")
    await knowledge_service.check_freshness(project.project.id)
    assert (
        await knowledge_service.get_entry(derived.id)
    ).freshness is KnowledgeFreshness.POSSIBLY_OBSOLETE

    original_save = artifact_store.save_version

    async def wrong_version(*args: object, **kwargs: object) -> object:
        version = await original_save(*args, **kwargs)
        return version.model_copy(update={"version_number": version.version_number + 5})

    monkeypatch.setattr(artifact_store, "save_version", wrong_version)
    with pytest.raises(KnowledgeError):
        await knowledge_service.update_entry(entry.id, metadata=_meta("Versión"), content="nueva")
    monkeypatch.undo()

    monkeypatch.chdir(tmp_path)
    await knowledge_service.export_project(project.project.id, "relative")
    monkeypatch.undo()
    foreign = tmp_path / "foreign"
    await knowledge_service.export_project(project.project.id, foreign)
    manifest_path = foreign / "knowledge-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["entries"].append(
        {
            "entry_id": str(uuid4()),
            "stable_key": "x",
            "file": "x.md",
            "version": 1,
            "sha256": "a" * 64,
        }
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert any(
        item.startswith("entry:")
        for item in (await knowledge_service.verify_export(project.project.id, foreign))[1]
    )

    deleted = await knowledge_service.delete_entry(entry.id, confirm=True)
    assert deleted.status is KnowledgeEntryStatus.DELETED
    assert (await knowledge_service.search(project.project.id, "contenido")).total == 0
    with pytest.raises(KnowledgeError):
        await knowledge_service.propose_from_session(uuid4())

    await knowledge_service.delete_project(project.project.id, confirm=True)
    assert await knowledge_service.delete_project(project.project.id, confirm=True) >= 0


async def _prompt_artifact(project_id, artifact_store):
    artifact = await artifact_store.create_artifact(
        project_id=project_id,
        kind=ArtifactKind.PROMPT,
        title="Prompt",
        relative_path="prompts/valid-branch.md",
        content="x",
    )
    return artifact.artifact.id


def test_analyzer_and_selection_remaining_branches() -> None:
    from uuid import uuid4

    from pse.application.knowledge.analyzer import analyze_knowledge
    from pse.application.knowledge.config import KnowledgeConfig
    from pse.application.knowledge.security import redact_many
    from pse.domain.knowledge import (
        KnowledgeEntry,
        KnowledgeRelation,
        KnowledgeRelationKind,
    )

    now = utc_now()
    left = KnowledgeEntry(
        project_id=uuid4(),
        stable_key="left",
        type_key="objective",
        title="Izquierda",
        state=KnowledgeEntryState.INFERRED,
        content_hash="1" * 64,
        artifact_id=uuid4(),
        created_at=now,
        updated_at=now,
    )
    right = KnowledgeEntry(
        project_id=left.project_id,
        stable_key="right",
        type_key="objective",
        title="Derecha",
        state=KnowledgeEntryState.INFERRED,
        content_hash="2" * 64,
        artifact_id=uuid4(),
        created_at=now,
        updated_at=now,
    )
    relation = KnowledgeRelation(
        project_id=left.project_id,
        from_entry_id=left.id,
        to_entry_id=right.id,
        kind=KnowledgeRelationKind.CONTRADICTS,
    )
    findings, _ = analyze_knowledge(
        (left, right),
        {left.id: "", right.id: ""},
        (relation,),
        KnowledgeConfig(),
    )
    assert not any(item.category.value == "contradiction" for item in findings)
    assert redact_many(("sk-ABCDEFGHIJKLMNOP", "texto"))[0] == "***"


@pytest.mark.asyncio
async def test_prefill_skips_and_feedback_update_diff(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    knowledge_repositories: KnowledgeRepositories,
) -> None:
    project = await knowledge_service.create_project(name="Prefill edges")
    glossary = await knowledge_service.create_entry(
        project.project.id,
        stable_key="glossary",
        metadata=_meta("Glosario", type_key="glossary", state=KnowledgeEntryState.CONFIRMED),
        content="definición",
        confirm_state=True,
    )
    deleted = await knowledge_service.create_entry(
        project.project.id,
        stable_key="deleted",
        metadata=_meta("Eliminada", state=KnowledgeEntryState.CONFIRMED),
        content="eliminada",
        confirm_state=True,
    )
    package = await knowledge_service.create_package(
        project.project.id, task="skip", entry_ids=(glossary.id, deleted.id)
    )
    await knowledge_service.approve_package(package.id)
    await knowledge_service.delete_entry(deleted.id, confirm=True)
    session = Session(project_id=project.project.id, title="Prefill")
    await repositories.sessions.add(session)
    assert await knowledge_service.prefill_specification(session.id, package.id) == ()

    confirmed = SpecificationItem(
        dimension="objective",
        statement="Objetivo confirmado.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    pending = SpecificationItem(
        dimension="outputs",
        statement="Pendiente.",
        status=SpecificationStatus.PENDING,
        provenance=Provenance.USER,
    )
    await repositories.specifications.save(
        SessionSpecification(
            session_id=session.id,
            state=SpecificationState(items=(confirmed, pending)),
        )
    )
    matching = await knowledge_service.create_entry(
        project.project.id,
        stable_key=f"session-objective-{confirmed.id.hex[:8]}",
        metadata=_meta("Objetivo previo", state=KnowledgeEntryState.CONFIRMED),
        content="Contenido previo.",
        confirm_state=True,
    )
    proposals = await knowledge_service.propose_from_session(session.id)
    assert any(proposal.kind is KnowledgeProposalKind.UPDATE for proposal in proposals)
    assert pending.id not in {proposal.entry_id for proposal in proposals}
    assert matching.id in {proposal.entry_id for proposal in proposals}

    confirmed_constraint = SpecificationItem(
        dimension="constraints",
        statement="Usar datos internos.",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    inferred_constraint = SpecificationItem(
        dimension="constraints",
        statement="Usar datos internos.",
        status=SpecificationStatus.INFERRED,
        provenance=Provenance.IMPORTED,
        knowledge_entry_id=matching.id,
    )
    other_dimension = inferred_constraint.model_copy(
        update={"dimension": "objective", "id": uuid4()}
    )
    await repositories.specifications.save(
        SessionSpecification(
            session_id=session.id,
            state=SpecificationState(
                items=(confirmed_constraint, inferred_constraint, other_dimension)
            ),
        )
    )
    assert await knowledge_service.detect_contradictions(session.id) == ()


@pytest.mark.asyncio
async def test_project_listing_and_search_status_filters(
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Filter project")
    await knowledge_service.create_entry(
        project.project.id,
        stable_key="active",
        metadata=_meta("Activa", state=KnowledgeEntryState.CONFIRMED),
        content="contenido activo",
        confirm_state=True,
    )
    archived = await knowledge_service.create_entry(
        project.project.id,
        stable_key="archived",
        metadata=_meta("Archivada", state=KnowledgeEntryState.CONFIRMED),
        content="contenido archivado",
        confirm_state=True,
    )
    deleted = await knowledge_service.create_entry(
        project.project.id,
        stable_key="deleted",
        metadata=_meta("Eliminada", state=KnowledgeEntryState.CONFIRMED),
        content="contenido eliminado",
        confirm_state=True,
    )
    await knowledge_service.archive_entry(archived.id)
    await knowledge_service.delete_entry(deleted.id, confirm=True)
    assert (await knowledge_service.search(project.project.id, "contenido")).total == 1
    from pse.application.knowledge.ports import KnowledgeEntryFilters

    assert (
        await knowledge_service.search(
            project.project.id,
            "contenido",
            filters=KnowledgeEntryFilters(include_archived=True),
        )
    ).total == 2
    await knowledge_service.archive_project(project.project.id)
    projects, total = await knowledge_service.list_projects()
    assert project.project.id not in {item.project.id for item in projects}
    projects, total = await knowledge_service.list_projects(include_archived=True)
    assert project.project.id in {item.project.id for item in projects}


def test_selection_budget_and_budget_omission() -> None:
    from pse.application.knowledge.config import KnowledgeConfig
    from pse.application.knowledge.selection import KnowledgeCandidate, build_context_items
    from pse.domain.knowledge import KnowledgeContextPolicy, KnowledgeEntry

    now = utc_now()
    candidates = []
    for index in range(2):
        entry = KnowledgeEntry(
            project_id=uuid4(),
            stable_key=f"budget-{index}",
            type_key="objective",
            title=f"Budget {index}",
            state=KnowledgeEntryState.CONFIRMED,
            content_hash=f"{index + 10:064x}",
            artifact_id=uuid4(),
            created_at=now,
            updated_at=now,
        )
        candidates.append(KnowledgeCandidate(entry=entry, content="x" * 300))
    items, omitted, _ = build_context_items(
        task="budget",
        candidates=tuple(candidates),
        policy=KnowledgeContextPolicy(budget_chars=500, budget_tokens=100),
        config=KnowledgeConfig(),
    )
    assert len(items) == 1
    assert "excede presupuesto" in omitted


@pytest.mark.asyncio
async def test_archived_project_rejects_new_entries(
    knowledge_service: ProjectKnowledgeService,
) -> None:
    project = await knowledge_service.create_project(name="Archived entries")
    await knowledge_service.archive_project(project.project.id)
    with pytest.raises(KnowledgeValidationError):
        await knowledge_service.create_entry(
            project.project.id,
            stable_key="blocked",
            metadata=_meta("Bloqueada"),
            content="No debe crearse.",
        )
