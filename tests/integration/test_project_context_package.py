from __future__ import annotations

import hashlib
from pathlib import Path
from uuid import UUID

import pytest

from pse.application.artifacts import ArtifactStore
from pse.application.context import (
    ContextOptions,
    build_project_context,
    render_context,
)
from pse.application.interview.config import InterviewConfig
from pse.application.interview.engine import InterviewService
from pse.application.interview.ports import InterviewRepositories
from pse.application.interview.prompt_loader import (
    InterviewPromptTemplates,
    load_interview_prompts,
)
from pse.application.knowledge.service import ProjectKnowledgeService
from pse.application.ports import Repositories
from pse.application.prompt_generation.config import PromptGenerationConfig
from pse.application.prompt_generation.ports import (
    PromptModelRequest,
    PromptModelResponse,
    PromptRepositories,
)
from pse.application.prompt_generation.prompt_loader import load_prompt_templates
from pse.application.prompt_generation.service import PromptService
from pse.application.skill_architect.config import (
    SKILL_DIMENSIONS,
    SkillArchitectConfig,
)
from pse.application.skill_architect.ports import SkillRepositories
from pse.application.skill_architect.prompt_loader import load_skill_templates
from pse.application.skill_architect.service import SkillArchitectService
from pse.application.skill_optimizer.config import SkillOptimizerConfig
from pse.application.skill_optimizer.importer import ImportLimits
from pse.application.skill_optimizer.ports import OptimizerRepositories
from pse.application.skill_optimizer.prompt_loader import load_optimizer_templates
from pse.application.skill_optimizer.quality import AnalysisLimits
from pse.application.skill_optimizer.service import SkillOptimizerService
from pse.domain.errors import (
    ContextPathNotFoundError,
    KnowledgeError,
    KnowledgePrivacyError,
    PromptModelError,
)
from pse.domain.i18n import language_scope, t
from pse.domain.interview import InterviewSession
from pse.domain.knowledge import (
    KnowledgeContextPolicy,
    KnowledgeContextSource,
    KnowledgeContextStatus,
    KnowledgeSendStatus,
)
from pse.domain.models import (
    Provenance,
    Session,
    SessionKind,
    SessionSpecification,
    SessionStatus,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
    utc_now,
)
from pse.infrastructure.database import Database
from pse.infrastructure.settings import Settings
from pse.intelligence.interview_model import ProviderInterviewModel
from pse.intelligence.prompt_model import ProviderPromptModel
from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.providers.fake import FakeProvider
from pse.intelligence.types import ChatRequest, ChatResponse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


class CapturingProvider:
    """Wrap the offline fake provider and keep each ChatRequest."""

    def __init__(self) -> None:
        self.inner = FakeProvider(ProviderConfig(name="fake"))
        self.requests: list[ChatRequest] = []

    @property
    def provider_id(self) -> str:
        return self.inner.provider_id

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        self.requests.append(request)
        return await self.inner.complete(request, timeout_seconds=timeout_seconds)

    async def aclose(self) -> None:
        await self.inner.aclose()


