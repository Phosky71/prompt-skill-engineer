"""Skill Optimization list and safe import screens."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from pathlib import Path
from uuid import UUID

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.widgets import (
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    LoadingIndicator,
    Static,
)
from textual.worker import Worker

from pse.application.skill_optimizer.importer import ScannedSkill
from pse.application.skill_optimizer.ports import SkillImportSummary
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.optimization_workspace import _optimizer_provider_label


class SkillOptimizationScreen(ResumeReloadMixin, Screen[None]):
    """List imported skills and open their optimizer workspace."""

    BINDINGS = [
        Binding("n", "import_skill", "binding.import"),
        Binding("r", "refresh", "binding.refresh"),
    ]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._summaries: tuple[SkillImportSummary, ...] = ()
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static("Skill Optimization", id="pe-title", markup=False)
            yield Static(
                t("interface.screens.optimization_engineering.SkillOptimizationScreen.compose.001"),
                id="pe-subtitle",
                markup=False,
            )
            yield Static(
                t(
                    "extra4.interface.screens.optimization_engineering.SkillOptimizationScreen.compose.001"
                ),
                id="pe-status",
                markup=False,
            )
            yield ListView(id="pe-sessions")
            yield Static(
                t(
                    "extra4.interface.screens.optimization_engineering.SkillOptimizationScreen.compose.002"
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
        try:
            summaries, total = await self._app_context.optimizer_service.list_imports()
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._summaries = summaries
        status = (
            t("extra.interface.screens.optimization_engineering.SkillOptimizationScreen._load.001")
            if total == 0
            else t("screen.optimization.import_count", p1=total)
        )
        self.query_one("#pe-status", Static).update(status)
        list_view = self.query_one("#pe-sessions", ListView)
        await list_view.clear()
        for index, summary in enumerate(summaries):
            await list_view.append(
                ListItem(
                    Label(
                        t(
                            "screen.optimization.import_item",
                            p1=summary.status,
                            p2=summary.skill_id,
                            p3=summary.source_label,
                            p4=summary.file_count,
                        ),
                        markup=False,
                    ),
                    id=f"optimizer-{index}",
                )
            )
        if summaries:
            list_view.index = 0
        self.ready.set()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._summaries):
            return
        from pse.interface.screens.optimization_workspace import (
            OptimizationWorkspaceScreen,
        )

        self.app.push_screen(
            OptimizationWorkspaceScreen(self._app_context, self._summaries[index].session_id)
        )

    def action_import_skill(self) -> None:
        self.app.push_screen(ImportSkillScreen(self._app_context))

    def action_refresh(self) -> None:
        self._start(self._load())

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        self.run_worker(coroutine, exclusive=True, exit_on_error=False)

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class ImportSkillScreen(Screen[None]):
    """Preview an import report before persisting the copy."""

    BINDINGS = [
        Binding("ctrl+i", "preview", "binding.preview", priority=True),
        Binding("ctrl+s", "import_skill", "binding.import", priority=True),
    ]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._scanned: ScannedSkill | None = None
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="new-interview-panel"):
            yield Static(t("screen.optimization.import_title"), id="pe-title", markup=False)
            yield Static(
                t(
                    "interface.screens.optimization_engineering.ImportSkillScreen.compose.001",
                    p1=_optimizer_provider_label(self._app_context),
                ),
                id="new-provider",
                markup=False,
            )
            yield Static(
                t("extra.interface.screens.optimization_engineering.ImportSkillScreen.compose.001"),
                classes="field-label",
                markup=False,
            )
            yield Input(
                placeholder=t("screen.optimization.import_placeholder"),
                id="import-path",
            )
            yield Static(
                t("interface.screens.optimization_engineering.ImportSkillScreen.compose.002"),
                classes="field-label",
                markup=False,
            )
            yield Input(
                placeholder=t(
                    "extra3.interface.screens.optimization_engineering.ImportSkillScreen.compose.001"
                ),
                id="knowledge-package",
            )
            yield Static(
                t(
                    "extra3.interface.screens.optimization_engineering.ImportSkillScreen.compose.002"
                ),
                id="new-status",
                markup=False,
            )
            with VerticalScroll(id="settings-scroll"):
                yield Static("", id="import-report", markup=False)
            yield LoadingIndicator(id="new-activity")
            yield Static(
                t("hint.ctrl_i_preview_ctrl_s_import_esc_back"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#new-activity", LoadingIndicator).display = False
        self.query_one("#import-path", Input).focus()
        self.ready.set()

    def _path(self) -> Path:
        raw = self.query_one("#import-path", Input).value.strip()
        if not raw:
            raise ValueError(
                t("interface.screens.optimization_engineering.ImportSkillScreen._path.001")
            )
        return Path(raw).expanduser()

    async def _preview(self) -> None:
        self._set_busy(
            True, t("interface.screens.optimization_engineering.ImportSkillScreen._preview.001")
        )
        try:
            self._scanned = await self._app_context.optimizer_service.inspect_skill(self._path())
        except Exception as error:
            self._report(error)
        else:
            self._render_report(self._scanned)
            self.query_one("#new-status", Static).update(
                t(
                    "extra3.interface.screens.optimization_engineering.ImportSkillScreen._preview.001"
                )
            )
        finally:
            self._set_busy(False)

    async def _import(self) -> None:
        if self._scanned is None:
            await self._preview()
            if self._scanned is None:
                return
        self._set_busy(
            True,
            t("extra.interface.screens.optimization_engineering.ImportSkillScreen._import.001"),
        )
        try:
            result = await self._app_context.optimizer_service.import_skill(self._path())
        except Exception as error:
            self._report(error)
        else:
            from pse.interface.screens.optimization_workspace import (
                OptimizationWorkspaceScreen,
            )

            package_raw = self.query_one("#knowledge-package", Input).value.strip()
            if package_raw:
                try:
                    package_id = UUID(package_raw)
                    await self._app_context.knowledge_service.attach_to_session(
                        result.session_id, package_id
                    )
                    await self._app_context.knowledge_service.record_artifact_usage(
                        package_id, result.artifact_id, kind="skill"
                    )
                except Exception as error:
                    self._report(error)
            self.app.switch_screen(
                OptimizationWorkspaceScreen(self._app_context, result.session_id)
            )
        finally:
            self._set_busy(False)

    def _render_report(self, scanned: ScannedSkill) -> None:
        report = scanned.report
        lines = [
            f"Formato: {report.format}",
            f"ID: {report.skill_id}",
            t(
                "extra5.interface.screens.optimization_engineering.ImportSkillScreen._render_report.001",
                p1=report.name,
            ),
            t(
                "interface.screens.optimization_engineering.ImportSkillScreen._render_report.001",
                p1=report.description
                or t(
                    "extra3.interface.screens.optimization_engineering.ImportSkillScreen._render_report.001"
                ),
            ),
            t(
                "extra5.interface.screens.optimization_engineering.ImportSkillScreen._render_report.002",
                p1=len(report.accepted_files),
            ),
            t(
                "extra5.interface.screens.optimization_engineering.ImportSkillScreen._render_report.003",
                p1=len(report.skipped_files),
            ),
            t(
                "extra5.interface.screens.optimization_engineering.ImportSkillScreen._render_report.004",
                p1=report.total_bytes,
            ),
        ]
        if report.duplicate_of_session_id is not None:
            lines.append(
                t("interface.screens.optimization_engineering.ImportSkillScreen._render_report.002")
            )
        if report.changed_from_session_id is not None:
            lines.append(
                t("interface.screens.optimization_engineering.ImportSkillScreen._render_report.003")
            )
        for item in report.skipped_files:
            lines.append(t("status.omitted_item", p1=item.path, p2=item.reason))
        for warning in report.warnings:
            lines.append(t("cli.warning.prefix", p1=warning))
        for warning in report.secret_warnings:
            lines.append(t("status.security_prefix", p1=warning))
        self.query_one("#import-report", Static).update("\n".join(lines))

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self.query_one("#new-activity", LoadingIndicator).display = busy
        if message:
            self.query_one("#new-status", Static).update(message)

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(coroutine, exclusive=True, exit_on_error=False)

    def action_preview(self) -> None:
        self._start(self._preview())

    def action_import_skill(self) -> None:
        self._start(self._import())

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)
