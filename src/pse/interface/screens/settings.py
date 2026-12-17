"""Effective settings screen with masked credentials."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Footer, Header, Static

from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.interface.localized import LocalizedScreen as Screen


class SettingsScreen(Screen[None]):
    """Read-only view of the configuration actually in use."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context

    def compose(self) -> ComposeResult:
        rows = list(self._app_context.settings.public_summary())
        rows.append(
            (
                t("extra4.interface.screens.settings.SettingsScreen.compose.001"),
                str(self._app_context.schema_version),
            )
        )
        rows.append(
            (
                t("extra3.interface.screens.settings.SettingsScreen.compose.001"),
                str(self._app_context.log_path),
            )
        )

        body = Text()
        for label, value in rows:
            body.append(f"{label}: ", style="bold")
            body.append(f"{value}\n")

        yield Header()
        yield Static(
            t("interface.screens.settings.SettingsScreen.compose.001"),
            id="settings-title",
            markup=False,
        )
        with VerticalScroll(id="settings-scroll"):
            yield Static(body, id="settings-body", markup=False)
            yield Static(
                t("interface.screens.settings.SettingsScreen.compose.002"),
                id="settings-note",
                markup=False,
            )
        yield Static(t("hint.esc_back_quit"), id="key-hints", markup=False)
        yield Footer()
