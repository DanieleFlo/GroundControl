"""Live Activity: the box of Overview, and the whole Activity Log page (S084)."""

from __future__ import annotations

from typing import Any

from nicegui import run, ui

from groundcontrol.config.activity import EVENT_LOOKS, EventGroup, EventType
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


def _create_list() -> _LiveActivity:
    box = _LiveActivity().classes("gc-activity-host")
    box.props["looks"] = {kind.value: look._asdict() for kind, look in EVENT_LOOKS.items()}
    return box


def render_activity_box(live) -> None:
    """Render the box of Overview, with one button for each group of types."""
    with ui.card().classes("gc-card p-4 w-full"):
        box = _create_list()
        box.props["groups"] = [name.value for name in EventGroup]
    _connect(live, box, lambda shown: {"group": shown} if shown in ("", *EventGroup) else None)


def render_activity_log(live) -> None:
    """Render the list as tall as the window, with a menu whose choice of types is stored at once."""
    hidden = get_context().engine().get_ui_preferences().activity_hidden_types
    with ui.card().classes("gc-card gc-activity-log p-4 w-full"):
        box = _create_list()
        box.props["stored"] = hidden

    def store(event) -> None:
        asked = [kind.value for kind in EventType if kind in event.args["hidden"]]
        store_preference("activity_hidden_types", asked, lambda kept: box.run_method("restore", kept))

    box.on("choose", store)
    _connect(live, box, lambda shown: {"hidden": shown.split(",")})


def _connect(live, box: _LiveActivity, read_filter) -> None:
    """Send the events that the list asks for, and the new ones after each shared check that finds some.

    The list names its filter with a text and gets it back with the answer, so that it can drop a late one.
    `read_filter` turns that text into the arguments of the feed, or into None when it is not valid.
    """
    feed = get_context().activity
    client = ui.context.client
    shown = ""
    running = False

    async def send(method: str, **place: Any) -> None:
        nonlocal running
        asked = shown
        page = await run.io_bound(read_page, feed, **read_filter(asked), **place)
        if client.is_deleted:
            return
        if method != "append":
            running = bool(page) and any(event["state"] == "running" for event in page["events"])
        box.run_method(method, asked, page)

    async def load(event) -> None:
        nonlocal shown
        asked = str(event.args.get("filter", ""))
        if read_filter(asked) is None:
            return
        shown = asked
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
