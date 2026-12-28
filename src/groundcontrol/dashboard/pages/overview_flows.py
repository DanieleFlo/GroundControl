"""Compact priority-ordered Project Flows table rendered above Todos on the Overview page."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.dashboard.layout import preview_heading
from groundcontrol.dashboard.state import get_context


def _short_date(iso_ts: str | None) -> str:
    return iso_ts[:10] if iso_ts else ""


def render_flows_overview(live) -> None:
    """Render Overview Project Flows table ordered Out of Sync -> Favorites -> Others."""
    ctx = get_context()
    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Project Flows", "/flows")
        container = ui.column().classes("w-full gap-0")

        def refresh() -> None:
            items = ctx.engine().list_flows(sort_mode="overview")
            container.clear()
            with container:
                if not items:
                    ui.label("No Project Flows yet.").classes("gc-muted text-sm py-2")
                    return
                with ui.element("table").classes("gc-overview-flows-table"):
                    with ui.element("thead"), ui.element("tr"):
                        for heading in ("Title", "Status", "Created", "Last Modified"):
                            with ui.element("th"):
                                ui.label(heading)
                    with ui.element("tbody"):
                        for item in items:
                            row_cls = "gc-overview-flows-row"
                            if item["is_out_of_sync"]:
                                row_cls += " gc-overview-flows-row-stale"
                            fid = item["id"]
                            with (
                                ui.element("tr")
                                .classes(row_cls)
                                .on("click", lambda _, target=fid: ui.navigate.to(f"/flows/{target}"))
                            ):
                                with ui.element("td"), ui.row().classes("items-center gap-2 no-wrap"):
                                    if item["is_favorite"]:
                                        ui.label("★").classes("gc-overview-flows-star").props(
                                            'aria-label="Favorite"'
                                        )
                                    ui.label(fid).classes("text-xs font-mono gc-muted")
                                    ui.label(item["title"]).classes("font-medium gc-heading")
                                with ui.element("td"):
                                    badge_cls = (
                                        "gc-flow-badge gc-flow-badge-stale"
                                        if item["is_out_of_sync"]
                                        else "gc-flow-badge gc-flow-badge-ok"
                                    )
                                    ui.label(
                                        "OUT OF SYNC" if item["is_out_of_sync"] else "IN SYNC"
                                    ).classes(badge_cls)
                                with ui.element("td"):
                                    ui.label(_short_date(item["created_at"])).classes(
                                        "gc-muted gc-tabular"
                                    )
                                with ui.element("td"):
                                    ui.label(_short_date(item["updated_at"])).classes(
                                        "gc-muted gc-tabular"
                                    )

        refresh()
        live.on_change(refresh)
