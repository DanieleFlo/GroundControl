"""Rows and feedback shared by the settings pages (S072)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from nicegui import ui

from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import UiPreferences

_FOLLOW_SECONDS = 1.5


def page_heading(title: str, lead: str) -> None:
    with ui.column().classes("gap-1"):
        ui.label(title).classes("text-2xl font-bold gc-heading").props('role="heading" aria-level="1"')
        ui.label(lead).classes("gc-settings-lead")


@contextmanager
def settings_card(title: str = "") -> Iterator[None]:
    """Group the rows of one topic."""
    with ui.element("section").classes("gc-card gc-settings-card"):
        if title:
            ui.label(title).classes("gc-heading").props('role="heading" aria-level="2"')
        yield


def setting_text(name: str, hint: str, key: str = "") -> None:
    """Say what a setting is, what it does and, on request, its name in the configuration file."""
    with ui.element("div"):
        ui.label(name).classes("gc-setting-name")
        if hint:
            ui.label(hint).classes("gc-setting-hint")
        if key:
            ui.label(key).classes("gc-setting-key")


def link_icon(title: str, route: str) -> None:
    with ui.link(target=route).classes("gc-preview-link").props(f'aria-label="Open {title}"'):
        ui.icon("arrow_forward", size="18px").props('aria-hidden="true"')
        ui.tooltip(f"Open {title}")


def store_preference(name: str, value: Any, show: Callable[[Any], object]) -> None:
    """Store a personal choice and confirm it. After a failure, show the stored value again."""
    engine = get_context().engine()
    stored = getattr(engine.get_ui_preferences(), name)
    if value == stored:
        return  # The control only follows the stored value.
    try:
        engine.update_ui_preferences(**{name: value})
    except (OSError, ValueError) as error:
        ui.notify(f"Not saved: {error}", type="negative")
        show(stored)
    else:
        ui.notify("Saved", type="positive")


def follow_preferences(show: Callable[[UiPreferences], None]) -> None:
    """Show the preferences now, and again whenever another tab or page changes them."""
    shown: list[UiPreferences] = []

    def refresh() -> None:
        preferences = get_context().engine().get_ui_preferences()
        if shown != [preferences]:
            shown[:] = [preferences]
            show(preferences)

    refresh()
    ui.timer(_FOLLOW_SECONDS, refresh)
