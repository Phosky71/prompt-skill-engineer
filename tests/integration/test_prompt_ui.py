from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from textual.widgets import Input, ListView, TextArea

from pse.domain.models import SpecificationStatus
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.history import HistoryScreen
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.prompt_engineering import (
    InterviewScreen,
    NewInterviewScreen,
    PromptEngineeringScreen,
    SkillCreationScreen,
)
from pse.interface.screens.prompt_workspace import PromptWorkspaceScreen
from pse.interface.screens.settings import SettingsScreen
from pse.interface.screens.skill_workspace import SkillWorkspaceScreen


async def _wait_until(pilot, predicate, timeout: float = 8.0) -> None:
    elapsed = 0.0
    while elapsed < timeout:
        await pilot.pause(0.02)
        if predicate():
            return
        elapsed += 0.02
    raise AssertionError("condition was not reached")


async def _open_prompt(app: PSEApp, pilot) -> PromptEngineeringScreen:
    await asyncio.wait_for(app.startup_done.wait(), timeout=10)
    await pilot.pause()
    await pilot.press("enter")
    await pilot.pause()
    assert isinstance(app.screen, PromptEngineeringScreen)
    await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
    return app.screen


@pytest.mark.asyncio
async def test_prompt_engineering_full_ui_flow(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        prompt = await _open_prompt(app, pilot)
        assert "No hay entrevistas" in str(prompt.query_one("#pe-status").renderable)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewInterviewScreen)
        assert "fake · determinista" in str(app.screen.query_one("#new-provider").renderable)
        app.screen.query_one("#project-name", Input).value = "UI project"
        app.screen.query_one(
            "#initial-idea", TextArea
        ).text = "Quiero un prompt para revisar propuestas técnicas."
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        assert "fake · determinista" in str(interview.query_one("#interview-provider").renderable)
        assert "CONFIRMADO" in str(interview.query_one("#specification").renderable.plain)
        assert interview.query_one("#interview-status").renderable

        interview.query_one("#answer", TextArea).text = "Equipo de producto"
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "Turno aplicado" in str(interview.query_one("#interview-status").renderable),
        )
        interview.query_one("#answer", TextArea).text = "Informe en Markdown"
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "Turno aplicado" in str(interview.query_one("#interview-status").renderable),
        )
        await pilot.press("ctrl+g")
        await _wait_until(
            pilot,
            lambda: "Cerrada" in str(interview.query_one("#interview-status").renderable),
        )
        assert interview._snapshot is not None
        assert interview._snapshot.session.status.value == "completed"
        assert interview._snapshot.interview.specification_artifact_id is not None
        await pilot.press("f2")
        await _wait_until(
            pilot,
            lambda: (
                "Especificación guardada"
                in str(interview.query_one("#interview-status").renderable)
            ),
        )
        await pilot.press("f5")
        await _wait_until(pilot, lambda: isinstance(app.screen, PromptWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        assert "Aún no hay prompt generado" in str(
            workspace.query_one("#prompt-workspace-status").renderable
        )
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Genera el prompt"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "Ejecuta la revisión"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+s")
        for key in ("a", "m", "e", "ctrl+a"):
            await pilot.press(key)
            await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, PromptWorkspaceScreen)
        await pilot.press("g")
        await _wait_until(
            pilot,
            lambda: (
                "Prompt generado" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Revisión determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta aceptada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Nueva versión" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        export_path = tmp_path / "exported-prompt.md"
        workspace.query_one("#export-path", Input).value = str(export_path)
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "exportado" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        assert export_path.exists()
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Revisión determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert workspace._workspace is not None
        workspace.query_one("#proposal-list", ListView).index = (
            len(workspace._workspace.proposals) - 1
        )
        await pilot.press("d")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta rechazada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Revisión determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+a")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta aceptada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+d")
        await pilot.pause()
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Nueva versión" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert workspace._workspace is not None
        assert workspace._workspace.artifact is not None
        assert app.context is not None
        manual = app.context.artifact_store.root / workspace._workspace.artifact.relative_path
        manual.write_text("# Manual\n", encoding="utf-8")
        await pilot.press("m")
        await pilot.pause()
        assert not isinstance(app.screen, ErrorScreen), (
            app.screen.query_one("#error-message").renderable
            if isinstance(app.screen, ErrorScreen)
            else ""
        )
        await _wait_until(
            pilot,
            lambda: "adoptada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        workspace.query_one("#export-path", Input).value = ""
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "exportado" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("e")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptWorkspaceScreen)
        await pilot.press("a")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptWorkspaceScreen)
        assert app.context is not None

        async def fail_proposals(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("proposals failed")

        monkeypatch.setattr(app.context.prompt_service, "create_proposals", fail_proposals)
        await pilot.press("o")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        async def fail_apply(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("apply failed")

        monkeypatch.setattr(app.context.prompt_service, "apply_accepted", fail_apply)
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        async def fail_generate(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("generate failed")

        monkeypatch.setattr(app.context.prompt_service, "generate", fail_generate)
        await pilot.press("g")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptWorkspaceScreen)

        async def slow_generate(*args: object, **kwargs: object) -> object:
            del args, kwargs
            await asyncio.sleep(30)
            raise AssertionError("cancelled")

        monkeypatch.setattr(app.context.prompt_service, "generate", slow_generate)
        await pilot.press("g")
        await _wait_until(
            pilot,
            lambda: "Trabajando" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+x")
        await _wait_until(
            pilot,
            lambda: "Cancelando" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("h")
        await _wait_until(pilot, lambda: isinstance(app.screen, HistoryScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptWorkspaceScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, InterviewScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptEngineeringScreen)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        assert "Cerrada" in str(app.screen.query_one("#interview-status").renderable)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_prompt_ui_error_is_comprehensible_and_retry_is_visible(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(100, 34)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("n")
        await pilot.pause()
        app.screen.query_one("#project-name", Input).value = "Error project"
        app.screen.query_one("#initial-idea", TextArea).text = "Idea"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        assert app.context is not None

        async def fail_submit(*args: object, **kwargs: object) -> object:
            del args, kwargs
            from pse.domain.errors import ProviderNetworkError

            raise ProviderNetworkError("offline", provider="fake", request_id="r1")

        monkeypatch.setattr(app.context.interview_service, "submit_answer", fail_submit)
        interview.query_one("#answer", TextArea).text = "Respuesta"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        assert app.screen.allow_back is True
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, InterviewScreen)
        assert "Reintentar" in str(app.screen.query_one("#key-hints").renderable)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_prompt_screen_is_not_pending_in_menu(settings: Settings) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(100, 30)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, PromptEngineeringScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_ui_cancels_activity_without_losing_turn(
    settings: Settings, interview_service
) -> None:
    project = await interview_service.get_or_create_project("Cancel project")
    await interview_service.start_interview(project_id=project.id, title="Cancel", idea="Idea")
    app = PSEApp(settings)
    async with app.run_test(size=(100, 34)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        assert app.context is not None

        class SlowModel:
            async def complete(self, request: object) -> object:
                del request
                await asyncio.sleep(30)
                raise AssertionError("cancelled request should not complete")

            async def aclose(self) -> None:
                return None

        app.context.interview_service._model = SlowModel()
        interview.query_one("#answer", TextArea).text = "Respuesta lenta"
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "Trabajando" in str(interview.query_one("#interview-status").renderable),
        )
        await pilot.press("ctrl+x")
        await _wait_until(
            pilot,
            lambda: "cancelado" in str(interview.query_one("#interview-status").renderable).lower(),
        )
        assert isinstance(app.screen, InterviewScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_new_interview_validates_fields_and_shows_provider_problem(
    settings_factory,
) -> None:
    settings = settings_factory(ai_provider="reflection")
    app = PSEApp(settings)
    async with app.run_test(size=(110, 36)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewInterviewScreen)
        assert "Proveedor no disponible" in str(
            app.screen.query_one("#new-provider-error").renderable
        )
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "obligatorios" in str(app.screen.query_one("#new-status").renderable),
        )
        app.screen.query_one("#initial-idea", TextArea).text = "Idea"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, NewInterviewScreen)
        assert "No se pudo iniciar" in str(app.screen.query_one("#new-status").renderable)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_interview_guards_empty_answer_and_surfaces_action_errors(
    settings: Settings, interview_service
) -> None:
    project = await interview_service.get_or_create_project("Actions")
    await interview_service.start_interview(project_id=project.id, title="Actions", idea="Idea")
    app = PSEApp(settings)
    async with app.run_test(size=(110, 38)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Escribe una respuesta" in str(interview.query_one("#interview-status").renderable)
            ),
        )
        interview.query_one("#answer", TextArea).text = "Equipo de producto"
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "Turno aplicado" in str(interview.query_one("#interview-status").renderable),
        )
        await pilot.press("ctrl+r")
        await _wait_until(
            pilot,
            lambda: (
                interview._snapshot is not None
                and not any(
                    item.status is SpecificationStatus.INFERRED
                    for item in interview._snapshot.specification.items
                )
            ),
        )
        await pilot.press("ctrl+t")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, InterviewScreen)
        await pilot.press("f3")
        await _wait_until(
            pilot,
            lambda: "Cerrada" in str(app.screen.query_one("#interview-status").renderable),
        )
        await pilot.press("q")


@pytest.mark.asyncio
async def test_interview_loads_once_on_push_and_reloads_on_resume(
    settings: Settings, interview_service, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = await interview_service.get_or_create_project("Load")
    await interview_service.start_interview(project_id=project.id, title="Load", idea="Idea")
    original_load = InterviewScreen._load
    calls = 0

    async def counted_load(self) -> None:
        nonlocal calls
        calls += 1
        await original_load(self)

    monkeypatch.setattr(InterviewScreen, "_load", counted_load)
    app = PSEApp(settings)
    async with app.run_test(size=(110, 38)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        await pilot.pause()
        assert calls == 1
        assert app.context is not None
        app.push_screen(SettingsScreen(app.context))
        await _wait_until(pilot, lambda: isinstance(app.screen, SettingsScreen))
        await pilot.press("escape")
        await _wait_until(pilot, lambda: app.screen is interview)
        await pilot.pause()
        assert calls == 2
        await pilot.press("q")


@pytest.mark.asyncio
async def test_interview_action_errors_are_reported(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(110, 38)) as pilot:
        await _open_prompt(app, pilot)
        await pilot.press("n")
        await pilot.pause()
        app.screen.query_one("#initial-idea", TextArea).text = "Idea"
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)

        await pilot.press("ctrl+g")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        await pilot.press("ctrl+t")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        assert app.context is not None

        async def fail_save(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("save failed")

        monkeypatch.setattr(app.context.interview_service, "save_specification", fail_save)
        await pilot.press("f2")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        async def fail_close(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("close failed")

        monkeypatch.setattr(app.context.interview_service, "force_close", fail_close)
        await pilot.press("f3")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()

        async def fail_resume(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("load failed")

        monkeypatch.setattr(app.context.interview_service, "resume", fail_resume)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, PromptEngineeringScreen)
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        monkeypatch.undo()
        for _ in range(3):
            await pilot.press("escape")
            await pilot.pause()
            if isinstance(app.screen, PromptEngineeringScreen):
                break
        assert isinstance(app.screen, PromptEngineeringScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_skill_creation_full_ui_flow(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(120, 42)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("down")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, SkillCreationScreen)
        await asyncio.wait_for(app.screen.ready.wait(), timeout=5)
        await pilot.press("n")
        await pilot.pause()
        assert isinstance(app.screen, NewInterviewScreen)
        app.screen.query_one("#project-name", Input).value = "Skill UI"
        app.screen.query_one(
            "#initial-idea", TextArea
        ).text = "Quiero una skill para revisar la seguridad de cambios."
        await pilot.press("ctrl+s")
        await _wait_until(pilot, lambda: isinstance(app.screen, InterviewScreen))
        interview = app.screen
        await asyncio.wait_for(interview.ready.wait(), timeout=5)
        assert "Entrevista de skill" in str(interview.query_one("#pe-title").renderable)
        interview.query_one(
            "#answer", TextArea
        ).text = "Revisar cambios y señalar riesgos concretos."
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: "Turno aplicado" in str(interview.query_one("#interview-status").renderable),
        )
        await pilot.press("ctrl+g")
        await _wait_until(
            pilot,
            lambda: "Cerrada" in str(interview.query_one("#interview-status").renderable),
        )
        await pilot.press("f5")
        await _wait_until(pilot, lambda: isinstance(app.screen, SkillWorkspaceScreen))
        workspace = app.screen
        await asyncio.wait_for(workspace.ready.wait(), timeout=5)
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Genera la skill" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "Ejecuta la revisión"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+s")
        for key in ("a", "m", "e", "ctrl+a"):
            await pilot.press(key)
            await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, SkillWorkspaceScreen)
        await pilot.press("g")
        await _wait_until(
            pilot,
            lambda: (
                "Skill generada" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert "name:" in str(workspace.query_one("#prompt-view").renderable)
        assert "SKILL.md" in str(workspace.query_one("#review-view").renderable)
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Revisión determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("a")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta aceptada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+s")
        await _wait_until(
            pilot,
            lambda: (
                "Nueva versión" in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        target = tmp_path / "skill-export"
        workspace.query_one("#export-path", Input).value = str(target)
        await pilot.press("e")
        await _wait_until(
            pilot,
            lambda: "exportada" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        assert (target / "SKILL.md").is_file()
        await pilot.press("v")
        await _wait_until(
            pilot,
            lambda: (
                "Revisión determinista + IA"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("o")
        await _wait_until(
            pilot,
            lambda: (
                "propuesta(s) creadas"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert workspace._workspace is not None
        workspace.query_one("#proposal-list", ListView).index = (
            len(workspace._workspace.proposals) - 1
        )
        await pilot.press("d")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta rechazada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        await pilot.press("ctrl+a")
        await pilot.press("ctrl+d")
        await _wait_until(
            pilot,
            lambda: (
                "Propuesta rechazada"
                in str(workspace.query_one("#prompt-workspace-status").renderable)
            ),
        )
        assert app.context is not None

        async def fail_review(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("review failed")

        monkeypatch.setattr(app.context.skill_service, "review", fail_review)
        await pilot.press("v")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SkillWorkspaceScreen)

        async def slow_generate(*args: object, **kwargs: object) -> object:
            del args, kwargs
            await asyncio.sleep(30)
            raise AssertionError("cancelled")

        monkeypatch.setattr(app.context.skill_service, "generate", slow_generate)
        await pilot.press("g")
        await _wait_until(
            pilot,
            lambda: "Trabajando" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("ctrl+x")
        await _wait_until(
            pilot,
            lambda: "Cancelando" in str(workspace.query_one("#prompt-workspace-status").renderable),
        )
        await pilot.press("h")
        await _wait_until(pilot, lambda: isinstance(app.screen, HistoryScreen))
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SkillWorkspaceScreen)
        await pilot.press("q")


@pytest.mark.asyncio
async def test_skill_list_load_error_is_reported(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = PSEApp(settings)
    async with app.run_test(size=(100, 34)) as pilot:
        await asyncio.wait_for(app.startup_done.wait(), timeout=10)
        await pilot.pause()
        assert app.context is not None

        async def fail_list(*args: object, **kwargs: object) -> object:
            del args, kwargs
            raise RuntimeError("list failed")

        monkeypatch.setattr(app.context.skill_interview_service, "list_interviews", fail_list)
        await pilot.press("down")
        await pilot.press("enter")
        await _wait_until(pilot, lambda: isinstance(app.screen, ErrorScreen))
        monkeypatch.undo()
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SkillCreationScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, MainMenuScreen)
        await pilot.press("q")
