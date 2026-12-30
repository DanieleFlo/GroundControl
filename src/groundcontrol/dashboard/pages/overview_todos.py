"""Continuous grouped Todos feed inside the Overview scroll viewport."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.ui.preferences import TASK_BATCH_SIZE
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.components.progress_ring import render_progress_ring
from groundcontrol.dashboard.layout import local_time, preview_heading
from groundcontrol.dashboard.state import get_context

_SECTION_ORDER = (
    ("new", "New"),
    ("in_progress", "In Progress"),
    ("completed", "Completed"),
)


def _todo_badge_spec(item: dict) -> tuple[str, str, str]:
    """Return (label, badge_css_class, ring_tone) for one compact Overview Todo row."""
    state = item["state"]
    if state == "new":
        return ("NEW", "gc-badge-mutable", "pending")
    if state == "failed":
        return ("FAILED", "gc-badge-negative", "failed")
    if state == "completed":
        return ("COMPLETED", "gc-badge-positive", "done")
    if item["blocked_tasks"] > 0:
        return ("BLOCKED", "gc-badge-warning", "pending")
    if item["in_progress_tasks"] > 0:
        return ("IN PROGRESS", "gc-badge-info", "in_progress")
    return ("PLANNED", "gc-badge-info", "pending")


def _todo_subtitle(item: dict) -> str:
    """Build a single terse metadata line so first-time users can scan rows effortlessly."""
    if item["has_plan"]:
        parts = [f"{item['done_tasks']}/{item['total_tasks']} tasks"]
        if item["current_task_title"]:
            parts.append(item["current_task_title"])
        if item["blocked_approvals"]:
            parts.append(f"Waiting: {', '.join(item['blocked_approvals'])}")
        if item["failed_tasks"]:
            parts.append(f"{item['failed_tasks']} failed")
        if item["completion_blocked"]:
            parts.append("Run spec run to complete")
        return " · ".join(parts)
    parts = ["Unplanned"]
    if item["notes_count"]:
        parts.append(f"{item['notes_count']} note" + ("" if item["notes_count"] == 1 else "s"))
    if item["media_count"]:
        parts.append(f"{item['media_count']} media")
    return " · ".join(parts)


def _todo_date_label(item: dict) -> str:
    """Return a concise state-appropriate timestamp string for an Overview Todo row."""
    state = item["state"]
    if state == "completed":
        return f"Completed {local_time(item.get('completed_at') or item.get('updated_at'))}"
    created = local_time(item.get("created_at") or item.get("updated_at"))
    updated = local_time(item.get("updated_at") or item.get("created_at"))
    if state == "new":
        if created != updated:
            return f"Created {created} · Updated {updated}"
        return f"Created {created}"
    return f"Updated {updated}"


def render_todo_feed(live) -> None:
    """Render the grouped Overview Todos panel with Show New toggle and infinite scroll."""
    ctx = get_context()
    items: list[dict] = []
    total = 0
    new_count = 0
    position = 0.0
    height = visible_height = 0.0
    last_load_height = 0.0
    retry_append: bool | None = None

    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Todos", "/todos")
        with ui.row().classes("w-full items-center justify-end gc-todo-feed-controls"):
            show_new = ui.checkbox("Show New", value=False).props(
                'dense aria-label="Show New Todos"'
            )
            show_new.tooltip("Show unplanned New Todos at the top")
        with (
            ui.scroll_area()
            .classes("gc-todo-feed w-full")
            .props('tabindex="0" aria-label="Todos history"') as pane
        ):
            empty = ui.label("No Todos yet.").classes("gc-muted text-sm py-4")
            empty.set_visibility(False)
            rows = ui.column().classes("w-full gap-0")
        with ui.row().classes("w-full items-center justify-between"):
            count = ui.label("").classes("text-xs gc-muted").props('role="status"')
            retry = action_button(ActionKind.retry, lambda: retry_read())
            retry.set_visibility(False)

    def render_divider(label: str) -> None:
        with (
            ui.element("div")
            .classes("gc-todo-section-divider")
            .props(f'role="separator" aria-label="{label}"')
        ):
            ui.element("span").classes("gc-todo-divider-line")
            ui.label(label).classes("gc-todo-divider-label")
            ui.element("span").classes("gc-todo-divider-line")

    def render_row(item: dict) -> None:
        badge_label, badge_cls, ring_tone = _todo_badge_spec(item)
        row_cls = "gc-todo-feed-row w-full items-center justify-between gap-3"
        if item["state"] == "failed":
            row_cls += " gc-todo-feed-row-failed"
        elif item["state"] == "planned" and item["blocked_tasks"] > 0:
            row_cls += " gc-todo-feed-row-blocked"
        elif item["state"] == "planned" and item["in_progress_tasks"] > 0:
            row_cls += " gc-todo-feed-row-active"
        target = f"/todos/{item['id']}#plan" if item["has_plan"] else f"/todos/{item['id']}"
        with ui.row().classes(row_cls):
            with ui.column().classes("flex-1 min-w-0 gap-0.5"):
                ui.link(f"{item['id']} — {item['title']}", target).classes(
                    "gc-link text-sm font-semibold"
                )
                ui.label(_todo_subtitle(item)).classes("text-xs gc-muted gc-todo-feed-meta")
            with ui.row().classes("items-center gap-2 shrink-0"):
                ui.label(_todo_date_label(item)).classes(
                    "text-xs gc-muted gc-tabular gc-todo-feed-date"
                )
                ui.badge(badge_label, color=None).classes(
                    f"text-[10px] font-semibold px-2 py-0.5 {badge_cls}"
                )
                if item["has_plan"] and item["state"] != "completed":
                    render_progress_ring(
                        item["progress_pct"],
                        tone=ring_tone,
                        compact=True,
                        label=f"Progress for {item['id']}",
                    )

    def render_groups(entries: list[dict]) -> None:
        rows.clear()
        with rows:
            visible_sections = [
                (label, [e for e in entries if e["section"] == sec_key])
                for sec_key, label in _SECTION_ORDER
                if sec_key != "new" or show_new.value
            ]
            non_empty = [(label, grp) for label, grp in visible_sections if grp]
            for idx, (label, grp) in enumerate(non_empty):
                if idx > 0:
                    render_divider(label)
                for entry in grp:
                    render_row(entry)

    def fill(*, append: bool) -> None:
        nonlocal items, total, new_count, retry_append
        try:
            result = ctx.engine().todo_feed(
                loaded_ids=[item["id"] for item in items],
                limit=TASK_BATCH_SIZE,
                include_new=bool(show_new.value),
            )
        except Exception:
            retry_append = append
            retry.set_visibility(True)
            count.set_text("Could not load Todos. Try again.")
            return

        retry_append = None
        retry.set_visibility(False)
        total = result["total"]
        new_count = result["new_count"]
        retained = result["retained"]
        if not append and position == 0:
            head = result["head"]
            head_ids = {item["id"] for item in head}
            retained = head + [item for item in retained if item["id"] not in head_ids]
        next_items = list(retained)
        if append:
            next_items.extend(result["items"])
        if next_items != items:
            items = next_items
            render_groups(items)
            pane.scroll_to(pixels=position)

        if not items and not show_new.value and new_count > 0:
            empty.set_text(
                f"No active or completed Todos yet. Check Show New to view {new_count} unplanned Todo(s)."
            )
        else:
            empty.set_text("No Todos yet.")
        empty.set_visibility(not items)
        count.set_text(
            f"{1 if items else 0}–{len(items)} of {total} todos"
            + (" · End of list" if len(items) >= total else "")
        )

    def retry_read() -> None:
        if retry_append is not None:
            fill(append=retry_append)

    def on_toggle_new() -> None:
        nonlocal items, position, last_load_height
        items = []
        position = 0.0
        last_load_height = 0.0
        rows.clear()
        pane.scroll_to(pixels=0)
        fill(append=True)

    def load_near_end() -> None:
        """Load the next Todos when less than one screen of rows is left below."""
        nonlocal last_load_height
        if (
            retry_append is None
            and len(items) < total
            and height > visible_height
            and height - visible_height - position <= visible_height
            and height != last_load_height
        ):
            last_load_height = height
            fill(append=True)

    def on_scroll(event) -> None:
        nonlocal position, height, visible_height
        position = event.vertical_position
        height, visible_height = event.vertical_size, event.vertical_container_size
        load_near_end()

    def on_change() -> None:
        """Refresh the rows. A reader who is already at the end sends no scroll event for a new Todo."""
        nonlocal last_load_height
        last_load_height = 0.0
        fill(append=False)
        load_near_end()

    show_new.on_value_change(lambda _e: on_toggle_new())
    pane.on_scroll(on_scroll)
    fill(append=True)
    live.on_change(on_change)
