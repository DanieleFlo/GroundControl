"""Compact priority-ordered Project Flows table rendered beside Live Activity on the Overview page."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import local_time, preview_heading
from groundcontrol.dashboard.state import get_context

# Only a scroll position within one viewport of the end reaches the server.
_EMIT_NEAR_END = """(event) => {
  const el = event.target;
  if (el.scrollHeight - el.scrollTop - el.clientHeight <= el.clientHeight) emit();
}"""


def _render_row(item: dict) -> None:
    stale = item["is_out_of_sync"]
    with (
        ui.element("tr")
        .classes("gc-overview-flows-row")
        .on("click", lambda: ui.navigate.to(f"/flows/{item['id']}"))
    ):
        with ui.element("td"), ui.column().classes("gap-0"):
            with ui.row().classes("items-center gap-x-2 gap-y-0"):
                if item["is_favorite"]:
                    ui.label("★").classes("gc-overview-flows-star").props('aria-label="Favorite"')
                ui.label(item["id"]).classes("text-xs font-mono gc-muted shrink-0")
                # The row reacts to the mouse only, so its title is also a link for the keyboard.
                ui.link(item["title"], f"/flows/{item['id']}").classes("font-medium gc-heading no-underline").on(
                    "click", js_handler="(event) => event.stopPropagation()"
                )
            created, updated = (local_time(item[name])[:10] for name in ("created_at", "updated_at"))
            ui.label(f"Created {created} · Modified {updated}").classes("text-xs gc-muted gc-tabular")
        with ui.element("td"):
            ui.label("OUT OF SYNC" if stale else "IN SYNC").classes(
                "gc-flow-badge " + ("gc-flow-badge-stale" if stale else "gc-flow-badge-ok")
            )


def render_flows_overview(live) -> None:
    """Render the batch-loaded Overview table ordered Out of Sync -> Favorites -> Others."""
    ctx = get_context()
    rows: list[dict] = []
    total = 0
    failed_append: bool | None = None

    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Project Flows", "/flows")
        empty = ui.label("No Project Flows yet.").classes("gc-muted text-sm py-2")
        with (
            ui.element("div")
            .classes("gc-overview-flows-scroll")
            .props('tabindex="0" role="region" aria-label="Project Flows"') as pane,
            ui.element("table").classes("gc-overview-flows-table"),
        ):
            with ui.element("thead"), ui.element("tr"):
                for heading in ("Title and dates", "Status"):
                    with ui.element("th"):
                        ui.label(heading)
            body = ui.element("tbody")
        with ui.row().classes("w-full items-center justify-between"):
            count = ui.label("").classes("text-xs gc-muted").props('role="status"')
            retry = action_button(ActionKind.retry, lambda: fill(append=bool(failed_append)))

    def fill(*, append: bool) -> None:
        nonlocal rows, total, failed_append
        try:
            feed = ctx.engine().flow_feed(loaded_ids=[row["id"] for row in rows], append=append)
        except Exception:
            failed_append = append
            retry.set_visibility(True)
            count.set_text("Could not load Project Flows. Try again.")
            return
        failed_append = None
        retry.set_visibility(False)
        total = feed["total"]
        if feed["rows"] != rows:
            rows = feed["rows"]
            body.clear()
            with body:
                for item in rows:
                    _render_row(item)
        empty.set_visibility(not rows)
        pane.set_visibility(bool(rows))
        count.set_text(f"1–{len(rows)} of {total} flows" if rows else "")

    def on_near_end() -> None:
        if failed_append is None and len(rows) < total:
            fill(append=True)

    pane.on("scroll", on_near_end, throttle=0.2, js_handler=_EMIT_NEAR_END)
    fill(append=False)
    live.on_change(lambda: fill(append=False))
