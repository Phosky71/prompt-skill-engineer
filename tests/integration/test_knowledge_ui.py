from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Input, Static, TextArea

from pse.domain.knowledge import KnowledgeProposalStatus
from pse.domain.models import (
    Provenance,
    Session,
    SessionSpecification,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.knowledge_context import KnowledgeContextScreen
from pse.interface.screens.knowledge_editors import (
    KnowledgeEntryEditorScreen,
    KnowledgeHistoryScreen,
    KnowledgeImportScreen,
    KnowledgePolicyScreen,
    KnowledgeProposalsScreen,
)
from pse.interface.screens.knowledge_management import (
    KnowledgeManagementScreen,
    KnowledgeProjectEditorScreen,
)
from pse.interface.screens.knowledge_workspace import KnowledgeWorkspaceScreen
from pse.interface.screens.main_menu import MainMenuScreen


async def _wait_until(pilot, predicate, timeout: float = 8.0) -> None:
    elapsed = 0.0
    while elapsed < timeout:
        await pilot.pause(0.02)
        if predicate():
            return
        elapsed += 0.02
    raise AssertionError("condition was not reached")


@pytest.mark.asyncio
async def test_project_knowledge_full_ui_flow(settings: Settings, tmp_path: Path) -> None:
    source = tmp_path / "docs"
    source.mkdir()
    (source / "guide.md").write_text("# Guía\n\nContenido importado.", encoding="utf-8")
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("down", "down", "down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, KnowledgeManagementScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, KnowledgeProjectEditorScreen)
        app.screen.query_one("#knowledge-project-name", Input).value = "UI knowledge"
        app.screen.query_one("#knowledge-project-description", TextArea).text = "Proyecto UI"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("n")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeEntryEditorScreen))
        editor = app.screen
        await asyncio.wait_for(editor.ready.wait(), timeout=5)
        editor.query_one("#knowledge-stable-key", Input).value = "objective-ui"
        editor.query_one("#knowledge-title", Input).value = "Objetivo UI"
        editor.query_one(
            "#knowledge-content", TextArea
        ).text = "Construir una revisión trazable del proyecto."
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("i")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeImportScreen))
        import_screen = app.screen
        import_screen.query_one("#knowledge-import-path", Input).value = str(source)
        await pilot.press("f8")
        await _wait_until(
            pilot,
            lambda: (
                "Aceptados:" in str(import_screen.query_one("#knowledge-import-report").renderable)
            ),
        )
        await pilot.press("i")
        await _wait_until(
            pilot,
            lambda: (
                "Aceptados: 1"
                in str(import_screen.query_one("#knowledge-import-report").renderable)
            ),
        )
        await pilot.press("escape")
        await pilot.pause()
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        workspace.query_one("#knowledge-query", Input).value = "trazable"
        await pilot.press("ctrl+r")
        await _wait_until(
            pilot,
            lambda: (
                "1 entrada(s)" in str(workspace.query_one("#prompt-workspace-status").renderable)
                and "Trabajando"
                not in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        workspace.query_one("#knowledge-query", Input).value = ""
        await pilot.press("e")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeEntryEditorScreen))
        editor = app.screen
        await asyncio.wait_for(editor.ready.wait(), timeout=5)
        editor.query_one("#knowledge-state", Input).value = "confirmed"
        editor.query_one(
            "#knowledge-content", TextArea
        ).text = "Construir una revisión trazable y confirmada."
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("h")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeHistoryScreen))
        history = app.screen
        await asyncio.wait_for(history.ready.wait(), timeout=5)
        await pilot.press("d")
        await _wait_until(
            pilot,
            lambda: "---" in str(history.query_one("#knowledge-history-detail").renderable),
        )
        assert "---" in str(history.query_one("#knowledge-history-detail").renderable)
        await pilot.press("escape")
        await pilot.pause()
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("p")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeContextScreen))
        context_screen = app.screen
        await asyncio.wait_for(context_screen.ready.wait(), timeout=5)
        context_screen.query_one("#knowledge-task", Input).value = "revisión"
        await pilot.press("b")
        await _wait_until(
            pilot,
            lambda: "Paquete" in str(context_screen.query_one("#knowledge-preview").renderable),
        )
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                "aprobado" in str(context_screen.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("s")
        await _wait_until(
            pilot,
            lambda: "Análisis:" in str(context_screen.query_one("#knowledge-preview").renderable),
        )
        await pilot.press("escape")
        await pilot.pause()
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        workspace.query_one("#export-path", Input).value = str(tmp_path / "knowledge-export")
        await pilot.press("x")
        await _wait_until(
            pilot,
            lambda: "Exportadas" in str(workspace.query_one("#knowledge-detail").renderable),
        )
        await pilot.press("s")
        await _wait_until(
            pilot,
            lambda: (
                "REGISTRO DE ENVÍOS" in str(workspace.query_one("#knowledge-detail").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgePolicyScreen))
        policy_screen = app.screen
        policy_screen.query_one("#knowledge-policy-never", Input).value = "s"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await _wait_until(
            pilot,
            lambda: "sin envío" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        assert app.context is not None
        session = Session(project_id=workspace.project_id, title="Sesión UI")
        await app.context.repositories.sessions.add(session)
        item = SpecificationItem(
            dimension="objective",
            statement="Entregar una revisión trazable.",
            status=SpecificationStatus.CONFIRMED,
            provenance=Provenance.USER,
        )
        await app.context.repositories.specifications.save(
            SessionSpecification(session_id=session.id, state=SpecificationState(items=(item,)))
        )
        await app.context.knowledge_service.propose_from_session(session.id)
        await pilot.press("g")
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeProposalsScreen))
        proposals_screen = app.screen
        await asyncio.wait_for(proposals_screen.ready.wait(), timeout=5)
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                bool(proposals_screen._proposals)
                and proposals_screen._proposals[0].status is KnowledgeProposalStatus.APPLIED
            ),
        )
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("q")


