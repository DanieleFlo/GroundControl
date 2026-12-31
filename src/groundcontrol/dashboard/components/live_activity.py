"""Live Activity: the box of Overview, and the whole Activity Log page (S084)."""

from __future__ import annotations

from typing import Any

from nicegui import run, ui

from groundcontrol.config.activity import EVENT_LOOKS, EventType
from groundcontrol.dashboard.components.setting_rows import store_preference
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.activity import SIGN_OF_LIFE_SECONDS
from groundcontrol.services.activity_feed import read_page


class _LiveActivity(
    ui.element,
    component="../assets/js/live_activity.js",
    dependencies=["../assets/js/action_button.js", "../assets/js/near_end.js"],
):
    """List of events that keeps its place while new ones arrive."""


def render_live_activity(live, *, whole_page: bool = False) -> None:
    """Render the list with the menu that chooses its types, as the box of Overview or as a whole page.

    Both share one stored choice. The list gets new events after each shared check that finds some.
    """
    with ui.card().classes("gc-card p-4 w-full" + (" gc-activity-log" if whole_page else "")):
        box = _LiveActivity().classes("gc-activity-host")
        box.props["looks"] = {kind.value: look._asdict() for kind, look in EVENT_LOOKS.items()}
        box.props["stored"] = get_context().engine().get_ui_preferences().activity_hidden_types
        box.props["whole-page"] = whole_page

    def store(event) -> None:
        asked = [kind.value for kind in EventType if kind in event.args["hidden"]]
        store_preference("activity_hidden_types", asked, lambda kept: box.run_method("restore", kept))

    box.on("choose", store)
    _connect(live, box)


def _connect(live, box: _LiveActivity) -> None:
    """Send the events that the list asks for, and the new ones.

    The list names the types it leaves out and gets them back with the answer, so that it can drop a late one.
    """
    feed = get_context().activity
    client = ui.context.client
    hidden = ""
    running = False

    async def send(method: str, **place: Any) -> None:
        nonlocal running
        asked = hidden
        page = await run.io_bound(read_page, feed, hidden=asked.split(","), **place)
        if client.is_deleted:
            return
        if method != "append":
            running = bool(page) and any(event["state"] == "running" for event in page["events"])
        box.run_method(method, asked, page)

    async def load(event) -> None:
        nonlocal hidden
        hidden = str(event.args.get("hidden", ""))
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
