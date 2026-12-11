"""Textual application shell and executable entry point."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from collections.abc import Sequence

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from pse import __version__
from pse.bootstrap import ApplicationContext, startup
from pse.domain.errors import ConfigurationError, PSEError
from pse.infrastructure.settings import Settings, load_settings
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MainMenuScreen

logger = logging.getLogger(__name__)


class PSEApp(App[None]):
    """Local-first terminal application."""

    TITLE = "Prompt & Skill Engineer"
    SUB_TITLE = "Fase 1 · cimentación técnica"
    CSS_PATH = "app.tcss"
    BINDINGS = [
        Binding("q", "quit", "Salir"),
        Binding("escape", "go_back", "Volver"),
    ]

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.context: ApplicationContext | None = None
        self.startup_done = asyncio.Event()
        self._handling_error = False
        self._had_error = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="startup-panel"):
            yield Static("Prompt & Skill Engineer", id="startup-title", markup=False)
            yield Static(
                "Iniciando configuración, logging y base de datos…",
                id="startup-status",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        try:
            self.context = await startup(self.settings)
            logger.info("Starting main menu")
            self.push_screen(MainMenuScreen(self.context))
        except Exception as error:
            self.handle_exception(error)
        finally:
            self.startup_done.set()

    async def on_unmount(self) -> None:
        if self.context is not None:
            try:
                await self.context.close()
            except Exception:
                logger.exception("Could not close the database connection")
            else:
                logger.info("Database connection closed")

    def action_go_back(self) -> None:
        if isinstance(self.screen, (MainMenuScreen, ErrorScreen)):
            return
        if len(self.screen_stack) > 1:
            self.pop_screen()

    def handle_exception(self, error: Exception) -> None:
        """Log an exception and present a readable screen instead of a traceback."""
        self._had_error = True
        if logging.getLogger("pse").handlers:
            logger.error(
                "Unhandled PSE error",
                exc_info=(type(error), error, error.__traceback__),
            )
        user_message = (
            error.user_message
            if isinstance(error, PSEError)
            else "Ha ocurrido un error inesperado. Revisa el registro de PSE."
        )
        if self.context is not None:
            log_path = self.context.log_path
        else:
            assert self.settings.logs_dir is not None
            log_path = self.settings.logs_dir / "pse.log"
        screen = ErrorScreen(user_message, log_path)
        try:
            current_screen = self.screen
        except Exception:
            current_screen = None
        if isinstance(current_screen, ErrorScreen):
            return
        self.push_screen(screen)

    def _handle_exception(self, error: Exception) -> None:
        """Keep the application open on unexpected handler failures.

        Textual 1.x routes unhandled exceptions here and exits by default. The
        project pins Textual below 2.0; revisit this hook when upgrading.
        """
        if self._handling_error:
            super()._handle_exception(error)
            return
        self._handling_error = True
        try:
            self.handle_exception(error)
        except Exception:
            super()._handle_exception(error)
        finally:
            self._handling_error = False

    @property
    def had_error(self) -> bool:
        return self._had_error


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pse",
        description="Prompt & Skill Engineer, local terminal application.",
    )
    parser.add_argument("--version", action="version", version=f"pse {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    """CLI entry point."""
    _build_parser().parse_args(argv)
    try:
        settings = load_settings()
    except ConfigurationError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    app = PSEApp(settings)
    app.run()


if __name__ == "__main__":
    main()
