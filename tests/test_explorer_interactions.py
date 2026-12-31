"""Explorer interaction tests supplementing the live Chrome scenarios."""

import asyncio
import shutil
from pathlib import Path
from types import SimpleNamespace

from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context


def test_explorer_controls(tmp_path: Path):
    shutil.copytree(
        Path(__file__).resolve().parents[1] / ".spec",
        tmp_path / ".spec",
        ignore=shutil.ignore_patterns("cache", "*.db*"),
    )

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open("/specs/S032")
            with user.client:
                tree = next(iter(user.find(ui.tree).elements))
                tree.expand()
                expanded = set(tree.props["expanded"])
                select = next(
                    e.handler for e in tree._event_listeners.values() if e.type == "update:selected"
                )
                for key in ("S001", None):
                    select(SimpleNamespace(args=key))
                    assert tree.props["selected"] == "S001"
                    assert set(tree.props["expanded"]) == expanded
                    assert tree in user.find(ui.tree).elements

                query = next(
                    i
                    for i in user.find(ui.input).elements
                    if "Filter by ID" in i.props.get("placeholder", "")
                )
                query.set_value("S032")
                card = next(
                    c for c in user.find(ui.column).elements if "gc-list-item-active" in c.classes
                )
                await next(e.handler for e in card._event_listeners.values() if e.type == "click")()
                query.set_value("")
                assert next(iter(user.find(ui.tree).elements)).props["selected"] == "S032"

    asyncio.run(scenario())
