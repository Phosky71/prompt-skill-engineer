from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from textual.widgets import Input, Static, TextArea

from pse.domain.knowledge import (
    KnowledgeEntryState,
    KnowledgeMetadata,
    KnowledgeOrigin,
)
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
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


async def _wait_for_worker(pilot, screen, timeout: float = 8.0) -> None:
    await _wait_until(
        pilot,
        lambda: screen._worker is None or screen._worker.is_finished,
        timeout=timeout,
    )


async def _wait_for_screen_workers(pilot, screen, timeout: float = 8.0) -> None:
    await _wait_until(
        pilot,
        lambda: all(worker.is_finished for worker in screen.workers),
        timeout=timeout,
    )


async def _wait_error_screen(pilot, app) -> None:
    await _wait_until(
        pilot,
        lambda: isinstance(app.screen, ErrorScreen) and bool(app.screen.query("#error-message")),
    )
    await pilot.pause(0.05)


async def _wait_for_project_status(
    pilot, service, project_id, expected: str, timeout: float = 8.0
) -> None:
    elapsed = 0.0
    while elapsed < timeout:
        profile = await service.profile(project_id)
        if profile.status.value == expected:
            return
        await pilot.pause(0.02)
        elapsed += 0.02
    raise AssertionError(f"project status did not become {expected}")


def _meta(title: str, type_key: str = "objective") -> KnowledgeMetadata:
    return KnowledgeMetadata(
        type_key=type_key,
        title=title,
        state=KnowledgeEntryState.CONFIRMED,
        origin=KnowledgeOrigin.USER,
    )


@pytest.mark.asyncio
async def test_knowledge_management_and_workspace_error_branches(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        context = app.context
        first = await context.knowledge_service.create_project(name="Management")
        management = KnowledgeManagementScreen(context)
        app.push_screen(management)
        await asyncio.wait_for(management.ready.wait(), timeout=5)
        management.on_list_view_selected(SimpleNamespace(list_view=SimpleNamespace(index=99)))
        management.action_archive()
        await _wait_for_screen_workers(pilot, management)
        await _wait_for_project_status(
            pilot, context.knowledge_service, first.project.id, "archived"
        )
        management.action_delete()
        management.action_delete()
        await _wait_for_screen_workers(pilot, management)
        await _wait_for_project_status(
            pilot, context.knowledge_service, first.project.id, "deleted"
        )
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, MainMenuScreen))

        editor_screen = KnowledgeProjectEditorScreen(context)
        app.push_screen(editor_screen)
        await pilot.pause()
        editor_screen.action_save()
        assert "obligatorio" in str(editor_screen.query_one("#new-status").renderable)

        original_create = context.knowledge_service.create_project

        async def failing_create(**kwargs: object) -> object:
            raise RuntimeError("create failed")

        monkeypatch.setattr(context.knowledge_service, "create_project", failing_create)
        editor_screen.query_one("#knowledge-project-name", Input).value = "Falla"
        editor_screen.action_save()
        await _wait_error_screen(pilot, app)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeProjectEditorScreen))
        monkeypatch.setattr(context.knowledge_service, "create_project", original_create)

        original_list = context.knowledge_service.list_projects

        async def failing_list(**kwargs: object) -> object:
            raise RuntimeError("list failed")

        monkeypatch.setattr(context.knowledge_service, "list_projects", failing_list)
        broken_management = KnowledgeManagementScreen(context)
        app.push_screen(broken_management)
        await asyncio.wait_for(broken_management.ready.wait(), timeout=5)
        await _wait_error_screen(pilot, app)
        monkeypatch.setattr(context.knowledge_service, "list_projects", original_list)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeManagementScreen))
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeProjectEditorScreen))

        project = await context.knowledge_service.create_project(name="Workspace branches")
        await context.knowledge_service.create_entry(
            project.project.id,
            stable_key="one",
            metadata=_meta("Uno"),
            content="Contenido uno",
            confirm_state=True,
        )
        workspace = KnowledgeWorkspaceScreen(context, project.project.id)
        app.push_screen(workspace)
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        workspace.action_archive_entry()
        await _wait_for_worker(pilot, workspace)
        await context.knowledge_service.create_entry(
            project.project.id,
            stable_key="two",
            metadata=_meta("Dos"),
            content="Contenido dos",
            confirm_state=True,
        )
        workspace.action_refresh()
        await _wait_for_worker(pilot, workspace)
        assert [entry.stable_key for entry in workspace._entries] == ["two"]
        workspace.action_delete_entry()
        assert "otra vez" in str(workspace.query_one("#knowledge-detail").renderable)
        workspace.action_delete_entry()
        await _wait_for_worker(pilot, workspace)
        workspace.action_analyze()
        await _wait_until(
            pilot,
            lambda: (
                "Análisis determinista" in str(workspace.query_one("#knowledge-detail").renderable)
            ),
        )
        await _wait_for_worker(pilot, workspace)
        workspace.action_freshness()
        await _wait_for_worker(pilot, workspace)
        workspace.action_sends()
        await _wait_until(
            pilot,
            lambda: (
                "REGISTRO DE ENVÍOS" in str(workspace.query_one("#knowledge-detail").renderable)
            ),
        )
        await _wait_for_worker(pilot, workspace)
        workspace.action_export()
        await _wait_for_worker(pilot, workspace)

        original_summary = context.knowledge_service.project_summary

        async def failing_summary(project_id: UUID) -> object:
            raise RuntimeError("summary failed")

        monkeypatch.setattr(context.knowledge_service, "project_summary", failing_summary)
        broken_workspace = KnowledgeWorkspaceScreen(context, project.project.id)
        app.push_screen(broken_workspace)
        await asyncio.wait_for(broken_workspace.ready.wait(), timeout=5)
        await _wait_error_screen(pilot, app)
        monkeypatch.setattr(context.knowledge_service, "project_summary", original_summary)
        await app.pop_screen()
        await pilot.pause()
        await pilot.press("q")


