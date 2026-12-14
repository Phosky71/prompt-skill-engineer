from __future__ import annotations

import pytest

from pse.domain.errors import PersistenceError
from pse.domain.knowledge import KnowledgeMetadata
from pse.infrastructure.repositories.knowledge_sqlite import (
    _analysis,
    _entry,
    _import,
    _loads,
    _package,
    _profile,
    _proposal,
    _send,
    _type,
    _validated,
    _version,
)


def test_knowledge_json_and_model_helpers_reject_corrupt_payloads() -> None:
    with pytest.raises(PersistenceError):
        _loads("{bad")
    with pytest.raises(PersistenceError):
        _validated(KnowledgeMetadata, {"type_key": "objective"})
    with pytest.raises(PersistenceError):
        _profile({"project_id": "x", "policy_json": "{"})
    with pytest.raises(PersistenceError):
        _type(
            {
                "key": "objective",
                "label": "Objetivo",
                "description": "",
                "sensitive": 0,
                "expected_dimensions_json": "{",
                "sort_order": 0,
            }
        )
    with pytest.raises(PersistenceError):
        _entry({"tags_json": "{"})
    with pytest.raises(PersistenceError):
        _version({"details_json": "{"})
    with pytest.raises(PersistenceError):
        _import({"files_json": "{", "created_entry_ids_json": "[]"})
    with pytest.raises(PersistenceError):
        _package({"items_json": "{"})
    with pytest.raises(PersistenceError):
        _send({"entry_ids_json": "{"})
    with pytest.raises(PersistenceError):
        _proposal({"details_json": "{"})
    with pytest.raises(PersistenceError):
        _analysis({"findings_json": "{"})
