"""Project Knowledge project list and creation screens."""

from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import UUID

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Footer, Header, Input, Label, ListItem, ListView, Static, TextArea
from textual.worker import Worker

from pse.application.knowledge.service_projects import KnowledgeProject
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.knowledge import KnowledgeProjectStatus
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin


class KnowledgeManagementScreen(ResumeReloadMixin, Screen[None]):
    BINDINGS = [
        Binding("n", "new_project", "binding.new_project"),
        Binding("r", "refresh", "binding.refresh"),
        Binding("a", "archive", "binding.archive"),
        Binding("d", "delete", "binding.delete"),
        Binding("x", "export", "binding.export"),
    ]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._projects: list[KnowledgeProject] = []
        self._delete_armed = False
        self._load_lock = asyncio.Lock()
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static("Project Knowledge", id="pe-title", markup=False)
            yield Static(
                t(
                    "extra.interface.screens.knowledge_management.KnowledgeManagementScreen.compose.001"
                ),
                id="pe-subtitle",
                markup=False,
            )
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_management.KnowledgeManagementScreen.compose.001"
                ),
                id="pe-status",
                markup=False,
            )
            yield ListView(id="pe-sessions")
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_management.KnowledgeManagementScreen.compose.002"
                ),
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
        async with self._load_lock:
            try:
                projects, total = await self._app_context.knowledge_service.list_projects(
                    include_archived=True
                )
            except Exception as error:
                self._report(error)
                self.ready.set()
                return
            self._projects = list(projects)
            self.query_one("#pe-status", Static).update(
                t(
                    "extra.interface.screens.knowledge_management.KnowledgeManagementScreen._load.001"
                )
                if total == 0
                else t("screen.knowledge_management.project_count", p1=total)
            )
            list_view = self.query_one("#pe-sessions", ListView)
            await list_view.clear()
            for index, item in enumerate(projects):
                suffix = (
                    t(
                        "extra4.interface.screens.knowledge_management.KnowledgeManagementScreen._load.001"
                    )
                    if item.profile.status is not KnowledgeProjectStatus.ACTIVE
                    else ""
                )
                count = await self._app_context.knowledge_service.entry_count(item.project.id)
                await list_view.append(
                    ListItem(
                        Label(
                            t(
                                "screen.knowledge_management.project_item",
                                p1=item.project.name,
                                p2=count,
                                p3=suffix,
                            ),
                            markup=False,
                        ),
                        id=f"project-{index}",
                    )
                )
            if projects and list_view.index is None:
                list_view.index = 0
            self.ready.set()

    def _selected(self) -> KnowledgeProject | None:
        index = self.query_one("#pe-sessions", ListView).index
        if index is None or index < 0 or index >= len(self._projects):
            # During a reload the ListView is briefly empty; fall back to the
            # first project so keyboard actions are never silently dropped.
            return self._projects[0] if self._projects else None
        return self._projects[index]

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._projects):
            return
        from pse.interface.screens.knowledge_workspace import KnowledgeWorkspaceScreen

        self.app.push_screen(
            KnowledgeWorkspaceScreen(self._app_context, self._projects[index].project.id)
        )

    def action_new_project(self) -> None:
        self.app.push_screen(KnowledgeProjectEditorScreen(self._app_context))

    def action_refresh(self) -> None:
        self.run_worker(self._load(), exclusive=True, exit_on_error=False)

    def action_archive(self) -> None:
        selected = self._selected()
        if selected is None:
            return
        self.run_worker(self._archive(selected.project.id), exclusive=True, exit_on_error=False)

    async def _archive(self, project_id: UUID) -> None:
        try:
            await self._app_context.knowledge_service.archive_project(project_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()

    def action_delete(self) -> None:
        selected = self._selected()
        if selected is None:
            return
        if not self._delete_armed:
            self._delete_armed = True
            self.query_one("#pe-status", Static).update(
                t(
                    "interface.screens.knowledge_management.KnowledgeManagementScreen.action_delete.001"
                )
            )
            return
        self._delete_armed = False
        self.run_worker(self._delete(selected.project.id), exclusive=True, exit_on_error=False)

    async def _delete(self, project_id: UUID) -> None:
        try:
            await self._app_context.knowledge_service.delete_project(project_id, confirm=True)
        except Exception as error:
            self._report(error)
        else:
            await self._load()

    def action_export(self) -> None:
        selected = self._selected()
        if selected is None:
            return
        target = (
            self._app_context.settings.data_dir
            / "knowledge-exports"
            / selected.project.name.replace(" ", "-").casefold()
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        self.run_worker(
            self._export(selected.project.id, target), exclusive=True, exit_on_error=False
        )

    async def _export(self, project_id: UUID, target: Path) -> None:
        try:
            result = await self._app_context.knowledge_service.export_project(
                project_id, Path(str(target)), overwrite=True
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#pe-status", Static).update(
                t(
                    "extra5.interface.screens.knowledge_management.KnowledgeManagementScreen._export.001",
                    p1=result.entries_exported,
                    p2=result.destination,
                )
            )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class KnowledgeProjectEditorScreen(Screen[None]):
    BINDINGS = [Binding("ctrl+s", "save", "binding.create", priority=True)]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._worker: Worker[None] | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="new-interview-panel"):
            yield Static(
                t(
                    "extra3.interface.screens.knowledge_management.KnowledgeProjectEditorScreen.compose.001"
                ),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t(
                    "extra5.interface.screens.knowledge_management.KnowledgeProjectEditorScreen.compose.001",
                    p1=self._app_context.settings.ai_provider,
                ),
                id="knowledge-provider",
                markup=False,
            )
            yield Static(
                t("screen.knowledge_management.project_name_label"),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-project-name")
            yield Static(
                t(
                    "interface.screens.knowledge_management.KnowledgeProjectEditorScreen.compose.001"
                ),
                classes="field-label",
                markup=False,
            )
            yield TextArea(id="knowledge-project-description")
            yield Static(t("hint.ctrl_s_create_esc_back"), id="new-status", markup=False)
        yield Footer()

    def action_save(self) -> None:
        name = self.query_one("#knowledge-project-name", Input).value.strip()
        if not name:
            self.query_one("#new-status", Static).update(
                t(
                    "extra3.interface.screens.knowledge_management.KnowledgeProjectEditorScreen.action_save.001"
                )
            )
            return
        description = self.query_one("#knowledge-project-description", TextArea).text.strip()
        self._worker = self.run_worker(
            self._save(name, description), exclusive=True, exit_on_error=False
        )

    async def _save(self, name: str, description: str) -> None:
        try:
            project = await self._app_context.knowledge_service.create_project(
                name=name, description=description
            )
        except Exception as error:
            self._report(error)
        else:
            from pse.interface.screens.knowledge_workspace import KnowledgeWorkspaceScreen

            self.app.switch_screen(KnowledgeWorkspaceScreen(self._app_context, project.project.id))

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


__all__ = ["KnowledgeManagementScreen", "KnowledgeProjectEditorScreen"]
