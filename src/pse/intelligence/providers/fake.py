"""Deterministic fake provider and scripted interview responses."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence

from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

FAKE_MODEL = "fake-deterministic"
INTERVIEW_MARKER = "PSE_INTERVIEW"
GENERATION_MARKER = "PSE_PROMPT_GENERATOR"
REVIEW_MARKER = "PSE_PROMPT_REVIEWER"

_DEFAULT_INTERVIEW_OUTPUTS: tuple[dict[str, object], ...] = (
    {
        "analysis": "La idea inicial está registrada. Falta precisar la audiencia.",
        "updates": [],
        "contradictions": [],
        "questions": [
            {
                "dimension": "audience",
                "text": "¿Quién utilizará el prompt y en qué situación?",
                "rationale": "La audiencia cambia el tono y el nivel de detalle.",
                "priority": 90,
            }
        ],
        "sufficiency_suggested": False,
    },
    {
        "analysis": "Se infieren cobertura de entradas, salida y restricciones.",
        "updates": [
            {
                "dimension": "audience",
                "statement": "Audiencia pendiente de precisar por el usuario.",
                "status": "inferred",
                "confidence": 0.35,
            },
            {
                "dimension": "inputs",
                "statement": "Entrada: texto o documentos proporcionados por el usuario.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "outputs",
                "statement": "Salida: respuesta estructurada en Markdown.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "constraints",
                "statement": "Restricciones: no inventar datos y citar supuestos.",
                "status": "inferred",
                "confidence": 0.45,
            },
            {
                "dimension": "quality",
                "statement": "Calidad: respuesta verificable, explícita y accionable.",
                "status": "inferred",
                "confidence": 0.5,
            },
        ],
        "contradictions": [],
        "questions": [
            {
                "dimension": "tone",
                "text": "¿Qué tono y estilo debe usar la respuesta?",
                "rationale": "El tono es una preferencia opcional.",
                "priority": 50,
            }
        ],
        "sufficiency_suggested": False,
    },
    {
        "analysis": "La cobertura temática está preparada; confirma las inferencias.",
        "updates": [
            {
                "dimension": "tone",
                "statement": "Tono: profesional, directo y sin adornos.",
                "status": "inferred",
                "confidence": 0.5,
            },
            {
                "dimension": "examples",
                "statement": "Sin ejemplos proporcionados; preferencia opcional.",
                "status": "inferred",
                "confidence": 0.3,
            },
        ],
        "contradictions": [],
        "questions": [],
        "sufficiency_suggested": True,
    },
)

DEFAULT_INTERVIEW_SCRIPT: tuple[str, ...] = tuple(
    json.dumps(output, ensure_ascii=False) for output in _DEFAULT_INTERVIEW_OUTPUTS
)


class FakeProvider:
    """Return predictable text without network access.

    With a script, each completion returns the next scripted item. The default
    script is used only when the system prompt carries the interview marker.
    """

    def __init__(
        self,
        config: ProviderConfig,
        *,
        script: Sequence[str] | None = None,
        scripts: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        self._model = config.model or FAKE_MODEL
        self._script = tuple(script) if script is not None else None
        self._scripts = {marker: tuple(values) for marker, values in (scripts or {}).items()}
        self._script_index = 0

    @property
    def provider_id(self) -> str:
        return "fake"

    async def complete(
        self, request: ChatRequest, *, timeout_seconds: float | None = None
    ) -> ChatResponse:
        del timeout_seconds  # The fake provider never blocks.
        last_message = request.messages[-1]
        system_text = request.messages[0].content if request.messages else ""
        content = self._next_content(system_text, last_message.content)
        fingerprint = hashlib.sha256(
            json.dumps(
                request.model_dump(mode="json"),
                sort_keys=True,
                ensure_ascii=True,
            ).encode("utf-8")
        ).hexdigest()[:24]
        prompt_tokens = sum(len(message.content.split()) for message in request.messages)
        completion_tokens = max(1, len(content.split()))
        return ChatResponse(
            content=content,
            provider="fake",
            model=request.model or self._model,
            request_id=f"fake-{fingerprint}",
            finish_reason="stop",
            reasoning_content="Respuesta determinista del proveedor fake.",
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                reasoning_tokens=0,
            ),
        )

    def _next_content(self, system_text: str, last_content: str) -> str:
        marker = next(
            (
                item
                for item in (GENERATION_MARKER, REVIEW_MARKER, INTERVIEW_MARKER)
                if item in system_text
            ),
            "",
        )
        scenario = self._scripts.get(marker)
        if scenario:
            content = scenario[self._script_index % len(scenario)]
            self._script_index += 1
            return content
        if self._script is not None and self._script:
            content = self._script[self._script_index % len(self._script)]
            self._script_index += 1
            return content
        if marker == GENERATION_MARKER:
            self._script_index += 1
            return _default_generation(last_content)
        if marker == REVIEW_MARKER:
            self._script_index += 1
            return _default_review(last_content)
        if marker == INTERVIEW_MARKER:
            index = min(self._script_index, len(DEFAULT_INTERVIEW_SCRIPT) - 1)
            self._script_index += 1
            return DEFAULT_INTERVIEW_SCRIPT[index]
        return f"[fake] {last_content}"

    async def aclose(self) -> None:
        return None


def create_fake_provider(config: ProviderConfig) -> FakeProvider:
    return FakeProvider(config)


def _extract(user_prompt: str, marker: str) -> str:
    pattern = rf"<<<{marker}\n(.*?)\n{marker}>>>"
    match = re.search(pattern, user_prompt, re.DOTALL)
    return match.group(1) if match else ""


def _default_generation(user_prompt: str) -> str:
    raw = _extract(user_prompt, "SPECIFICATION")
    try:
        spec = json.loads(raw) if raw else {"items": []}
    except json.JSONDecodeError:
        spec = {"items": []}
    items = [item for item in spec.get("items", []) if isinstance(item, dict)]
    by_dimension: dict[str, list[dict[str, object]]] = {}
    for item in items:
        if item.get("status") != "confirmed":
            continue
        by_dimension.setdefault(str(item.get("dimension", "general")), []).append(item)
    sections: list[dict[str, object]] = []

    def add(key: str, title: str, dimensions: tuple[str, ...], text: str) -> None:
        selected = [item for dimension in dimensions for item in by_dimension.get(dimension, [])]
        if not selected:
            return
        sections.append(
            {
                "key": key,
                "title": title,
                "content": text + " ".join(str(item.get("statement", "")) for item in selected),
                "item_ids": [str(item["id"]) for item in selected],
            }
        )

    all_ids = [str(item["id"]) for item in items if "id" in item]
    add(
        "role",
        "Rol",
        ("objective",),
        "Actúa como un asistente experto orientado al siguiente objetivo: ",
    )
    add("context", "Contexto", ("audience",), "Trabaja para este contexto: ")
    add("objective", "Objetivo", ("objective",), "Objetivo: ")
    add("inputs", "Entradas", ("inputs",), "Entradas disponibles: ")
    add(
        "instructions",
        "Instrucciones",
        ("objective", "constraints"),
        "Sigue estas instrucciones: ",
    )
    add("output_format", "Formato de salida", ("outputs",), "Devuelve: ")
    add("constraints", "Restricciones", ("constraints",), "Respeta: ")
    add("quality_criteria", "Criterios de calidad", ("quality",), "Comprueba: ")
    add("examples", "Ejemplos", ("examples",), "Ejemplos de referencia: ")
    if not sections:
        sections.append(
            {
                "key": "role",
                "title": "Rol",
                "content": "Actúa como un asistente útil.",
                "item_ids": all_ids[:1],
            }
        )
    return json.dumps(
        {
            "title": "Prompt generado",
            "sections": sections,
            "variables": [],
        },
        ensure_ascii=False,
    )


def _default_review(user_prompt: str) -> str:
    raw = _extract(user_prompt, "PROMPT_SECTIONS")
    try:
        sections = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        sections = []
    target = next(
        (section for section in sections if section.get("key") == "instructions"),
        sections[0] if sections else None,
    )
    if not isinstance(target, dict):
        return json.dumps({"findings": []})
    content = str(target.get("content", "")).strip()
    if not content:
        return json.dumps({"findings": []})
    excerpt = content.splitlines()[0][:300]
    return json.dumps(
        {
            "findings": [
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "section": str(target.get("key", "instructions")),
                    "excerpt": excerpt,
                    "justification": (
                        "La instrucción puede concretarse con un criterio verificable."
                    ),
                    "proposed_text": excerpt
                    + " Añade un criterio verificable para comprobar el resultado.",
                }
            ]
        },
        ensure_ascii=False,
    )
