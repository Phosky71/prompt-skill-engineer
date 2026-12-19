"""Project Knowledge workspace: entries, search, actions and status."""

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

from pse.application.knowledge.ports import KnowledgeEntryFilters
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.knowledge import KnowledgeEntry
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin


class KnowledgeWorkspaceScreen(ResumeReloadMixin, Screen[None]):
    BINDINGS = [
        Binding("n", "new_entry", "binding.new_entry", priority=True),
        Binding("e", "edit_entry", "binding.edit", priority=True),
        Binding("d", "delete_entry", "binding.delete", priority=True),
        Binding("a", "archive_entry", "binding.archive", priority=True),
        Binding("i", "import", "binding.import_documents", priority=True),
        Binding("h", "history", "binding.history", priority=True),
        Binding("p", "context", "binding.context_package", priority=True),
        Binding("ctrl+a", "analyze", "binding.analyze", priority=True),
        Binding("f", "freshness", "binding.review_freshness", priority=True),
        Binding("x", "export", "binding.export", priority=True),
        Binding("s", "sends", "binding.sends", priority=True),
        Binding("o", "policy", "binding.policy", priority=True),
        Binding("g", "proposals", "binding.proposals", priority=True),
        Binding("ctrl+r", "refresh", "binding.refresh", priority=True),
    ]

    def __init__(self, context: ApplicationContext, project_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id
        self._entries: tuple[KnowledgeEntry, ...] = ()
        self._workspace: object | None = None
        self._delete_armed = False
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    @property
    def project_id(self) -> UUID:
        return self._project_id

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Project Knowledge", id="prompt-workspace-title", markup=False)
            yield Static(
                t(
                    "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.001",
                    p1=self._app_context.settings.ai_provider,
                ),
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.001"
                ),
                id="prompt-workspace-status",
                markup=False,
            )
            yield Input(
                placeholder=t(
                    "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.002"
                ),
                id="knowledge-query",
            )
            yield Input(
                placeholder=t(
                    "extra3.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.001"
                ),
                id="knowledge-type",
            )
            yield Input(
                placeholder=t(
                    "extra3.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.002"
                ),
                id="knowledge-state",
            )
            yield ListView(id="knowledge-entries")
            with VerticalScroll(id="knowledge-detail-scroll"):
                yield Static("", id="knowledge-detail", markup=False)
            yield Input(
                placeholder=t(
                    "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.003"
                ),
                id="export-path",
            )
            yield LoadingIndicator(id="knowledge-activity")
            yield Static(
                t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.compose.004"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#knowledge-activity", LoadingIndicator).display = False
        await self._load()
        self.query_one("#knowledge-entries", ListView).focus()

    async def on_screen_resume(self) -> None:
        if self._consume_resume_reload():
            await self._load()

    async def _load(self) -> None:
        try:
            summary = await self._app_context.knowledge_service.project_summary(self._project_id)
            workspace = await self._app_context.knowledge_service.workspace(self._project_id)
            query = self.query_one("#knowledge-query", Input).value.strip()
            type_key = self.query_one("#knowledge-type", Input).value.strip() or None
            state = self.query_one("#knowledge-state", Input).value.strip() or None
            filters = KnowledgeEntryFilters(type_key=type_key, state=state)
            if query:
                page = await self._app_context.knowledge_service.search(
                    self._project_id, query, filters=filters, limit=200
                )
            else:
                page = await self._app_context.knowledge_service.list_entries(
                    self._project_id, filters=filters, limit=200
                )
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._workspace = workspace
        self._entries = page.items
        policy_label = (
            t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.002")
            if summary.profile.policy.never_send
            else t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.003")
        )
        self.query_one("#prompt-workspace-status", Static).update(
            t(
                "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.001",
                p1=summary.project.name,
                p2=page.total,
                p3=policy_label,
            )
        )
        list_view = self.query_one("#knowledge-entries", ListView)
        await list_view.clear()
        for index, entry in enumerate(self._entries):
            await list_view.append(
                ListItem(
                    Label(
                        f"{entry.stable_key} · {entry.type_key} · {entry.state.value} · "
                        f"{entry.freshness.value} · {entry.title}",
                        markup=False,
                    ),
                    id=f"knowledge-{index}",
                )
            )
        if self._entries:
            list_view.index = 0
        detail_lines = [
            summary.project.description
            or t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.004"),
            "",
            t(
                "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.005",
                p1=", ".join(summary.profile.policy.allowed_types),
            ),
            t(
                "extra5.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.001",
                p1=summary.profile.policy.budget_chars,
                p2=summary.profile.policy.budget_tokens,
            ),
        ]
        if workspace.latest_analysis is not None:
            analysis = workspace.latest_analysis
            detail_lines.extend(
                [
                    "",
                    t(
                        "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.006",
                        p1=analysis.score,
                    ),
                ]
            )
            for finding in analysis.findings[:20]:
                detail_lines.append(
                    f"[{finding.severity.value}] {finding.category.value} · {finding.justification}"
                )
        if workspace.proposals:
            detail_lines.append(
                t(
                    "extra5.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._load.002",
                    p1=len(workspace.proposals),
                )
            )
        self.query_one("#knowledge-detail", Static).update("\n".join(detail_lines))
        self.ready.set()

    def _selected(self) -> KnowledgeEntry | None:
        index = self.query_one("#knowledge-entries", ListView).index
        if index is None or index < 0 or index >= len(self._entries):
            # During a reload the ListView is briefly empty; keep the first
            # entry actionable instead of silently dropping keyboard actions.
            return self._entries[0] if self._entries else None
        return self._entries[index]

    def _set_busy(self, busy: bool) -> None:
        self.query_one("#knowledge-activity", LoadingIndicator).display = busy
        if busy:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra4.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._set_busy.001"
                )
            )

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(coroutine, exclusive=True, exit_on_error=False)

    def action_new_entry(self) -> None:
        from pse.interface.screens.knowledge_editors import KnowledgeEntryEditorScreen

        self.app.push_screen(KnowledgeEntryEditorScreen(self._app_context, self._project_id))

    def action_edit_entry(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        from pse.interface.screens.knowledge_editors import KnowledgeEntryEditorScreen

        self.app.push_screen(
            KnowledgeEntryEditorScreen(self._app_context, self._project_id, entry.id)
        )

    def action_delete_entry(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        if not self._delete_armed:
            self._delete_armed = True
            self.query_one("#knowledge-detail", Static).update(
                t(
                    "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen.action_delete_entry.001"
                )
            )
            return
        self._delete_armed = False
        self._start(self._delete(entry.id))

    async def _delete(self, entry_id: UUID) -> None:
        self._set_busy(True)
        try:
            await self._app_context.knowledge_service.delete_entry(entry_id, confirm=True)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
        finally:
            self._set_busy(False)

    def action_archive_entry(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        self._start(self._archive(entry.id))

    async def _archive(self, entry_id: UUID) -> None:
        self._set_busy(True)
        try:
            await self._app_context.knowledge_service.archive_entry(entry_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
        finally:
            self._set_busy(False)

    def action_import(self) -> None:
        from pse.interface.screens.knowledge_editors import KnowledgeImportScreen

        self.app.push_screen(KnowledgeImportScreen(self._app_context, self._project_id))

    def action_history(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        from pse.interface.screens.knowledge_editors import KnowledgeHistoryScreen

        self.app.push_screen(KnowledgeHistoryScreen(self._app_context, self._project_id, entry.id))

    def action_context(self) -> None:
        from pse.interface.screens.knowledge_context import KnowledgeContextScreen

        self.app.push_screen(KnowledgeContextScreen(self._app_context, self._project_id))

    def action_analyze(self) -> None:
        self._start(self._analyze())

    async def _analyze(self) -> None:
        self._set_busy(True)
        try:
            analysis = await self._app_context.knowledge_service.analyze(self._project_id)
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-detail", Static).update(
                t(
                    "interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._analyze.001",
                    p1=analysis.score,
                    p2=len(analysis.findings),
                )
            )
        finally:
            self._set_busy(False)

    def action_freshness(self) -> None:
        self._start(self._freshness())

    async def _freshness(self) -> None:
        self._set_busy(True)
        try:
            changed = await self._app_context.knowledge_service.check_freshness(self._project_id)
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-detail", Static).update(
                t(
                    "extra3.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._freshness.001",
                    p1=len(changed),
                )
            )
            await self._load()
        finally:
            self._set_busy(False)

    def action_export(self) -> None:
        raw = self.query_one("#export-path", Input).value.strip()
        target = (
            Path(raw)
            if raw
            else self._app_context.settings.data_dir
            / "knowledge-exports"
            / str(self._project_id)[:8]
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        self._start(self._export(target))

    async def _export(self, target: Path) -> None:
        self._set_busy(True)
        try:
            result = await self._app_context.knowledge_service.export_project(
                self._project_id, target, overwrite=True
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-detail", Static).update(
                t(
                    "extra5.interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._export.001",
                    p1=result.entries_exported,
                    p2=result.destination,
                )
            )
        finally:
            self._set_busy(False)

    def action_sends(self) -> None:
        self._start(self._sends())

    async def _sends(self) -> None:
        try:
            page = await self._app_context.knowledge_service.send_logs(self._project_id)
        except Exception as error:
            self._report(error)
            return
        lines = [t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._sends.001")]
        for log in page.items:
            line = (
                f"{log.created_at.strftime('%Y-%m-%d %H:%M')} · {log.provider}/{log.model} · "
                f"{log.purpose} · {log.content_chars} chars · {log.status.value} · "
                f"hash {log.package_hash[:12]}"
            )
            if log.source_scan_hash:
                line += f" · scan {log.source_scan_hash[:12]}"
            lines.append(line)
        if not page.items:
            lines.append(
                t("interface.screens.knowledge_workspace.KnowledgeWorkspaceScreen._sends.002")
            )
        self.query_one("#knowledge-detail", Static).update("\n".join(lines))

    def action_policy(self) -> None:
        from pse.interface.screens.knowledge_editors import KnowledgePolicyScreen

        self.app.push_screen(KnowledgePolicyScreen(self._app_context, self._project_id))

    def action_proposals(self) -> None:
        from pse.interface.screens.knowledge_editors import KnowledgeProposalsScreen

        self.app.push_screen(KnowledgeProposalsScreen(self._app_context, self._project_id))

    def action_refresh(self) -> None:
        self._start(self._load())

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


__all__ = ["KnowledgeWorkspaceScreen"]
