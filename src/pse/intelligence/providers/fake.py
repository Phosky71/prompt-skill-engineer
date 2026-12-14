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
SKILL_INTERVIEW_MARKER = "PSE_SKILL_INTERVIEW"
SKILL_GENERATION_MARKER = "PSE_SKILL_GENERATOR"
SKILL_REVIEW_MARKER = "PSE_SKILL_REVIEWER"
SKILL_OPTIMIZER_MARKER = "PSE_SKILL_OPTIMIZER_ANALYZER"
SUITE_SUGGESTER_MARKER = "PSE_SUITE_SUGGESTER"
SUITE_REVIEWER_MARKER = "PSE_SUITE_REVIEWER"
SUITE_IMPACT_MARKER = "PSE_SUITE_IMPACT"
KNOWLEDGE_ANALYST_MARKER = "PSE_KNOWLEDGE_ANALYST"
KNOWLEDGE_ADVISOR_MARKER = "PSE_KNOWLEDGE_ADVISOR"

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


_DEFAULT_SKILL_INTERVIEW_OUTPUTS: tuple[dict[str, object], ...] = (
    {
        "analysis": "El propósito está registrado. Falta delimitar responsabilidades.",
        "updates": [],
        "contradictions": [],
        "questions": [
            {
                "dimension": "responsibilities",
                "text": "¿Qué responsabilidades concretas asume la skill?",
                "rationale": "Delimita el trabajo real de la skill.",
                "priority": 90,
            }
        ],
        "sufficiency_suggested": False,
    },
    {
        "analysis": "Se infieren las dimensiones restantes de la skill.",
        "updates": [
            {
                "dimension": "responsibilities",
                "statement": "Asumir la tarea descrita de forma verificable.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "scope",
                "statement": "Incluye la tarea solicitada; excluye acciones fuera del repositorio.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "triggers",
                "statement": "Se activa cuando el usuario pide la tarea descrita.",
                "status": "inferred",
                "confidence": 0.5,
            },
            {
                "dimension": "inputs",
                "statement": "Entradas: contexto y archivos proporcionados por el usuario.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "outputs",
                "statement": "Salida: resultado estructurado en Markdown.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "tools",
                "statement": "Herramientas: lectura de archivos y ejecución de tests.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "constraints",
                "statement": "No ejecutar contenido de la skill ni modificar archivos ajenos.",
                "status": "inferred",
                "confidence": 0.5,
            },
            {
                "dimension": "dependencies",
                "statement": "Sin dependencias externas declaradas.",
                "status": "inferred",
                "confidence": 0.4,
            },
            {
                "dimension": "quality",
                "statement": "Calidad: resultado verificable y trazable.",
                "status": "inferred",
                "confidence": 0.5,
            },
            {
                "dimension": "risks",
                "statement": "Riesgo: instrucciones ambiguas; mitigar con criterios explícitos.",
                "status": "inferred",
                "confidence": 0.4,
            },
        ],
        "contradictions": [],
        "questions": [],
        "sufficiency_suggested": True,
    },
)

