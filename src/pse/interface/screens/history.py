"""Read-only History & Versions screens."""

from __future__ import annotations

import asyncio
import logging
from typing import TypeVar

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.widgets import Footer, Header, Label, ListItem, ListView, Static

from pse.application.pagination import Page
from pse.bootstrap import ApplicationContext
from pse.domain.errors import PSEError
from pse.domain.i18n import t
from pse.domain.models import Artifact, ArtifactVersion
from pse.domain.redaction import redact_text
from pse.interface.localized import LocalizedScreen as Screen

logger = logging.getLogger(__name__)

PAGE_SIZE = 20
ItemT = TypeVar("ItemT")


def _status_label(page: Page[ItemT], noun: str) -> str:
    if page.total == 0:
        return t("extra3.interface.screens.history._status_label.001", p1=noun)
    first = page.offset + 1
    last = page.offset + len(page.items)
    suffix = t("extra4.interface.screens.history._status_label.001") if page.has_more else ""
    return t(
        "screen.history.range",
        p1=first,
        p2=last,
        p3=page.total,
        p4=noun,
        p5=suffix,
    )


def _report_error(screen: Screen[None], context: ApplicationContext, error: Exception) -> None:
    logger.exception("History & Versions error")
    # Local import avoids an interface module cycle while preserving the app's
    # single error-screen path and log handling.
    from pse.interface.app import PSEApp

    if isinstance(screen.app, PSEApp):
        screen.app.handle_exception(error, allow_back=True)
        return
    from pse.interface.screens.error import ErrorScreen

    user_message = (
        error.user_message
        if isinstance(error, PSEError)
        else (t("extra.interface.screens.history._report_error.001"))
    )
    screen.app.push_screen(ErrorScreen(user_message, context.log_path, allow_back=True))


