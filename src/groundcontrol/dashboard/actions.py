"""Shared dashboard button: the kind of action decides its style, icon and read-only behavior (S064)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ACTIONS, ActionKind

READ_ONLY_HINT = "Disabled in --read-only mode"


def action_button(
    kind: ActionKind,
    on_click: Callable[..., Any],
    *,
    label: str | None = None,
    icon_only: bool = False,
    read_only: bool = False,
) -> ui.button:
    """Create the button for one kind of action. `label` may name the object, as in "Delete Flow"."""
    action = ACTIONS[kind]
    text = label or action.label
    # Without a Quasar color the semantic tokens in actions.css own the palette.
    button = ui.button("" if icon_only else text, icon=action.icon, on_click=on_click, color=None)
    button.props("unelevated no-caps dense").classes(f"gc-action gc-action-{action.role}")
    if icon_only:
        button.classes("gc-action-compact")
        button.props["aria-label"] = text
    if read_only and action.changes_data:
        button.disable()
        button.tooltip(READ_ONLY_HINT)
    elif icon_only:
        button.tooltip(text)
    return button
