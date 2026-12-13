from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Input, ListView

from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.optimization_engineering import (
    ImportSkillScreen,
    SkillOptimizationScreen,
)
from pse.interface.screens.optimization_workspace import OptimizationWorkspaceScreen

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
async def test_skill_optimization_full_ui_flow(settings: Settings, tmp_path: Path) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, SkillOptimizationScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        assert "No hay skills importadas" in str(app.screen.query_one("#pe-status").renderable)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, ImportSkillScreen)
        app.screen.query_one("#import-path", Input).value = str(FIXTURES / "good-skill")
        await pilot.press("ctrl+i")
        await _wait_until(
            pilot,
            lambda: "Vista previa lista" in str(app.screen.query_one("#new-status").renderable),
        )
        assert "Archivos aceptados: 2" in str(app.screen.query_one("#import-report").renderable)
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, OptimizationWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        assert "good-skill" in str(workspace.query_one("#prompt-workspace-status").renderable)
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Análisis determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert "weak_instruction" in str(workspace.query_one("#review-view").renderable.plain)
        await pilot.press("f")
        assert "severidad=" in str(workspace.query_one("#review-view").renderable.plain)
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta aceptada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Nueva versión v2"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("t")
        await _wait_until(
            pilot,
            lambda: (
                "Comparación" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        target = tmp_path / "optimizer-export"
        workspace.query_one("#export-path", Input).value = str(target)
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        assert (target / "SKILL.md").is_file()
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "ya existe" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+e")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SkillOptimizationScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        assert len(app.screen.query_one("#pe-sessions", ListView).children) == 1
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, OptimizationWorkspaceScreen))
        assert "good-skill" in str(app.screen.query_one("#prompt-workspace-status").renderable)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_optimizer_workspace_actions_and_export_guards(
    settings: Settings, tmp_path: Path
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None
        imported = await app.context.optimizer_service.import_skill(FIXTURES / "good-skill")
        await pilot.press("down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, SkillOptimizationScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, OptimizationWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "Ejecuta el análisis"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                "No hay una propuesta"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("d")
        await pilot.pause()
        await pilot.press("ctrl+a")
        await _wait_until(
            pilot,
            lambda: (
                "No hay informe" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("m")
        await _wait_until(
            pilot,
            lambda: (
                "No se pudo adoptar"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("t")
        await _wait_until(
            pilot,
            lambda: (
                "Comparación" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Análisis determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        for key in ("c", "l", "c", "l"):
            await pilot.press(key)
            await pilot.pause()
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+a")
        await _wait_until(
            pilot,
            lambda: "aceptada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+g")
        await pilot.pause()
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Nueva versión" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        workspace.query_one("#export-path", Input).value = ""
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        workspace.query_one("#export-path", Input).value = str(FIXTURES / "good-skill")
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "ya existe" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+e")
        await _wait_until(
            pilot,
            lambda: "original" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("h")
        await pilot.pause()
        assert not isinstance(app.screen, OptimizationWorkspaceScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, OptimizationWorkspaceScreen)
        await pilot.press("ctrl+x")
        await pilot.pause()
        assert imported.session_id == workspace._session_id
        await pilot.press("q")


@pytest.mark.asyncio
async def test_optimizer_import_screen_reports_errors_and_skips(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None

        async def fail_list(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("list failed")

        monkeypatch.setattr(app.context.optimizer_service, "list_imports", fail_list)
        await pilot.press("down", "down", "enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        monkeypatch.undo()
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SkillOptimizationScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        app.screen.action_refresh()
        await pilot.pause()
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, ImportSkillScreen)
        screen = app.screen
        await pilot.press("ctrl+i")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, ImportSkillScreen)

        skill = tmp_path / "skipped-skill"
        skill.mkdir()
        (skill / "SKILL.md").write_text(
            "---\nname: Skipped\ndescription: Descripción con archivos omitidos.\n---\n",
            encoding="utf-8",
        )
        (skill / "references").mkdir()
        (skill / "references" / "binary.md").write_bytes(b"\x00\x01")
        screen.query_one("#import-path", Input).value = str(skill)
        await pilot.press("ctrl+i")
        await _wait_until(
            pilot,
            lambda: "Vista previa lista" in str(app.screen.query_one("#new-status").renderable),
        )
        assert "OMITIDO" in str(app.screen.query_one("#import-report").renderable)

        async def fail_import(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("import failed")

        monkeypatch.setattr(app.context.optimizer_service, "import_skill", fail_import)
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        monkeypatch.undo()
        imported = await app.context.optimizer_service.import_skill(skill)
        assert imported.version == 1
        app.screen.query_one("#import-path", Input).value = str(skill)
        await pilot.press("ctrl+i")
        await _wait_until(
            pilot,
            lambda: "Duplicado exacto" in str(app.screen.query_one("#import-report").renderable),
        )
        await pilot.press("q")
