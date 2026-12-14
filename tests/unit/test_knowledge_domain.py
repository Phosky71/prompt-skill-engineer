from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from pse.application.knowledge.security import contains_secret, redact_knowledge
from pse.domain.knowledge import (
    KnowledgeContextPolicy,
    KnowledgeEntry,
    KnowledgeEntryState,
    KnowledgeFreshness,
    KnowledgeMetadata,
    KnowledgeOrigin,
    KnowledgeProjectProfile,
    KnowledgeProjectStatus,
    KnowledgeRelation,
    KnowledgeRelationKind,
    knowledge_state_from_spec,
    mark_possibly_obsolete,
    provenance_for_origin,
    transition_knowledge_state,
)
from pse.domain.models import Provenance, SpecificationStatus


def _entry(**overrides: object) -> KnowledgeEntry:
    values: dict[str, object] = {
        "project_id": uuid4(),
        "stable_key": "demo",
        "type_key": "objective",
        "title": "Demo",
        "content_hash": "a" * 64,
        "artifact_id": uuid4(),
    }
    values.update(overrides)
    return KnowledgeEntry.model_validate(values)


def test_knowledge_state_transitions_require_user_confirmation() -> None:
    assert (
        transition_knowledge_state(KnowledgeEntryState.INFERRED, KnowledgeEntryState.CONFIRMED)
        is False
    )
    assert (
        transition_knowledge_state(
            KnowledgeEntryState.INFERRED,
            KnowledgeEntryState.CONFIRMED,
            user_confirmation=True,
        )
        is True
    )
    assert (
        transition_knowledge_state(KnowledgeEntryState.CONFIRMED, KnowledgeEntryState.INFERRED)
        is False
    )
    assert (
        transition_knowledge_state(KnowledgeEntryState.PENDING, KnowledgeEntryState.INFERRED)
        is True
    )
    assert (
        transition_knowledge_state(KnowledgeEntryState.CONFIRMED, KnowledgeEntryState.CONFIRMED)
        is True
    )
    assert knowledge_state_from_spec(SpecificationStatus.CONFIRMED) is KnowledgeEntryState.CONFIRMED
    assert knowledge_state_from_spec(SpecificationStatus.INFERRED) is KnowledgeEntryState.INFERRED
    assert knowledge_state_from_spec(SpecificationStatus.PENDING) is KnowledgeEntryState.PENDING


def test_freshness_never_auto_confirms_and_origins_map() -> None:
    assert mark_possibly_obsolete(
        KnowledgeFreshness.CURRENT, source_changed=True, reason="changed"
    ) == (KnowledgeFreshness.POSSIBLY_OBSOLETE, "changed")
    assert mark_possibly_obsolete(
        KnowledgeFreshness.OBSOLETE, source_changed=True, reason="changed"
    ) == (KnowledgeFreshness.OBSOLETE, "")
    assert mark_possibly_obsolete(
        KnowledgeFreshness.CURRENT, source_changed=False, reason="changed"
    ) == (KnowledgeFreshness.CURRENT, "")
    assert provenance_for_origin(KnowledgeOrigin.USER) is Provenance.USER
    assert provenance_for_origin(KnowledgeOrigin.SESSION) is Provenance.IMPORTED
    assert provenance_for_origin(KnowledgeOrigin.MODEL) is Provenance.MODEL


def test_knowledge_models_validate_edges() -> None:
    with pytest.raises(ValidationError):
        _entry(tags=("Uno", "uno"))
    with pytest.raises(ValidationError):
        _entry(details={"": "valor"})
    with pytest.raises(ValidationError):
        KnowledgeMetadata(type_key="objective", title="Título", state="invalid")
    with pytest.raises(ValidationError):
        shared = uuid4()
        KnowledgeRelation(
            project_id=uuid4(),
            from_entry_id=shared,
            to_entry_id=shared,
            kind=KnowledgeRelationKind.CONTRADICTS,
        )
    with pytest.raises(ValidationError):
        KnowledgeContextPolicy(allowed_types=("objective", "objective"))
    profile = KnowledgeProjectProfile(project_id=uuid4())
    assert profile.status is KnowledgeProjectStatus.ACTIVE
    assert profile.policy.budget_chars == 12_000


def test_secret_detection_covers_common_formats() -> None:
    for value in (
        "sk-ABCDEFGHIJKLMNOP",
        "AKIAABCDEFGHIJKLMNOP",
        "Bearer abcdefghijklmnop",
        "password=hunter2",
        "-----BEGIN PRIVATE KEY-----",
    ):
        assert contains_secret(value)
        assert redact_knowledge(value) != value
    assert contains_secret("texto normal") is False
