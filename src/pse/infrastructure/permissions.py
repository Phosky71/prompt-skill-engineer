"""Least-privilege filesystem permissions for user data.

POSIX systems honour ``chmod``; Windows ACLs are inherited from the user
profile and ``chmod`` only toggles the read-only bit, so the call is a no-op
there. The application never widens permissions and ignores failures caused by
filesystems that do not support them, logging at debug level instead.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

DIRECTORY_MODE = 0o700
FILE_MODE = 0o600


def restrict_permissions(
    path: Path,
    mode: int,
    *,
    posix: bool | None = None,
) -> bool:
    """Apply ``mode`` on POSIX and return whether a change was attempted.

    ``posix`` is injectable so the behaviour can be tested on any platform.
    """
    effective = os.name != "nt" if posix is None else posix
    if not effective:
        return False
    try:
        os.chmod(path, mode)
    except OSError as exc:
        logger.debug("Could not restrict permissions on %s: %s", path, exc)
        return False
    return True


def restrict_directory(path: Path, *, posix: bool | None = None) -> bool:
    return restrict_permissions(path, DIRECTORY_MODE, posix=posix)


def restrict_file(path: Path, *, posix: bool | None = None) -> bool:
    return restrict_permissions(path, FILE_MODE, posix=posix)
