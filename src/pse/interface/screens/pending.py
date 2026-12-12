"""Screen for features intentionally outside Phase 1."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static


class PendingScreen(Screen[None]):
    """Clearly mark a future feature without simulating functionality."""

    def __init__(self, feature_name: str, description: str) -> None:
        super().__init__()
        self._feature_name = feature_name
        self._description = description

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pending-panel"):
            yield Static("PENDIENTE", id="pending-badge", markup=False)
            yield Static(self._feature_name, id="pending-title", markup=False)
            yield Static(
                "Esta sección todavía no está implementada en la fase actual.",
                id="pending-status",
                markup=False,
            )
            yield Static(self._description, id="pending-description", markup=False)
            yield Static(
                "La Fase 3 añade la entrevista adaptativa de Prompt Engineering. "
                "Generación del prompt, skills, suites y conocimiento siguen pendientes.",
                id="pending-note",
                markup=False,
            )
            yield Static("Esc Volver · Q Salir", id="key-hints", markup=False)
        yield Footer()
