from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Input, TextArea

from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.suite_management import (
    AddSuiteMemberScreen,
    NewSuiteScreen,
    SuiteDefinitionEditorScreen,
    SuiteManagementScreen,
    SuiteWorkspaceScreen,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "skills"


async def _wait_until(pilot, predicate, timeout: float = 8.0) -> None:
    elapsed = 0.0
    while elapsed < timeout:
        await pilot.pause(0.02)
        if predicate():
            return
        elapsed += 0.02
    raise AssertionError("condition was not reached")


@pytest.mark.asyncio
async def test_suite_management_full_ui_flow(settings: Settings, tmp_path: Path) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        await app.context.optimizer_service.import_skill(FIXTURES / "good-skill")
        imported = await app.context.optimizer_service.import_skill(FIXTURES / "good-skill")
        analysis = await app.context.optimizer_service.analyze(imported.session_id)
        assert analysis.review_id is not None
        proposals = await app.context.optimizer_service.create_proposals(analysis.review_id)
        if proposals:
            await app.context.optimizer_service.decide_proposal(
                proposals[0].id, accept=True, confirm_high_impact=True
            )
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("down", "down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, SuiteManagementScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewSuiteScreen)
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert "obligatorio" in str(app.screen.query_one("#new-status").renderable)
        app.screen.query_one("#suite-name", Input).value = "UI suite"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, SuiteWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.pause()
        await pilot.press("i")
        await _wait_until(
            pilot,
            lambda: (
                "No hay propuestas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("c")
        await _wait_until(
            pilot,
            lambda: (
                "No hay propuestas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("e")
        await pilot.pause()
        assert isinstance(app.screen, SuiteDefinitionEditorScreen)
        app.screen.query_one("#suite-json", TextArea).text = "{"
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert "inválidos" in str(app.screen.query_one("#new-status").renderable)
        await pilot.press("escape")
        await pilot.pause()
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, AddSuiteMemberScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("a")
        await _wait_until(pilot, lambda: isinstance(app.screen, SuiteWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Validación:" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("i")
        await _wait_until(
            pilot,
            lambda: "Impacto:" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("c")
        await _wait_until(
            pilot,
            lambda: "Conjunto" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "aplicado" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("e")
        await pilot.pause()
        assert isinstance(app.screen, SuiteDefinitionEditorScreen)
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, SuiteWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("r")
        await _wait_until(
            pilot,
            lambda: "revertida" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        workspace.query_one("#export-path", Input).value = str(tmp_path / "suite-ui-export")
        await pilot.press("x")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("h")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SuiteWorkspaceScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_suite_management_error_and_empty_branches(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    from pse.interface.screens.error import ErrorScreen

    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        context = app.context

        original_list = context.suite_service.list_suites

        async def failing_list():
            raise RuntimeError("database down")

        monkeypatch.setattr(context.suite_service, "list_suites", failing_list)
        management = SuiteManagementScreen(context)
        app.push_screen(management)
        await asyncio.wait_for(management.ready.wait(), timeout=5)
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        monkeypatch.setattr(context.suite_service, "list_suites", original_list)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, SuiteManagementScreen))
        assert isinstance(app.screen, SuiteManagementScreen)
        management.on_list_view_selected(SimpleNamespace(list_view=SimpleNamespace(index=99)))
        management.action_refresh()
        await pilot.pause()

        workspace = await context.suite_service.create_suite(name="Error suite")

        original_workspace = context.suite_service.workspace

        async def failing_workspace(suite_id):
            raise RuntimeError("workspace down")

        monkeypatch.setattr(context.suite_service, "workspace", failing_workspace)
        broken = SuiteWorkspaceScreen(context, workspace.suite.id)
        app.push_screen(broken)
        await asyncio.wait_for(broken.ready.wait(), timeout=5)
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        monkeypatch.setattr(context.suite_service, "workspace", original_workspace)
        await app.pop_screen()
        await _wait_until(pilot, lambda: not isinstance(app.screen, ErrorScreen))

        screen = SuiteWorkspaceScreen(context, workspace.suite.id)
        app.push_screen(screen)
        await asyncio.wait_for(screen.ready.wait(), timeout=5)
        await pilot.pause()
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert "No hay conjunto" in str(screen.query_one("#prompt-workspace-status").renderable)
        await pilot.press("r")
        await pilot.pause()
        await pilot.press("x")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(screen.query_one("#prompt-workspace-status").renderable),
        )
        assert (settings.data_dir / "exports" / "error-suite").is_dir()

        saved = screen._workspace
        screen._workspace = None
        screen.action_edit()
        screen.action_export()
        await screen._impact()
        await screen._apply()
        await screen._changeset()
        assert await screen._accepted_items() == ()
        screen._workspace = saved

        async def failing_create(**kwargs):
            raise RuntimeError("create down")

        monkeypatch.setattr(context.suite_service, "create_suite", failing_create)
        new_screen = NewSuiteScreen(context)
        app.push_screen(new_screen)
        await pilot.pause()
        new_screen.query_one("#suite-name", Input).value = "Broken"
        await pilot.press("ctrl+s")
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, NewSuiteScreen))
        monkeypatch.undo()

        async def failing_addments(suite_id, **kwargs):
            raise RuntimeError("add down")

        monkeypatch.setattr(context.suite_service, "add_member", failing_addments)
        imported = await context.optimizer_service.import_skill(FIXTURES / "good-skill")
        member_screen = AddSuiteMemberScreen(context, workspace.suite.id)
        app.push_screen(member_screen)
        await asyncio.wait_for(member_screen.ready.wait(), timeout=5)
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        await app.pop_screen()
        await _wait_until(pilot, lambda: isinstance(app.screen, AddSuiteMemberScreen))
        monkeypatch.undo()
        assert imported.generation_id is not None
