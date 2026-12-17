"""Localized Textual screen base class with runtime-translated bindings."""

from __future__ import annotations

import dataclasses
from typing import Any

from textual.binding import BindingsMap
from textual.screen import Screen, ScreenResultType

from pse.domain.i18n import t


def localize_bindings(bindings: BindingsMap | None) -> BindingsMap | None:
    """Return a copy of ``bindings`` with catalog-key descriptions translated."""
    if bindings is None:
        return None
    translated = {
        key: [
            dataclasses.replace(binding, description=t(binding.description))
            if binding.description.startswith("binding.")
            else binding
            for binding in items
        ]
        for key, items in bindings.key_to_bindings.items()
    }
    return BindingsMap.from_keys(translated)


class LocalizedScreen(Screen[ScreenResultType]):
    """Screen that translates binding descriptions for the active language."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        localized = localize_bindings(self._merged_bindings)
        if localized is not None:
            self._merged_bindings = localized  # type: ignore[misc]
        super().__init__(*args, **kwargs)
