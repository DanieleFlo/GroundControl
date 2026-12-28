"""NiceGUI dashboard tests for Project Flows (/flows, Overview table, /settings prompts)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException
from nicegui import ui
from nicegui.testing.user_interaction import UserInteraction
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.pages import flows as flows_page
from groundcontrol.dashboard.state import configure_context, get_context
from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine


def _setup_dashboard_project(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="FlowUIDemo", description="UI tests")
    eng.create_node(node_id="DOM1", kind=NodeKind.domain, title="UI Domain", scope="ui")
    eng.create_node(
        node_id="S1",
        kind=NodeKind.spec,
        title="Screen Spec",
        scope="ui.flows",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.create_flow(
        "Alpha Flow",
        [{"id": "a", "label": "Start", "kind": "start", "spec_ids": ["S1"]}],
        [],
        tracked_roots=["DOM1"],
    )
    eng.create_flow(
        "Beta Flow",
        [{"id": "b", "label": "Entry", "kind": "process", "spec_ids": ["S1"]}],
        [],
        tracked_roots=["DOM1"],
    )
    eng.toggle_favorite_flow("FLW-0002")
    # Trigger out-of-sync state on FLW-0001 by adding a new spec under tracked root DOM1
    eng.create_node(
        node_id="S2",
        kind=NodeKind.spec,
        title="New Flow Spec",
        scope="ui.flows",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    return eng


def test_flow_rpc_transport_and_readonly_guard(tmp_path: Path) -> None:
    _setup_dashboard_project(tmp_path)
    configure_context(tmp_path, read_only=False)

    # Bad token rejected
    with pytest.raises(HTTPException) as exc:
        flows_page._request({"action": "feed"}, token="invalid")
    assert exc.value.status_code == 403

    # Happy path CRUD via RPC
    feed = flows_page._request({"action": "feed"}, token=flows_page._TOKEN)
    assert [f["id"] for f in feed["favorites"]] == ["FLW-0002"]
    assert [f["id"] for f in feed["rows"]] == ["FLW-0001"]
    assert feed["total"] == 1

    detail = flows_page._request({"action": "show", "id": "FLW-0001"}, token=flows_page._TOKEN)
    assert detail["id"] == "FLW-0001"

    # Any other version can be compared; invalid pairs are reported as validation errors
    show = {"action": "show", "id": "FLW-0001"}
    stored = get_context().engine().flows.get_flow("FLW-0001").versions[0]
    get_context().engine().sync_flow("FLW-0001", stored.nodes, stored.edges)
    configure_context(tmp_path, read_only=True)
    compared = flows_page._request({**show, "version": 1, "compare_to": 2}, token=flows_page._TOKEN)
    assert compared["comparison"]["now_version"] == 2
    configure_context(tmp_path, read_only=False)
    with pytest.raises(HTTPException) as same_version:
        flows_page._request({**show, "compare_to": 2}, token=flows_page._TOKEN)
    assert same_version.value.status_code == 422

    fav = flows_page._request({"action": "toggle_favorite", "id": "FLW-0001"}, token=flows_page._TOKEN)
    assert "FLW-0001" in fav["favorite_flow_ids"]

    with pytest.raises(HTTPException) as bad_act:
        flows_page._request({"action": "unknown"}, token=flows_page._TOKEN)
    assert bad_act.value.status_code == 422

    # ELK asset response
    resp = flows_page._elk_bundle()
    assert resp.media_type == "application/javascript"

    # Read-only blocks delete but allows list/show/toggle_favorite
    configure_context(tmp_path, read_only=True)
    with pytest.raises(HTTPException) as ro_exc:
        flows_page._request({"action": "delete", "id": "FLW-0001"}, token=flows_page._TOKEN)
    assert ro_exc.value.status_code == 403

    # Writable human delete succeeds directly
    configure_context(tmp_path, read_only=False)
    deleted = flows_page._request({"action": "delete", "id": "FLW-0002"}, token=flows_page._TOKEN)
    assert deleted["deleted"] is True


def test_overview_flow_table_loads_batches_without_red_rows(tmp_path: Path, monkeypatch) -> None:
    eng = _setup_dashboard_project(tmp_path)
    monkeypatch.setitem(GroundControlEngine.flow_feed.__globals__, "TASK_BATCH_SIZE", 1)
    eng.create_flow("Gamma Flow", [{"id": "c", "label": "Entry", "spec_ids": ["S1"]}], [])

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("1–1 of 3 flows")
            await user.should_see("OUT OF SYNC")
            elements = list(user.client.elements.values())
            assert not any("gc-overview-flows-row-stale" in e.classes for e in elements)
            pane = next(e for e in elements if "gc-overview-flows-scroll" in e.classes)

            def scroll() -> None:
                UserInteraction(user, {pane}, None).trigger("scroll")

            scroll()
            await user.should_see("1–2 of 3 flows")
            with monkeypatch.context() as broken:
                broken.setattr(GroundControlEngine, "flow_feed", lambda *_, **__: 1 / 0)
                scroll()
                await user.should_see("Could not load Project Flows. Try again.")
                scroll()
            retry = next(
                e for e in user.client.elements.values()
                if isinstance(e, ui.button) and e.text == "Retry" and e.visible
            )
            UserInteraction(user, {retry}, None).click()
            await user.should_see("1–3 of 3 flows")
            scroll()
            await user.should_see("1–3 of 3 flows")

    asyncio.run(scenario())


def test_flows_overview_and_settings_pages(tmp_path: Path) -> None:
    eng = _setup_dashboard_project(tmp_path)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # Overview shows Project Flows above Todos with favorite indicator
            await user.open("/")
            await user.should_see("Project Flows")
            await user.should_see("Alpha Flow")
            await user.should_see("Beta Flow")

            # Dedicated /flows and /flows/{id}
            await user.open("/flows")
            await user.should_see("Project Flows")
            await user.open("/flows/FLW-0001")
            await user.should_see("Project Flows")

            # /settings includes editable Project Flow Agent Prompts and reset
            await user.open("/settings")
            await user.should_see("Project Flow Agent Prompts")
            with user.client:
                for ta in user.find(ui.textarea).elements:
                    if ta.props.get("label") == "Sync flow prompt":
                        ta.set_value("Custom sync {id}")
            assert eng.get_ui_preferences().flow_prompt_sync == "Custom sync {id}"
            with user.client:
                reset_buttons = sorted(
                    (b for b in user.find(ui.button).elements if b.text == "Reset to defaults"),
                    key=lambda b: b.id,
                )
                assert len(reset_buttons) == 2
                for listener in reset_buttons[-1]._event_listeners.values():
                    if listener.type == "click":
                        listener.handler(None)
            assert eng.get_ui_preferences().flow_prompt_sync.startswith("Synchronize Project Flow")

    asyncio.run(scenario())


def test_flows_page_refreshes_when_the_project_changes(tmp_path: Path, monkeypatch) -> None:
    eng = _setup_dashboard_project(tmp_path)
    scripts: list[str] = []

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/flows")
            monkeypatch.setattr(flows_page.ui, "run_javascript", scripts.append)
            eng.create_flow("Gamma Flow", [{"id": "c", "label": "Entry", "spec_ids": ["S1"]}], [])
            with user.client:
                for timer in list(user.find(ui.timer).elements):
                    timer.callback()
            await asyncio.sleep(0.1)

    asyncio.run(scenario())
    assert any("gc-flows-refresh" in script for script in scripts)


def test_overview_flows_empty_state(tmp_path: Path) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="EmptyFlows", description="Empty state test")

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("No Project Flows yet.")

    asyncio.run(scenario())
