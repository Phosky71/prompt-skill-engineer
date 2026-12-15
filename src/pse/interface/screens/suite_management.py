"""Skill Suite Management list screen."""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Label, ListItem, ListView, Static

from pse.bootstrap import ApplicationContext
from pse.domain.suite import SuiteDefinition
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.suite_editors import (
    AddSuiteMemberScreen,
    SuiteDefinitionEditorScreen,
)
from pse.interface.screens.suite_workspace import (
    NewSuiteScreen,
    SuiteWorkspaceScreen,
)


class SuiteManagementScreen(ResumeReloadMixin, Screen[None]):
    BINDINGS = [
        Binding("n", "new_suite", "Nueva suite"),
        Binding("r", "refresh", "Actualizar"),
    ]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._suites: tuple[SuiteDefinition, ...] = ()
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static("Skill Suite Management", id="pe-title", markup=False)
            yield Static(
                "Conjuntos de skills con dependencias, contratos, convenciones, "
                "validación conjunta e impacto antes de aplicar.",
                id="pe-subtitle",
                markup=False,
            )
            yield Static("Cargando suites.", id="pe-status", markup=False)
            yield ListView(id="pe-sessions")
            yield Static(
                "↑/↓ Navegar · Enter Abrir · N Crear suite · R Actualizar · Esc Volver",
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#pe-sessions", ListView).focus()
        await self._load()

    async def on_screen_resume(self) -> None:
        if self._consume_resume_reload():
            await self._load()

    async def _load(self) -> None:
        try:
            suites, total = await self._app_context.suite_service.list_suites()
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._suites = suites
        self.query_one("#pe-status", Static).update(
            "No hay suites. Pulsa N para crear una." if total == 0 else f"{total} suite(s)."
        )
        list_view = self.query_one("#pe-sessions", ListView)
        await list_view.clear()
        for index, suite in enumerate(suites):
            await list_view.append(
                ListItem(
                    Label(
                        f"{suite.name} · v{suite.version} · {len(suite.members)} miembro(s)",
                        markup=False,
                    ),
                    id=f"suite-{index}",
                )
            )
        if suites:
            list_view.index = 0
        self.ready.set()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._suites):
            return
        self.app.push_screen(SuiteWorkspaceScreen(self._app_context, self._suites[index].id))

    def action_new_suite(self) -> None:
        self.app.push_screen(NewSuiteScreen(self._app_context))

    def action_refresh(self) -> None:
        self.run_worker(self._load(), exclusive=True, exit_on_error=False)

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


__all__ = [
    "AddSuiteMemberScreen",
    "NewSuiteScreen",
    "SuiteDefinitionEditorScreen",
    "SuiteManagementScreen",
    "SuiteWorkspaceScreen",
]
