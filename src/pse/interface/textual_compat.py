"""Containment for Textual's private exception hook.

Textual 8.x still routes unhandled handler exceptions through the private
``App._handle_exception`` method (it exists in the tested 8.2.8 line as well as
in the previously pinned 1.x line). There is no verified public replacement, so
the project keeps the hook in this module only. The contract test fails with an
actionable message if a Textual upgrade changes the hook.
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import Callable

from textual.app import App

from pse.domain.i18n import t

PRIVATE_HOOK_NAME = "_handle_exception"
EXPECTED_ERROR_PARAMETER = "error"

logger = logging.getLogger(__name__)


class TextualHookContractError(RuntimeError):
    """Textual's private exception hook no longer matches the expected contract."""


def validate_textual_hook() -> None:
    """Raise a clear error if Textual's private hook changed."""
    hook = getattr(App, PRIVATE_HOOK_NAME, None)
    if not callable(hook):
        raise TextualHookContractError(
            f"Textual.App.{PRIVATE_HOOK_NAME} is missing; PSE's error boundary "
            "must be redesigned before upgrading Textual."
        )
    parameters = list(inspect.signature(hook).parameters.values())
    names = [parameter.name for parameter in parameters]
    if len(parameters) < 2 or names[0] != "self" or EXPECTED_ERROR_PARAMETER not in names:
        raise TextualHookContractError(
            f"Textual.App.{PRIVATE_HOOK_NAME} signature changed: {names!r}. "
            "PSE expects (self, error); update interface/textual_compat.py."
        )


class TextualErrorBoundary:
    """Install and guard the single Textual private hook used by PSE."""

    def __init__(self, handler: Callable[[Exception], None]) -> None:
        self._handler = handler

    def install(self, app: object) -> bool:
        """Install the hook; return False if the private API is unavailable."""
        hook = getattr(app, PRIVATE_HOOK_NAME, None)
        if not callable(hook):
            logger.error(
                "Textual private hook %s is unavailable; falling back to Textual's "
                "default shutdown. A contract test must be updated before release.",
                PRIVATE_HOOK_NAME,
            )
            return False

        def handle(error: Exception) -> None:
            try:
                self._handler(error)
            except Exception:
                logger.exception("PSE error boundary failed while handling an error")
                panic = getattr(app, "panic", None)
                if callable(panic):
                    panic(t("interface.textual_compat.TextualErrorBoundary.install.handle.001"))
                else:
                    raise

        setattr(app, PRIVATE_HOOK_NAME, handle)
        return True
