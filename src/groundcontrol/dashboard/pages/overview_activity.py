"""Live Activity box of Overview, beside Project Flows (S084)."""

from __future__ import annotations

from typing import Any

from nicegui import run, ui

from groundcontrol.config.activity import EVENT_LOOKS, EventGroup
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.activity import SIGN_OF_LIFE_SECONDS
from groundcontrol.services.activity_feed import read_page


class _LiveActivity(
    ui.element,
    component="../assets/js/live_activity.js",
    dependencies=["../assets/js/action_button.js", "../assets/js/near_end.js"],
):
    """List of events that keeps its place while new ones arrive."""


def render_live_activity(live) -> None:
    """Render the box and send it the new events after each shared check that finds some."""
    feed = get_context().activity
    client = ui.context.client
    group = ""
    running = False

    with ui.card().classes("gc-card p-4 w-full"):
        box = _LiveActivity().classes("gc-activity-host")
        box.props["looks"] = {kind.value: look._asdict() for kind, look in EVENT_LOOKS.items()}
        box.props["groups"] = [name.value for name in EventGroup]

    async def send(method: str, **choice: Any) -> None:
        nonlocal running
        asked = group
        page = await run.io_bound(read_page, feed, group=asked, **choice)
        if client.is_deleted:
            return
        if method != "append":
            running = bool(page) and any(event["state"] == "running" for event in page["events"])
        box.run_method(method, asked, page)

    async def load(event) -> None:
        nonlocal group
        group = str(event.args.get("group", ""))
        if group and group not in list(EventGroup):
            return
        before = event.args.get("before")
        if before:
            await send("append", before=(str(before[0]), str(before[1])))
        else:
            await send("replace")

    async def look_for_interrupted() -> None:
        """A killed command writes nothing, so only time tells that it is over."""
        if running:
            await send("arrived")

    box.on("load", load)
    live.on_activity(lambda: send("arrived"))
    ui.timer(SIGN_OF_LIFE_SECONDS, look_for_interrupted)
