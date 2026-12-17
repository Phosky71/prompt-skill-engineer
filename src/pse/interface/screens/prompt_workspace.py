"""Prompt generation, review, optimization and export workspace."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from pathlib import Path
from uuid import UUID

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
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

from pse.application.prompt_generation.models import PromptWorkspace
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.prompt import PromptProposal
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.workspace_common import (
    diff_text,
    proposal_label,
    review_text,
)

logger = logging.getLogger(__name__)


def _workspace_status(workspace: PromptWorkspace) -> str:
    if workspace.external_edit:
        return t("interface.screens.prompt_workspace._workspace_status.001")
    if workspace.generation is None:
        return t("interface.screens.prompt_workspace._workspace_status.002")
    generation = workspace.generation
    return t(
        "interface.screens.prompt_workspace._workspace_status.003",
        p1=generation.status.value,
        p2=generation.artifact_version or "-",
        p3=generation.provider or "-",
        p4=generation.model or "-",
    )


class PromptWorkspaceScreen(ResumeReloadMixin, Screen[None]):
    """Post-interview prompt workflow with review, proposals and export."""

    BINDINGS = [
        Binding("g", "generate", "binding.generate", priority=True),
        Binding("v", "review", "binding.review_ai", priority=True),
        Binding("o", "propose", "binding.proposals", priority=True),
        Binding("a", "accept", "binding.accept", priority=True),
        Binding("d", "reject", "binding.reject", priority=True),
        Binding("ctrl+a", "accept_all", "binding.accept_all", priority=True),
        Binding("ctrl+d", "reject_all", "binding.reject_all", priority=True),
        Binding("ctrl+s", "apply", "binding.apply", priority=True),
        Binding("ctrl+x", "cancel", "binding.cancel", priority=True),
        Binding("e", "export", "binding.export", priority=True),
        Binding("m", "adopt", "binding.adopt_edit", priority=True),
        Binding("h", "history", "binding.history", priority=True),
    ]

    def __init__(self, context: ApplicationContext, session_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._session_id = session_id
        self._workspace: PromptWorkspace | None = None
        self._proposals: tuple[PromptProposal, ...] = ()
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Prompt Architect", id="prompt-workspace-title", markup=False)
            yield Static(
                t(
                    "extra5.interface.screens.prompt_workspace.PromptWorkspaceScreen.compose.001",
                    p1=self._app_context.settings.ai_provider,
                    p2=self._app_context.settings.ai_model,
                ),
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.prompt_workspace.PromptWorkspaceScreen.compose.001"),
                id="prompt-workspace-status",
                markup=False,
            )
            with Horizontal(id="prompt-workspace-layout"):
                with VerticalScroll(id="prompt-view-scroll"):
                    yield Static("", id="prompt-view", markup=False)
                with VerticalScroll(id="review-view-scroll"):
                    yield Static("", id="review-view", markup=False)
            with Horizontal(id="proposal-diff-layout"):
                with VerticalScroll(id="proposal-original-scroll"):
                    yield Static("Original", id="proposal-original", markup=False)
                with VerticalScroll(id="proposal-proposed-scroll"):
                    yield Static(
                        t("screen.diff.proposed_title"), id="proposal-proposed", markup=False
                    )
            yield ListView(id="proposal-list")
            with VerticalScroll(id="proposal-diff-scroll"):
                yield Static("", id="proposal-diff", markup=False)
            yield Input(
                placeholder=t(
                    "interface.screens.prompt_workspace.PromptWorkspaceScreen.compose.001"
                ),
                id="export-path",
            )
            yield LoadingIndicator(id="prompt-activity")
            yield Static(
                t("interface.screens.prompt_workspace.PromptWorkspaceScreen.compose.002"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#prompt-activity", LoadingIndicator).display = False
        self.query_one("#proposal-list", ListView).focus()
        await self._load()

    async def on_screen_resume(self) -> None:
        if self._consume_resume_reload():
            await self._load()

    async def _load(self) -> None:
        try:
            workspace = await self._app_context.prompt_service.workspace(self._session_id)
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._workspace = workspace
        self._proposals = workspace.proposals
        prompt_text = workspace.content or t(
            "interface.screens.prompt_workspace.PromptWorkspaceScreen._load.001"
        )
        self.query_one("#prompt-view", Static).update(prompt_text)
        findings = workspace.review.findings if workspace.review is not None else ()
        self.query_one("#review-view", Static).update(
            review_text(
                findings,
                empty_message=t(
                    "interface.screens.prompt_workspace.PromptWorkspaceScreen._load.002"
                ),
            )
        )
        self.query_one("#prompt-workspace-status", Static).update(_workspace_status(workspace))
        list_view = self.query_one("#proposal-list", ListView)
        await list_view.clear()
        for index, proposal in enumerate(self._proposals):
            await list_view.append(
                ListItem(Label(proposal_label(proposal), markup=False), id=f"proposal-{index}")
            )
        if self._proposals:
            list_view.index = 0
        self._show_proposal(None)
        self.ready.set()

    def _show_proposal(self, proposal: PromptProposal | None) -> None:
        self.query_one("#proposal-original", Static).update(
            proposal.original_text
            if proposal
            else t(
                "extra4.interface.screens.prompt_workspace.PromptWorkspaceScreen._show_proposal.001"
            )
        )
        self.query_one("#proposal-proposed", Static).update(
            proposal.proposed_text if proposal else ""
        )
        self.query_one("#proposal-diff", Static).update(diff_text(proposal))

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._proposals):
            self._show_proposal(None)
            return
        self._show_proposal(self._proposals[index])

    def _selected_proposal(self) -> PromptProposal | None:
        index = self.query_one("#proposal-list", ListView).index
        if index is None or index < 0 or index >= len(self._proposals):
            return None
        return self._proposals[index]

    def _set_busy(self, busy: bool) -> None:
        self.query_one("#prompt-activity", LoadingIndicator).display = busy
        if busy:
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra3.interface.screens.prompt_workspace.PromptWorkspaceScreen._set_busy.001")
            )

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(
            coroutine,
            exclusive=True,
            exit_on_error=False,
            name="prompt-worker",
        )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)

    async def _generate(self) -> None:
        self._set_busy(True)
        try:
            await self._app_context.prompt_service.generate(self._session_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            await self._record_context_usage()
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra3.interface.screens.prompt_workspace.PromptWorkspaceScreen._generate.001")
            )
        finally:
            self._set_busy(False)

    async def _record_context_usage(self) -> None:
        if self._workspace is None or self._workspace.generation is None:
            return
        artifact_id = self._workspace.generation.artifact_id
        if artifact_id is None:
            return
        try:
            await self._app_context.knowledge_service.record_session_artifact(
                self._session_id, artifact_id, kind="prompt"
            )
        except Exception as error:
            logger.warning("Could not record knowledge usage: %s", type(error).__name__)

    async def _review(self) -> None:
        if self._workspace is None or self._workspace.generation is None:
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.prompt_workspace.PromptWorkspaceScreen._review.001")
            )
            return
        self._set_busy(True)
        try:
            await self._app_context.prompt_service.review(self._workspace.generation.id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.prompt_workspace.PromptWorkspaceScreen._review.002")
            )
        finally:
            self._set_busy(False)

    async def _propose(self) -> None:
        if self._workspace is None or self._workspace.review is None:
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.prompt_workspace.PromptWorkspaceScreen._propose.001")
            )
            return
        self._set_busy(True)
        try:
            created = await self._app_context.prompt_service.create_proposals(
                self._workspace.review.id
            )
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra5.interface.screens.prompt_workspace.PromptWorkspaceScreen._propose.001",
                    p1=len(created),
                )
            )
        finally:
            self._set_busy(False)

    async def _decide(self, *, accept: bool, all_items: bool = False) -> None:
        self._set_busy(True)
        try:
            if all_items:
                if self._workspace is None or self._workspace.review is None:
                    raise RuntimeError(
                        t("interface.screens.prompt_workspace.PromptWorkspaceScreen._decide.001")
                    )
                await self._app_context.prompt_service.decide_all(
                    self._workspace.review.id, accept=accept
                )
            else:
                proposal = self._selected_proposal()
                if proposal is None:
                    raise RuntimeError(
                        t(
                            "extra.interface.screens.prompt_workspace.PromptWorkspaceScreen._decide.001"
                        )
                    )
                await self._app_context.prompt_service.decide_proposal(proposal.id, accept=accept)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra4.interface.screens.prompt_workspace.PromptWorkspaceScreen._decide.001")
                if accept
                else t(
                    "extra4.interface.screens.prompt_workspace.PromptWorkspaceScreen._decide.002"
                )
            )
        finally:
            self._set_busy(False)

    async def _apply(self) -> None:
        if self._workspace is None or self._workspace.generation is None:
            return
        self._set_busy(True)
        try:
            result = await self._app_context.prompt_service.apply_accepted(
                self._workspace.generation.id
            )
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "interface.screens.prompt_workspace.PromptWorkspaceScreen._apply.001",
                    p1=result.applied_version,
                )
            )
        finally:
            self._set_busy(False)

    async def _adopt(self) -> None:
        self._set_busy(True)
        try:
            await self._app_context.prompt_service.adopt_manual_edit(self._session_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.prompt_workspace.PromptWorkspaceScreen._adopt.001")
            )
        finally:
            self._set_busy(False)

    async def _export(self) -> None:
        raw = self.query_one("#export-path", Input).value.strip()
        if raw:
            destination = Path(raw)
        else:
            exports = self._app_context.settings.data_dir / "exports"
            exports.mkdir(parents=True, exist_ok=True)
            destination = exports / f"prompt-{self._session_id}.md"
        self._set_busy(True)
        try:
            result = await self._app_context.prompt_service.export_prompt(
                self._session_id, destination
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra5.interface.screens.prompt_workspace.PromptWorkspaceScreen._export.001",
                    p1=result.destination,
                    p2=result.size_bytes,
                )
            )
        finally:
            self._set_busy(False)

    def action_generate(self) -> None:
        self._start(self._generate())

    def action_review(self) -> None:
        self._start(self._review())

    def action_propose(self) -> None:
        self._start(self._propose())

    def action_accept(self) -> None:
        self._start(self._decide(accept=True))

    def action_reject(self) -> None:
        self._start(self._decide(accept=False))

    def action_accept_all(self) -> None:
        self._start(self._decide(accept=True, all_items=True))

    def action_reject_all(self) -> None:
        self._start(self._decide(accept=False, all_items=True))

    def action_apply(self) -> None:
        self._start(self._apply())

    def action_adopt(self) -> None:
        self._start(self._adopt())

    def action_export(self) -> None:
        self._start(self._export())

    def action_cancel(self) -> None:
        if self._worker is not None and self._worker.is_running:
            self._worker.cancel()
            self.query_one("#prompt-workspace-status", Static).update("Cancelando…")

    def action_history(self) -> None:
        from pse.interface.screens.history import HistoryScreen

        self.app.push_screen(HistoryScreen(self._app_context))
