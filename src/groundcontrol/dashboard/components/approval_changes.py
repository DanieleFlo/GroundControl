"""Readable list of what an approval request changes: sentences, never serialized data (S005)."""

from __future__ import annotations

import re
from collections.abc import Callable
from html import escape

from nicegui import ui

from groundcontrol.config.locales.preferences import DIFF_MODES
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.approval_review import (
    ChangeKind,
    ReviewEntry,
    ReviewItem,
    field_title,
    text_parts,
)

_TAGS = {
    ChangeKind.added: "+ Added",
    ChangeKind.edited: "~ Edited",
    ChangeKind.removed: "− Removed",
    ChangeKind.unchanged: "Unchanged",
}
_MARKS = {ChangeKind.added: "ins", ChangeKind.removed: "del"}



def _html(text: str) -> str:
    """Escape untrusted text, then show `code` as code."""
    return re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escape(text))


def render_text(text: str) -> None:
    """Show untrusted text with its line breaks and `code`."""
    ui.html(_html(text), sanitize=False).classes("gc-review-text")


def _render_words(item: ReviewItem) -> None:
    parts = (
        f"<{_MARKS[kind]}>{_html(text)}</{_MARKS[kind]}>" if kind in _MARKS else _html(text)
        for kind, text in text_parts(item.before, item.after)
    )
    ui.html("".join(parts), sanitize=False).classes("gc-review-text")


def _render_item(item: ReviewItem, view: str) -> None:
    with ui.element("div").classes(f"gc-review-item gc-review-{item.kind.value}"):
        with ui.element("div").classes("gc-review-item-head"):
            ui.label(_TAGS[item.kind]).classes("gc-review-tag")
            if item.label:
                ui.label(item.label).classes("font-bold")
        if item.kind != ChangeKind.edited:
            render_text(item.after or item.before)
        elif view == "unified":
            _render_words(item)
        else:
            with ui.element("div").classes("gc-diff-grid"):
                for title, text in (("Before", item.before), ("After", item.after)):
                    with ui.element("div").classes("gc-review-side"):
                        ui.label(title).classes("gc-muted text-xs")
                        render_text(text)


def _render_items(items: list[ReviewItem], view: str) -> None:
    for field in dict.fromkeys(item.field for item in items):
        group = [item for item in items if item.field == field]
        with ui.element("div").classes("gc-review-change"):
            with ui.element("h4").classes("gc-review-field"):
                ui.label(field_title(field))
                if not group[0].single:
                    ui.label(str(len(group))).classes("gc-muted")
            for item in group:
                _render_item(item, view)


def render_entry(entry: ReviewEntry, view: str) -> None:
    """Show the changes of one entity. Record keeping and unchanged values stay closed."""
    if not entry.changes:
        ui.label("No visible change.").classes("gc-muted text-sm")
    _render_items(entry.changes, view)
    show_unchanged = get_context().engine().get_ui_preferences().diff_show_unchanged
    for title, items, opened in (
        ("Record keeping", entry.technical, False),
        ("Unchanged", entry.unchanged, show_unchanged),
    ):
        if items:
            closed_section(f"{title} ({len(items)})", lambda items=items: _render_items(items, view), opened=opened)


def closed_section(
    title: str, build: Callable[[], None], *, caption: str = "", classes: str = "", opened: bool = False
) -> None:
    """Create a closed section whose content is built the first time it opens, so long requests load fast."""
    section = ui.expansion(title, caption=caption or None).classes(f"w-full gc-review-section {classes}")
    built: list[bool] = []

    def show(event) -> None:
        if event.value and not built:
            built.append(True)
            with section:
                build()

    section.on_value_change(show)
    section.set_value(opened)


def _render_batch(entries: tuple[ReviewEntry, ...], view: str) -> None:
    for entry in entries:
        caption = entry.summary
        if entry.obligations:
            noun = "obligation" if entry.obligations == 1 else "obligations"
            caption = f"{entry.obligations} {noun} edited or removed · {caption}"
        closed_section(
            f"{entry.entity_id} {entry.title}",
            lambda entry=entry: render_entry(entry, view),
            caption=caption,
            classes="gc-review-change" + (" gc-review-attention" if entry.obligations else ""),
        )


def render_changes(entries: tuple[ReviewEntry, ...]) -> None:
    """Show every change, with the choice of how edits are read. The choice is remembered (S021)."""
    ctx = get_context()
    stored = ctx.engine().get_ui_preferences().diff_mode
    edited = any(item.kind == ChangeKind.edited for entry in entries for item in entry.changes)

    def redraw(view: str) -> None:
        container.clear()
        with container:
            if len(entries) == 1:
                render_entry(entries[0], view)
            else:
                _render_batch(entries, view)

    def choose(event) -> None:
        ctx.engine().update_ui_preferences(diff_mode=event.value)
        redraw(event.value)

    view = stored if stored in DIFF_MODES else "unified"
    with ui.element("div").classes("gc-review-title"):
        with ui.element("h3"):
            ui.label("What changes")
        if edited:
            ui.toggle(DIFF_MODES, value=view, on_change=choose).props(
                'dense no-caps unelevated aria-label="How edits are shown"'
            ).classes("gc-review-views")
    container = ui.element("div").classes("w-full")
    redraw(view)
