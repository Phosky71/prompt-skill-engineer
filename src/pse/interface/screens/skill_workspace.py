"""Skill Creation workspace for generated, reviewed and exported skills."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from pathlib import Path
from uuid import UUID

from rich.text import Text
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

from pse.application.skill_architect.ports import SkillWorkspace
from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.prompt import PromptProposal
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.prompt_engineering import _provider_label
from pse.interface.screens.workspace_common import diff_text, proposal_label, review_text

logger = logging.getLogger(__name__)


def _review_text(workspace: SkillWorkspace) -> Text:
    findings = workspace.review.findings if workspace.review is not None else ()
    text = review_text(
        findings,
        empty_message=t("interface.screens.skill_workspace._review_text.001"),
    )
    if workspace.generation is not None:
        text.append("\nTRAZABILIDAD\n", style="bold")
        items = {item.id: item for item in workspace.specification.items}
        for section in workspace.generation.sections:
            labels = [
                f"{items[item_id].dimension}:{items[item_id].status.value}"
                for item_id in section.item_ids
                if item_id in items
            ]
            missing_label = t("interface.screens.skill_workspace._review_text.002")
            text.append(f"  {section.key}: {', '.join(labels) or missing_label}\n")
    text.append(t("screen.skill_workspace.files_heading"), style="bold")
    for file in workspace.files:
        text.append(f"  {file.path} · {file.sha256[:12]}\n")
    return text


class SkillWorkspaceScreen(ResumeReloadMixin, Screen[None]):
    """Generate, review, optimize, export and inspect a portable skill."""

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
        Binding("ctrl+e", "export_overwrite", "binding.overwrite", priority=True),
        Binding("m", "adopt", "binding.adopt_edit", priority=True),
        Binding("h", "history", "binding.history", priority=True),
    ]

    def __init__(self, context: ApplicationContext, session_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._session_id = session_id
        self._workspace: SkillWorkspace | None = None
        self._proposals: tuple[PromptProposal, ...] = ()
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Skill Architect", id="prompt-workspace-title", markup=False)
            yield Static(
                t(
                    "extra5.interface.screens.skill_workspace.SkillWorkspaceScreen.compose.001",
                    p1=_provider_label(self._app_context),
                ),
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.skill_workspace.SkillWorkspaceScreen.compose.001"),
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
                placeholder=t("interface.screens.skill_workspace.SkillWorkspaceScreen.compose.001"),
                id="export-path",
            )
            yield LoadingIndicator(id="prompt-activity")
            yield Static(
                t("interface.screens.skill_workspace.SkillWorkspaceScreen.compose.002"),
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
            workspace = await self._app_context.skill_service.workspace(self._session_id)
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._workspace = workspace
        self._proposals = workspace.proposals
        self.query_one("#prompt-view", Static).update(
            workspace.content
            or t("extra3.interface.screens.skill_workspace.SkillWorkspaceScreen._load.001")
        )
        review = _review_text(workspace)
        self.query_one("#review-view", Static).update(review)
        status = (
            t("interface.screens.skill_workspace.SkillWorkspaceScreen._load.001")
            if workspace.external_edit
            else (
                t("interface.screens.skill_workspace.SkillWorkspaceScreen._load.002")
                if workspace.generation is None
                else f"Skill {workspace.generation.skill_id} · "
                f"v{workspace.generation.artifact_version or '-'} · "
                f"{workspace.generation.provider or '-'} / "
                f"{workspace.generation.model or '-'}"
            )
        )
        self.query_one("#prompt-workspace-status", Static).update(status)
        list_view = self.query_one("#proposal-list", ListView)
        await list_view.clear()
        for index, proposal in enumerate(self._proposals):
            await list_view.append(
                ListItem(
                    Label(proposal_label(proposal), markup=False),
                    id=f"proposal-{index}",
                )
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
                "extra4.interface.screens.skill_workspace.SkillWorkspaceScreen._show_proposal.001"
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
                t("extra3.interface.screens.skill_workspace.SkillWorkspaceScreen._set_busy.001")
            )

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(
            coroutine,
            exclusive=True,
            exit_on_error=False,
            name="skill-worker",
        )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)

    async def _generate(self) -> None:
        self._set_busy(True)
        try:
            await self._app_context.skill_service.generate(self._session_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            await self._record_context_usage()
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra3.interface.screens.skill_workspace.SkillWorkspaceScreen._generate.001")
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
                self._session_id, artifact_id, kind="skill"
            )
        except Exception as error:
            logger.warning("Could not record knowledge usage: %s", type(error).__name__)

    async def _review(self) -> None:
        if self._workspace is None or self._workspace.generation is None:
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.skill_workspace.SkillWorkspaceScreen._review.001")
            )
            return
        self._set_busy(True)
        try:
            await self._app_context.skill_service.review(self._workspace.generation.id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.skill_workspace.SkillWorkspaceScreen._review.002")
            )
        finally:
            self._set_busy(False)

    async def _propose(self) -> None:
        if self._workspace is None or self._workspace.review is None:
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.skill_workspace.SkillWorkspaceScreen._propose.001")
            )
            return
        self._set_busy(True)
        try:
            created = await self._app_context.skill_service.create_proposals(
                self._workspace.review.id
            )
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra5.interface.screens.skill_workspace.SkillWorkspaceScreen._propose.001",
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
                        t("interface.screens.skill_workspace.SkillWorkspaceScreen._decide.001")
                    )
                await self._app_context.skill_service.decide_all(
                    self._workspace.review.id, accept=accept
                )
            else:
                proposal = self._selected_proposal()
                if proposal is None:
                    raise RuntimeError(
                        t(
                            "extra.interface.screens.skill_workspace.SkillWorkspaceScreen._decide.001"
                        )
                    )
                await self._app_context.skill_service.decide_proposal(proposal.id, accept=accept)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra4.interface.screens.skill_workspace.SkillWorkspaceScreen._decide.001")
                if accept
                else t("extra4.interface.screens.skill_workspace.SkillWorkspaceScreen._decide.002")
            )
        finally:
            self._set_busy(False)

    async def _apply(self) -> None:
        if self._workspace is None or self._workspace.generation is None:
            return
        self._set_busy(True)
        try:
            result = await self._app_context.skill_service.apply_accepted(
                self._workspace.generation.id
            )
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "interface.screens.skill_workspace.SkillWorkspaceScreen._apply.001",
                    p1=result.applied_version,
                )
            )
        finally:
            self._set_busy(False)

    async def _adopt(self) -> None:
        self._set_busy(True)
        try:
            await self._app_context.skill_service.adopt_manual_edit(self._session_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.skill_workspace.SkillWorkspaceScreen._adopt.001")
            )
        finally:
            self._set_busy(False)

    async def _export(self, *, overwrite: bool = False) -> None:
        raw = self.query_one("#export-path", Input).value.strip()
        if raw:
            destination = Path(raw)
        else:
            exports = self._app_context.settings.data_dir / "exports"
            exports.mkdir(parents=True, exist_ok=True)
            generation = self._workspace.generation if self._workspace else None
            destination = exports / (generation.skill_id if generation else "skill")
        if destination.exists() and not overwrite:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra.interface.screens.skill_workspace.SkillWorkspaceScreen._export.001",
                    p1=destination,
                )
            )
            return
        self._set_busy(True)
        try:
            result = await self._app_context.skill_service.export_skill(
                self._session_id, destination, overwrite=overwrite
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "screen.skill_workspace.exported",
                    p1=result.destination,
                    p2=result.files_written,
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

    def action_export_overwrite(self) -> None:
        self._start(self._export(overwrite=True))

    def action_cancel(self) -> None:
        if self._worker is not None and self._worker.is_running:
            self._worker.cancel()
            self.query_one("#prompt-workspace-status", Static).update("Cancelando…")

    def action_history(self) -> None:
        from pse.interface.screens.history import HistoryScreen

        self.app.push_screen(HistoryScreen(self._app_context))
