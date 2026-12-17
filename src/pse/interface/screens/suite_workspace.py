"""Skill Suite workspace and creation screens."""

from __future__ import annotations

import asyncio
import json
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
    LoadingIndicator,
    Static,
    TextArea,
)
from textual.worker import Worker

from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.domain.suite import (
    SuiteChangeItem,
    SuiteChangeStatus,
    SuiteImpactClassification,
    SuiteWorkspace,
)
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.lifecycle import ResumeReloadMixin
from pse.interface.screens.suite_editors import (
    AddSuiteMemberScreen,
    SuiteDefinitionEditorScreen,
)


class NewSuiteScreen(Screen[None]):
    BINDINGS = [Binding("ctrl+s", "create", "binding.create", priority=True)]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._worker: Worker[None] | None = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="new-interview-panel"):
            yield Static(
                t("extra4.interface.screens.suite_workspace.NewSuiteScreen.compose.001"),
                id="pe-title",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.suite_workspace.NewSuiteScreen.compose.002"),
                classes="field-label",
                markup=False,
            )
            yield Input(
                placeholder=t("interface.screens.suite_workspace.NewSuiteScreen.compose.001"),
                id="suite-name",
            )
            yield Static(
                t("interface.screens.suite_workspace.NewSuiteScreen.compose.002"),
                classes="field-label",
                markup=False,
            )
            yield TextArea(id="suite-description")
            yield Static(t("hint.ctrl_s_create_esc_back"), id="new-status", markup=False)
        yield Footer()

    def action_create(self) -> None:
        name = self.query_one("#suite-name", Input).value.strip()
        description = self.query_one("#suite-description", TextArea).text.strip()
        if not name:
            self.query_one("#new-status", Static).update(
                t("extra3.interface.screens.suite_workspace.NewSuiteScreen.action_create.001")
            )
            return
        self.run_worker(self._create(name, description), exclusive=True, exit_on_error=False)

    async def _create(self, name: str, description: str) -> None:
        try:
            workspace = await self._app_context.suite_service.create_suite(
                name=name, description=description
            )
        except Exception as error:
            self._report(error)
        else:
            self.app.switch_screen(SuiteWorkspaceScreen(self._app_context, workspace.suite.id))

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class SuiteWorkspaceScreen(ResumeReloadMixin, Screen[None]):
    BINDINGS = [
        Binding("v", "validate", "binding.validate", priority=True),
        Binding("a", "add_member", "binding.add_member", priority=True),
        Binding("e", "edit", "binding.edit_definition", priority=True),
        Binding("i", "impact", "binding.impact", priority=True),
        Binding("c", "changeset", "binding.change_set", priority=True),
        Binding("ctrl+s", "apply", "binding.apply", priority=True),
        Binding("x", "export", "binding.export", priority=True),
        Binding("r", "revert", "binding.revert_version", priority=True),
        Binding("h", "history", "binding.history", priority=True),
    ]

    def __init__(self, context: ApplicationContext, suite_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._suite_id = suite_id
        self._workspace: SuiteWorkspace | None = None
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Skill Suite", id="prompt-workspace-title", markup=False)
            yield Static(
                t(
                    "interface.screens.suite_workspace.SuiteWorkspaceScreen.compose.001",
                    p1=self._app_context.settings.ai_provider,
                ),
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.suite_workspace.SuiteWorkspaceScreen.compose.001"),
                id="prompt-workspace-status",
                markup=False,
            )
            with VerticalScroll(id="prompt-view-scroll"):
                yield Static("", id="prompt-view", markup=False)
            with VerticalScroll(id="review-view-scroll"):
                yield Static("", id="review-view", markup=False)
            yield Input(
                placeholder=t("interface.screens.suite_workspace.SuiteWorkspaceScreen.compose.002"),
                id="export-path",
            )
            yield Input(
                placeholder=t("interface.screens.suite_workspace.SuiteWorkspaceScreen.compose.003"),
                id="knowledge-package",
            )
            yield LoadingIndicator(id="prompt-activity")
            yield Static(
                t("interface.screens.suite_workspace.SuiteWorkspaceScreen.compose.004"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#prompt-activity", LoadingIndicator).display = False
        await self._load()

    async def on_screen_resume(self) -> None:
        if self._consume_resume_reload():
            await self._load()

    async def _load(self) -> None:
        try:
            workspace = await self._app_context.suite_service.workspace(self._suite_id)
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._workspace = workspace
        suite = workspace.suite
        graph = await self._app_context.suite_service.graph_lines(self._suite_id)
        body = [
            t(
                "interface.screens.suite_workspace.SuiteWorkspaceScreen._load.001",
                p1=suite.name,
                p2=suite.version,
                p3=suite.status.value,
            ),
            f"{suite.description}",
            "",
            t("suite.workspace.members_heading"),
            *[
                f"  {member.skill_id} · pin {member.version_selector} · {member.role}"
                for member in suite.members
            ],
            "",
            *graph,
            "",
            t("interface.screens.suite_workspace.SuiteWorkspaceScreen._load.002"),
            json.dumps(suite.model_dump(mode="json"), ensure_ascii=False, indent=2),
        ]
        self.query_one("#prompt-view", Static).update("\n".join(body))
        review = workspace.latest_review
        impact = workspace.latest_impact
        review_lines: list[str] = []
        if review is None:
            review_lines.append(
                t("interface.screens.suite_workspace.SuiteWorkspaceScreen._load.003")
            )
        else:
            review_lines.append(f"VEREDICTO: {review.verdict.value}")
            for finding in review.findings:
                review_lines.append(
                    f"[{finding.severity.value}] {finding.category.value} · "
                    f"{finding.member_skill_id or '-'} · {finding.justification}"
                )
        if impact is not None:
            review_lines.extend(
                [
                    "",
                    t("suite.workspace.impact_heading"),
                    t(
                        "interface.screens.suite_workspace.SuiteWorkspaceScreen._load.004",
                        p1=impact.classification.value,
                    ),
                    t(
                        "suite.workspace.direct",
                        p1=", ".join(impact.affected_direct) or "-",
                    ),
                    t(
                        "suite.workspace.indirect",
                        p1=", ".join(impact.affected_indirect) or "-",
                    ),
                    t(
                        "extra5.interface.screens.suite_workspace.SuiteWorkspaceScreen._load.001",
                        p1=", ".join(impact.contracts_touched) or "-",
                    ),
                    impact.summary,
                ]
            )
        self.query_one("#review-view", Static).update("\n".join(review_lines))
        self.query_one("#prompt-workspace-status", Static).update(
            t(
                "suite.workspace.summary",
                p1=suite.name,
                p2=suite.version,
                p3=len(suite.members),
            )
        )
        self.ready.set()

    def _set_busy(self, busy: bool) -> None:
        self.query_one("#prompt-activity", LoadingIndicator).display = busy
        if busy:
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra4.interface.screens.suite_workspace.SuiteWorkspaceScreen._set_busy.001")
            )

    def _start(self, coroutine: Coroutine[None, None, None]) -> None:
        # exclusive=True cancels the previous worker: the latest user action wins
        # and the coroutine is never dropped without being awaited.
        self._worker = self.run_worker(coroutine, exclusive=True, exit_on_error=False)

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)

    async def _validate(self) -> None:
        self._set_busy(True)
        try:
            review = await self._app_context.suite_service.validate_suite(self._suite_id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "interface.screens.suite_workspace.SuiteWorkspaceScreen._validate.001",
                    p1=review.verdict.value,
                    p2=len(review.findings),
                )
            )
        finally:
            self._set_busy(False)

    async def _impact(self) -> None:
        if self._workspace is None:
            return
        items = await self._accepted_items()
        if not items:
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.suite_workspace.SuiteWorkspaceScreen._impact.001")
            )
            return
        self._set_busy(True)
        try:
            impact = await self._app_context.suite_service.analyze_impact(self._suite_id, items)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            suffix = (
                t("interface.screens.suite_workspace.SuiteWorkspaceScreen._impact.002")
                if impact.classification is not SuiteImpactClassification.COMPATIBLE
                else ""
            )
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "suite.workspace.impact_status",
                    p1=impact.classification.value,
                    p2=suffix,
                )
            )
        finally:
            self._set_busy(False)

    async def _changeset(self) -> None:
        items = await self._accepted_items()
        if not items:
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra.interface.screens.suite_workspace.SuiteWorkspaceScreen._changeset.001")
            )
            return
        self._set_busy(True)
        try:
            change = await self._app_context.suite_service.create_change_set(self._suite_id, items)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra5.interface.screens.suite_workspace.SuiteWorkspaceScreen._changeset.001",
                    p1=change.id,
                )
            )
        finally:
            self._set_busy(False)

    async def _apply(self) -> None:
        if self._workspace is None:
            return
        candidates = [
            item
            for item in self._workspace.changes
            if item.status in {SuiteChangeStatus.PROPOSED, SuiteChangeStatus.ACCEPTED}
        ]
        if not candidates:
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra.interface.screens.suite_workspace.SuiteWorkspaceScreen._apply.001")
            )
            return
        change = candidates[0]
        self._set_busy(True)
        try:
            await self._app_context.suite_service.apply_change_set(
                change.id, confirm_impact=True, confirm_regression=True
            )
        except Exception as error:
            from pse.domain.errors import PSEError

            if isinstance(error, PSEError):
                self.query_one("#prompt-workspace-status", Static).update(error.user_message)
            else:
                self._report(error)
        else:
            await self._load()
            package_raw = self.query_one("#knowledge-package", Input).value.strip()
            if package_raw:
                try:
                    await self._app_context.knowledge_service.record_usage(
                        UUID(package_raw),
                        target_kind="skill_suite",
                        target_id=self._suite_id,
                        purpose="suite_apply",
                    )
                except Exception as error:
                    self._report(error)
            self.query_one("#prompt-workspace-status", Static).update(
                t("extra4.interface.screens.suite_workspace.SuiteWorkspaceScreen._apply.001")
            )
        finally:
            self._set_busy(False)

    async def _accepted_items(self) -> tuple[SuiteChangeItem, ...]:
        return await self._app_context.suite_service.accepted_items(self._suite_id)

    def action_validate(self) -> None:
        self._start(self._validate())

    def action_impact(self) -> None:
        self._start(self._impact())

    def action_changeset(self) -> None:
        self._start(self._changeset())

    def action_apply(self) -> None:
        self._start(self._apply())

    def action_add_member(self) -> None:
        self.app.push_screen(AddSuiteMemberScreen(self._app_context, self._suite_id))

    def action_edit(self) -> None:
        if self._workspace is None:
            return
        self.app.push_screen(
            SuiteDefinitionEditorScreen(self._app_context, self._suite_id, self._workspace)
        )

    def action_export(self) -> None:
        if self._workspace is None:
            return
        raw = self.query_one("#export-path", Input).value.strip()
        if not raw:
            exports_root = self._app_context.settings.data_dir / "exports"
            exports_root.mkdir(parents=True, exist_ok=True)
            destination = exports_root / self._workspace.suite.name.replace(" ", "-").casefold()
        else:
            destination = Path(raw)
        self._start(self._export(destination))

    async def _export(self, destination: Path) -> None:
        self._set_busy(True)
        try:
            result = await self._app_context.suite_service.export_suite(
                self._suite_id, destination, overwrite=True
            )
        except Exception as error:
            self._report(error)
        else:
            self.query_one("#prompt-workspace-status", Static).update(
                t(
                    "extra5.interface.screens.suite_workspace.SuiteWorkspaceScreen._export.001",
                    p1=result.destination,
                    p2=result.files_written,
                )
            )
        finally:
            self._set_busy(False)

    def action_revert(self) -> None:
        if self._workspace is None or self._workspace.suite.version <= 1:
            return
        self._start(self._revert(self._workspace.suite.version - 1))

    async def _revert(self, version: int) -> None:
        self._set_busy(True)
        try:
            await self._app_context.suite_service.revert_suite(self._suite_id, version)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#prompt-workspace-status", Static).update(
                t("interface.screens.suite_workspace.SuiteWorkspaceScreen._revert.001", p1=version)
            )
        finally:
            self._set_busy(False)

    def action_history(self) -> None:
        from pse.interface.screens.history import HistoryScreen

        self.app.push_screen(HistoryScreen(self._app_context))


__all__ = ["NewSuiteScreen", "SuiteWorkspaceScreen"]
