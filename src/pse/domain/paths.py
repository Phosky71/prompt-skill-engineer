"""Pure path rules for user-owned artifacts.

Artifacts are stored inside a configured root. The application layer must never
join an untrusted relative path without applying these rules and resolving the
result to ensure it stays inside the root.
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from pse.domain.errors import ArtifactPathError

RESERVED_SEGMENTS = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}
FORBIDDEN_CHARACTERS = frozenset('<>:"|?*')
INTERNAL_PREFIX = ".pse"


def validate_artifact_path(value: str) -> str:
    """Validate a user-facing artifact path and return a normalised POSIX path."""
    text = value.strip()
    if not text:
        raise ArtifactPathError("artifact path must not be empty")
    if "\\" in text:
        raise ArtifactPathError("artifact path must use forward slashes")
    path = PurePosixPath(text)
    if path.is_absolute() or path == PurePosixPath(".") or ".." in path.parts:
        raise ArtifactPathError("artifact path must stay inside the artifacts directory")
    if path.parts and path.parts[0].lower() == INTERNAL_PREFIX:
        raise ArtifactPathError("artifact path uses a reserved PSE directory")
    for part in path.parts:
        if not part or part in {".", ".."}:
            raise ArtifactPathError("artifact path contains an invalid segment")
        if len(part) > 255:
            raise ArtifactPathError("artifact path segment is too long")
        if any(ord(character) < 32 for character in part):
            raise ArtifactPathError("artifact path contains control characters")
        if any(character in FORBIDDEN_CHARACTERS for character in part):
            raise ArtifactPathError("artifact path contains unsafe characters")
        if part.endswith((".", " ")):
            raise ArtifactPathError("artifact path segments must not end with dot or space")
        reserved_stem = part.split(".", 1)[0].upper()
        if reserved_stem in RESERVED_SEGMENTS:
            raise ArtifactPathError("artifact path uses a reserved Windows name")
    return path.as_posix()


ArtifactPath = Annotated[
    str,
    StringConstraints(max_length=1024),
    AfterValidator(validate_artifact_path),
]


def validate_version_path(value: str) -> str:
    """Validate an internal version path; it may use the reserved .pse directory."""
    text = value.strip()
    if not text:
        raise ArtifactPathError("version path must not be empty")
    if "\\" in text:
        raise ArtifactPathError("version path must use forward slashes")
    path = PurePosixPath(text)
    if path.is_absolute() or path == PurePosixPath(".") or ".." in path.parts:
        raise ArtifactPathError("version path must stay inside the artifacts directory")
    for part in path.parts:
        if not part or part in {".", ".."}:
            raise ArtifactPathError("version path contains an invalid segment")
        if len(part) > 255:
            raise ArtifactPathError("version path segment is too long")
        if any(ord(character) < 32 for character in part):
            raise ArtifactPathError("version path contains control characters")
        if any(character in FORBIDDEN_CHARACTERS for character in part):
            raise ArtifactPathError("version path contains unsafe characters")
        if part.endswith((".", " ")):
            raise ArtifactPathError("version path segments must not end with dot or space")
    return path.as_posix()
