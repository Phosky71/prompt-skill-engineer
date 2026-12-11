"""Screens for the Phase 1 terminal application."""

from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.history import (
    ArtifactVersionsScreen,
    HistoryScreen,
    VersionContentScreen,
    VersionDiffScreen,
)
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.pending import PendingScreen
from pse.interface.screens.settings import SettingsScreen

__all__ = [
    "ArtifactVersionsScreen",
    "ErrorScreen",
    "HistoryScreen",
    "MainMenuScreen",
    "PendingScreen",
    "SettingsScreen",
    "VersionContentScreen",
    "VersionDiffScreen",
]
