"""Screen lifecycle helpers."""

from __future__ import annotations


class ResumeReloadMixin:
    """Reload a screen only when it resumes after an actual suspension.

    Textual emits ``ScreenResume`` on the initial push as well as when returning
    from a child screen. Loading from both ``on_mount`` and ``on_screen_resume``
    duplicates the reload and can overwrite status messages produced by a user
    action while the second load finishes. This mixin tracks explicit
    suspension so the initial resume is ignored.
    """

    _suspended: bool = False

    async def on_screen_suspend(self) -> None:
        self._suspended = True

    def _consume_resume_reload(self) -> bool:
        if not self._suspended:
            return False
        self._suspended = False
        return True
