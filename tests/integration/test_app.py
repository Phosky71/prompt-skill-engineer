from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from pydantic import SecretStr
from textual.pilot import Pilot
from textual.widgets import ListView, Static

from pse.domain.errors import PSEError
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MENU_ITEMS, MainMenuScreen
from pse.interface.screens.pending import PendingScreen
from pse.interface.screens.settings import SettingsScreen

EXPECTED_LABELS = [
    "Prompt Engineering · disponible",
    "Skill Creation · disponible",
    "Skill Optimization · disponible",
    "Skill Suite Management · disponible",
    "Project Knowledge · pendiente",
    "History & Versions · disponible",
    "Settings · disponible",
]


async def _started(app: PSEApp, pilot: Pilot[None]) -> None:
    await asyncio.wait_for(app.startup_done.wait(), timeout=10)
    await pilot.pause()


def _menu(app: PSEApp) -> ListView:
    assert isinstance(app.screen, MainMenuScreen)
    return app.screen.query_one("#main-menu", ListView)


@pytest.mark.asyncio
async def test_menu_has_seven_sections_in_order(settings: Settings) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _started(app, pilot)
        menu = _menu(app)
        labels = [str(item.query_one("Label").renderable) for item in menu.children]
        assert labels == EXPECTED_LABELS
        assert len(menu.children) == 7
        hints = app.screen.query_one("#key-hints", Static)
        assert "Navegar" in str(hints.renderable)

        await pilot.resize_terminal(70, 20)
        await pilot.pause()
        assert app.screen is not None
        await pilot.press("q")
    assert app.context is not None
    assert app.context.database.is_closed is True


@pytest.mark.asyncio
async def test_keyboard_navigation_opens_pending_screen(settings: Settings) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _started(app, pilot)
        menu = _menu(app)
        assert menu.index == 0
        await pilot.press("down", "down", "down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, PendingScreen)
        assert app.screen.query_one("#pending-title", Static).renderable == "Project Knowledge"
        assert app.screen.query_one("#pending-badge", Static).renderable == "PENDIENTE"
        assert "no está implementada" in str(
            app.screen.query_one("#pending-status", Static).renderable
        )
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        assert _menu(app).index == 4


@pytest.mark.asyncio
async def test_settings_screen_masks_secrets(settings: Settings) -> None:
    secret = "sk-settings-secret-value"
    settings_with_secret = settings.model_copy(update={"ai_api_key": SecretStr(secret)})
    app = PSEApp(settings_with_secret)
    async with app.run_test(size=(120, 32)) as pilot:
        await _started(app, pilot)
        _menu(app)
        for _ in range(6):
            await pilot.press("down")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, SettingsScreen)
        body = app.screen.query_one("#settings-body", Static).renderable
        assert "Clave de API: ***" in body.plain
        assert secret not in body.plain
        assert "Esquema SQLite: 7" in body.plain
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)


@pytest.mark.asyncio
async def test_central_error_handler_shows_screen_and_logs(
    settings: Settings,
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _started(app, pilot)
        app.handle_exception(PSEError("technical boom", user_message="Mensaje comprensible"))
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.query_one("#error-message", Static).renderable == ("Mensaje comprensible")
        assert app.had_error is True
        assert settings.logs_dir is not None
        log_path = settings.logs_dir / "pse.log"
        assert "technical boom" in log_path.read_text(encoding="utf-8")
        await pilot.press("q")


@pytest.mark.asyncio
async def test_textual_unhandled_exception_hook_keeps_app_open(
    settings: Settings,
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _started(app, pilot)
        app._handle_exception(PSEError("hook boom", user_message="Mensaje del hook"))
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.query_one("#error-message", Static).renderable == "Mensaje del hook"
        assert app.had_error is True
        await pilot.press("q")


@pytest.mark.asyncio
async def test_tiny_terminal_and_repeated_errors_are_stable(
    settings: Settings,
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(30, 10)) as pilot:
        await _started(app, pilot)
        await pilot.resize_terminal(20, 6)
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        app.handle_exception(PSEError("first"))
        await pilot.pause()
        app.handle_exception(PSEError("second"))
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_escape_on_main_menu_does_not_expose_startup_screen(
    settings: Settings,
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        await _started(app, pilot)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_startup_failure_shows_error_screen(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    assert settings.database_path is not None
    settings.database_path.mkdir(parents=True)
    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.had_error is True
        assert app.context is None
        await pilot.press("q")


def test_unsupported_textual_hook_is_logged_and_not_fatal(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pse.interface import app as app_module

    monkeypatch.setattr(app_module.TextualErrorBoundary, "install", lambda self, app: False)
    app = PSEApp(settings)
    assert app.error_hook_supported is False


@pytest.mark.asyncio
async def test_unmount_close_failure_is_logged_not_raised(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        await _started(app, pilot)
        assert app.context is not None
        original_close = app.context.database.close

        async def fail_close() -> None:
            raise RuntimeError("simulated close failure")

        monkeypatch.setattr(app.context.database, "close", fail_close)
        await pilot.press("q")
    assert app.context is not None
    monkeypatch.setattr(app.context.database, "close", original_close)
    await app.context.database.close()


def test_menu_items_are_unique_and_ordered() -> None:
    assert [item.name for item in MENU_ITEMS] == [
        "Prompt Engineering",
        "Skill Creation",
        "Skill Optimization",
        "Skill Suite Management",
        "Project Knowledge",
        "History & Versions",
        "Settings",
    ]
    assert [item.pending for item in MENU_ITEMS] == [False, False, False, False, True, False, False]