def _write_payload(root: Path) -> None:
    root.mkdir()
    (root / "README.md").write_text("# Demo project\n\nREADME_MARKER\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "main.py").write_text(
        'print("MAIN_MARKER")\nAPI_KEY = "sk-textsecret12345678"\n', encoding="utf-8"
    )
    (root / ".env").write_text("SECRET_ENV=SHOULD_NOT_LEAK\n", encoding="utf-8")
    (root / "server.pem").write_text("PEM_LEAK\n", encoding="utf-8")
    (root / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
    (root / "ignored.txt").write_text("IGNORED_MARKER\n", encoding="utf-8")


def _last_user_content(provider: CapturingProvider) -> str:
    request = provider.requests[-1]
    return request.messages[-1].content


def _full_prompt_items() -> tuple[tuple[str, str, SpecificationStatus], ...]:
    return (
        ("objective", "Objetivo de contexto", SpecificationStatus.CONFIRMED),
        ("audience", "Audiencia de contexto", SpecificationStatus.CONFIRMED),
        ("inputs", "Entradas de contexto", SpecificationStatus.CONFIRMED),
        ("outputs", "Salida de contexto", SpecificationStatus.CONFIRMED),
        ("constraints", "Restricciones de contexto", SpecificationStatus.CONFIRMED),
        ("quality", "Calidad de contexto", SpecificationStatus.CONFIRMED),
    )


async def _seed_completed_prompt_session(
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    project_id: UUID,
) -> Session:
    now = utc_now()
    session = Session(
        project_id=project_id,
        title="Context prompt session",
        kind=SessionKind.PROMPT,
        status=SessionStatus.COMPLETED,
    )
    await repositories.sessions.add(session)
    items = tuple(
        SpecificationItem(
            dimension=dimension,
            statement=statement,
            status=status,
            provenance=Provenance.USER,
            created_at=now,
            updated_at=now,
        )
        for dimension, statement, status in _full_prompt_items()
    )
    await repositories.specifications.save(
        SessionSpecification(
            session_id=session.id,
            state=SpecificationState(items=items),
            updated_at=now,
        )
    )
    await interview_repositories.sessions.add(
        InterviewSession(
            session_id=session.id,
            initial_idea="Idea inicial",
            closure_reason="sufficient",
            last_turn_sequence=1,
            created_at=now,
            updated_at=now,
        )
    )
    return session


def _prompt_service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    artifact_store: ArtifactStore,
    model: ProviderPromptModel,
    knowledge_service: ProjectKnowledgeService,
) -> PromptService:
    return PromptService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_prompt_templates(),
        config=PromptGenerationConfig(
            language=settings.language,
            max_chars=settings.prompt_max_chars,
            max_section_chars=settings.prompt_max_section_chars,
            max_repair_attempts=settings.prompt_max_repair_attempts,
            max_optimization_iterations=settings.prompt_max_optimization_iterations,
        ),
        context_gate=knowledge_service,
    )


def _skill_service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    artifact_store: ArtifactStore,
    model: ProviderPromptModel,
    knowledge_service: ProjectKnowledgeService,
) -> SkillArchitectService:
    return SkillArchitectService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_skill_templates(),
        config=SkillArchitectConfig(
            language=settings.language,
            max_chars=settings.skill_max_chars,
            max_section_chars=settings.skill_max_section_chars,
            max_description_chars=settings.skill_max_description_chars,
            max_repair_attempts=settings.skill_max_repair_attempts,
            max_optimization_iterations=settings.skill_max_optimization_iterations,
        ),
        context_gate=knowledge_service,
    )


def _optimizer_service(
    *,
    settings: Settings,
    database: Database,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    artifact_store: ArtifactStore,
    model: ProviderPromptModel,
    knowledge_service: ProjectKnowledgeService,
) -> SkillOptimizerService:
    return SkillOptimizerService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        skill_templates=load_skill_templates(),
        optimizer_templates=load_optimizer_templates(),
        config=SkillOptimizerConfig(
            language=settings.language,
            import_limits=ImportLimits(
                max_files=settings.skill_import_max_files,
                max_file_bytes=settings.skill_import_max_file_bytes,
                max_total_bytes=settings.skill_import_max_total_bytes,
                max_depth=settings.skill_import_max_depth,
            ),
            analysis_limits=AnalysisLimits(
                max_description_chars=settings.skill_max_description_chars,
                redundancy_threshold=settings.skill_redundancy_threshold,
            ),
            max_description_chars=settings.skill_max_description_chars,
            max_repair_attempts=settings.skill_max_repair_attempts,
            max_optimization_iterations=settings.skill_max_optimization_iterations,
            max_context_chars=settings.skill_analysis_max_context_chars,
        ),
        context_gate=knowledge_service,
    )


