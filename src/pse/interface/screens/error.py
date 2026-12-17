"""User-facing error screen."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from pse.domain.i18n import t
from pse.interface.localized import LocalizedScreen as Screen


class ErrorScreen(Screen[None]):
    """Show a comprehensible message and point to the technical log."""

    def __init__(self, user_message: str, log_path: Path, *, allow_back: bool = False) -> None:
        super().__init__()
        self._user_message = user_message
        self._log_path = log_path
        self.allow_back = allow_back

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="error-panel"):
            yield Static(
                t("extra.interface.screens.error.ErrorScreen.compose.001"),
                id="error-badge",
                markup=False,
            )
            yield Static(self._user_message, id="error-message", markup=False)
            yield Static(
                t("interface.screens.error.ErrorScreen.compose.001", p1=self._log_path),
                id="error-log-path",
                markup=False,
            )
            yield Static(
                t("interface.screens.error.ErrorScreen.compose.002"),
                id="error-note",
                markup=False,
            )
            hints = (
                t("hint.esc_back_quit")
                if self.allow_back
                else t("extra4.interface.screens.error.ErrorScreen.compose.001")
            )
            yield Static(hints, id="key-hints", markup=False)
        yield Footer()
