"""Screens for the terminal application."""

from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.history import (
    ArtifactVersionsScreen,
    HistoryScreen,
    VersionContentScreen,
    VersionDiffScreen,
)
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.pending import PendingScreen
from pse.interface.screens.prompt_engineering import (
    InterviewScreen,
    NewInterviewScreen,
    PromptEngineeringScreen,
    SkillCreationScreen,
)
from pse.interface.screens.prompt_workspace import PromptWorkspaceScreen
from pse.interface.screens.settings import SettingsScreen
from pse.interface.screens.skill_workspace import SkillWorkspaceScreen

__all__ = [
    "ArtifactVersionsScreen",
    "ErrorScreen",
    "HistoryScreen",
    "InterviewScreen",
    "MainMenuScreen",
    "NewInterviewScreen",
    "PendingScreen",
    "PromptEngineeringScreen",
    "PromptWorkspaceScreen",
    "SettingsScreen",
    "SkillCreationScreen",
    "SkillWorkspaceScreen",
    "VersionContentScreen",
    "VersionDiffScreen",
]
