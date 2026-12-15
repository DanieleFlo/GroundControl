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
                next(e.handler for e in card._event_listeners.values() if e.type == "click")(None)
                query.set_value("")
                assert next(iter(user.find(ui.tree).elements)).props["selected"] == "S032"

            await user.open("/graph")
            with user.client:
                toolbar = next(
                    row for row in user.find(ui.row).elements if "gc-graph-actions" in row.classes
                )
                assert [button.text for button in toolbar] == ["Back", "Full graph", "Reset view"]
                assert "gc-graph-map" in toolbar.parent_slot.parent.classes
                search = next(
                    i
                    for i in user.find(ui.input).elements
                    if i.props.get("placeholder") == "Find by ID or title"
                )
                search.set_value("missing-node")
                user.find(kind=ui.button, content="Explore").click()
                await user.should_see("No matching node.")
                search.set_value("dashboard loading skeletons")
                user.find(kind=ui.button, content="Explore").click()
                await user.should_see("S032 and direct neighbors")
                user.find(
                    kind=ui.button, content="Optional NiceGUI Frontend Dashboard (S007)"
                ).click()
                user.find(kind=ui.button, content="Frontend Dashboard (NiceGUI) (DOM003)").click()
                series = next(iter(user.find(ui.echart).elements)).options["series"][0]
                displayed = {n["id"]: n for n in series["data"]}
                assert {"DOM003", "S007", "S032"} <= displayed.keys()
                assert not series["labelLayout"]["hideOverlap"]
                assert displayed["DOM003"]["symbolSize"] > displayed["S007"]["symbolSize"]
                assert sum(edge["lineStyle"].get("width", 1) > 1 for edge in series["links"]) >= 2
                # Clicking an already-visited node via neighbor button rewinds the path (`follow` -> `go_back`)
                neighbor_s007 = next(
                    b
                    for b in user.find(
                        kind=ui.button, content="Optional NiceGUI Frontend Dashboard (S007)"
                    ).elements
                    if "gc-graph-path" not in b.parent_slot.parent.classes
                )
                next(e.handler for e in neighbor_s007._event_listeners.values() if e.type == "click")(
                    None
                )
                await user.should_see("S007 and direct neighbors")
                user.find(
                    kind=ui.button, content="Route-specific dashboard loading skeletons"
                ).click()
                await user.should_see("S032 and direct neighbors")
                user.find("Full graph").click()
                await user.should_see("Full graph")
                data = next(iter(user.find(ui.echart).elements)).options["series"][0]["data"]
                assert len(data) > 16
                for item in data:
                    label = item["label"]["formatter"]
                    assert label.endswith(f"\n({item['id']})")
                    assert item["value"].startswith(label.splitlines()[0].removesuffix(chr(8230)))
                user.find("Back").click()
                await user.should_see("S032 and direct neighbors")
                user.find("Full graph").click()
                kinds = next(s for s in user.find(ui.select).elements if "contract" in s.options)
                kinds.set_value("spec")
                await user.should_see("Filtered graph")
                filtered = next(iter(user.find(ui.echart).elements)).options["series"][0]["data"]
                assert len(filtered) > 16
                assert all(
                    item["label"]["formatter"].endswith(f"\n({item['id']})") for item in filtered
                )
                user.find(
                    kind=ui.button, content="Route-specific dashboard loading skeletons"
                ).click()
                await user.should_see("S032 and direct neighbors")
                user.find("Back").click()
                await user.should_see("Filtered graph")
                assert kinds.value == "spec"
                user.find("Reset view").click()
                assert search.value == ""
                assert (
                    len(next(iter(user.find(ui.echart).elements)).options["series"][0]["data"])
                    <= 16
                )

    asyncio.run(scenario())
