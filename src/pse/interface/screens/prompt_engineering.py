"""Prompt Engineering screens: sessions, interview, specification panel."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from uuid import UUID

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    LoadingIndicator,
    Static,
    TextArea,
)
from textual.worker import Worker

from pse.application.interview.engine import InterviewService
from pse.application.interview.models import InterviewSnapshot
from pse.application.pagination import Page
from pse.bootstrap import ApplicationContext
from pse.domain.interview import ContradictionStatus, QuestionStatus
from pse.domain.models import Session, SessionKind, SpecificationStatus

logger = logging.getLogger(__name__)

SESSION_PAGE_SIZE = 30


def _provider_label(context: ApplicationContext) -> str:
    provider = context.settings.ai_provider
    if provider == "fake":
        return "fake · determinista, sin red"
    return f"{provider} · modelo {context.settings.ai_model}"


def _status_text(snapshot: InterviewSnapshot) -> str:
    sufficiency = snapshot.sufficiency
    if snapshot.session.status.value == "completed":
        return f"Cerrada · {snapshot.interview.closure_reason or 'sin motivo'} · 100 %"
    return (
        f"{sufficiency.progress_percent} % de dimensiones obligatorias confirmadas · "
        f"{len(sufficiency.missing_required)} pendientes · "
        f"{sufficiency.open_contradictions} contradicciones abiertas"
    )


def _specification_text(snapshot: InterviewSnapshot) -> Text:
    text = Text()
    for title, status in (
        ("CONFIRMADO", SpecificationStatus.CONFIRMED),
        ("INFERIDO", SpecificationStatus.INFERRED),
        ("PENDIENTE", SpecificationStatus.PENDING),
    ):
        items = [item for item in snapshot.specification.items if item.status is status]
        text.append(f"{title}\n", style="bold")
        if not items:
            text.append("  (sin elementos)\n", style="dim")
        for item in items:
            text.append(f"  [{item.dimension}] {item.statement}\n")
        text.append("\n")
    text.append("CONTRADICCIONES\n", style="bold")
    open_contradictions = [
        item for item in snapshot.contradictions if item.status is ContradictionStatus.OPEN
    ]
    if not open_contradictions:
        text.append("  (ninguna abierta)\n", style="dim")
    for contradiction in open_contradictions:
        text.append(f"  {contradiction.dimension}: {contradiction.description}\n", style="italic")
    text.append("\nPREGUNTAS\n", style="bold")
    active = [
        item
        for item in snapshot.questions
        if item.status in {QuestionStatus.ASKED, QuestionStatus.OPEN}
    ]
    if not active:
        text.append("  (ninguna abierta)\n", style="dim")
    for question in active:
        text.append(f"  {question.dimension}: {question.text}\n")
    text.append("\nSUFICIENCIA\n", style="bold")
    text.append(f"  {_status_text(snapshot)}\n")
    text.append(f"  modelo sugiere: {'sí' if snapshot.sufficiency.model_suggested else 'no'}\n")
    if snapshot.interview.specification_artifact_id is not None:
        text.append("  especificación guardada como artefacto\n", style="dim")
    return text


def _conversation_text(snapshot: InterviewSnapshot) -> Text:
    text = Text()
    for turn in snapshot.turns.items:
        if turn.status.value == "failed":
            text.append(f"[{turn.action.value} error] {turn.content}\n", style="red")
            continue
        prefix = "Tú" if turn.role.value == "user" else "Entrevistador"
        text.append(f"{prefix} · {turn.action.value}\n", style="bold")
        text.append(f"{turn.content}\n\n")
    if not snapshot.turns.items:
        text.append("Todavía no hay turnos.", style="dim")
    return text


class PromptEngineeringScreen(Screen[None]):
    """List recoverable interviews and start a new one."""

    BINDINGS = [
        Binding("n", "new_interview", "Nueva entrevista"),
    ]

    def __init__(
        self, context: ApplicationContext, *, kind: SessionKind = SessionKind.PROMPT
    ) -> None:
        super().__init__()
        self._app_context = context
        self._kind = kind
        self._page: Page[Session] | None = None
        self.ready = asyncio.Event()

    @property
    def _service(self) -> InterviewService:
        if self._kind is SessionKind.SKILL:
            return self._app_context.skill_interview_service
        return self._app_context.interview_service

    @property
    def _is_skill(self) -> bool:
        return self._kind is SessionKind.SKILL

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="pe-panel"):
            yield Static("Prompt Engineering", id="pe-title", markup=False)
            yield Static(
                "Entrevista adaptativa para construir una especificación viva. "
                "No se genera todavía el prompt final.",
                id="pe-subtitle",
                markup=False,
            )
            yield Static("Cargando sesiones…", id="pe-status", markup=False)
            yield ListView(id="pe-sessions")
            yield Static(
                "↑/↓ Navegar · Enter Reanudar · N Nueva entrevista · Esc Volver · Q Salir",
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        self.query_one("#pe-sessions", ListView).focus()
        await self._load()

    async def on_screen_resume(self) -> None:
        await self._load()

    async def _load(self) -> None:
        try:
            page = await self._service.list_interviews(limit=SESSION_PAGE_SIZE, kind=self._kind)
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._page = page
        list_view = self.query_one("#pe-sessions", ListView)
        await list_view.clear()
        for index, session in enumerate(page.items):
            await list_view.append(
                ListItem(
                    Label(
                        f"{session.title} · {session.status.value} · "
                        f"{session.updated_at.strftime('%Y-%m-%d %H:%M')}",
                        markup=False,
                    ),
                    id=f"pe-session-{index}",
                )
            )
        if page.items:
            list_view.index = 0
            list_view.focus()
        self.query_one("#pe-status", Static).update(
            "No hay entrevistas todavía. Pulsa N para crear una."
            if page.total == 0
            else f"{page.total} entrevista(s) recuperable(s)."
        )
        self.ready.set()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if self._page is None:
            return
        index = event.list_view.index
        if index is None or index < 0 or index >= len(self._page.items):
            return
        session = self._page.items[index]
        self.app.push_screen(
            InterviewScreen(
                self._app_context,
                session.id,
                service=self._service,
                kind=self._kind,
            )
        )

    def action_new_interview(self) -> None:
        self.app.push_screen(
            NewInterviewScreen(self._app_context, service=self._service, kind=self._kind)
        )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class NewInterviewScreen(Screen[None]):
    """Collect project, title and initial idea."""

    BINDINGS = [Binding("ctrl+s", "start", "Iniciar", priority=True)]

    def __init__(
        self,
        context: ApplicationContext,
        *,
        service: InterviewService | None = None,
        kind: SessionKind = SessionKind.PROMPT,
    ) -> None:
        super().__init__()
        self._app_context = context
        self._service = service or context.interview_service
        self._kind = kind
        self._working = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="new-interview-panel"):
            yield Static(
                "Nueva skill" if self._kind is SessionKind.SKILL else "Nueva entrevista",
                id="pe-title",
                markup=False,
            )
            yield Static(
                f"Proveedor activo: {_provider_label(self._app_context)}",
                id="new-provider",
                markup=False,
            )
            if self._app_context.interview_model_error:
                yield Static(
                    f"Proveedor no disponible: {self._app_context.interview_model_error}",
                    id="new-provider-error",
                    markup=False,
                )
            yield Static("Proyecto", classes="field-label", markup=False)
            yield Input(value="Prompt Engineering", id="project-name")
            yield Static("Idea inicial (multilínea)", classes="field-label", markup=False)
            yield TextArea(
                "",
                id="initial-idea",
                soft_wrap=True,
                tab_behavior="focus",
            )
            yield Static(
                "Contexto de proyecto (ID de paquete aprobado, opcional)",
                classes="field-label",
                markup=False,
            )
            yield Input(placeholder="ID de paquete aprobado", id="knowledge-package")
            yield LoadingIndicator(id="new-activity")
            yield Static(
                "Ctrl+S Iniciar · Esc Volver · Q Salir",
                id="new-status",
                markup=False,
            )
            yield Static("Ctrl+S Iniciar · Esc Volver · Q Salir", id="key-hints", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#initial-idea", TextArea).focus()

    async def action_start(self) -> None:
        if self._working:
            return
        project_name = self.query_one("#project-name", Input).value.strip()
        idea = self.query_one("#initial-idea", TextArea).text.strip()
        if not project_name or not idea:
            self.query_one("#new-status", Static).update(
                "El proyecto y la idea inicial son obligatorios."
            )
            return
        self._working = True
        self.query_one("#new-activity", LoadingIndicator).display = True
        self.query_one("#new-status", Static).update("Creando sesión y consultando al proveedor…")
        try:
            project = await self._service.get_or_create_project(project_name)
            title = idea.splitlines()[0].strip()[:100] or (
                "Entrevista de skill" if self._kind is SessionKind.SKILL else "Entrevista de prompt"
            )
            result = await self._service.start_interview(
                project_id=project.id,
                title=title,
                idea=idea,
                kind=self._kind,
            )
            package_raw = self.query_one("#knowledge-package", Input).value.strip()
            knowledge_note = ""
            if package_raw:
                try:
                    package_id = UUID(package_raw)
                    await self._app_context.knowledge_service.attach_to_session(
                        result.snapshot.session.id, package_id
                    )
                    added = await self._app_context.knowledge_service.prefill_specification(
                        result.snapshot.session.id, package_id
                    )
                    contradictions = (
                        await self._app_context.knowledge_service.detect_contradictions(
                            result.snapshot.session.id
                        )
                    )
                except Exception as error:
                    self._report(error)
                    knowledge_note = "La sesión se creó, pero el contexto no se pudo adjuntar."
                else:
                    knowledge_note = (
                        f"Contexto de proyecto adjunto: {len(added)} inferencia(s), "
                        f"{len(contradictions)} contradicción(es) abiertas."
                    )
        except Exception as error:
            self._working = False
            self.query_one("#new-activity", LoadingIndicator).display = False
            self._report(error)
            self.query_one("#new-status", Static).update(
                "No se pudo iniciar la entrevista. Revisa el error y vuelve a intentarlo."
            )
            return
        self._working = False
        self.query_one("#new-activity", LoadingIndicator).display = False
        if knowledge_note:
            self.query_one("#new-status", Static).update(knowledge_note)
        self.app.switch_screen(
            InterviewScreen(
                self._app_context,
                result.snapshot.session.id,
                service=self._service,
                kind=self._kind,
            )
        )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class InterviewScreen(Screen[None]):
    """Conversation plus live specification panel."""

    BINDINGS = [
        Binding("ctrl+s", "submit", "Enviar", priority=True),
        Binding("ctrl+x", "cancel", "Cancelar", priority=True),
        Binding("ctrl+g", "confirm_all", "Confirmar inferencias", priority=True),
        Binding("ctrl+r", "reject_all", "Rechazar inferencias", priority=True),
        Binding("ctrl+t", "retry", "Reintentar", priority=True),
        Binding("f2", "save_specification", "Guardar especificación", priority=True),
        Binding("f3", "force_close", "Cerrar con pendientes", priority=True),
        Binding("f5", "prompt_workspace", "Generar prompt", priority=True),
    ]

    def __init__(
        self,
        context: ApplicationContext,
        session_id: UUID,
        *,
        service: InterviewService | None = None,
        kind: SessionKind = SessionKind.PROMPT,
    ) -> None:
        super().__init__()
        self._app_context = context
        self._session_id = session_id
        self._service = service or context.interview_service
        self._kind = kind
        self._snapshot: InterviewSnapshot | None = None
        self._worker: Worker[None] | None = None
        self.ready = asyncio.Event()

    @property
    def session_id(self) -> UUID:
        return self._session_id

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="interview-panel"):
            yield Static(
                "Entrevista de skill"
                if self._kind is SessionKind.SKILL
                else "Entrevista de prompt",
                id="pe-title",
                markup=False,
            )
            yield Static(
                f"Proveedor activo: {_provider_label(self._app_context)}",
                id="interview-provider",
                markup=False,
            )
            yield Static("Contexto de proyecto: no adjunto", id="interview-knowledge", markup=False)
            with Horizontal(id="interview-layout"):
                with VerticalScroll(id="conversation-scroll"):
                    yield Static("Cargando entrevista…", id="conversation", markup=False)
                with VerticalScroll(id="spec-scroll"):
                    yield Static("Cargando especificación…", id="specification", markup=False)
            yield LoadingIndicator(id="interview-activity")
            yield TextArea(
                "",
                id="answer",
                soft_wrap=True,
                tab_behavior="focus",
            )
            yield Static("", id="interview-status", markup=False)
            yield Static(
                "Ctrl+S Enviar · Ctrl+G Confirmar · Ctrl+R Rechazar · Ctrl+T Reintentar · "
                "F2 Guardar · F3 Cerrar · F5 Prompt · Ctrl+X Cancelar · Esc Volver · Q Salir",
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        await self._load()
        self.query_one("#answer", TextArea).focus()

    async def on_screen_resume(self) -> None:
        await self._load()

    async def _load(self) -> None:
        try:
            snapshot = await self._service.resume(self._session_id)
            session_context = await self._app_context.knowledge_service.context_for_session(
                self._session_id
            )
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._apply(snapshot)
        if session_context is not None and session_context.package_id is not None:
            self.query_one("#interview-knowledge", Static).update(
                f"Contexto de proyecto: paquete {session_context.package_id} adjunto."
            )
        self.ready.set()

    def _apply(self, snapshot: InterviewSnapshot) -> None:
        self._snapshot = snapshot
        self.query_one("#conversation", Static).update(_conversation_text(snapshot))
        self.query_one("#specification", Static).update(_specification_text(snapshot))
        self.query_one("#interview-status", Static).update(_status_text(snapshot))
        if snapshot.session.status.value == "completed":
            self.query_one("#answer", TextArea).disabled = True
            self.query_one("#interview-status", Static).update(
                f"{_status_text(snapshot)} · Sesión cerrada; usa F2 para guardar otra versión."
            )
        self.query_one("#answer", TextArea).focus()

    def _start_worker(self, coroutine: Coroutine[None, None, None]) -> None:
        self._worker = self.run_worker(
            coroutine,
            exclusive=True,
            exit_on_error=False,
            name="interview-worker",
        )

    def _set_busy(self, busy: bool) -> None:
        self.query_one("#interview-activity", LoadingIndicator).display = busy
        completed = (
            self._snapshot is not None and self._snapshot.session.status.value == "completed"
        )
        self.query_one("#answer", TextArea).disabled = busy or completed
        if busy:
            self.query_one("#interview-status", Static).update(
                "Trabajando… puedes cancelar con Ctrl+X."
            )

    async def _submit(self) -> None:
        if self._snapshot is None:
            return
        text = self.query_one("#answer", TextArea).text.strip()
        if not text:
            self.query_one("#interview-status", Static).update(
                "Escribe una respuesta antes de enviar."
            )
            return
        self._set_busy(True)
        try:
            result = await self._service.submit_answer(self._snapshot.session.id, text)
        except asyncio.CancelledError:
            self.query_one("#interview-status", Static).update(
                "Turno cancelado; el usuario puede reintentarlo con Ctrl+T."
            )
            return
        except Exception as error:
            self._report(error)
            self.query_one("#interview-status", Static).update(
                "El turno quedó guardado. Pulsa Ctrl+T para reintentar."
            )
            return
        else:
            self._apply(result.snapshot)
            self.query_one("#answer", TextArea).text = ""
            self.query_one("#interview-status", Static).update(
                "Turno aplicado. " + _status_text(result.snapshot)
            )
        finally:
            self._set_busy(False)

    async def _confirm(self, *, confirm: bool) -> None:
        if self._snapshot is None:
            return
        self._set_busy(True)
        try:
            if confirm:
                result = await self._service.confirm_inferences(self._snapshot.session.id)
            else:
                result = await self._service.reject_inferences(self._snapshot.session.id)
        except Exception as error:
            self._report(error)
        else:
            self._apply(result.snapshot)
        finally:
            self._set_busy(False)

    async def _retry(self) -> None:
        if self._snapshot is None:
            return
        self._set_busy(True)
        try:
            result = await self._service.retry_last(self._snapshot.session.id)
        except Exception as error:
            self._report(error)
        else:
            self._apply(result.snapshot)
        finally:
            self._set_busy(False)

    async def _save(self) -> None:
        if self._snapshot is None:
            return
        self._set_busy(True)
        try:
            artifact = await self._service.save_specification(self._snapshot.session.id)
        except Exception as error:
            self._report(error)
        else:
            await self._load()
            self.query_one("#interview-status", Static).update(
                f"Especificación guardada como artefacto {artifact.id} "
                f"(v{artifact.current_version})."
            )
        finally:
            self._set_busy(False)

    async def _close(self) -> None:
        if self._snapshot is None:
            return
        self._set_busy(True)
        try:
            snapshot = await self._service.force_close(
                self._snapshot.session.id,
                reason="Cierre explícito del usuario; la especificación puede tener pendientes.",
            )
        except Exception as error:
            self._report(error)
        else:
            self._apply(snapshot)
        finally:
            self._set_busy(False)

    def action_submit(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._submit())

    def action_cancel(self) -> None:
        if self._worker is not None and self._worker.is_running:
            self._worker.cancel()
            self.query_one("#interview-status", Static).update("Cancelando turno…")

    def action_confirm_all(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._confirm(confirm=True))

    def action_reject_all(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._confirm(confirm=False))

    def action_retry(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._retry())

    def action_save_specification(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._save())

    def action_force_close(self) -> None:
        if not self._worker_is_running():
            self._start_worker(self._close())

    def action_prompt_workspace(self) -> None:
        if self._kind is SessionKind.SKILL:
            from pse.interface.screens.skill_workspace import SkillWorkspaceScreen

            if self._snapshot is None or self._snapshot.session.status.value != "completed":
                self.query_one("#interview-status", Static).update(
                    "Cierra la entrevista antes de generar la skill."
                )
                return
            self.app.push_screen(SkillWorkspaceScreen(self._app_context, self._session_id))
            return
        from pse.interface.screens.prompt_workspace import PromptWorkspaceScreen

        if self._snapshot is None or self._snapshot.session.status.value != "completed":
            self.query_one("#interview-status", Static).update(
                "Cierra la entrevista antes de generar el prompt."
            )
            return
        self.app.push_screen(PromptWorkspaceScreen(self._app_context, self._session_id))

    def _worker_is_running(self) -> bool:
        return bool(self._worker is not None and self._worker.is_running)

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


class SkillCreationScreen(PromptEngineeringScreen):
    """Skill Creation list and new-skill entry point."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__(context, kind=SessionKind.SKILL)