@pytest.mark.asyncio
async def test_project_scan_package_is_deterministic_date_free_and_sanitized(
    knowledge_service: ProjectKnowledgeService, tmp_path: Path
) -> None:
    project = await knowledge_service.create_project(name="Scan source")
    root = tmp_path / "demo-project"
    _write_payload(root)
    package = await knowledge_service.create_project_context_package(
        project.project.id,
        path=str(root),
        task="review security",
    )
    assert package.source_kind is KnowledgeContextSource.PROJECT_SCAN
    assert package.source_label == "demo-project"
    assert package.source_scan_hash is not None and len(package.source_scan_hash) == 64
    assert (
        package.rendered_hash == hashlib.sha256(package.rendered_text.encode("utf-8")).hexdigest()
    )
    assert package.items == ()
    assert "README_MARKER" in package.rendered_text
    assert "MAIN_MARKER" in package.rendered_text
    assert "sk-textsecret12345678" not in package.rendered_text
    assert "SHOULD_NOT_LEAK" not in package.rendered_text
    assert "PEM_LEAK" not in package.rendered_text
    assert "IGNORED_MARKER" not in package.rendered_text
    assert "***" in package.rendered_text
    assert "Fecha:" not in package.rendered_text
    assert "Date:" not in package.rendered_text
    assert package.source_scan_hash in package.rendered_text
    assert package.omitted_summary

    scan = build_project_context(
        root, options=ContextOptions(include_date=False, project_label="demo-project")
    )
    expected_scan_hash = hashlib.sha256(render_context(scan).encode("utf-8")).hexdigest()
    assert package.source_scan_hash == expected_scan_hash

    second = await knowledge_service.create_project_context_package(
        project.project.id,
        path=str(root),
        task="review security",
    )
    assert second.id != package.id
    assert second.source_scan_hash == package.source_scan_hash
    assert second.rendered_hash == package.rendered_hash
    assert second.rendered_text == package.rendered_text
    stored = await knowledge_service.get_package(package.id)
    assert stored.source_kind is KnowledgeContextSource.PROJECT_SCAN
    assert stored.source_scan_hash == package.source_scan_hash
    assert stored.source_label == "demo-project"


@pytest.mark.asyncio
async def test_project_scan_package_respects_character_and_token_budgets(
    knowledge_service: ProjectKnowledgeService, tmp_path: Path
) -> None:
    project = await knowledge_service.create_project(name="Budget scan")
    root = tmp_path / "large-project"
    root.mkdir()
    (root / "README.md").write_text("# Large\n\n" + ("content " * 2_000), encoding="utf-8")
    policy = KnowledgeContextPolicy(budget_chars=500, budget_tokens=125)
    package = await knowledge_service.create_project_context_package(
        project.project.id,
        path=str(root),
        task="budget review",
        policy=policy,
    )
    assert package.budget_chars == 500
    assert package.budget_tokens == 125
    assert len(package.rendered_text) <= 500
    assert package.estimated_tokens <= 125
    assert t("knowledge.project_context.truncated") in package.rendered_text
    assert "limit 500" in package.omitted_summary or "límite 500" in package.omitted_summary
    await knowledge_service.approve_package(package.id)
    approved = await knowledge_service.get_package(package.id)
    assert approved.approved_hash == approved.rendered_hash

    token_policy = KnowledgeContextPolicy(budget_chars=2_000, budget_tokens=100)
    token_package = await knowledge_service.create_project_context_package(
        project.project.id,
        path=str(root),
        task="token review",
        policy=token_policy,
    )
    assert len(token_package.rendered_text) <= 2_000
    assert token_package.estimated_tokens <= 100


