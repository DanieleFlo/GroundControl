"""List of the files that can change behavior and still need an answer (S076)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import render_pagination_bar

_PAGE_SIZE = 8


def _copy(command: str) -> None:
    ui.clipboard.write(command)
    ui.notify("Command copied", type="positive")


def _open_items(summary: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Return what to show for each open file: its path, what is missing, and the command that solves it."""
    links = [(item["path"], f"No specification for {item['qualified_name']}", item["command"])
             for item in summary["missing_links"]]
    undecided = [
        (item["path"], f"Can it change behavior? {item['reason']}.", item["command"])
        for item in summary["undecided_files"]
    ]
    return undecided + links


def _headline(summary: dict[str, Any]) -> str:
    parts = [f"{summary['linked']} linked"]
    if summary["missing"]:
        parts.append(f"{summary['missing']} without a specification")
    if summary["undecided"]:
        parts.append(f"{summary['undecided']} undecided")
    return " · ".join(parts)


def render_behavior_files(summary: dict[str, Any], view: dict[str, Any], redraw: Callable[[], None]) -> None:
    """Show how many files are linked and, on request, the open ones. `view` keeps the page and the state."""
    items = _open_items(summary)
    caption = (
        "Files and values that can change what the software does. "
        + ("spec run fails while one has no answer." if summary["required"] else "Only shown: the check is off.")
    )
    section = ui.expansion(
        f"Behavior files: {_headline(summary)}", caption=caption, value=view["behavior_open"]
    ).classes("w-full gc-expansion")
    section.on_value_change(lambda event: view.__setitem__("behavior_open", event.value))
    with section:
        if not items:
            ui.label("Every file has an answer.").classes("text-sm gc-text-success")
            return
        shown, view["behavior_page"], _ = render_pagination_bar(
            items,
            page=view["behavior_page"],
            page_size=_PAGE_SIZE,
            on_page_change=lambda page: (view.__setitem__("behavior_page", page), redraw()),
            item_label="to answer",
        )
        for path, problem, command in shown:
            with ui.row().classes("w-full items-center justify-between flex-nowrap gap-2 py-1 gc-row-divider"):
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label(path).classes("text-xs font-mono gc-heading break-all")
                    ui.label(problem).classes("text-xs gc-muted break-all")
                action_button(
                    ActionKind.copy, lambda command=command: _copy(command),
                    label=f"Copy the command for {path}", icon_only=True,
                )
