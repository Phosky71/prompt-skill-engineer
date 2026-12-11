"""Filesystem path resolution for the artifact store."""

from __future__ import annotations

from pathlib import Path

from pse.domain.errors import ArtifactPathError
from pse.domain.paths import validate_artifact_path, validate_version_path


class ArtifactPathResolver:
    """Resolve paths inside one artifact root, following symlinks before checks."""

    def __init__(self, root: Path) -> None:
        self._root = root.expanduser().resolve()
        try:
            self._root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ArtifactPathError(f"Artifact root cannot be created: {self._root}") from exc
        if not self._root.is_dir():
            raise ArtifactPathError(f"Artifact root is not a directory: {self._root}")

    @property
    def root(self) -> Path:
        return self._root

    def resolve_user_path(self, relative_path: str) -> Path:
        safe = validate_artifact_path(relative_path)
        return self._resolve(safe)

    def resolve_internal_path(self, relative_path: str) -> Path:
        safe = validate_version_path(relative_path)
        return self._resolve(safe)

    def _resolve(self, safe_path: str) -> Path:
        candidate = (self._root / safe_path).resolve(strict=False)
        if candidate == self._root or not candidate.is_relative_to(self._root):
            raise ArtifactPathError(f"Path escapes the artifacts directory: {safe_path}")
        return candidate
