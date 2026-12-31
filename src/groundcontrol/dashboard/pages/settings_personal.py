"""Personal settings: how the dashboard looks and how other pages open (S021, S072)."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.activity import EVENT_LOOKS
from groundcontrol.config.locales import preferences as labels
from groundcontrol.dashboard.components.approval_changes import render_item
from groundcontrol.dashboard.components.setting_rows import (
    follow_preferences,
    setting_text,
    settings_card,
    store_preference,
)
from groundcontrol.dashboard.layout import preview_heading
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import UiPreferences
from groundcontrol.services.approval_review import ChangeKind, ReviewItem

_THEMES = {False: "Light", True: "Dark"}
_EXAMPLE = ReviewItem(
    ChangeKind.edited,
    "requirements",
    "Example",
    "The system SHALL write amounts with two decimals.",
    "The system SHALL write amounts with three decimals.",
)
_EVENT_TYPES = {kind.value: look.label for kind, look in EVENT_LOOKS.items()}
# Preferences that hold several of their options.
_LISTS = ("activity_hidden_types",)
# Page, address, and its choices as (preference, name, effect, options). A switch has no options.
_VIEWS = (
    (
        "Approvals & Notifications",
        "/approvals",
        (
            ("diff_mode", "Show edits", "How a changed sentence appears.", labels.DIFF_MODES),
            ("diff_show_unchanged", "Open unchanged values", "Show them together with the edits.", None),
        ),
    ),
    (
        "Unified Search",
        "/search",
        (("search_mode", "Search mode", "How results are found.", labels.SEARCH_MODES),),
    ),
    (
        "Docs & Reports",
        "/docs",
        (
            ("report_view", "Report", "Selected when you open the reports.", labels.REPORT_VIEWS),
            ("report_format", "Format", "How the report is written.", labels.REPORT_FORMATS),
        ),
    ),
    (
        "Activity Log",
        "/activity",
        (("activity_hidden_types", "Left out", "The types of event that the page and the box of Overview do not show.", _EVENT_TYPES),),
    ),
)


def render_appearance() -> None:
    """Let the user choose the theme from two samples."""
    theme = ui.context.client.storage["gc_theme"]
    cards: dict[bool, ui.element] = {}

    def show(dark: bool) -> None:
        theme.set_value(dark)
        for value, card in cards.items():
            card.props(f'aria-pressed="{str(value == dark).lower()}"')

    def choose(dark: bool) -> None:
        show(dark)
        store_preference("dark_mode", dark, show)

    with settings_card("Theme"):
        with ui.element("div").classes("gc-theme-choice").props('role="group" aria-label="Theme"'):
            for dark, name in _THEMES.items():
                with ui.element("button").classes("gc-theme-card").props('type="button"') as card:
                    ui.element("span").classes(f"gc-theme-sample gc-theme-{name.lower()}")
                    ui.label(name)
                card.on("click", lambda dark=dark: choose(dark))
                cards[dark] = card
        ui.label(f"The interface is in {labels.LANGUAGE}.").classes("gc-setting-hint pb-3")
    follow_preferences(lambda preferences: show(preferences.dark_mode))


def _choice(name: str, title: str, hint: str, options: dict[str, str] | None) -> ui.element:
    """Create the row of one preference and return its control."""

    def store(event) -> None:
        store_preference(name, event.value, control.set_value)

    with ui.element("div").classes("gc-setting"):
        setting_text(title, hint)
        if options is None:
            ui.element("div")
            with ui.element("div").classes("gc-setting-action"):
                control = ui.switch(on_change=store).props(f'dense aria-label="{title}"')
        else:
            with ui.element("div").classes("gc-setting-field"):
                several = name in _LISTS
                control = ui.select(
                    options, value=[] if several else next(iter(options)), on_change=store, multiple=several
                )
                control.props(f'outlined dense aria-label="{title}"').classes("w-full")
                if several:
                    control.props("use-chips")
    return control


def render_views() -> None:
    """Group each choice under the page it affects."""
    controls = {}
    for title, route, choices in _VIEWS:
        with settings_card():
            preview_heading(title, route)
            for name, *texts, options in choices:
                controls[name] = _choice(name, *texts, options)
                if name == "diff_mode":
                    example = ui.element("div").classes("w-full gc-review-change")
                elif name == "search_mode":
                    missing_key = ui.row().classes("items-center gap-1 text-sm gc-text-warning pb-3")
                    with missing_key:
                        ui.label("Search by meaning is not available. Until then, results come from words only.")
                        ui.link("See Semantic search", "/settings/search").classes("gc-link")

    def show(preferences: UiPreferences) -> None:
        for name, control in controls.items():
            value = getattr(preferences, name)
            # Earlier versions stored choices that no longer exist.
            if name in _LISTS:
                value = [item for item in value if item in control.options]
            elif not isinstance(control, ui.switch) and value not in control.options:
                value = next(iter(control.options))
            control.set_value(value)
        example.clear()
        with example:
            render_item(_EXAMPLE, controls["diff_mode"].value)
        by_meaning = preferences.search_mode != "lexical"
        missing_key.set_visibility(by_meaning and not get_context().engine().rag.status()["available"])

    follow_preferences(show)
