"""Effective settings screen with masked credentials."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Header, Static

from pse.bootstrap import ApplicationContext


class SettingsScreen(Screen[None]):
    """Read-only view of the configuration actually in use."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context

    def compose(self) -> ComposeResult:
        rows = list(self._app_context.settings.public_summary())
        rows.append(("Esquema SQLite", str(self._app_context.schema_version)))
        rows.append(("Ruta del log", str(self._app_context.log_path)))

        body = Text()
        for label, value in rows:
            body.append(f"{label}: ", style="bold")
            body.append(f"{value}\n")

        yield Header()
        yield Static(
            "Settings — configuración efectiva",
            id="settings-title",
            markup=False,
        )
        with VerticalScroll(id="settings-scroll"):
            yield Static(body, id="settings-body", markup=False)
            yield Static(
                "Los secretos se muestran enmascarados. La selección de proveedor "
                "no implica que se haya enviado ningún dato: la Fase 1 no realiza "
                "llamadas externas.",
                id="settings-note",
                markup=False,
            )
        yield Static("Esc Volver · Q Salir", id="key-hints", markup=False)
        yield Footer()