class HistoryScreen(Screen[None]):
    """Paginated artifact list; read-only and keyboard navigable."""

    BINDINGS = [
        Binding("n", "next_page", "binding.next", show=False),
        Binding("p", "previous_page", "binding.previous", show=False),
    ]

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context
        self._page: Page[Artifact] | None = None
        self._loading = False
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="history-panel"):
            yield Static("History & Versions", id="history-title", markup=False)
            yield Static(
                t("extra4.interface.screens.history.HistoryScreen.compose.001"),
                id="history-status",
                markup=False,
            )
            yield ListView(id="history-list")
            yield Static(
                t("interface.screens.history.HistoryScreen.compose.001"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#history-list", ListView).focus()
        await self._load_page(0)

    async def _load_page(self, offset: int) -> None:
        if self._loading:
            return
        self._loading = True
        try:
            page = await self._app_context.artifact_store.list_artifacts(
                limit=PAGE_SIZE, offset=offset
            )
        except Exception as error:
            _report_error(self, self._app_context, error)
            return
        finally:
            self._loading = False
        self._page = page
        list_view = self.query_one("#history-list", ListView)
        await list_view.clear()
        for index, artifact in enumerate(page.items):
            await list_view.append(
                ListItem(
                    Label(
                        f"{artifact.title} · v{artifact.current_version} · "
                        f"{artifact.relative_path}",
                        markup=False,
                    ),
                    id=f"artifact-{index}",
                )
            )
        self.query_one("#history-status", Static).update(_status_label(page, "artefactos"))
        if page.items:
            list_view.index = 0
        list_view.focus()
        self.ready.set()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if self._page is None:
            return
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._page.items):
            return
        self.app.push_screen(ArtifactVersionsScreen(self._app_context, self._page.items[index]))

    async def action_next_page(self) -> None:
        if self._page is not None and self._page.has_more:
            await self._load_page(self._page.next_offset)

    async def action_previous_page(self) -> None:
        if self._page is not None and self._page.offset > 0:
            await self._load_page(max(0, self._page.offset - PAGE_SIZE))


class ArtifactVersionsScreen(Screen[None]):
    """List the immutable versions of one artifact."""

    BINDINGS = [
        Binding("n", "next_page", "binding.next", show=False),
        Binding("p", "previous_page", "binding.previous", show=False),
        Binding("d", "show_diff", "binding.diff", show=False),
    ]

    def __init__(self, context: ApplicationContext, artifact: Artifact) -> None:
        super().__init__()
        self._app_context = context
        self._artifact = artifact
        self._page: Page[ArtifactVersion] | None = None
        self._loading = False
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="history-panel"):
            yield Static(
                t(
                    "extra5.interface.screens.history.ArtifactVersionsScreen.compose.001",
                    p1=self._artifact.title,
                ),
                id="history-title",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.history.ArtifactVersionsScreen.compose.001"),
                id="history-status",
                markup=False,
            )
            yield ListView(id="version-list")
            yield Static(
                t("interface.screens.history.ArtifactVersionsScreen.compose.001"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#version-list", ListView).focus()
        await self._load_page(0)

    async def _load_page(self, offset: int) -> None:
        if self._loading:
            return
        self._loading = True
        try:
            page = await self._app_context.artifact_store.list_versions(
                self._artifact.id, limit=PAGE_SIZE, offset=offset
            )
        except Exception as error:
            _report_error(self, self._app_context, error)
            return
        finally:
            self._loading = False
        self._page = page
        list_view = self.query_one("#version-list", ListView)
        await list_view.clear()
        unknown_author = t("extra3.interface.screens.history.ArtifactVersionsScreen._load_page.001")
        for index, version in enumerate(page.items):
            author = version.author or unknown_author
            await list_view.append(
                ListItem(
                    Label(
                        f"v{version.version_number} · {version.size_bytes} bytes · "
                        f"{author} · {version.origin.value}",
                        markup=False,
                    ),
                    id=f"version-{index}",
                )
            )
        self.query_one("#history-status", Static).update(_status_label(page, "versiones"))
        if page.items:
            list_view.index = 0
        list_view.focus()
        self.ready.set()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if self._page is None:
            return
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._page.items):
            return
        version = self._page.items[index]
        self.app.push_screen(
            VersionContentScreen(self._app_context, self._artifact, version.version_number)
        )

    def action_show_diff(self) -> None:
        if self._page is None:
            return
        list_view = self.query_one("#version-list", ListView)
        index = list_view.index
        if index is None or index < 1 or index >= len(self._page.items):
            self.query_one("#history-status", Static).update(
                t("interface.screens.history.ArtifactVersionsScreen.action_show_diff.001")
            )
            return
        current = self._page.items[index]
        previous = self._page.items[index - 1]
        self.app.push_screen(
            VersionDiffScreen(
                self._app_context,
                self._artifact,
                previous.version_number,
                current.version_number,
            )
        )

    async def action_next_page(self) -> None:
        if self._page is not None and self._page.has_more:
            await self._load_page(self._page.next_offset)

    async def action_previous_page(self) -> None:
        if self._page is not None and self._page.offset > 0:
            await self._load_page(max(0, self._page.offset - PAGE_SIZE))


class VersionContentScreen(Screen[None]):
    """Show the full text of a verified version."""

    def __init__(
        self, context: ApplicationContext, artifact: Artifact, version_number: int
    ) -> None:
        super().__init__()
        self._app_context = context
        self._artifact = artifact
        self._version_number = version_number
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="history-panel"):
            yield Static(
                f"v{self._version_number} · {self._artifact.title}",
                id="history-title",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.history.VersionContentScreen.compose.001"),
                id="history-status",
                markup=False,
            )
            with VerticalScroll(id="version-scroll"):
                yield Static("", id="version-body", markup=False)
            yield Static(t("hint.esc_back_quit"), id="key-hints", markup=False)
        yield Footer()

    async def on_mount(self) -> None:
        try:
            stored = await self._app_context.artifact_store.read_version(
                self._artifact.id, self._version_number
            )
        except Exception as error:
            _report_error(self, self._app_context, error)
            return
        version = stored.version
        metadata = Text()
        metadata.append(
            t(
                "interface.screens.history.VersionContentScreen.on_mount.001",
                p1=version.version_number,
            ),
            style="bold",
        )
        metadata.append(
            t("interface.screens.history.VersionContentScreen.on_mount.002", p1=version.size_bytes)
        )
        metadata.append(
            t(
                "extra5.interface.screens.history.VersionContentScreen.on_mount.001",
                p1=version.author
                or t("extra3.interface.screens.history.VersionContentScreen.on_mount.001"),
            )
        )
        metadata.append(
            t(
                "extra5.interface.screens.history.VersionContentScreen.on_mount.002",
                p1=version.origin.value,
            )
        )
        metadata.append(
            t(
                "extra5.interface.screens.history.VersionContentScreen.on_mount.003",
                p1=version.note
                or t("extra3.interface.screens.history.VersionContentScreen.on_mount.002"),
            )
        )
        metadata.append(f"Hash: {version.content_hash}\n")
        metadata.append(
            t(
                "extra5.interface.screens.history.VersionContentScreen.on_mount.004",
                p1=version.relative_path,
            )
        )
        metadata.append(redact_text(stored.content))
        self.query_one("#version-body", Static).update(metadata)
        self.query_one("#history-status", Static).update(
            t("extra3.interface.screens.history.VersionContentScreen.on_mount.003")
        )
        self.ready.set()


class VersionDiffScreen(Screen[None]):
    """Show a unified diff between two verified versions."""

    def __init__(
        self,
        context: ApplicationContext,
        artifact: Artifact,
        from_version: int,
        to_version: int,
    ) -> None:
        super().__init__()
        self._app_context = context
        self._artifact = artifact
        self._from_version = from_version
        self._to_version = to_version
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="history-panel"):
            yield Static(
                f"Diff v{self._from_version} → v{self._to_version} · {self._artifact.title}",
                id="history-title",
                markup=False,
            )
            yield Static(
                t("extra4.interface.screens.history.VersionDiffScreen.compose.001"),
                id="history-status",
                markup=False,
            )
            with VerticalScroll(id="version-scroll"):
                yield Static("", id="diff-body", markup=False)
            yield Static(t("hint.esc_back_quit"), id="key-hints", markup=False)
        yield Footer()

    async def on_mount(self) -> None:
        try:
            diff = await self._app_context.artifact_store.diff_versions(
                self._artifact.id, self._from_version, self._to_version
            )
        except Exception as error:
            _report_error(self, self._app_context, error)
            return
        body = (
            redact_text(diff)
            if diff
            else t("extra3.interface.screens.history.VersionDiffScreen.on_mount.001")
        )
        self.query_one("#diff-body", Static).update(body)
        self.query_one("#history-status", Static).update(
            t("extra3.interface.screens.history.VersionDiffScreen.on_mount.002")
        )
        self.ready.set()
