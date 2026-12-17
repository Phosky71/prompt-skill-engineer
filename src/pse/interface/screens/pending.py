"""Screen for features intentionally outside Phase 1."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Footer, Header, Static

from pse.domain.i18n import t
from pse.interface.localized import LocalizedScreen as Screen


class PendingScreen(Screen[None]):
    """Clearly mark a future feature without simulating functionality."""

    def __init__(self, feature_name: str, description: str) -> None:
        super().__init__()
        self._feature_name = feature_name
        self._description = description

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pending-panel"):
            yield Static(t("status.pending_upper"), id="pending-badge", markup=False)
            yield Static(self._feature_name, id="pending-title", markup=False)
            yield Static(
                t("interface.screens.pending.PendingScreen.compose.001"),
                id="pending-status",
                markup=False,
            )
            yield Static(self._description, id="pending-description", markup=False)
            yield Static(
                t("interface.screens.pending.PendingScreen.compose.002"),
                id="pending-note",
                markup=False,
            )
            yield Static(t("hint.esc_back_quit"), id="key-hints", markup=False)
        yield Footer()
