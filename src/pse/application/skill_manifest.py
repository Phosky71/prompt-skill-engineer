"""Public canonical codec for composite skill manifests.

The manifest is a JSON document stored by the ArtifactStore. Skill Architect,
Skill Optimizer and Skill Suite Architect all read and write the same format;
this module is the single place that defines and validates it.
"""

from __future__ import annotations

import hashlib
import json

from pydantic import ValidationError

from pse.domain.errors import PromptValidationError
from pse.domain.i18n import t
from pse.domain.skill import SkillFile

FORMAT = "pse-skill-manifest"
FORMAT_VERSION = 1


def sha256_text(value: str) -> str:
    """Return the lowercase SHA-256 of UTF-8 text."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(payload: object) -> str:
    """Serialize a payload deterministically for hashing and storage."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_skill_manifest(
    skill_id: str,
    name: str,
    description: str,
    files: tuple[SkillFile, ...],
) -> str:
    """Build the canonical manifest for a composite skill artifact."""
    return canonical_json(
        {
            "format": FORMAT,
            "format_version": FORMAT_VERSION,
            "skill_id": skill_id,
            "name": name,
            "description": description,
            "files": [
                {
                    "path": file.path,
                    "content": file.content,
                    "sha256": file.sha256,
                    "kind": file.kind.value,
                }
                for file in files
            ],
        }
    )


def parse_skill_manifest(content: str) -> tuple[tuple[SkillFile, ...], dict[str, object]]:
    """Validate and decode a composite skill manifest.

    Content is data: this function only parses JSON and validates paths,
    hashes and required files. It never executes anything from the manifest.
    """
    try:
        payload = json.loads(content)
        if not isinstance(payload, dict) or payload.get("format") != FORMAT:
            raise ValueError("unknown manifest format")
        raw_files = payload["files"]
        if not isinstance(raw_files, list):
            raise ValueError("manifest files must be a list")
        files = tuple(SkillFile.model_validate(item) for item in raw_files)
    except (json.JSONDecodeError, KeyError, TypeError, ValidationError, ValueError) as error:
        raise PromptValidationError(
            t("application.skill_manifest.parse_skill_manifest.001")
        ) from error
    if not files or not any(file.path == "SKILL.md" for file in files):
        raise PromptValidationError(t("extra.application.skill_manifest.parse_skill_manifest.001"))
    for file in files:
        if sha256_text(file.content) != file.sha256:
            raise PromptValidationError(t("application.skill_manifest.parse_skill_manifest.002"))
    return files, payload


__all__ = [
    "FORMAT",
    "FORMAT_VERSION",
    "build_skill_manifest",
    "canonical_json",
    "parse_skill_manifest",
    "sha256_text",
]
