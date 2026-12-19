"""Continuous workflow task history inside the Overview scroll viewport."""

from nicegui import ui

from groundcontrol.config.ui.preferences import TASK_BATCH_SIZE
from groundcontrol.dashboard.layout import preview_heading, workflow_state_badge
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import TaskRecord


def render_task_feed(live) -> None:
    ctx = get_context()
    items: list[TaskRecord] = []
    total = 0
    position = 0.0
    last_load_height = 0.0
    retry_append: bool | None = None

    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Workflow Tasks", "/workflows")
        with (
            ui.scroll_area()
            .classes("gc-task-feed w-full")
            .props('tabindex="0" aria-label="Workflow task history"') as pane
        ):
            empty = ui.label("No workflow tasks yet.").classes("gc-muted text-sm py-4")
            empty.set_visibility(False)
            rows = ui.column().classes("w-full gap-0")
        with ui.row().classes("w-full items-center justify-between"):
            count = ui.label("").classes("text-xs gc-muted").props('role="status"')
            retry = ui.button("Retry", on_click=lambda: retry_read()).props("flat no-caps dense")
            retry.set_visibility(False)

    def render_rows(tasks: list[TaskRecord]) -> None:
        with rows:
            for task in tasks:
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

    def fill(*, append: bool) -> None:
        nonlocal items, total, retry_append
        try:
            result = ctx.engine().task_feed(
                loaded_ids=[task.id for task in items], limit=TASK_BATCH_SIZE
            )
        except Exception:
            retry_append = append
            retry.set_visibility(True)
            count.set_text("Could not load workflow tasks. Try again.")
            return

        retry_append = None
        retry.set_visibility(False)
        total = result["total"]
        retained = result["retained"]
        if not append and position == 0:
            # At the top, show the current newest tasks without losing loaded history.
            head = result["head"]
            head_ids = {task.id for task in head}
            retained = head + [task for task in retained if task.id not in head_ids]
        if retained != items:
            items = retained
            rows.clear()
            render_rows(items)
            pane.scroll_to(pixels=position)
        if append:
            batch = result["items"]
            items.extend(batch)
            render_rows(batch)

        empty.set_visibility(not items)
        count.set_text(
            f"{1 if items else 0}–{len(items)} of {total} tasks"
            + (" · End of list" if len(items) >= total else "")
        )

    def retry_read() -> None:
        if retry_append is not None:
            fill(append=retry_append)

    def on_scroll(event) -> None:
        nonlocal position, last_load_height
        position = event.vertical_position
        remaining = event.vertical_size - event.vertical_container_size - position
        if (
            retry_append is None
            and len(items) < total
            and event.vertical_size > event.vertical_container_size
            and remaining <= event.vertical_container_size
            and event.vertical_size != last_load_height
        ):
            # Ignore queued events from the previous DOM height after appending a batch.
            last_load_height = event.vertical_size
            fill(append=True)

    pane.on_scroll(on_scroll)
    fill(append=True)
    live.on_change(lambda: fill(append=False))
