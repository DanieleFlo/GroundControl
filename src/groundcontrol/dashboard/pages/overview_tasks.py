"""Bounded, progressively loaded workflow task feed for the Overview."""

from nicegui import ui

from groundcontrol.config.ui.preferences import TASK_BATCH_SIZE, TASK_WINDOW_SIZE
from groundcontrol.dashboard.layout import preview_heading, workflow_state_badge
from groundcontrol.dashboard.state import get_context


def render_task_feed(live) -> None:
    ctx = get_context()
    offset = 0
    items = []
    total = 0
    position = 0.0
    retry_args = None

    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Workflow Tasks", "/workflows")
        with (
            ui.scroll_area()
            .classes("gc-task-feed w-full")
            .props('tabindex="0" aria-label="Workflow task history"') as pane
        ):
            rows = ui.column().classes("w-full gap-0")
        with ui.row().classes("w-full items-center justify-between"):
            previous = ui.button("Previous tasks", on_click=lambda: load_previous()).props(
                "flat no-caps dense"
            )
            count = ui.label("").classes("text-xs gc-muted")
            more = ui.button("Load more", on_click=lambda: load_more()).props("flat no-caps dense")

    def fill(
        *,
        append: bool = False,
        anchor: str | None = None,
        limit: int = TASK_BATCH_SIZE,
        requested_offset: int | None = None,
    ) -> None:
        nonlocal offset, items, total, retry_args
        try:
            result = ctx.engine().task_feed(
                offset=offset if requested_offset is None else requested_offset,
                limit=limit,
                anchor=anchor,
            )
        except Exception:
            retry_args = {
                "append": append,
                "anchor": anchor,
                "limit": limit,
                "requested_offset": requested_offset,
            }
            more.set_visibility(True)
            more.set_text("Retry")
            count.set_text("Could not load workflow tasks. Try again.")
            return
        retry_args = None
        more.set_text("Load more")
        offset = result["offset"]
        total = result["total"]
        items = result["items"]
        rows.clear()
        with rows:
            if not items:
                ui.label("No workflow tasks yet.").classes("gc-muted text-sm py-4")
            for task in items:
                with ui.row().classes(
                    "w-full items-center justify-between py-2 gc-row-divider gap-2"
                ):
                    with ui.column().classes("flex-1 min-w-0 gap-0"):
                        ui.link(f"{task.id} — {task.goal}", f"/tasks/{task.id}").classes(
                            "gc-link text-sm font-semibold"
                        )
                        ui.label(
                            f"Workflow: {task.workflow_id} · Stage: {task.stage} · Checkpoint #{task.checkpoint}"
                        ).classes("text-xs gc-muted")
                    workflow_state_badge(task.state)
        previous.set_visibility(offset > 0)
        more.set_visibility(offset + len(items) < total)
        count.set_text(
            f"{offset + 1 if items else 0}–{offset + len(items)} of {total} tasks"
            + (" · End of list" if offset + len(items) >= total else "")
        )
        pane.scroll_to(pixels=position if append else 0)

    def load_more() -> None:
        nonlocal position
        if retry_args:
            fill(**retry_args)
            return
        if offset + len(items) >= total:
            return
        if len(items) >= TASK_WINDOW_SIZE:
            position = 0
            fill(requested_offset=offset + len(items))
        else:
            fill(
                append=True,
                anchor=items[0].id,
                limit=min(TASK_WINDOW_SIZE, len(items) + TASK_BATCH_SIZE),
            )

    def load_previous() -> None:
        nonlocal position
        position = 0
        fill(limit=TASK_WINDOW_SIZE, requested_offset=max(0, offset - TASK_WINDOW_SIZE))

    def on_scroll(event) -> None:
        nonlocal position
        position = event.vertical_position
        if (
            event.vertical_percentage >= 0.95
            and event.vertical_size > event.vertical_container_size
        ):
            load_more()

    def refresh() -> None:
        anchor = items[0].id if items and (offset or position) else None
        fill(append=True, anchor=anchor, limit=max(len(items), TASK_BATCH_SIZE))

    pane.on_scroll(on_scroll)
    fill()
    live.on_change(refresh)
