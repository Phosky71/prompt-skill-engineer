"""Screens for the terminal application."""

from pse.interface.screens.error import ErrorScreen
from pse.interface.screens.history import (
    ArtifactVersionsScreen,
    HistoryScreen,
    VersionContentScreen,
    VersionDiffScreen,
)
from pse.interface.screens.knowledge_management import (
    KnowledgeManagementScreen,
    KnowledgeProjectEditorScreen,
)
from pse.interface.screens.main_menu import MainMenuScreen
from pse.interface.screens.optimization_engineering import (
    ImportSkillScreen,
    SkillOptimizationScreen,
)
from pse.interface.screens.optimization_workspace import OptimizationWorkspaceScreen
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
from pse.interface.screens.suite_management import (
    SuiteDefinitionEditorScreen,
    SuiteManagementScreen,
    SuiteWorkspaceScreen,
)

__all__ = [
    "ArtifactVersionsScreen",
    "ErrorScreen",
    "HistoryScreen",
    "ImportSkillScreen",
    "InterviewScreen",
    "KnowledgeManagementScreen",
    "KnowledgeProjectEditorScreen",
    "MainMenuScreen",
    "NewInterviewScreen",
    "OptimizationWorkspaceScreen",
    "PendingScreen",
    "PromptEngineeringScreen",
    "PromptWorkspaceScreen",
    "SettingsScreen",
    "SkillCreationScreen",
    "SkillOptimizationScreen",
    "SkillWorkspaceScreen",
    "SuiteDefinitionEditorScreen",
    "SuiteManagementScreen",
    "SuiteWorkspaceScreen",
    "VersionContentScreen",
    "VersionDiffScreen",
]
