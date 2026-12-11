from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from pse.domain.models import (
    Artifact,
    ArtifactKind,
    ArtifactVersion,
    Project,
    Provenance,
    Session,
    SessionStatus,
    SpecificationItem,
    SpecificationState,
    SpecificationStatus,
)

HASH = "a" * 64


def test_project_strips_text_and_uses_utc() -> None:
    project = Project(name="  Demo  ", description="  descripción  ")
    assert project.name == "Demo"
    assert project.description == "descripción"
    assert project.created_at.utcoffset() == timedelta(0)
    assert project.id != uuid4()


def test_project_rejects_empty_name_and_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Project(name="   ")
    with pytest.raises(ValidationError):
        Project.model_validate({"name": "Demo", "unexpected": "value"})


def test_naive_timestamps_are_rejected_and_offsets_are_normalised() -> None:
    with pytest.raises(ValidationError):
        Project(name="Demo", created_at=datetime(2024, 1, 1))
    tz = timezone(timedelta(hours=2))
    project = Project(
        name="Demo",
        created_at=datetime(2024, 1, 1, 12, 0, tzinfo=tz),
        updated_at=datetime(2024, 1, 1, 12, 1, tzinfo=tz),
    )
    assert project.created_at.utcoffset() == timedelta(0)
    assert project.updated_at.hour == 10


def test_updated_at_cannot_precede_created_at() -> None:
    with pytest.raises(ValidationError):
        Project(
            name="Demo",
            created_at=datetime(2024, 1, 2, tzinfo=UTC),
            updated_at=datetime(2024, 1, 1, tzinfo=UTC),
        )


def test_session_status_defaults_to_active() -> None:
    session = Session(project_id=uuid4(), title="Entrevista")
    assert session.status is SessionStatus.ACTIVE
    assert {status.value for status in SessionStatus} == {
        "active",
        "paused",
        "completed",
        "archived",
    }


@pytest.mark.parametrize(
    "path",
    ["../secret.md", "/etc/passwd", "C:/secret.md", "prompts\\demo.md", ""],
)
def test_artifact_rejects_unsafe_paths(path: str) -> None:
    with pytest.raises(ValidationError):
        Artifact(
            project_id=uuid4(),
            kind=ArtifactKind.PROMPT,
            title="Prompt",
            relative_path=path,
        )


def test_artifact_accepts_relative_posix_path() -> None:
    artifact = Artifact(
        project_id=uuid4(),
        kind=ArtifactKind.SKILL,
        title="Skill",
        relative_path="skills/demo/SKILL.md",
    )
    assert artifact.relative_path == "skills/demo/SKILL.md"
    assert artifact.current_version == 0


def test_artifact_version_hash_is_normalised_and_validated() -> None:
    version = ArtifactVersion(
        artifact_id=uuid4(),
        version_number=1,
        relative_path="prompts/demo.md",
        content_hash=HASH.upper(),
    )
    assert version.content_hash == HASH
    with pytest.raises(ValidationError):
        ArtifactVersion(
            artifact_id=uuid4(),
            version_number=0,
            relative_path="prompts/demo.md",
            content_hash=HASH,
        )
    with pytest.raises(ValidationError):
        ArtifactVersion(
            artifact_id=uuid4(),
            version_number=1,
            relative_path="prompts/demo.md",
            content_hash="not-a-hash",
        )


def test_specification_state_groups_without_promoting_information() -> None:
    confirmed = SpecificationItem(
        statement="El usuario quiere una TUI",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    inferred = SpecificationItem(
        statement="Probablemente use Python",
        status=SpecificationStatus.INFERRED,
        provenance=Provenance.MODEL,
    )
    pending = SpecificationItem(
        statement="Falta decidir el formato de exportación",
        status=SpecificationStatus.PENDING,
        provenance=Provenance.SYSTEM,
    )
    state = SpecificationState(items=(confirmed, inferred, pending))
    assert state.confirmed == (confirmed,)
    assert state.inferred == (inferred,)
    assert state.pending == (pending,)


def test_specification_state_rejects_duplicate_ids() -> None:
    item = SpecificationItem(
        statement="Dato",
        status=SpecificationStatus.CONFIRMED,
        provenance=Provenance.USER,
    )
    with pytest.raises(ValidationError):
        SpecificationState(items=(item, item))
