"""User-facing error screen."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static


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
            yield Static("SE HA PRODUCIDO UN ERROR", id="error-badge", markup=False)
            yield Static(self._user_message, id="error-message", markup=False)
            yield Static(
                f"El detalle técnico se ha registrado en:\n{self._log_path}",
                id="error-log-path",
                markup=False,
            )
            yield Static(
                "No se muestra el detalle técnico en pantalla para evitar exponer datos sensibles.",
                id="error-note",
                markup=False,
            )
            hints = "Esc Volver · Q Salir" if self.allow_back else "Q Salir"
            yield Static(hints, id="key-hints", markup=False)
        yield Footer()
