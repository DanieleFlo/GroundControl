"""Activity Log page (`/activity`): everything that Live Activity can show, over the whole page (S084)."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.dashboard.components.live_activity import render_live_activity
from groundcontrol.dashboard.layout import app_shell, loading_page


def register_activity_page() -> None:
    @ui.page("/activity")
    @loading_page
    def activity_page() -> None:
        with app_shell("/activity", "Activity Log") as live:
            with ui.column().classes("gap-0"):
                ui.label("Activity Log").classes("text-2xl font-bold gc-heading")
                ui.label("What agents and you do in this project, newest first.").classes("text-xs gc-muted")
            render_live_activity(live, whole_page=True)
