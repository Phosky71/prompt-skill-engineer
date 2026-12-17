"""Main navigation screen."""

from __future__ import annotations

from dataclasses import dataclass

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Footer, Header, Label, ListItem, ListView, Static

from pse.bootstrap import ApplicationContext
from pse.domain.i18n import t
from pse.interface.localized import LocalizedScreen as Screen
from pse.interface.screens.history import HistoryScreen
from pse.interface.screens.knowledge_management import KnowledgeManagementScreen
from pse.interface.screens.optimization_engineering import SkillOptimizationScreen
from pse.interface.screens.pending import PendingScreen
from pse.interface.screens.prompt_engineering import (
    PromptEngineeringScreen,
    SkillCreationScreen,
)
from pse.interface.screens.settings import SettingsScreen
from pse.interface.screens.suite_management import SuiteManagementScreen


@dataclass(frozen=True, slots=True)
class MenuItem:
    name: str
    description: str
    pending: bool


MENU_ITEMS: tuple[MenuItem, ...] = (
    MenuItem(
        "Prompt Engineering",
        "menu.prompt_engineering.description",
        False,
    ),
    MenuItem(
        "Skill Creation",
        "menu.skill_creation.description",
        False,
    ),
    MenuItem(
        "Skill Optimization",
        "menu.skill_optimization.description",
        False,
    ),
    MenuItem(
        "Skill Suite Management",
        "menu.suite_management.description",
        False,
    ),
    MenuItem(
        "Project Knowledge",
        "menu.project_knowledge.description",
        False,
    ),
    MenuItem(
        "History & Versions",
        "menu.history.description",
        False,
    ),
    MenuItem(
        "Settings",
        "menu.settings.description",
        False,
    ),
)


class MainMenuScreen(Screen[None]):
    """Seven-section menu with keyboard navigation."""

    def __init__(self, context: ApplicationContext) -> None:
        super().__init__()
        self._app_context = context

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="menu-panel"):
            yield Static(
                "Prompt & Skill Engineer",
                id="menu-title",
                markup=False,
            )
            yield Static(
                t("interface.screens.main_menu.MainMenuScreen.compose.001"),
                id="menu-subtitle",
                markup=False,
            )
            yield ListView(
                *[
                    ListItem(
                        Label(
                            t(
                                "menu.item.label",
                                p1=item.name,
                                p2=(
                                    t("menu.status.pending")
                                    if item.pending
                                    else t("menu.status.available")
                                ),
                            ),
                            markup=False,
                        ),
                        id=f"menu-item-{index}",
                    )
                    for index, item in enumerate(MENU_ITEMS)
                ],
                id="main-menu",
            )
            yield Static(
                t("hint.navigate_enter_open_esc_back_quit"),
                id="key-hints",
                markup=False,
            )
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#main-menu", ListView).focus()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = event.list_view.index
        if index is None or index < 0 or index >= len(MENU_ITEMS):
            return
        item = MENU_ITEMS[index]
        if item.name == "Settings":
            self.app.push_screen(SettingsScreen(self._app_context))
        elif item.name == "Prompt Engineering":
            self.app.push_screen(PromptEngineeringScreen(self._app_context))
        elif item.name == "Skill Creation":
            self.app.push_screen(SkillCreationScreen(self._app_context))
        elif item.name == "Skill Optimization":
            self.app.push_screen(SkillOptimizationScreen(self._app_context))
        elif item.name == "Skill Suite Management":
            self.app.push_screen(SuiteManagementScreen(self._app_context))
        elif item.name == "Project Knowledge":
            self.app.push_screen(KnowledgeManagementScreen(self._app_context))
        elif item.name == "History & Versions":
            self.app.push_screen(HistoryScreen(self._app_context))
        else:
            self.app.push_screen(PendingScreen(item.name, t(item.description)))
