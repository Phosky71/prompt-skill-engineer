from __future__ import annotations

import hashlib
import json

import pytest

from pse.application.skill_manifest import (
    build_skill_manifest,
    canonical_json,
    parse_skill_manifest,
    sha256_text,
)
from pse.domain.errors import PromptValidationError
from pse.domain.skill import SkillFile, SkillFileKind


def _file(path: str, content: str) -> SkillFile:
    return SkillFile(
        path=path,
        content=content,
        sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        kind=SkillFileKind.DOCUMENT if path == "SKILL.md" else SkillFileKind.REFERENCE,
    )


def test_skill_manifest_roundtrip_is_canonical() -> None:
    files = (_file("SKILL.md", "# Skill\n"), _file("references/guide.md", "guía"))
    manifest = build_skill_manifest("demo-skill", "Demo", "Descripción", files)
    parsed, payload = parse_skill_manifest(manifest)
    assert parsed == files
    assert payload["format"] == "pse-skill-manifest"
    assert manifest == canonical_json(json.loads(manifest))
    assert sha256_text("hola") == hashlib.sha256(b"hola").hexdigest()


@pytest.mark.parametrize(
    "content",
    (
        "{bad",
        "[]",
        '{"format":"other","files":[]}',
        '{"format":"pse-skill-manifest","files":[]}',
        '{"format":"pse-skill-manifest","files":[{"path":"SKILL.md"}]}',
    ),
)
def test_skill_manifest_rejects_invalid_documents(content: str) -> None:
    with pytest.raises(PromptValidationError):
        parse_skill_manifest(content)


def test_skill_manifest_rejects_hash_mismatch() -> None:
    file = _file("SKILL.md", "# Skill\n")
    payload = json.loads(build_skill_manifest("demo-skill", "Demo", "Descripción", (file,)))
    payload["files"][0]["sha256"] = "0" * 64
    with pytest.raises(PromptValidationError, match="hash"):
        parse_skill_manifest(json.dumps(payload))
