"""Portable skill entities, files, generation and export metadata."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints, model_validator

from pse.domain.models import (
    ContentHash,
    DescriptionText,
    DomainModel,
    ShortText,
    UTCDateTime,
    utc_now,
)
from pse.domain.paths import ArtifactPath


class SkillFileKind(StrEnum):
    DOCUMENT = "document"
    REFERENCE = "reference"
    TEMPLATE = "template"
    SCRIPT = "script"


class SkillGenerationStatus(StrEnum):
    PENDING = "pending"
    GENERATED = "generated"
    FAILED = "failed"


FileContent = Annotated[str, StringConstraints(max_length=100_000)]
SkillId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
    ),
]


class SkillFile(DomainModel):
    path: ArtifactPath
    content: FileContent
    sha256: ContentHash
    kind: SkillFileKind = SkillFileKind.REFERENCE


class SkillSection(DomainModel):
    key: str = Field(min_length=1, max_length=80)
    title: ShortText
    content: DescriptionText
    item_ids: tuple[UUID, ...] = ()


class SkillGeneration(DomainModel):
    id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    project_id: UUID
    artifact_id: UUID | None = None
    artifact_version: int | None = Field(default=None, gt=0)
    status: SkillGenerationStatus = SkillGenerationStatus.PENDING
    template_version: str = Field(min_length=1, max_length=40)
    skill_id: SkillId
    name: ShortText
    description: DescriptionText
    sections: tuple[SkillSection, ...] = ()
    files: tuple[SkillFile, ...] = ()
    spec_snapshot_hash: ContentHash
    content_hash: ContentHash | None = None
    expected_content_hash: ContentHash | None = None
    provider: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=200)
    request_id: str | None = Field(default=None, max_length=200)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    error_message: DescriptionText | None = None
    created_at: UTCDateTime = Field(default_factory=utc_now)
    updated_at: UTCDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _generated_has_content(self) -> SkillGeneration:
        if self.status is SkillGenerationStatus.GENERATED and not self.files:
            raise ValueError("generated skill must contain files")
        return self

    @property
    def skill_markdown(self) -> str:
        for file in self.files:
            if file.path == "SKILL.md":
                return file.content
        return ""

    @property
    def resources(self) -> tuple[SkillFile, ...]:
        return tuple(file for file in self.files if file.path != "SKILL.md")


class SkillExportResult(DomainModel):
    skill_id: SkillId
    destination: str = Field(min_length=1, max_length=2_000)
    files_written: int = Field(ge=1)
    manifest_hash: ContentHash
    created_at: UTCDateTime = Field(default_factory=utc_now)