@pytest.mark.asyncio
async def test_prompt_interview_ui_uses_approved_knowledge_package(
    settings: Settings,
) -> None:
    from pse.domain.knowledge import KnowledgeEntryState, KnowledgeMetadata
    from pse.interface.screens.prompt_engineering import (
        InterviewScreen,
        NewInterviewScreen,
        PromptEngineeringScreen,
    )

    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        project = await app.context.knowledge_service.create_project(name="Prompt context")
        entry = await app.context.knowledge_service.create_entry(
            project.project.id,
            stable_key="prompt-objective",
            metadata=KnowledgeMetadata(
                type_key="objective",
                title="Objetivo precargado",
                state=KnowledgeEntryState.CONFIRMED,
            ),
            content="Mantener trazabilidad entre contexto y prompt.",
            confirm_state=True,
        )
        package = await app.context.knowledge_service.create_package(
            project.project.id, task="prompt", entry_ids=(entry.id,)
        )
        await app.context.knowledge_service.approve_package(package.id)
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, PromptEngineeringScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewInterviewScreen)
        app.screen.query_one("#project-name", Input).value = "Prompt context"
        app.screen.query_one(
            "#initial-idea", TextArea
        ).text = "Crear un prompt para revisar cambios."
        app.screen.query_one("#knowledge-package", Input).value = str(package.id)
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        assert "paquete" in str(interview.query_one("#interview-knowledge", Static).renderable)
        snapshot = await app.context.interview_service.resume(interview.session_id)
        assert any(
            item.status.value == "inferred" and item.knowledge_entry_id == entry.id
            for item in snapshot.specification.items
        )
        await pilot.press("ctrl+g")
        elapsed = 0.0
        while elapsed < 8.0:
            await pilot.pause(0.02)
            snapshot = await app.context.interview_service.resume(interview.session_id)
            if any(
                item.status.value == "confirmed" and item.knowledge_entry_id == entry.id
                for item in snapshot.specification.items
            ):
                break
            elapsed += 0.02
        else:
            raise AssertionError("the knowledge item was not confirmed")
        assert any(
            item.status.value == "confirmed" and item.knowledge_entry_id == entry.id
            for item in snapshot.specification.items
        )
        await pilot.press("f3")
        await _wait_until(
            pilot,
            lambda: "Cerrada" in str(interview.query_one("#interview-status", Static).renderable),
        )
        proposals = await app.context.knowledge_service.propose_from_session(interview.session_id)
        if proposals:
            applied = await app.context.knowledge_service.decide_proposal(
                proposals[0].id, accept=True, confirm=True
            )
            assert applied.applied_entry_id is not None
        await pilot.press("q")


@pytest.mark.asyncio
async def test_entry_editor_masks_secrets_in_ui(settings: Settings) -> None:
    from textual.widgets import TextArea

    from pse.domain.knowledge import KnowledgeEntryState, KnowledgeMetadata

    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        project = await app.context.knowledge_service.create_project(name="Secret UI")
        entry = await app.context.knowledge_service.create_entry(
            project.project.id,
            stable_key="secret-entry",
            metadata=KnowledgeMetadata(
                type_key="documentation",
                title="Secreto",
                state=KnowledgeEntryState.CONFIRMED,
            ),
            content="API_KEY=sk-ABCDEFGHIJKLMNOP",
            confirm_state=True,
        )
        editor = KnowledgeEntryEditorScreen(app.context, project.project.id, entry.id)
        app.push_screen(editor)
        await asyncio.wait_for(editor.ready.wait(), timeout=5)
        rendered = editor.query_one("#knowledge-content", TextArea).text
        assert "sk-ABCDEFGHIJKLMNOP" not in rendered
        assert "***" in rendered
        await pilot.press("q")


@pytest.mark.asyncio
async def test_project_knowledge_persists_after_restart(settings: Settings) -> None:
    from pse.domain.knowledge import KnowledgeEntryState, KnowledgeMetadata

    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        project = await app.context.knowledge_service.create_project(name="Persist")
        entry = await app.context.knowledge_service.create_entry(
            project.project.id,
            stable_key="persist-entry",
            metadata=KnowledgeMetadata(
                type_key="objective",
                title="Persistente",
                state=KnowledgeEntryState.CONFIRMED,
            ),
            content="Sobrevive al reinicio.",
            confirm_state=True,
        )
        await pilot.press("q")
    restarted = PSEApp(settings)
    async with restarted.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(restarted.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert restarted.context is not None
        projects, total = await restarted.context.knowledge_service.list_projects()
        assert total == 1
        assert projects[0].project.id == project.project.id
        restored = await restarted.context.knowledge_service.get_entry(entry.id)
        assert restored.title == "Persistente"
        await pilot.press("q")
