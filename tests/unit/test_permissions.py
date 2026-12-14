from __future__ import annotations

from pathlib import Path

import pytest

from pse.infrastructure import logging as logging_module
from pse.infrastructure import permissions
from pse.infrastructure.permissions import restrict_directory, restrict_file, restrict_permissions
from pse.infrastructure.settings import Settings


def test_posix_permissions_are_applied(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls: list[tuple[Path, int]] = []

    def chmod(path: Path, mode: int) -> None:
        calls.append((Path(path), mode))

    monkeypatch.setattr(permissions.os, "chmod", chmod)
    assert restrict_directory(tmp_path, posix=True) is True
    assert restrict_file(tmp_path / "file", posix=True) is True
    assert calls == [
        (tmp_path, permissions.DIRECTORY_MODE),
        (tmp_path / "file", permissions.FILE_MODE),
    ]
    assert permissions.DIRECTORY_MODE == 0o700
    assert permissions.FILE_MODE == 0o600


def test_windows_permissions_are_a_noop(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def fail(path: Path, mode: int) -> None:
        raise AssertionError(f"chmod must not be called on Windows: {path} {mode}")

    monkeypatch.setattr(permissions.os, "chmod", fail)
    assert restrict_permissions(tmp_path, 0o600, posix=False) is False


def test_permission_failures_do_not_break_startup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fail(path: Path, mode: int) -> None:
        raise OSError("filesystem does not support chmod")

    monkeypatch.setattr(permissions.os, "chmod", fail)
    assert restrict_file(tmp_path / "file", posix=True) is False


def test_settings_restrict_created_directories(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    restricted: list[Path] = []
    monkeypatch.setattr(
        "pse.infrastructure.settings.restrict_directory",
        lambda path: restricted.append(Path(path)),
    )
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    settings.ensure_directories()
    assert settings.data_dir in restricted
    assert settings.artifacts_dir in restricted
    assert settings.logs_dir in restricted


def test_log_file_is_restricted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    restricted: list[Path] = []
    monkeypatch.setattr(
        logging_module,
        "restrict_file",
        lambda path: restricted.append(Path(path)),
    )
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")
    path = logging_module.configure_logging(settings)
    logging_module.reset_logging()
    assert path in restricted
