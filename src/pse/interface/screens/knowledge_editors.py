"""Editors, history, import, policy and proposal screens for knowledge."""

from __future__ import annotations

import asyncio
import json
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
    Static,
    TextArea,
)
from textual.worker import Worker

from pse.application.knowledge.security import redact_knowledge
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.knowledge import (
    KnowledgeContextPolicy,
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeEntryVersion,
    KnowledgeImportReport,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProposal,
)
from pse.interface.localized import LocalizedScreen as Screen


class KnowledgeEntryEditorScreen(Screen[None]):
    BINDINGS = [Binding("ctrl+s", "save", "binding.save", priority=True)]

    def __init__(
        self, context: ApplicationContext, project_id: UUID, entry_id: UUID | None = None
    ) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id
        self._entry_id = entry_id
        self._entry: KnowledgeEntry | None = None
        self._content = ""
        self._raw_content = ""
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id="new-interview-panel"):
            yield Static(
                t(
                    "extra3.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.001"
                )
                if self._entry_id
                else t(
                    "extra4.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.001"
                ),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t("interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.001"),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-stable-key")
            yield Static(
                t("interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.002"),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-title")
            yield Static(
                t("screen.knowledge.editor_type_label"), classes="field-label", markup=False
            )
            yield Input(id="knowledge-type", value="objective")
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.002"
                ),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-state", value="inferred")
            yield Static(
                t(
                    "extra3.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.002"
                ),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-tags")
            yield Static(
                t("screen.knowledge.editor_content_label"), classes="field-label", markup=False
            )
            yield TextArea(id="knowledge-content", soft_wrap=True)
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen.compose.003"
                ),
                classes="field-label",
                markup=False,
            )
            yield TextArea(id="knowledge-details", text="{}")
            yield Static(t("hint.ctrl_s_save_esc_back"), id="new-status", markup=False)
        yield Footer()

    async def on_mount(self) -> None:
        if self._entry_id is not None:
            try:
                entry = await self._app_context.knowledge_service.get_entry(self._entry_id)
                content = await self._app_context.knowledge_service.entry_content(entry)
            except Exception as error:
                self._report(error)
                self.ready.set()
                return
            self._entry = entry
            self._raw_content = content
            self._content = redact_knowledge(content)
            self.query_one("#knowledge-stable-key", Input).value = entry.stable_key
            self.query_one("#knowledge-title", Input).value = entry.title
            self.query_one("#knowledge-type", Input).value = entry.type_key
            self.query_one("#knowledge-state", Input).value = entry.state.value
            self.query_one("#knowledge-tags", Input).value = ", ".join(entry.tags)
            self.query_one("#knowledge-content", TextArea).text = self._content
            self.query_one("#knowledge-details", TextArea).text = json.dumps(
                entry.details, ensure_ascii=False, indent=2
            )
        self.query_one("#knowledge-content", TextArea).focus()
        self.ready.set()

    def action_save(self) -> None:
        # exclusive=True cancels a previous save: the latest content wins.
        self._worker = self.run_worker(self._save(), exclusive=True, exit_on_error=False)

    async def _save(self) -> None:
        try:
            title = self.query_one("#knowledge-title", Input).value.strip()
            stable_key = self.query_one("#knowledge-stable-key", Input).value.strip()
            type_key = self.query_one("#knowledge-type", Input).value.strip()
            state = KnowledgeEntryState(self.query_one("#knowledge-state", Input).value.strip())
            tags = tuple(
                item.strip()
                for item in self.query_one("#knowledge-tags", Input).value.split(",")
                if item.strip()
            )
            content = self.query_one("#knowledge-content", TextArea).text
            if (
                self._entry is not None
                and self._raw_content
                and content == redact_knowledge(self._raw_content)
            ):
                content = self._raw_content
            details_raw = self.query_one("#knowledge-details", TextArea).text.strip() or "{}"
            details = json.loads(details_raw)
            if not isinstance(details, dict):
                raise ValueError("details must be an object")
            metadata = KnowledgeMetadata(
                type_key=type_key,
                title=title,
                tags=tags,
                state=state,
                origin=(self._entry.origin if self._entry is not None else KnowledgeOrigin.USER),
                source_ref=self._entry.source_ref if self._entry is not None else "",
                source_hash=self._entry.source_hash if self._entry is not None else None,
                details={str(key): str(value) for key, value in details.items()},
            )
            if self._entry is None:
                await self._app_context.knowledge_service.create_entry(
                    self._project_id,
                    stable_key=stable_key or "entry",
                    metadata=metadata,
                    content=content,
                    confirm_state=state is KnowledgeEntryState.CONFIRMED,
                )
            else:
                await self._app_context.knowledge_service.update_entry(
                    self._entry.id,
                    metadata=metadata,
                    content=content,
                    confirm_state=state is KnowledgeEntryState.CONFIRMED,
                )
        except Exception as error:
            self.query_one("#new-status", Static).update(
                t(
                    "extra.interface.screens.knowledge_editors.KnowledgeEntryEditorScreen._save.001",
                    p1=type(error).__name__,
                    p2=error,
                )
            )
        else:
            self.app.pop_screen()

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class KnowledgeHistoryScreen(Screen[None]):
    BINDINGS = [
        Binding("d", "diff", "binding.diff", priority=True),
        Binding("r", "revert", "binding.revert", priority=True),
    ]

    def __init__(self, context: ApplicationContext, project_id: UUID, entry_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id
        self._entry_id = entry_id
        self._versions: tuple[KnowledgeEntryVersion, ...] = ()
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgeHistoryScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.knowledge_editors.KnowledgeHistoryScreen.compose.001"),
                id="pe-status",
                markup=False,
            )
            yield ListView(id="knowledge-versions")
            with VerticalScroll(id="knowledge-history-scroll"):
                yield Static("", id="knowledge-history-detail", markup=False)
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgeHistoryScreen.compose.002"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        try:
            self._versions = await self._app_context.knowledge_service.entry_versions(
                self._entry_id
            )
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        list_view = self.query_one("#knowledge-versions", ListView)
        await list_view.clear()
        for index, version in enumerate(self._versions):
            await list_view.append(
                ListItem(
                    Label(
                        f"v{version.version} · artefacto v{version.artifact_version} · "
                        f"{version.state.value} · {version.title}",
                        markup=False,
                    ),
                    id=f"version-{index}",
                )
            )
        if self._versions:
            list_view.index = 0
        self.query_one("#pe-status", Static).update(
            t(
                "interface.screens.knowledge_editors.KnowledgeHistoryScreen.on_mount.001",
                p1=len(self._versions),
            )
        )
        self.ready.set()

    def _selected(self) -> KnowledgeEntryVersion | None:
        index = self.query_one("#knowledge-versions", ListView).index
        if index is None or index < 0 or index >= len(self._versions):
            return None
        return self._versions[index]

    def action_diff(self) -> None:
        version = self._selected()
        if version is None:
            return
        previous = next((item for item in self._versions if item.version < version.version), None)
        self.run_worker(
            self._show_diff(previous.version if previous else version.version, version.version),
            exclusive=True,
            exit_on_error=False,
        )

    async def _show_diff(self, before: int, after: int) -> None:
        try:
            diff = await self._app_context.knowledge_service.diff_versions(
                self._entry_id, before, after
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-history-detail", Static).update(
                redact_knowledge(diff)[:60_000]
                or t(
                    "extra3.interface.screens.knowledge_editors.KnowledgeHistoryScreen._show_diff.001"
                )
            )

    def action_revert(self) -> None:
        version = self._selected()
        if version is None:
            return
        self.run_worker(self._revert(version.version), exclusive=True, exit_on_error=False)

    async def _revert(self, version: int) -> None:
        try:
            await self._app_context.knowledge_service.revert_entry(self._entry_id, version)
        except Exception as error:
            self._report(error)
        else:
            await self.on_mount()

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class KnowledgeImportScreen(Screen[None]):
    BINDINGS = [
        Binding("f8", "preview", "binding.preview", priority=True),
        Binding("f9", "import", "binding.import", priority=True),
    ]

    def __init__(self, context: ApplicationContext, project_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static(
                t("interface.screens.knowledge_editors.KnowledgeImportScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgeImportScreen.compose.001"),
                classes="field-label",
                markup=False,
            )
            yield Input(id="knowledge-import-path")
            yield Static(t("hint.f8_preview_f9_import_esc_back"), id="key-hints", markup=False)
            with VerticalScroll(id="knowledge-import-scroll"):
                yield Static("", id="knowledge-import-report", markup=False)
        yield Footer()

    def _path(self) -> str:
        return self.query_one("#knowledge-import-path", Input).value.strip()

    def action_preview(self) -> None:
        path = self._path()
        if not path:
            return
        self.run_worker(self._preview(path), exclusive=True, exit_on_error=False)

    async def _preview(self, path: str) -> None:
        try:
            report = await self._app_context.knowledge_service.preview_documents(
                self._project_id, path
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-import-report", Static).update(self._report_text(report))

    def action_import(self) -> None:
        path = self._path()
        if not path:
            return
        self.run_worker(self._import(path), exclusive=True, exit_on_error=False)

    async def _import(self, path: str) -> None:
        try:
            report = await self._app_context.knowledge_service.import_documents(
                self._project_id, path
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#knowledge-import-report", Static).update(self._report_text(report))

    def _report_text(self, report: KnowledgeImportReport) -> str:
        lines = [
            t(
                "extra5.interface.screens.knowledge_editors.KnowledgeImportScreen._report_text.001",
                p1=len(report.accepted),
                p2=len(report.skipped),
            )
        ]
        for item in report.accepted:
            lines.append(f"OK {item.label} ({item.size_bytes} bytes)")
        for item in report.skipped:
            lines.append(t("status.omitted_item", p1=item.label, p2=item.reason))
        for warning in report.warnings:
            lines.append(t("cli.warning.prefix", p1=warning))
        return "\n".join(lines)

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class KnowledgePolicyScreen(Screen[None]):
    BINDINGS = [Binding("ctrl+s", "save", "binding.save", priority=True)]

    def __init__(self, context: ApplicationContext, project_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static(
                t("interface.screens.knowledge_editors.KnowledgePolicyScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgePolicyScreen.compose.001"),
                classes="field-label",
            )
            yield Input(id="knowledge-policy-types")
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgePolicyScreen.compose.002"),
                classes="field-label",
            )
            yield Input(id="knowledge-policy-chars")
            yield Static(
                t("extra3.interface.screens.knowledge_editors.KnowledgePolicyScreen.compose.003"),
                classes="field-label",
            )
            yield Input(id="knowledge-policy-tokens")
            yield Static(
                t("interface.screens.knowledge_editors.KnowledgePolicyScreen.compose.002"),
                classes="field-label",
            )
            yield Input(id="knowledge-policy-never")
            yield Static(t("hint.ctrl_s_save_esc_back"), id="new-status", markup=False)
        yield Footer()

    async def on_mount(self) -> None:
        profile = await self._app_context.knowledge_service.profile(self._project_id)
        policy = profile.policy
        self.query_one("#knowledge-policy-types", Input).value = ", ".join(policy.allowed_types)
        self.query_one("#knowledge-policy-chars", Input).value = str(policy.budget_chars)
        self.query_one("#knowledge-policy-tokens", Input).value = str(policy.budget_tokens)
        self.query_one("#knowledge-policy-never", Input).value = "s" if policy.never_send else "n"

    def action_save(self) -> None:
        self.run_worker(self._save(), exclusive=True, exit_on_error=False)

    async def _save(self) -> None:
        try:
            types = tuple(
                item.strip()
                for item in self.query_one("#knowledge-policy-types", Input).value.split(",")
                if item.strip()
            )
            policy = KnowledgeContextPolicy(
                allowed_types=types,
                budget_chars=int(self.query_one("#knowledge-policy-chars", Input).value),
                budget_tokens=int(self.query_one("#knowledge-policy-tokens", Input).value),
                never_send=self.query_one("#knowledge-policy-never", Input).value.strip().casefold()
                in {
                    "s",
                    "si",
                    t("interface.screens.knowledge_editors.KnowledgePolicyScreen._save.001"),
                    "yes",
                    "y",
                },
            )
            await self._app_context.knowledge_service.update_policy(self._project_id, policy)
        except Exception as error:
            self.query_one("#new-status", Static).update(
                t(
                    "extra.interface.screens.knowledge_editors.KnowledgePolicyScreen._save.001",
                    p1=type(error).__name__,
                )
            )
        else:
            self.app.pop_screen()


class KnowledgeProposalsScreen(Screen[None]):
    BINDINGS = [
        Binding("a", "accept", "binding.accept", priority=True),
        Binding("d", "reject", "binding.reject", priority=True),
    ]

    def __init__(self, context: ApplicationContext, project_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id
        self._proposals: list[KnowledgeProposal] = []
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static(
                t(
                    "extra3.interface.screens.knowledge_editors.KnowledgeProposalsScreen.compose.001"
                ),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t(
                    "extra4.interface.screens.knowledge_editors.KnowledgeProposalsScreen.compose.001"
                ),
                id="pe-status",
                markup=False,
            )
            yield ListView(id="knowledge-proposals")
            with VerticalScroll(id="knowledge-proposal-scroll"):
                yield Static("", id="knowledge-proposal-detail", markup=False)
            yield Static(
                t("hint.navigate_accept_reject_esc_back"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        try:
            self._proposals = list(
                await self._app_context.knowledge_service.list_proposals(self._project_id)
            )
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        list_view = self.query_one("#knowledge-proposals", ListView)
        await list_view.clear()
        for index, proposal in enumerate(self._proposals):
            await list_view.append(
                ListItem(
                    Label(
                        f"{proposal.kind.value} · {proposal.type_key} · "
                        f"{proposal.status.value} · {proposal.title}",
                        markup=False,
                    ),
                    id=f"proposal-{index}",
                )
            )
        if self._proposals:
            list_view.index = 0
        self.query_one("#pe-status", Static).update(
            t(
                "extra5.interface.screens.knowledge_editors.KnowledgeProposalsScreen.on_mount.001",
                p1=len(self._proposals),
            )
        )
        self.ready.set()

    def _selected(self) -> KnowledgeProposal | None:
        index = self.query_one("#knowledge-proposals", ListView).index
        if index is None or index < 0 or index >= len(self._proposals):
            return None
        return self._proposals[index]

    def action_accept(self) -> None:
        proposal = self._selected()
        if proposal is None:
            return
        self.run_worker(self._decide(proposal.id, True), exclusive=True, exit_on_error=False)

    def action_reject(self) -> None:
        proposal = self._selected()
        if proposal is None:
            return
        self.run_worker(self._decide(proposal.id, False), exclusive=True, exit_on_error=False)

    async def _decide(self, proposal_id: UUID, accept: bool) -> None:
        try:
            await self._app_context.knowledge_service.decide_proposal(
                proposal_id, accept=accept, confirm=True
            )
        except Exception as error:
            self._report(error)
        else:
            await self.on_mount()

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


__all__ = [
    "KnowledgeEntryEditorScreen",
    "KnowledgeHistoryScreen",
    "KnowledgeImportScreen",
    "KnowledgePolicyScreen",
    "KnowledgeProposalsScreen",
]