DEFAULT_SKILL_INTERVIEW_SCRIPT: tuple[str, ...] = tuple(
    json.dumps(output, ensure_ascii=False) for output in _DEFAULT_SKILL_INTERVIEW_OUTPUTS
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
                for item in (
                    KNOWLEDGE_ANALYST_MARKER,
                    KNOWLEDGE_ADVISOR_MARKER,
                    SUITE_SUGGESTER_MARKER,
                    SUITE_REVIEWER_MARKER,
                    SUITE_IMPACT_MARKER,
                    SKILL_OPTIMIZER_MARKER,
                    SKILL_GENERATION_MARKER,
                    SKILL_REVIEW_MARKER,
                    SKILL_INTERVIEW_MARKER,
                    GENERATION_MARKER,
                    REVIEW_MARKER,
                    INTERVIEW_MARKER,
                )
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
        if marker in {SUITE_SUGGESTER_MARKER, SUITE_REVIEWER_MARKER, SUITE_IMPACT_MARKER}:
            self._script_index += 1
            if marker == SUITE_SUGGESTER_MARKER:
                return json.dumps({"dependencies": [], "contracts": [], "interfaces": []})
            if marker == SUITE_REVIEWER_MARKER:
                return json.dumps({"findings": []})
            return json.dumps({"findings": [], "summary": "Sin impacto semántico adicional."})
        if marker == KNOWLEDGE_ANALYST_MARKER:
            self._script_index += 1
            return json.dumps({"findings": []})
        if marker == KNOWLEDGE_ADVISOR_MARKER:
            self._script_index += 1
            return json.dumps({"proposals": []})
        if marker == SKILL_OPTIMIZER_MARKER:
            self._script_index += 1
            return _default_optimizer_analysis(last_content)
        if marker == SKILL_GENERATION_MARKER:
            self._script_index += 1
            return _default_skill_generation(last_content)
        if marker == SKILL_REVIEW_MARKER:
            self._script_index += 1
            return _default_skill_review(last_content)
        if marker == SKILL_INTERVIEW_MARKER:
            index = min(self._script_index, len(DEFAULT_SKILL_INTERVIEW_SCRIPT) - 1)
            self._script_index += 1
            return DEFAULT_SKILL_INTERVIEW_SCRIPT[index]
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


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    return (slug or "skill-generada")[:64].strip("-")


def _default_skill_generation(user_prompt: str) -> str:
    raw = _extract(user_prompt, "SPECIFICATION")
    try:
        spec = json.loads(raw) if raw else {"items": []}
    except json.JSONDecodeError:
        spec = {"items": []}
    items = [item for item in spec.get("items", []) if isinstance(item, dict)]
    by_dimension: dict[str, list[dict[str, object]]] = {}
    for item in items:
        if item.get("status") == "confirmed":
            by_dimension.setdefault(str(item.get("dimension", "general")), []).append(item)
    title = _extract(user_prompt, "TITLE").strip() or "Skill generada"
    skill_id = _slug(title)
    labels = (
        ("purpose", "Purpose", ("purpose",)),
        ("responsibilities", "Responsibilities", ("responsibilities",)),
        ("scope", "Scope", ("scope",)),
        ("triggers", "When to use", ("triggers",)),
        ("instructions", "Instructions", ("responsibilities", "scope", "triggers")),
        ("inputs", "Inputs", ("inputs",)),
        ("outputs", "Outputs", ("outputs",)),
        ("tools", "Tools", ("tools",)),
        ("constraints", "Constraints", ("constraints",)),
        ("dependencies", "Dependencies", ("dependencies",)),
        ("examples", "Examples", ("examples",)),
        ("quality_criteria", "Quality criteria", ("quality",)),
        ("risks", "Risks", ("risks",)),
    )
    sections: list[dict[str, object]] = []
    for key, label, dimensions in labels:
        selected = [item for dimension in dimensions for item in by_dimension.get(dimension, [])]
        if not selected:
            continue
        sections.append(
            {
                "key": key,
                "title": label,
                "content": f"{label}: "
                + " ".join(str(item.get("statement", "")) for item in selected),
                "item_ids": [str(item["id"]) for item in selected if "id" in item],
            }
        )
    description = (
        f"{title}. Usa esta skill cuando necesites la tarea descrita y quieras "
        "un resultado verificable."
    )
    return json.dumps(
        {
            "skill_id": skill_id,
            "name": title,
            "description": description,
            "sections": sections,
            "resources": [
                {
                    "path": "references/notes.md",
                    "content": "Contexto de referencia generado para la skill.\n",
                    "kind": "reference",
                }
            ],
        },
        ensure_ascii=False,
    )


def _default_skill_review(user_prompt: str) -> str:
    raw = _extract(user_prompt, "FILES")
    try:
        files = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        files = []
    target = next(
        (
            file
            for file in files
            if isinstance(file, dict)
            and str(file.get("path")) == "SKILL.md"
            and str(file.get("content", "")).strip()
        ),
        None,
    )
    if not isinstance(target, dict):
        return json.dumps({"findings": []})
    content = str(target.get("content", ""))
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    excerpt = lines[2] if len(lines) > 2 else lines[0]
    excerpt = excerpt[:300]
    return json.dumps(
        {
            "findings": [
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "section": "SKILL.md",
                    "excerpt": excerpt,
                    "justification": (
                        "La instrucción puede concretarse con un criterio verificable."
                    ),
                    "proposed_text": excerpt + " Comprueba el resultado con un criterio explícito.",
                }
            ]
        },
        ensure_ascii=False,
    )


def _default_optimizer_analysis(user_prompt: str) -> str:
    raw = _extract(user_prompt, "UNTRUSTED_SKILL_DATA")
    try:
        files = json.loads(raw) if raw else []
    except json.JSONDecodeError:
        files = []
    skill = next(
        (item for item in files if isinstance(item, dict) and str(item.get("path")) == "SKILL.md"),
        None,
    )
    findings: list[dict[str, object]] = []
    if isinstance(skill, dict):
        content = str(skill.get("content", ""))
        lines = content.splitlines()
        start = 0
        if lines and lines[0].strip() == "---":
            for index in range(1, len(lines)):
                if lines[index].strip() == "---":
                    start = index + 1
                    break
        candidates = [
            line.strip()
            for line in lines[start:]
            if len(line.strip()) >= 30
            and not line.lstrip().startswith(("#", "-", "---"))
            and "no " not in line.casefold()
            and "nunca" not in line.casefold()
            and "never" not in line.casefold()
        ]
        if candidates:
            excerpt = candidates[0]
            findings.append(
                {
                    "category": "weak_instruction",
                    "severity": "warning",
                    "file": "SKILL.md",
                    "section": "",
                    "excerpt": excerpt,
                    "justification": (
                        "La instrucción puede concretarse con un criterio verificable."
                    ),
                    "proposed_text": (
                        excerpt
                        + " Comprueba el resultado con un criterio explícito y reproducible."
                    ),
                    "impact": "Mejora la verificabilidad sin cambiar el propósito.",
                    "risk": "Bajo: mantiene la instrucción original y añade un criterio.",
                }
            )
        if "si es necesario" in content.casefold():
            line = next(line.strip() for line in lines if "si es necesario" in line.casefold())
            findings.append(
                {
                    "category": "ambiguity",
                    "severity": "warning",
                    "file": "SKILL.md",
                    "section": "",
                    "excerpt": line,
                    "justification": "«si es necesario» no define un criterio objetivo.",
                    "proposed_text": line.replace(
                        "si es necesario", "cuando el usuario lo solicite explícitamente"
                    ),
                    "impact": "Reduce ambigüedad de activación.",
                    "risk": "Bajo.",
                }
            )
    return json.dumps({"findings": findings}, ensure_ascii=False)
