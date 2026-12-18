from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.pilot import Pilot

from pse.application.artifacts import ArtifactStore
from pse.application.ports import Repositories
from pse.domain.errors import PSEError
from pse.domain.models import ArtifactKind, Project
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.history import (
    ArtifactVersionsScreen,
    HistoryScreen,
    VersionContentScreen,
    VersionDiffScreen,
)
from pse.interface.screens.main_menu import MainMenuScreen

HISTORY_INDEX = 5


async def _open_history(app: PSEApp, pilot: Pilot[None]) -> HistoryScreen:
    await asyncio.wait_for(app.startup_done.wait(), timeout=10)
    await pilot.pause()
    for _ in range(HISTORY_INDEX):
        await pilot.press("down")
    await pilot.press("enter")
    await pilot.pause()
    assert isinstance(app.screen, HistoryScreen)
    await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
    await pilot.pause()
    return app.screen


async def _seed_artifact(artifact_store: ArtifactStore, repositories: Repositories) -> None:
    project = Project(name="History")
    await repositories.projects.add(project)
    await artifact_store.create_artifact(
        project_id=project.id,
        kind=ArtifactKind.PROMPT,
        title="History prompt",
        relative_path="prompts/history.md",
        content="primera\n",
        note="v1",
    )
    artifacts = await repositories.artifacts.list()
    assert len(artifacts.items) == 1
    await artifact_store.save_version(artifacts.items[0].id, "primera\nsegunda\n", note="v2")