@pytest.mark.asyncio
async def test_knowledge_editor_history_import_policy_context_branches(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        context = app.context
        project = await context.knowledge_service.create_project(name="Editor branches")
        workspace = KnowledgeWorkspaceScreen(context, project.project.id)
        app.push_screen(workspace)
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        entry = await context.knowledge_service.create_entry(
            project.project.id,
            stable_key="base",
            metadata=_meta("Base"),
            content="Contenido base",
            confirm_state=True,
        )
        await context.knowledge_service.update_entry(
            entry.id,
            metadata=_meta("Base actualizada"),
            content="Contenido actualizado",
            confirm_state=True,
        )
        editor = KnowledgeEntryEditorScreen(context, project.project.id)
        app.push_screen(editor)
        await asyncio.wait_for(editor.ready.wait(), timeout=5)
        editor.query_one("#knowledge-title", Input).value = "Inválida"
        editor.query_one("#knowledge-content", TextArea).text = "contenido"
        editor.query_one("#knowledge-details", TextArea).text = "{"
        editor.action_save()
        await _wait_until(
            pilot,
            lambda: "No se pudo guardar" in str(editor.query_one("#new-status").renderable),
        )
        await pilot.press("escape")
        await pilot.pause()

        edit_existing = KnowledgeEntryEditorScreen(context, project.project.id, entry.id)
        app.push_screen(edit_existing)
        await asyncio.wait_for(edit_existing.ready.wait(), timeout=5)
        original_update = context.knowledge_service.update_entry

        async def failing_update(*args: object, **kwargs: object) -> object:
            raise RuntimeError("update failed")

        monkeypatch.setattr(context.knowledge_service, "update_entry", failing_update)
        edit_existing.query_one("#knowledge-content", TextArea).text = "falla"
        edit_existing.action_save()
        await _wait_until(
            pilot,
            lambda: "No se pudo guardar" in str(edit_existing.query_one("#new-status").renderable),
        )
        monkeypatch.setattr(context.knowledge_service, "update_entry", original_update)
        await pilot.press("escape")
        await pilot.pause()

        history = KnowledgeHistoryScreen(context, project.project.id, entry.id)
        app.push_screen(history)
        await asyncio.wait_for(history.ready.wait(), timeout=5)
        history.action_diff()
        await _wait_until(
            pilot,
            lambda: bool(
                str(history.query_one("#knowledge-history-detail", Static).renderable).strip()
            ),
        )
        versions_before_revert = len(history._versions)
        history.action_revert()
        await _wait_until(pilot, lambda: len(history._versions) > versions_before_revert)
        await pilot.press("escape")
        await pilot.pause()

        import_screen = KnowledgeImportScreen(context, project.project.id)
        app.push_screen(import_screen)
        await pilot.pause()
        import_screen.action_preview()
        import_screen.action_import()
        import_screen.query_one("#knowledge-import-path", Input).value = str(tmp_path / "missing")
        import_screen.action_preview()
        await _wait_error_screen(pilot, app)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeImportScreen))
        await pilot.press("escape")
        await pilot.pause()

        policy = KnowledgePolicyScreen(context, project.project.id)
        app.push_screen(policy)
        await pilot.pause()
        policy.query_one("#knowledge-policy-chars", Input).value = "bad"
        policy.action_save()
        await _wait_until(
            pilot,
            lambda: "No se pudo guardar" in str(policy.query_one("#new-status").renderable),
        )
        policy.query_one("#knowledge-policy-chars", Input).value = "1000"
        policy.action_save()
        await _wait_until(pilot, lambda: isinstance(app.screen, KnowledgeWorkspaceScreen))

        proposals = KnowledgeProposalsScreen(context, project.project.id)
        app.push_screen(proposals)
        await asyncio.wait_for(proposals.ready.wait(), timeout=5)
        proposals.action_accept()
        proposals.action_reject()
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()

        context_screen = KnowledgeContextScreen(context, project.project.id)
        app.push_screen(context_screen)
        await asyncio.wait_for(context_screen.ready.wait(), timeout=5)
        context_screen.action_include()
        context_screen.action_build()
        assert "tarea" in str(context_screen.query_one("#prompt-workspace-status").renderable)
        context_screen.query_one("#knowledge-task", Input).value = "tarea"
        context_screen.query_one("#knowledge-budget", Input).value = "bad"
        context_screen.action_build()
        assert "entero" in str(context_screen.query_one("#prompt-workspace-status").renderable)
        context_screen.action_approve()
        assert "vista previa" in str(
            context_screen.query_one("#prompt-workspace-status").renderable
        )
        context_screen.action_send()
        assert "aprobado" in str(context_screen.query_one("#prompt-workspace-status").renderable)
        await pilot.press("q")