@pytest.mark.asyncio
async def test_project_scan_package_requires_existing_project_path_and_localized_errors(
    knowledge_service: ProjectKnowledgeService, tmp_path: Path
) -> None:
    project = await knowledge_service.create_project(name="No path")
    before = await knowledge_service.packages_for_project(project.project.id)
    with language_scope("en"):
        with pytest.raises(ContextPathNotFoundError) as english:
            await knowledge_service.create_project_context_package(
                project.project.id, path="   ", task="task"
            )
    assert "path" in english.value.user_message.lower()
    with language_scope("es"):
        with pytest.raises(ContextPathNotFoundError) as spanish:
            await knowledge_service.create_project_context_package(
                project.project.id, path="   ", task="task"
            )
    assert "ruta" in spanish.value.user_message.lower()
    missing = tmp_path / "missing"
    with pytest.raises(ContextPathNotFoundError) as not_found:
        await knowledge_service.create_project_context_package(
            project.project.id, path=str(missing), task="task"
        )
    assert not_found.value.user_message
    after = await knowledge_service.packages_for_project(project.project.id)
    assert after.total == before.total
    with pytest.raises(KnowledgeError):
        await knowledge_service.create_project_context_package(
            project.project.id, path=str(missing), task="   "
        )

    archived = await knowledge_service.create_project(name="Archived scan")
    await knowledge_service.archive_project(archived.project.id)
    with language_scope("es"):
        with pytest.raises(KnowledgePrivacyError) as archived_error:
            await knowledge_service.create_project_context_package(
                archived.project.id, path=str(tmp_path), task="task"
            )
    assert "archivado" in archived_error.value.user_message.lower()


@pytest.mark.asyncio
async def test_project_scan_gate_requires_approval_hash_and_never_send(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    prompt_repositories: PromptRepositories,
    interview_repositories: InterviewRepositories,
    database: Database,
    artifact_store: ArtifactStore,
    settings: Settings,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Gate")
    root = tmp_path / "gate-project"
    _write_payload(root)
    package = await knowledge_service.create_project_context_package(
        project.project.id, path=str(root), task="gate review"
    )
    session = await _seed_completed_prompt_session(
        repositories, interview_repositories, project.project.id
    )
    await knowledge_service._repos.session_contexts.attach(session.id, package.id)
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.approved_context_for_session(session.id, purpose="prompt")
    with pytest.raises(KnowledgePrivacyError):
        await knowledge_service.attach_to_session(session.id, package.id)

    approved = await knowledge_service.approve_package(package.id)
    context = await knowledge_service.approved_context_for_session(
        session.id, purpose="prompt_generation"
    )
    assert context is not None
    assert context.rendered_text == approved.rendered_text
    assert context.source_scan_hash == package.source_scan_hash
    assert context.package_hash == approved.rendered_hash

    tampered = approved.model_copy(update={"rendered_text": approved.rendered_text + "TAMPER"})
    await knowledge_service._repos.packages.update(tampered)
    with language_scope("es"):
        with pytest.raises(KnowledgePrivacyError) as changed:
            await knowledge_service.approved_context_for_session(session.id, purpose="prompt")
    assert "contenido" in changed.value.user_message.lower()
    await knowledge_service._repos.packages.update(approved)

    bad_approval = approved.model_copy(update={"approved_hash": None})
    await knowledge_service._repos.packages.update(bad_approval)
    with language_scope("en"):
        with pytest.raises(KnowledgePrivacyError) as mismatch:
            await knowledge_service.approved_context_for_session(session.id, purpose="prompt")
    assert "hash" in mismatch.value.user_message.lower()
    await knowledge_service._repos.packages.update(approved)

    await knowledge_service.set_never_send(project.project.id, True)
    with language_scope("es"):
        with pytest.raises(KnowledgePrivacyError) as never_send:
            await knowledge_service.approved_context_for_session(session.id, purpose="prompt")
    assert "no enviar" in never_send.value.user_message.lower()

    provider = CapturingProvider()
    model = ProviderPromptModel(provider)
    prompt_service = _prompt_service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=model,
        knowledge_service=knowledge_service,
    )
    try:
        with pytest.raises(KnowledgePrivacyError):
            await prompt_service.generate(session.id)
        assert provider.requests == []
        logs = await knowledge_service.send_logs(project.project.id)
        assert logs.total == 0
    finally:
        await model.aclose()


