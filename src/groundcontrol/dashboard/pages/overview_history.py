"""Compact history chart and the diagnostic list for the latest verification run."""

from nicegui import ui

from groundcontrol.dashboard.layout import preview_heading, status_badge


def render_verification_history(runs: list) -> None:
    with ui.card().classes("gc-card p-4 w-full"):
        preview_heading("Verification History", "/verification")
        if not runs:
            ui.label("No verification runs recorded yet.").classes("text-xs gc-muted py-3")
            return
        ordered = list(reversed(runs[:15]))
        ui.echart(
            {
                "tooltip": {"trigger": "axis"},
                "xAxis": {"type": "category", "data": [r.id for r in ordered]},
                "yAxis": {"type": "value", "name": "Duration (s)"},
                "series": [
                    {
                        "name": "Passed",
                        "type": "bar",
                        "stack": "run",
                        "data": [r.duration_seconds if r.ok else None for r in ordered],
                        "itemStyle": {"color": "#10b981"},
                    },
                    {
                        "name": "Failed",
                        "type": "bar",
                        "stack": "run",
                        "data": [None if r.ok else r.duration_seconds for r in ordered],
                        "itemStyle": {"color": "#ef4444"},
                    },
                ],
                "legend": {"show": True},
            }
        ).classes("w-full h-56")
        last_run = runs[0]
        ui.separator()
        with ui.row().classes("w-full items-center gap-2"):
            ui.label("Latest Run Diagnostics").classes("text-sm font-bold gc-heading")
            ui.link(last_run.id, f"/runs/{last_run.id}").classes("gc-link text-xs")
            status_badge("passed" if last_run.ok else "failed")
        if not last_run.diagnostics:
            ui.label(f"Run {last_run.id} completed with 0 diagnostics.").classes(
                "text-xs gc-text-success"
            )
        with ui.column().classes("w-full gc-scroll-pane-sm gap-1"):
            for diagnostic in last_run.diagnostics:
                with ui.row().classes("w-full items-center gc-row-divider py-1 gap-2"):
                    ui.badge(
                        diagnostic.code,
                        color="negative" if diagnostic.severity == "error" else "warning",
                    ).classes("text-xs font-mono")
                    ui.label(diagnostic.severity.title()).classes("text-xs gc-muted")
                    ui.label(diagnostic.message).classes("text-xs gc-heading flex-1 min-w-0")