@pytest.mark.asyncio
async def test_history_empty_state(settings: Settings) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        history = await _open_history(app, pilot)
        assert history.query_one("#history-status").renderable == "No hay artefactos."
        assert len(history.query_one("#history-list").children) == 0
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_history_content_and_diff_navigation(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    await _seed_artifact(artifact_store, repositories)
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        history = await _open_history(app, pilot)
        assert len(history.query_one("#history-list").children) == 1
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        versions = app.screen.query_one("#version-list")
        assert len(versions.children) == 2

        await pilot.press("down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, VersionContentScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        body = app.screen.query_one("#version-body").renderable
        assert "primera" in body.plain
        assert "segunda" in body.plain

        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await pilot.press("d")
        await pilot.pause()
        assert isinstance(app.screen, VersionDiffScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        diff = app.screen.query_one("#diff-body").renderable
        assert "+segunda" in diff
        for expected_screen in (ArtifactVersionsScreen, HistoryScreen, MainMenuScreen):
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, expected_screen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_history_integrity_error_is_readable(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    await _seed_artifact(artifact_store, repositories)
    artifact = (await repositories.artifacts.list()).items[0]
    version = await repositories.artifact_versions.get_by_number(artifact.id, 1)
    assert version is not None
    snapshot = artifact_store.root / version.relative_path
    snapshot.write_text("alterado\n", encoding="utf-8")

    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _open_history(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.allow_back is True
        message = app.screen.query_one("#error-message").renderable
        assert "no coincide" in message
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, VersionContentScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_history_pagination_keyboard(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    project = Project(name="Many")
    await repositories.projects.add(project)
    for index in range(21):
        await artifact_store.create_artifact(
            project_id=project.id,
            kind=ArtifactKind.OTHER,
            title=f"Item {index:02d}",
            relative_path=f"items/{index:02d}.md",
            content=f"content {index}\n",
        )
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        history = await _open_history(app, pilot)
        list_view = history.query_one("#history-list")
        assert len(list_view.children) == 20
        assert "1-20 de 21" in str(history.query_one("#history-status").renderable)
        await pilot.press("n")
        await pilot.pause()
        assert len(history.query_one("#history-list").children) == 1
        assert "21-21 de 21" in str(history.query_one("#history-status").renderable)
        await pilot.press("p")
        await pilot.pause()
        assert "1-20 de 21" in str(history.query_one("#history-status").renderable)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_history_load_error_opens_readable_screen(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del artifact_store, repositories

    async def fail_list(**kwargs: object) -> object:
        del kwargs
        raise RuntimeError("simulated history failure")

    app = PSEApp(settings)
    monkeypatch.setattr(app, "context", None)
    async with app.run_test(size=(100, 30)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        assert app.context is not None
        monkeypatch.setattr(app.context.artifact_store, "list_artifacts", fail_list)
        for _ in range(HISTORY_INDEX):
            await pilot.press("down")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.allow_back is True
        await pilot.press("q")


@pytest.mark.asyncio
async def test_versions_pagination_and_diff_requires_previous(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    await _seed_artifact(artifact_store, repositories)
    artifact = (await repositories.artifacts.list()).items[0]
    for number in range(3, 22):
        await artifact_store.save_version(artifact.id, f"version {number}\n", note=f"v{number}")

    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _open_history(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        versions = app.screen.query_one("#version-list")
        assert len(versions.children) == 20
        await pilot.press("d")
        await pilot.pause()
        status = str(app.screen.query_one("#history-status").renderable)
        assert "posterior a la primera" in status
        await pilot.press("n")
        await pilot.pause()
        assert len(app.screen.query_one("#version-list").children) == 1
        await pilot.press("p")
        await pilot.pause()
        assert len(app.screen.query_one("#version-list").children) == 20
        await pilot.press("q")


@pytest.mark.asyncio
async def test_diff_failure_opens_readable_screen(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_artifact(artifact_store, repositories)
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _open_history(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        assert app.context is not None

        async def fail_diff(*args: object, **kwargs: object) -> str:
            del args, kwargs
            raise RuntimeError("simulated diff failure")

        monkeypatch.setattr(app.context.artifact_store, "diff_versions", fail_diff)
        await pilot.press("down", "d")
        await pilot.pause()
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.allow_back is True
        await pilot.press("q")


@pytest.mark.asyncio
async def test_versions_load_error_opens_readable_screen(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _seed_artifact(artifact_store, repositories)
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _open_history(app, pilot)
        assert app.context is not None

        async def fail_versions(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("simulated versions failure")

        monkeypatch.setattr(app.context.artifact_store, "list_versions", fail_versions)
        await pilot.press("enter")
        await pilot.pause()
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        assert app.screen.allow_back is True
        await pilot.press("q")


@pytest.mark.asyncio
async def test_history_guards_and_invalid_selection_are_noops(
    settings: Settings,
) -> None:
    from types import SimpleNamespace

    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        history = await _open_history(app, pilot)
        history._loading = True
        await history._load_page(0)
        history._loading = False
        history._page = None
        history.on_list_view_selected(SimpleNamespace(list_view=SimpleNamespace(index=0)))
        assert isinstance(app.screen, HistoryScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_versions_guards_and_diff_without_page_are_noops(
    settings: Settings,
    artifact_store: ArtifactStore,
    repositories: Repositories,
) -> None:
    from types import SimpleNamespace

    await _seed_artifact(artifact_store, repositories)
    app = PSEApp(settings)
    async with app.run_test(size=(120, 32)) as pilot:
        await _open_history(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, ArtifactVersionsScreen)
        versions = app.screen
        await asyncio.wait_for(versions.ready.wait(), timeout=5)
        versions._page = None
        versions.action_show_diff()
        versions.on_list_view_selected(SimpleNamespace(list_view=SimpleNamespace(index=99)))
        assert isinstance(app.screen, ArtifactVersionsScreen)
        await pilot.press("q")


def test_report_error_fallback_without_pse_app(tmp_path: Path) -> None:
    from types import SimpleNamespace

    from pse.interface.screens.history import _report_error

    pushed: list[object] = []

    class FakeApp:
        def push_screen(self, screen: object) -> None:
            pushed.append(screen)

    class FakeScreen:
        app = FakeApp()

    context = SimpleNamespace(log_path=tmp_path / "log.txt")
    _report_error(FakeScreen(), context, PSEError("fallback"))
    assert len(pushed) == 1
    assert isinstance(pushed[0], ErrorScreen)
