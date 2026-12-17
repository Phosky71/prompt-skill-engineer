"""Skill Suite creation, member and definition editor screens."""

from __future__ import annotations

import asyncio
import json
from uuid import UUID

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import (
    Footer,
    Header,
    Label,
    ListItem,
    ListView,
    Static,
    TextArea,
)

from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.suite import SuiteWorkspace
from pse.interface.localized import LocalizedScreen as Screen


class AddSuiteMemberScreen(Screen[None]):
    BINDINGS = [
        Binding("enter", "add", "binding.add", priority=True),
        Binding("a", "add", "binding.add", priority=True),
    ]

    def __init__(self, context: ApplicationContext, suite_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._suite_id = suite_id
        self._skills: tuple[tuple[UUID, str, str], ...] = ()
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static(
                t("interface.screens.suite_editors.AddSuiteMemberScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield ListView(id="pe-sessions")
            yield Static(
                t("interface.screens.suite_editors.AddSuiteMemberScreen.compose.002"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self._skills = await self._app_context.suite_service.available_skills()
        list_view = self.query_one("#pe-sessions", ListView)
        for index, (_, skill_id, name) in enumerate(self._skills):
            await list_view.append(
                ListItem(Label(f"{skill_id} · {name}", markup=False), id=f"skill-{index}")
            )
        if self._skills:
            list_view.index = 0
        list_view.focus()
        self.ready.set()

    def action_add(self) -> None:
        index = self.query_one("#pe-sessions", ListView).index
        if index is None or index < 0 or index >= len(self._skills):
            return
        self.run_worker(self._add(self._skills[index][0]), exclusive=True, exit_on_error=False)

    async def _add(self, generation_id: UUID) -> None:
        try:
            await self._app_context.suite_service.add_member(
                self._suite_id, generation_id=generation_id
            )
        except Exception as error:
            from pse.interface.app import PSEApp

            if isinstance(self.app, PSEApp):
                self.app.handle_exception(error, allow_back=True)
        else:
            self.app.pop_screen()


class SuiteDefinitionEditorScreen(Screen[None]):
    BINDINGS = [Binding("ctrl+s", "save", "binding.save", priority=True)]

    def __init__(
        self, context: ApplicationContext, suite_id: UUID, workspace: SuiteWorkspace
    ) -> None:
        super().__init__()
        self._app_context = context
        self._suite_id = suite_id
        self._workspace = workspace
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="new-interview-panel"):
            yield Static(
                t("interface.screens.suite_editors.SuiteDefinitionEditorScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield TextArea(
                json.dumps(
                    self._workspace.suite.model_dump(mode="json"),
                    ensure_ascii=False,
                    indent=2,
                ),
                id="suite-json",
            )
            yield Static(t("hint.ctrl_s_save_esc_back"), id="new-status", markup=False)
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#suite-json", TextArea).focus()
        self.ready.set()

    def action_save(self) -> None:
        self.run_worker(self._save(), exclusive=True, exit_on_error=False)

    async def _save(self) -> None:
        raw = self.query_one("#suite-json", TextArea).text
        try:
            payload = json.loads(raw)
            from pse.domain.suite import SuiteDefinition

            definition = SuiteDefinition.model_validate(payload)
            await self._app_context.suite_service.save_definition(
                self._suite_id,
                name=definition.name,
                description=definition.description,
                status=definition.status,
                members=definition.members,
                dependencies=definition.dependencies,
                contracts=definition.contracts,
                interfaces=definition.interfaces,
                conventions=definition.conventions,
                note=t("interface.screens.suite_editors.SuiteDefinitionEditorScreen._save.001"),
            )
        except Exception as error:
            self.query_one("#new-status", Static).update(
                t(
                    "interface.screens.suite_editors.SuiteDefinitionEditorScreen._save.002",
                    p1=type(error).__name__,
                )
            )
        else:
            self.app.pop_screen()


__all__ = [
    "AddSuiteMemberScreen",
    "SuiteDefinitionEditorScreen",
]
