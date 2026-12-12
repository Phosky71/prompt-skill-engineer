from __future__ import annotations

from pse.domain.models import SpecificationState, SpecificationStatus
from pse.domain.specification import (
    DEFAULT_DIMENSIONS,
    dimension_for,
    evaluate_sufficiency,
    transition_allowed,
)


def test_transition_rules_keep_confirmed_items_protected() -> None:
    assert transition_allowed(SpecificationStatus.INFERRED, SpecificationStatus.INFERRED)
    assert transition_allowed(SpecificationStatus.PENDING, SpecificationStatus.INFERRED)
    assert transition_allowed(SpecificationStatus.INFERRED, SpecificationStatus.PENDING)
    assert not transition_allowed(SpecificationStatus.CONFIRMED, SpecificationStatus.INFERRED)
    assert not transition_allowed(SpecificationStatus.INFERRED, SpecificationStatus.CONFIRMED)
    assert transition_allowed(
        SpecificationStatus.INFERRED,
        SpecificationStatus.CONFIRMED,
        user_confirmation=True,
    )


def test_empty_dimension_set_has_zero_progress_and_is_sufficient() -> None:
    result = evaluate_sufficiency(SpecificationState(), dimensions=())
    assert result.progress_percent == 0
    assert result.sufficient is True
    assert result.required_total == 0


def test_dimension_lookup_is_data_driven() -> None:
    objective = dimension_for("objective", DEFAULT_DIMENSIONS)
    assert objective is not None
    assert objective.required is True
    assert dimension_for("unknown", DEFAULT_DIMENSIONS) is None
