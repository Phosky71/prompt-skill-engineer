"""Living specification dimensions, transitions and sufficiency rules."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from pse.domain.models import SpecificationState, SpecificationStatus

DIMENSION_KEY = "general"


class DimensionDefinition(BaseModel):
    """Data describing one interview topic; the engine contains no hardcoded topic list."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=2_000)
    question_hint: str = Field(min_length=1, max_length=500)
    required: bool = True
    critical: bool = True
    order: int = Field(default=0, ge=0)


DEFAULT_DIMENSIONS: tuple[DimensionDefinition, ...] = (
    DimensionDefinition(
        key="objective",
        label="Objetivo",
        description="Qué debe conseguir el prompt y para qué se usará.",
        question_hint="¿Cuál es el objetivo principal y qué resultado debe producir el prompt?",
        required=True,
        critical=True,
        order=10,
    ),
    DimensionDefinition(
        key="audience",
        label="Audiencia y contexto",
        description="Quién usará el prompt y en qué contexto.",
        question_hint="¿Quién utilizará el prompt y en qué situación?",
        required=True,
        critical=True,
        order=20,
    ),
    DimensionDefinition(
        key="inputs",
        label="Entradas",
        description="Datos, documentos o variables que recibirá el prompt.",
        question_hint="¿Qué información de entrada recibirá el prompt?",
        required=True,
        critical=True,
        order=30,
    ),
    DimensionDefinition(
        key="outputs",
        label="Salidas y formato",
        description="Formato, estructura y longitud esperados de la respuesta.",
        question_hint="¿Qué formato y estructura debe tener la salida?",
        required=True,
        critical=True,
        order=40,
    ),
    DimensionDefinition(
        key="constraints",
        label="Restricciones",
        description="Límites, prohibiciones y condiciones obligatorias.",
        question_hint="¿Qué restricciones o límites debe respetar el prompt?",
        required=True,
        critical=True,
        order=50,
    ),
    DimensionDefinition(
        key="quality",
        label="Criterios de calidad",
        description="Cómo se comprobará que la salida es correcta y útil.",
        question_hint="¿Cómo sabrás que la respuesta es correcta y útil?",
        required=True,
        critical=True,
        order=60,
    ),
    DimensionDefinition(
        key="tone",
        label="Tono y estilo",
        description="Registro, voz y convenciones de comunicación.",
        question_hint="¿Qué tono y estilo debe usar la respuesta?",
        required=False,
        critical=False,
        order=70,
    ),
    DimensionDefinition(
        key="examples",
        label="Ejemplos",
        description="Ejemplos positivos, negativos o deseables.",
        question_hint="¿Hay ejemplos que deba imitar o evitar?",
        required=False,
        critical=False,
        order=80,
    ),
    DimensionDefinition(
        key="tools",
        label="Herramientas y entorno",
        description="Herramientas disponibles, modelo destino o entorno de ejecución.",
        question_hint="¿Qué herramientas o entorno tendrá disponibles el prompt?",
        required=False,
        critical=False,
        order=90,
    ),
    DimensionDefinition(
        key="risks",
        label="Riesgos",
        description="Riesgos, fallos esperables y mitigaciones.",
        question_hint="¿Qué riesgos o fallos debería anticipar el prompt?",
        required=False,
        critical=False,
        order=100,
    ),
    DimensionDefinition(
        key=DIMENSION_KEY,
        label="General",
        description="Información que no encaja todavía en una dimensión específica.",
        question_hint="¿Hay algún contexto adicional relevante?",
        required=False,
        critical=False,
        order=110,
    ),
)

DIMENSIONS_BY_KEY = {dimension.key: dimension for dimension in DEFAULT_DIMENSIONS}


@dataclass(frozen=True, slots=True)
class SufficiencyResult:
    """Deterministic verdict over the living specification."""

    sufficient: bool
    missing_dimensions: tuple[str, ...]
    open_contradictions: int
    critical_pending: int
    confirmed_required: int
    required_total: int
    missing_required: tuple[str, ...]
    model_suggested: bool = False

    @property
    def progress_percent(self) -> int:
        if self.required_total == 0:
            return 0
        return round(100 * self.confirmed_required / self.required_total)


def transition_allowed(
    current: SpecificationStatus,
    proposed: SpecificationStatus,
    *,
    user_confirmation: bool = False,
) -> bool:
    """Only explicit user confirmation may promote information to confirmed.

    Confirmed information is never downgraded by a model proposal. The engine
    may still replace its content through a user correction in a future phase,
    but that is deliberately outside this contract.
    """
    if current is proposed:
        return True
    if current is SpecificationStatus.CONFIRMED:
        return False
    if proposed is SpecificationStatus.CONFIRMED:
        return user_confirmation
    return True


def evaluate_sufficiency(
    state: SpecificationState,
    dimensions: tuple[DimensionDefinition, ...] = DEFAULT_DIMENSIONS,
    *,
    open_contradictions: int = 0,
    max_critical_pending: int = 0,
    model_suggested: bool = False,
) -> SufficiencyResult:
    """Decide sufficiency from coverage, contradictions and critical pending items."""
    confirmed_dimensions = {
        item.dimension for item in state.items if item.status is SpecificationStatus.CONFIRMED
    }
    required = tuple(dimension for dimension in dimensions if dimension.required)
    missing_required = tuple(
        dimension.key for dimension in required if dimension.key not in confirmed_dimensions
    )
    critical_keys = {dimension.key for dimension in dimensions if dimension.critical}
    critical_pending = sum(
        1
        for item in state.items
        if item.status is SpecificationStatus.PENDING and item.dimension in critical_keys
    )
    confirmed_required = sum(1 for dimension in required if dimension.key in confirmed_dimensions)
    sufficient = (
        not missing_required
        and open_contradictions == 0
        and critical_pending <= max_critical_pending
    )
    return SufficiencyResult(
        sufficient=sufficient,
        missing_dimensions=missing_required,
        open_contradictions=open_contradictions,
        critical_pending=critical_pending,
        confirmed_required=confirmed_required,
        required_total=len(required),
        missing_required=missing_required,
        model_suggested=model_suggested,
    )


def dimension_for(
    key: str, dimensions: tuple[DimensionDefinition, ...]
) -> DimensionDefinition | None:
    return next((dimension for dimension in dimensions if dimension.key == key), None)
