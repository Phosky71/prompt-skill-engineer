"""Optimizer workspace: analyze, review, propose, apply, compare and export."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from pathlib import Path
from typing import TypeVar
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

from pse.application.skill_optimizer.ports import OptimizerWorkspace
from pse.bootstrap import ApplicationContext
from pse.domain.errors import PSEError, SkillImportError
from pse.domain.i18n import t
from pse.domain.prompt import (
    FindingCategory,
    FindingSeverity,
    PromptFinding,
    PromptProposal,
)
from pse.domain.redaction import redact_text
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.prompt_engineering import _provider_label
from pse.interface.screens.workspace_common import (
    diff_text,
    proposal_label,
    review_text,
)


def _optimizer_provider_label(context: ApplicationContext) -> str:
    label = _provider_label(context)
    if context.settings.ai_provider != "fake" and context.skill_model is None:
        label += t("interface.screens.optimization_workspace._optimizer_provider_label.001")
    return label


T = TypeVar("T")


class OptimizationWorkspaceScreen(ResumeReloadMixin, Screen[None]):
    """Workspace for an imported skill copy."""

    BINDINGS = [
        Binding("v", "analyze", "binding.analyze", priority=True),
        Binding("o", "propose", "binding.proposals", priority=True),
        Binding("a", "accept", "binding.accept", priority=True),
        Binding("d", "reject", "binding.reject", priority=True),
        Binding("ctrl+a", "accept_all", "binding.accept_all", priority=True),
        Binding("ctrl+d", "reject_all", "binding.reject_all", priority=True),
        Binding("ctrl+g", "accept_high_impact", "binding.confirm_high_impact", priority=True),
        Binding("ctrl+s", "apply", "binding.apply", priority=True),
        Binding("ctrl+r", "apply_regression", "binding.apply_with_regression", priority=True),
        Binding("ctrl+x", "cancel", "binding.cancel", priority=True),
        Binding("e", "export", "binding.export", priority=True),
        Binding("ctrl+e", "export_overwrite", "binding.overwrite", priority=True),
        Binding("ctrl+o", "export_original", "binding.export_to_original", priority=True),
        Binding("m", "adopt", "binding.adopt_edit", priority=True),
        Binding("t", "compare", "binding.compare", priority=True),
        Binding("f", "filter_severity", "binding.severity", priority=True),
        Binding("c", "filter_category", "binding.category", priority=True),
        Binding("l", "filter_file", "binding.file", priority=True),
        Binding("h", "history", "binding.history", priority=True),
    ]

    def __init__(self, context: ApplicationContext, session_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._session_id = session_id
        self._workspace: OptimizerWorkspace | None = None
        self._proposals: tuple[PromptProposal, ...] = ()
        self._worker: Worker[None] | None = None
        self._severity: FindingSeverity | None = None
        self._category: FindingCategory | None = None
        self._file_filter: str | None = None
        self._comparison: str | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Skill Optimization", id="prompt-workspace-title", markup=False)
            yield Static(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen.compose.001",
                    p1=_optimizer_provider_label(self._app_context),
                ),
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static(
                t(
                    "extra4.interface.screens.optimization_workspace.OptimizationWorkspaceScreen.compose.001"
                ),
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
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen.compose.002"
                ),
                id="export-path",
            )
            yield LoadingIndicator(id="prompt-activity")
            yield Static(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen.compose.003"
                ),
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
            workspace = await self._app_context.optimizer_service.workspace(self._session_id)
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._workspace = workspace
        self._proposals = workspace.proposals
        self._comparison = None
        self.query_one("#prompt-view", Static).update(
            workspace.content
            or t(
                "extra3.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._load.001"
            )
        )
        self._render_review()
        status = (
            f"Skill {workspace.generation.skill_id} · "
            f"v{workspace.generation.artifact_version or '-'} · "
            f"{workspace.import_record.source_label} · "
            f"{workspace.generation.provider or 'import'}"
        )
        if workspace.external_edit:
            status = t(
                "extra.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._load.001"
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

    def _findings(self) -> tuple[PromptFinding, ...]:
        if self._workspace is None:
            return ()
        findings = self._workspace.findings
        if self._severity is not None:
            findings = tuple(item for item in findings if item.severity is self._severity)
        if self._category is not None:
            findings = tuple(item for item in findings if item.category is self._category)
        if self._file_filter is not None:
            findings = tuple(item for item in findings if item.file_path == self._file_filter)
        return findings

    def _render_review(self) -> None:
        if self._comparison is not None:
            self.query_one("#review-view", Static).update(
                Text(redact_text(self._comparison), style="dim")
            )
            return
        text = review_text(
            self._findings(),
            empty_message=t(
                "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.001"
            ),
        )
        if self._workspace is not None and self._workspace.analysis is not None:
            analysis = self._workspace.analysis
            text.append(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.002"
                ),
                style="bold",
            )
            text.append(
                t(
                    "extra5.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.001",
                    p1=analysis.status.value,
                )
            )
            if analysis.provider or analysis.model:
                text.append(
                    t(
                        "extra5.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.002",
                        p1=analysis.provider or "-",
                        p2=analysis.model or "-",
                    )
                )
            if analysis.error_message:
                text.append(
                    t(
                        "extra5.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.003",
                        p1=analysis.error_message,
                    ),
                    style="yellow",
                )
        text.append(
            t(
                "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._render_review.003",
                p1=self._severity.value if self._severity else "todas",
                p2=self._category.value if self._category else "todas",
                p3=self._file_filter or "todos",
            ),
            style="dim",
        )
        self.query_one("#review-view", Static).update(text)

    def _selected_proposal(self) -> PromptProposal | None:
        index = self.query_one("#proposal-list", ListView).index
        if index is None or index < 0 or index >= len(self._proposals):
            return None
        return self._proposals[index]

    def _show_proposal(self, proposal: PromptProposal | None) -> None:
        self.query_one("#proposal-original", Static).update(
            redact_text(proposal.original_text)
            if proposal
            else t(
                "extra4.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._show_proposal.001"
            )
        )
        self.query_one("#proposal-proposed", Static).update(
            redact_text(proposal.proposed_text) if proposal else ""
        )
        self.query_one("#proposal-diff", Static).update(diff_text(proposal))

    def on_list_view_highlighted(self, event: ListView.Highlighted) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._proposals):
            self._show_proposal(None)
            return
        self._show_proposal(self._proposals[index])

    def _set_busy(self, busy: bool) -> None:
        self.query_one("#prompt-activity", LoadingIndicator).display = busy
        if busy:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra3.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._set_busy.001"
                )
            )

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(
            coroutine,
            exclusive=True,
            exit_on_error=False,
            name="optimizer-worker",
        )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)

    def _status(self, message: str) -> None:
        self.query_one("#prompt-workspace-status", Static).update(message)

    def _handle_action_error(self, error: Exception) -> None:
        if isinstance(error, PSEError):
            self._status(error.user_message)
        else:
            self._report(error)

    async def _analyze(self) -> None:
        self._set_busy(True)
        try:
            analysis = await self._app_context.optimizer_service.analyze(
                self._session_id, include_ai=True
            )
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            if analysis.status.value == "failed":
                self._status(
                    analysis.error_message
                    or t(
                        "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._analyze.001"
                    )
                )
            else:
                self._status(
                    t(
                        "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._analyze.002"
                    )
                )
        finally:
            self._set_busy(False)

    async def _propose(self) -> None:
        if self._workspace is None or self._workspace.review is None:
            self._status(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._propose.001"
                )
            )
            return
        self._set_busy(True)
        try:
            created = await self._app_context.optimizer_service.create_proposals(
                self._workspace.review.id
            )
        except Exception as error:
            self._handle_action_error(error)
        else:
            await self._load()
            self._status(
                t(
                    "extra5.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._propose.001",
                    p1=len(created),
                )
            )
        finally:
            self._set_busy(False)

    async def _decide(
        self, *, accept: bool, all_items: bool = False, confirm_high: bool = False
    ) -> None:
        self._set_busy(True)
        try:
            if all_items:
                if self._workspace is None or self._workspace.review is None:
                    raise SkillImportError(
                        "No review report",
                        user_message=t(
                            "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._decide.001"
                        ),
                    )
                await self._app_context.optimizer_service.decide_all(
                    self._workspace.review.id,
                    accept=accept,
                    confirm_high_impact=confirm_high,
                )
            else:
                proposal = self._selected_proposal()
                if proposal is None:
                    raise SkillImportError(
                        "No selected proposal",
                        user_message=t(
                            "extra.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._decide.001"
                        ),
                    )
                await self._app_context.optimizer_service.decide_proposal(
                    proposal.id,
                    accept=accept,
                    confirm_high_impact=confirm_high,
                )
        except Exception as error:
            self._handle_action_error(error)
        else:
            await self._load()
            self._status(
                t(
                    "extra4.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._decide.001"
                )
                if accept
                else t(
                    "extra4.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._decide.002"
                )
            )
        finally:
            self._set_busy(False)

    async def _apply(self, *, confirm_regression: bool = False) -> None:
        if self._workspace is None:
            return
        self._set_busy(True)
        try:
            result = await self._app_context.optimizer_service.apply_accepted(
                self._workspace.generation.id,
                confirm_regression=confirm_regression,
            )
        except Exception as error:
            self._handle_action_error(error)
        else:
            await self._load()
            self._status(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._apply.001",
                    p1=result.applied_version,
                )
            )
        finally:
            self._set_busy(False)

    async def _export(
        self,
        *,
        overwrite: bool = False,
        confirm_original: bool = False,
    ) -> None:
        raw = self.query_one("#export-path", Input).value.strip()
        if raw:
            destination = Path(raw)
        else:
            exports = self._app_context.settings.data_dir / "exports"
            exports.mkdir(parents=True, exist_ok=True)
            generation = self._workspace.generation if self._workspace else None
            destination = exports / (generation.skill_id if generation else "skill")
        if destination.exists() and not overwrite:
            self._status(
                t(
                    "extra.interface.screens.optimization_workspace.OptimizationWorkspaceScreen._export.001",
                    p1=destination,
                )
            )
            return
        self._set_busy(True)
        try:
            result = await self._app_context.optimizer_service.export_skill(
                self._session_id,
                destination,
                overwrite=overwrite,
                confirm_original_overwrite=confirm_original,
            )
        except Exception as error:
            self._handle_action_error(error)
        else:
            self._status(
                t(
                    "screen.skill_workspace.exported",
                    p1=result.destination,
                    p2=result.files_written,
                )
            )
        finally:
            self._set_busy(False)

    async def _adopt(self) -> None:
        self._set_busy(True)
        try:
            await self._app_context.optimizer_service.adopt_manual_edit(self._session_id)
        except Exception as error:
            self._handle_action_error(error)
        else:
            await self._load()
            self._status(
                t("interface.screens.optimization_workspace.OptimizationWorkspaceScreen._adopt.001")
            )
        finally:
            self._set_busy(False)

    async def _compare(self) -> None:
        self._set_busy(True)
        try:
            comparison = await self._app_context.optimizer_service.compare_with_original(
                self._session_id
            )
        except Exception as error:
            self._handle_action_error(error)
        else:
            self._comparison = comparison.diff or t(
                "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._compare.001"
            )
            self._render_review()
            self._status(
                t(
                    "interface.screens.optimization_workspace.OptimizationWorkspaceScreen._compare.002",
                    p1=comparison.original_version,
                    p2=comparison.current_version,
                    p3=len(comparison.applied_proposals),
                )
            )
        finally:
            self._set_busy(False)

    def _cycle_filter(self, values: list[T], current: T | None) -> T | None:
        if not values:
            return None
        if current is None:
            return values[0]
        try:
            index = values.index(current)
        except ValueError:
            return values[0]
        return values[index + 1] if index + 1 < len(values) else None

    def action_analyze(self) -> None:
        self._start(self._analyze())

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

    def action_accept_high_impact(self) -> None:
        self._start(self._decide(accept=True, confirm_high=True))

    def action_apply(self) -> None:
        self._start(self._apply())

    def action_apply_regression(self) -> None:
        self._start(self._apply(confirm_regression=True))

    def action_export(self) -> None:
        self._start(self._export())

    def action_export_overwrite(self) -> None:
        self._start(self._export(overwrite=True))

    def action_export_original(self) -> None:
        self._start(self._export(overwrite=True, confirm_original=True))

    def action_adopt(self) -> None:
        self._start(self._adopt())

    def action_compare(self) -> None:
        self._start(self._compare())

    def action_filter_severity(self) -> None:
        if self._workspace is None:
            return
        values = list({item.severity for item in self._workspace.findings})
        self._severity = self._cycle_filter(values, self._severity)
        self._render_review()

    def action_filter_category(self) -> None:
        if self._workspace is None:
            return
        values = list({item.category for item in self._workspace.findings})
        self._category = self._cycle_filter(values, self._category)
        self._render_review()

    def action_filter_file(self) -> None:
        if self._workspace is None:
            return
        values = sorted({item.file_path for item in self._workspace.findings if item.file_path})
        self._file_filter = self._cycle_filter(values, self._file_filter)
        self._render_review()

    def action_cancel(self) -> None:
        if self._worker is not None and self._worker.is_running:
            self._worker.cancel()
            self._status("Cancelando…")

    def action_history(self) -> None:
        from pse.interface.screens.history import HistoryScreen

        self.app.push_screen(HistoryScreen(self._app_context))


__all__ = ["OptimizationWorkspaceScreen"]