@pytest.mark.asyncio
async def test_interview_first_turn_uses_approved_scan_and_logs_fake_provider(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    database: Database,
    artifact_store: ArtifactStore,
    settings: Settings,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Interview context")
    root = tmp_path / "interview-project"
    _write_payload(root)
    package = await knowledge_service.create_project_context_package(
        project.project.id, path=str(root), task="interview help"
    )
    await knowledge_service.approve_package(package.id)
    provider = CapturingProvider()
    model = ProviderInterviewModel(provider)
    service = InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        prompts=load_interview_prompts(),
        config=InterviewConfig(
            language=settings.language,
            history_limit=settings.interview_history_limit,
            max_repair_attempts=settings.interview_max_repair_attempts,
            max_critical_pending=settings.interview_max_critical_pending,
        ),
        context_gate=knowledge_service,
    )
    try:
        started = await service.start_interview(
            project_id=project.project.id,
            title="Context interview",
            idea="Idea with project context",
            context_package_id=package.id,
        )
        assert provider.requests
        prompt = _last_user_content(provider)
        assert "<<<PSE_APPROVED_CONTEXT" in prompt
        assert package.rendered_text in prompt
        assert "sk-textsecret12345678" not in prompt
        assert "SHOULD_NOT_LEAK" not in prompt
        context = await knowledge_service.context_for_session(started.snapshot.session.id)
        assert context is not None and context.package_id == package.id
        logs = await knowledge_service.send_logs(project.project.id)
        assert logs.total == 1
        log = logs.items[0]
        assert log.provider == "fake"
        assert log.model
        assert log.purpose == "prompt_interview"
        assert log.package_hash == package.rendered_hash
        assert log.source_scan_hash == package.source_scan_hash
        assert log.entry_ids == ()
        assert log.content_chars == len(package.rendered_text)
        assert log.estimated_tokens == package.estimated_tokens
        assert log.status is KnowledgeSendStatus.SENT
        updated = await knowledge_service.get_package(package.id)
        assert updated.status is KnowledgeContextStatus.SENT
        assert updated.approved_hash == updated.rendered_hash
    finally:
        await model.aclose()


