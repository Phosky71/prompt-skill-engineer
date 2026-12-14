from __future__ import annotations

import pytest

from pse.domain.errors import PersistenceError
from pse.domain.suite import SuiteDefinition
from pse.infrastructure.repositories.suite_sqlite import (
    _change,
    _impact,
    _load,
    _review,
    _suite,
    _version,
)


def test_suite_row_helpers_reject_corrupt_payloads() -> None:
    with pytest.raises(PersistenceError):
        _load(SuiteDefinition, {"name": ""})
    with pytest.raises(PersistenceError):
        _suite({"definition_json": "{"})
    with pytest.raises(PersistenceError):
        _version({"definition_json": "{"})
    with pytest.raises(PersistenceError):
        _review({"findings_json": "{"})
    with pytest.raises(PersistenceError):
        _impact({"report_json": "{"})
    with pytest.raises(PersistenceError):
        _change({"items_json": "{"})
