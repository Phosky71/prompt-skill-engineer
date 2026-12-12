from __future__ import annotations

import asyncio

import pytest
from textual.widgets import Input, TextArea

from pse.domain.models import SpecificationStatus
from pse.infrastructure.settings import Settings
from pse.interface.app import PSEApp
from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.prompt_engineering import (
    InterviewScreen,
    NewInterviewScreen,
    PromptEngineeringScreen,
)


async def _wait_until(pilot, predicate, timeout: float = 5.0) -> None:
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
async def test_prompt_engineering_full_ui_flow(settings: Settings) -> None:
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