@pytest.mark.asyncio
async def test_prompt_generation_review_skill_and_optimizer_use_approved_context(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    skill_repositories: SkillRepositories,
    optimizer_repositories: OptimizerRepositories,
    database: Database,
    artifact_store: ArtifactStore,
    settings: Settings,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Orchestrator context")
    root = tmp_path / "orchestrator-project"
    _write_payload(root)
    package = await knowledge_service.create_project_context_package(
        project.project.id, path=str(root), task="orchestrator help"
    )
    await knowledge_service.approve_package(package.id)

    prompt_provider = CapturingProvider()
    prompt_model = ProviderPromptModel(prompt_provider)
    prompt_service = _prompt_service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        artifact_store=artifact_store,
        model=prompt_model,
        knowledge_service=knowledge_service,
    )
    prompt_session = await _seed_completed_prompt_session(
        repositories, interview_repositories, project.project.id
    )
    await knowledge_service.attach_to_session(prompt_session.id, package.id)
    try:
        workspace = await prompt_service.generate(prompt_session.id)
        assert workspace.generation is not None
        generated_prompt = _last_user_content(prompt_provider)
        assert package.rendered_text in generated_prompt
        assert "<<<PSE_APPROVED_CONTEXT" in generated_prompt
        review = await prompt_service.review(workspace.generation.id, include_ai=True)
        assert review
        reviewed_prompt = _last_user_content(prompt_provider)
        assert package.rendered_text in reviewed_prompt
        logs = await knowledge_service.send_logs(project.project.id)
        purposes = [log.purpose for log in logs.items]
        assert "prompt_generation" in purposes
        assert "prompt_review" in purposes
        assert all(log.provider == "fake" for log in logs.items)
        assert all(log.source_scan_hash == package.source_scan_hash for log in logs.items)
        assert all(
            package.rendered_text not in (log.model or "")
            and package.rendered_text not in log.provider
            for log in logs.items
        )
    finally:
        await prompt_model.aclose()

    skill_provider = CapturingProvider()
    skill_model = ProviderPromptModel(skill_provider)
    skill_service = _skill_service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        artifact_store=artifact_store,
        model=skill_model,
        knowledge_service=knowledge_service,
    )
    skill_templates = load_skill_templates()
    skill_interview_provider = CapturingProvider()
    skill_interview_model = ProviderInterviewModel(skill_interview_provider)
    skill_interview = InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=skill_interview_model,
        prompts=InterviewPromptTemplates(
            version=skill_templates.version,
            system=skill_templates.interview_system,
            turn=skill_templates.interview_turn,
        ),
        config=InterviewConfig(
            language=settings.language,
            history_limit=settings.interview_history_limit,
            max_repair_attempts=settings.interview_max_repair_attempts,
            max_critical_pending=settings.interview_max_critical_pending,
            dimensions=SKILL_DIMENSIONS,
        ),
        context_gate=knowledge_service,
    )
    try:
        started = await skill_interview.start_interview(
            project_id=project.project.id,
            title="Context skill",
            idea="Skill with project context",
            kind=SessionKind.SKILL,
            context_package_id=package.id,
        )
        assert package.rendered_text in _last_user_content(skill_interview_provider)
        answered = await skill_interview.submit_answer(
            started.snapshot.session.id,
            "Revisar cambios y señalar riesgos concretos.",
        )
        completed = await skill_interview.confirm_inferences(answered.snapshot.session.id)
        skill_workspace = await skill_service.generate(completed.snapshot.session.id)
        assert skill_workspace.generation is not None
        assert package.rendered_text in _last_user_content(skill_provider)
        await skill_service.review(skill_workspace.generation.id, include_ai=True)
        assert package.rendered_text in _last_user_content(skill_provider)
        logs = await knowledge_service.send_logs(project.project.id)
        purposes = [log.purpose for log in logs.items]
        assert "skill_interview" in purposes
        assert "skill_generation" in purposes
        assert "skill_review" in purposes
    finally:
        await skill_model.aclose()
        await skill_interview_model.aclose()

    optimizer_provider = CapturingProvider()
    optimizer_model = ProviderPromptModel(optimizer_provider)
    optimizer_service = _optimizer_service(
        settings=settings,
        database=database,
        repositories=repositories,
        interview_repositories=interview_repositories,
        skill_repositories=skill_repositories,
        optimizer_repositories=optimizer_repositories,
        artifact_store=artifact_store,
        model=optimizer_model,
        knowledge_service=knowledge_service,
    )
    try:
        imported = await optimizer_service.import_skill(FIXTURES / "good-skill")
        await knowledge_service.attach_to_session(imported.session_id, package.id)
        analysis = await optimizer_service.analyze(imported.session_id)
        assert analysis
        assert package.rendered_text in _last_user_content(optimizer_provider)
        logs = await knowledge_service.send_logs(project.project.id)
        assert "skill_optimization" in [log.purpose for log in logs.items]
    finally:
        await optimizer_model.aclose()


@pytest.mark.asyncio
async def test_interview_without_package_does_not_inject_or_log(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    database: Database,
    artifact_store: ArtifactStore,
    settings: Settings,
) -> None:
    project = await knowledge_service.create_project(name="No context")
    provider = CapturingProvider()
    model = ProviderInterviewModel(provider)
    service = InterviewService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        prompts=load_interview_prompts(),
        config=InterviewConfig(
            language=settings.language,
            history_limit=settings.interview_history_limit,
            max_repair_attempts=settings.interview_max_repair_attempts,
            max_critical_pending=settings.interview_max_critical_pending,
        ),
        context_gate=knowledge_service,
    )
    try:
        started = await service.start_interview(
            project_id=project.project.id,
            title="No context interview",
            idea="Plain idea",
        )
        prompt = _last_user_content(provider)
        assert "<<<PSE_APPROVED_CONTEXT" not in prompt
        assert await knowledge_service.context_for_session(started.snapshot.session.id) is None
        assert (await knowledge_service.send_logs(project.project.id)).total == 0
    finally:
        await model.aclose()


class FailingPromptModel:
    def __init__(self) -> None:
        self.requests: list[PromptModelRequest] = []

    async def complete(self, request: PromptModelRequest) -> PromptModelResponse:
        self.requests.append(request)
        raise RuntimeError("provider exploded")

    async def aclose(self) -> None:
        return None


