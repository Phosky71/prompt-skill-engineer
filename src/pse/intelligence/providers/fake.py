"""Deterministic fake provider and scripted interview responses."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence

from pse.intelligence.providers.base import ProviderConfig
from pse.intelligence.types import ChatRequest, ChatResponse, TokenUsage

FAKE_MODEL = "fake-deterministic"
INTERVIEW_MARKER = "PSE_INTERVIEW"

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
    ) -> None:
        self._model = config.model or FAKE_MODEL
        self._script = tuple(script) if script is not None else None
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
        if self._script is not None and self._script:
            content = self._script[self._script_index % len(self._script)]
            self._script_index += 1
            return content
        if INTERVIEW_MARKER in system_text:
            index = min(self._script_index, len(DEFAULT_INTERVIEW_SCRIPT) - 1)
            self._script_index += 1
            return DEFAULT_INTERVIEW_SCRIPT[index]
        return f"[fake] {last_content}"

    async def aclose(self) -> None:
        return None


def create_fake_provider(config: ProviderConfig) -> FakeProvider:
    return FakeProvider(config)
