"""Settings area: an own menu and one page for each group of settings (S072)."""

from __future__ import annotations

from nicegui import ui
from starlette.responses import RedirectResponse

from groundcontrol.config.locales.settings import SETTINGS_PAGES, SETTINGS_ROOT, SettingsPage
from groundcontrol.dashboard.components.setting_rows import page_heading
from groundcontrol.dashboard.layout import app_shell, loading_page
from groundcontrol.dashboard.pages.settings_personal import render_appearance, render_views
from groundcontrol.dashboard.pages.settings_project import ProjectSettings
from groundcontrol.dashboard.pages.settings_prompts import render_prompts

_PERSONAL = {"appearance": render_appearance, "views": render_views, "prompts": render_prompts}


def _register(page: SettingsPage) -> None:
    @ui.page(page.route)
    @loading_page
    def settings_page() -> None:
        with app_shell(page.route, page.title) as live, ui.element("div").classes("gc-settings"):
            page_heading(page.title, page.lead)
            if page.key in _PERSONAL:
                _PERSONAL[page.key]()
            else:
                live.on_change(ProjectSettings(page).refresh)


def register_settings_page() -> None:
    """Register every page of the catalog. The old address opens the first one."""

    @ui.page(SETTINGS_ROOT)
    def settings_root() -> RedirectResponse:
        return RedirectResponse(SETTINGS_PAGES["appearance"].route)

    for page in SETTINGS_PAGES.values():
        _register(page)