@pytest.mark.asyncio
async def test_failed_orchestrated_call_logs_metadata_only_and_keeps_approval(
    knowledge_service: ProjectKnowledgeService,
    repositories: Repositories,
    interview_repositories: InterviewRepositories,
    prompt_repositories: PromptRepositories,
    database: Database,
    artifact_store: ArtifactStore,
    settings: Settings,
    tmp_path: Path,
) -> None:
    project = await knowledge_service.create_project(name="Failure log")
    root = tmp_path / "failure-project"
    _write_payload(root)
    package = await knowledge_service.create_project_context_package(
        project.project.id, path=str(root), task="failure review"
    )
    await knowledge_service.approve_package(package.id)
    session = await _seed_completed_prompt_session(
        repositories, interview_repositories, project.project.id
    )
    await knowledge_service.attach_to_session(session.id, package.id)
    model = FailingPromptModel()
    prompt_service = PromptService(
        repositories=repositories,
        interview_repositories=interview_repositories,
        prompt_repositories=prompt_repositories,
        transactions=database,
        artifact_store=artifact_store,
        model=model,
        templates=load_prompt_templates(),
        config=PromptGenerationConfig(
            language=settings.language,
            max_chars=settings.prompt_max_chars,
            max_section_chars=settings.prompt_max_section_chars,
            max_repair_attempts=settings.prompt_max_repair_attempts,
            max_optimization_iterations=settings.prompt_max_optimization_iterations,
        ),
        context_gate=knowledge_service,
    )
    with pytest.raises(PromptModelError):
        await prompt_service.generate(session.id)
    assert model.requests
    assert package.rendered_text in model.requests[0].user_prompt
    logs = await knowledge_service.send_logs(project.project.id)
    assert logs.total == 1
    log = logs.items[0]
    assert log.status is KnowledgeSendStatus.FAILED
    assert log.purpose == "prompt_generation"
    assert log.error_type == "PromptModelError"
    assert log.package_hash == package.rendered_hash
    assert log.source_scan_hash == package.source_scan_hash
    assert package.rendered_text not in log.model
    assert package.rendered_text not in log.provider
    stored = await knowledge_service.get_package(package.id)
    assert stored.status is KnowledgeContextStatus.APPROVED
    assert stored.approved_hash == stored.rendered_hash


@pytest.mark.asyncio
async def test_tui_knowledge_context_screen_builds_scan_package_with_preview_approval(
    settings: Settings, tmp_path: Path
) -> None:
    import asyncio

    from textual.widgets import Input, Static

    from pse.interface.app import PSEApp
    from pse.interface.screens.knowledge_context import KnowledgeContextScreen

    root = tmp_path / "ui-scan"
    _write_payload(root)
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        project = await app.context.knowledge_service.create_project(name="UI scan")
        screen = KnowledgeContextScreen(app.context, project.project.id)
        app.push_screen(screen)
        await asyncio.wait_for(screen.ready.wait(), timeout=5)
        screen.query_one("#knowledge-task", Input).value = "ui scan review"
        screen.query_one("#knowledge-project-path", Input).value = str(root)
        await pilot.press("b")
        for _ in range(400):
            await pilot.pause(0.02)
            if screen._package is not None:
                break
        package = screen._package
        assert package is not None
        assert package.source_kind is KnowledgeContextSource.PROJECT_SCAN
        preview = str(screen.query_one("#knowledge-preview", Static).renderable)
        assert "ui-scan" in preview
        assert package.rendered_hash in preview
        assert package.rendered_text in preview
        await pilot.press("a")
        for _ in range(400):
            await pilot.pause(0.02)
            if screen._package is not None and screen._package.approved_hash:
                break
        assert screen._package is not None
        assert screen._package.approved_hash == package.rendered_hash
        stored = await app.context.knowledge_service.get_package(package.id)
        assert stored.approved_hash == stored.rendered_hash
        assert stored.source_kind is KnowledgeContextSource.PROJECT_SCAN
        await pilot.press("q")
