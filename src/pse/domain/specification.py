"""Living specification dimensions, transitions and sufficiency rules."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, computed_field

from pse.domain.i18n import t
from pse.domain.models import SpecificationState, SpecificationStatus

DIMENSION_KEY = "general"


class DimensionDefinition(BaseModel):
    """Data describing one interview topic with localized labels."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(min_length=1, max_length=80, pattern=r"^[a-z][a-z0-9_]*$")
    label_key: str = Field(exclude=True)
    description_key: str = Field(exclude=True)
    question_hint_key: str = Field(exclude=True)
    namespace: str = Field(default="prompt", exclude=True)
    required: bool = True
    critical: bool = True
    order: int = Field(default=0, ge=0)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def label(self) -> str:
        return t(self.label_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def description(self) -> str:
        return t(self.description_key)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def question_hint(self) -> str:
        return t(self.question_hint_key)


DEFAULT_DIMENSIONS: tuple[DimensionDefinition, ...] = (
    DimensionDefinition(
        key="objective",
        label_key="domain.dimension.prompt.objective.label",
        description_key="domain.dimension.prompt.objective.description",
        question_hint_key="domain.dimension.prompt.objective.question_hint",
        required=True,
        critical=True,
        order=10,
    ),
    DimensionDefinition(
        key="audience",
        label_key="domain.dimension.prompt.audience.label",
        description_key="domain.dimension.prompt.audience.description",
        question_hint_key="domain.dimension.prompt.audience.question_hint",
        required=True,
        critical=True,
        order=20,
    ),
    DimensionDefinition(
        key="inputs",
        label_key="domain.dimension.prompt.inputs.label",
        description_key="domain.dimension.prompt.inputs.description",
        question_hint_key="domain.dimension.prompt.inputs.question_hint",
        required=True,
        critical=True,
        order=30,
    ),
    DimensionDefinition(
        key="outputs",
        label_key="domain.dimension.prompt.outputs.label",
        description_key="domain.dimension.prompt.outputs.description",
        question_hint_key="domain.dimension.prompt.outputs.question_hint",
        required=True,
        critical=True,
        order=40,
    ),
    DimensionDefinition(
        key="constraints",
        label_key="domain.dimension.prompt.constraints.label",
        description_key="domain.dimension.prompt.constraints.description",
        question_hint_key="domain.dimension.prompt.constraints.question_hint",
        required=True,
        critical=True,
        order=50,
    ),
    DimensionDefinition(
        key="quality",
        label_key="domain.dimension.prompt.quality.label",
        description_key="domain.dimension.prompt.quality.description",
        question_hint_key="domain.dimension.prompt.quality.question_hint",
        required=True,
        critical=True,
        order=60,
    ),
    DimensionDefinition(
        key="tone",
        label_key="domain.dimension.prompt.tone.label",
        description_key="domain.dimension.prompt.tone.description",
        question_hint_key="domain.dimension.prompt.tone.question_hint",
        required=False,
        critical=False,
        order=70,
    ),
    DimensionDefinition(
        key="examples",
        label_key="domain.dimension.prompt.examples.label",
        description_key="domain.dimension.prompt.examples.description",
        question_hint_key="domain.dimension.prompt.examples.question_hint",
        required=False,
        critical=False,
        order=80,
    ),
    DimensionDefinition(
        key="tools",
        label_key="domain.dimension.prompt.tools.label",
        description_key="domain.dimension.prompt.tools.description",
        question_hint_key="domain.dimension.prompt.tools.question_hint",
        required=False,
        critical=False,
        order=90,
    ),
    DimensionDefinition(
        key="risks",
        label_key="domain.dimension.prompt.risks.label",
        description_key="domain.dimension.prompt.risks.description",
        question_hint_key="domain.dimension.prompt.risks.question_hint",
        required=False,
        critical=False,
        order=100,
    ),
    DimensionDefinition(
        key="general",
        label_key="domain.dimension.prompt.general.label",
        description_key="domain.dimension.prompt.general.description",
        question_hint_key="domain.dimension.prompt.general.question_hint",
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
