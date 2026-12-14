"""Context package builder with preview, approval and consent to send."""

from __future__ import annotations

import asyncio
from uuid import UUID

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import (
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Static,
)

from pse.bootstrap import ApplicationContext
from pse.domain.knowledge import (
    KnowledgeContextPackage,
    KnowledgeContextStatus,
    KnowledgeEntry,
)


class KnowledgeContextScreen(Screen[None]):
    BINDINGS = [
        Binding("b", "build", "Construir vista previa", priority=True),
        Binding("a", "approve", "Aprobar", priority=True),
        Binding("s", "send", "Enviar y analizar", priority=True),
        Binding("space", "include", "Incluir/quitar", priority=True),
    ]

    def __init__(self, context: ApplicationContext, project_id: UUID) -> None:
        super().__init__()
        self._app_context = context
        self._project_id = project_id
        self._entries: list[KnowledgeEntry] = []
        self._selected: set[UUID] = set()
        self._package: KnowledgeContextPackage | None = None
        self.ready = asyncio.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="prompt-workspace-panel"):
            yield Static("Paquete de contexto", id="prompt-workspace-title", markup=False)
            yield Static(
                f"Proveedor activo: {self._app_context.settings.ai_provider} · "
                "la vista previa muestra exactamente lo aprobable.",
                id="prompt-workspace-provider",
                markup=False,
            )
            yield Static("Cargando candidatos.", id="prompt-workspace-status", markup=False)
            yield Input(placeholder="Tarea o idea para seleccionar contexto", id="knowledge-task")
            yield Input(
                value="12000", placeholder="Presupuesto de caracteres", id="knowledge-budget"
            )
            yield ListView(id="knowledge-candidates")
            with VerticalScroll(id="knowledge-preview-scroll"):
                yield Static("", id="knowledge-preview", markup=False)
            yield Static(
                "Espacio Incluir/quitar · B Construir · A Aprobar · S Enviar y analizar · "
                "Esc Volver",
                id="key-hints",
                markup=False,
            )
        yield Footer()

    async def on_mount(self) -> None:
        try:
            candidates = await self._app_context.knowledge_service.preview_rank(
                self._project_id, ""
            )
        except Exception as error:
            self._report(error)
            self.ready.set()
            return
        self._entries = [entry for entry, _reason in candidates]
        self._selected = {entry.id for entry in self._entries}
        await self._render_list()
        self.query_one("#knowledge-candidates", ListView).focus()
        self.ready.set()

    async def _render_list(self) -> None:
        list_view = self.query_one("#knowledge-candidates", ListView)
        index = list_view.index
        await list_view.clear()
        for position, entry in enumerate(self._entries):
            mark = "x" if entry.id in self._selected else " "
            await list_view.append(
                ListItem(
                    Label(
                        f"[{mark}] {entry.stable_key} · {entry.type_key} · "
                        f"{entry.state.value} · {entry.freshness.value}",
                        markup=False,
                    ),
                    id=f"candidate-{position}",
                )
            )
        if self._entries:
            list_view.index = min(index or 0, len(self._entries) - 1)
        self.query_one("#prompt-workspace-status", Static).update(
            f"{len(self._selected)}/{len(self._entries)} entrada(s) incluidas."
        )

    def action_include(self) -> None:
        if not self._entries:
            return
        index = self.query_one("#knowledge-candidates", ListView).index
        if index is None or index < 0 or index >= len(self._entries):
            return
        entry_id = self._entries[index].id
        if entry_id in self._selected:
            self._selected.remove(entry_id)
        else:
            self._selected.add(entry_id)
        self._package = None
        self.run_worker(self._render_list(), exclusive=True, exit_on_error=False)

    def action_build(self) -> None:
        task = self.query_one("#knowledge-task", Input).value.strip()
        if not task:
            self.query_one("#prompt-workspace-status", Static).update(
                "Escribe una tarea antes de construir el paquete."
            )
            return
        try:
            budget = int(self.query_one("#knowledge-budget", Input).value)
        except ValueError:
            self.query_one("#prompt-workspace-status", Static).update(
                "El presupuesto debe ser un número entero."
            )
            return
        self.run_worker(self._build(task, budget), exclusive=True, exit_on_error=False)

    async def _build(self, task: str, budget: int) -> None:
        try:
            profile = await self._app_context.knowledge_service.profile(self._project_id)
            policy = profile.policy.model_copy(
                update={"budget_chars": max(500, budget), "budget_tokens": max(100, budget // 4)}
            )
            package = await self._app_context.knowledge_service.create_package(
                self._project_id,
                task=task,
                policy=policy,
                entry_ids=tuple(self._selected),
            )
        except Exception as error:
            self._report(error)
        else:
            self._package = package
            lines = [
                f"Paquete {package.id} · {len(package.items)} entrada(s) · "
                f"{package.content_chars} caracteres · ~{package.estimated_tokens} tokens",
                f"Hash de vista previa: {package.rendered_hash}",
                "",
                package.rendered_text,
            ]
            if package.omitted_summary:
                lines.extend(["", f"OMITIDO: {package.omitted_summary}"])
            self.query_one("#knowledge-preview", Static).update("\n".join(lines))
            self.query_one("#prompt-workspace-status", Static).update(
                "Vista previa creada. Revisa el texto y pulsa A para aprobar."
            )

    def action_approve(self) -> None:
        if self._package is None:
            self.query_one("#prompt-workspace-status", Static).update(
                "Construye una vista previa antes de aprobar."
            )
            return
        self.run_worker(self._approve(), exclusive=True, exit_on_error=False)

    async def _approve(self) -> None:
        assert self._package is not None
        try:
            approved = await self._app_context.knowledge_service.approve_package(self._package.id)
        except Exception as error:
            self._report(error)
        else:
            self._package = approved
            self.query_one("#prompt-workspace-status", Static).update(
                "Paquete aprobado. Pulsa S para enviarlo al proveedor y analizarlo."
            )

    def action_send(self) -> None:
        if self._package is None or self._package.status is not KnowledgeContextStatus.APPROVED:
            self.query_one("#prompt-workspace-status", Static).update(
                "El paquete debe estar aprobado antes de enviarse."
            )
            return
        self.run_worker(self._send(), exclusive=True, exit_on_error=False)

    async def _send(self) -> None:
        assert self._package is not None
        self.query_one("#prompt-workspace-status", Static).update(
            "Enviando paquete aprobado y analizando…"
        )
        try:
            analysis = await self._app_context.knowledge_service.analyze(
                self._project_id,
                package_id=self._package.id,
                use_ai=True,
                confirm_ai=True,
            )
        except Exception as error:
            self._report(error)
        else:
            lines = [f"Análisis: {analysis.score}/100"]
            for finding in analysis.findings:
                lines.append(
                    f"[{finding.source.value}/{finding.severity.value}] "
                    f"{finding.category.value} · {finding.justification}"
                )
            self.query_one("#knowledge-preview", Static).update("\n".join(lines))
            self.query_one("#prompt-workspace-status", Static).update(
                "Paquete enviado y registrado en el historial de envíos."
            )

    def _report(self, error: Exception) -> None:
        from pse.interface.app import PSEApp

        if isinstance(self.app, PSEApp):
            self.app.handle_exception(error, allow_back=True)


__all__ = ["KnowledgeContextScreen"]
