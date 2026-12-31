"""Regressions of the frontend audit AUD-0002 that need no browser (see also live_regressions.py)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.layout import ShownParts, _LiveSyncHandle, local_time
from groundcontrol.dashboard.pages import docs
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalStatus,
    ExclusionKind,
    NodeKind,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.services.compiler import SpecCompiler
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.graph import GraphService
from groundcontrol.services.wiki import WikiService
from tests.approval_ui import decide, press
from tests.dashboard_tick import tick


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Regressions", write_docs=False, write_skills=False)
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Rule")
    return eng


def _visit(engine: GroundControlEngine, scenario: Callable[[Any], Awaitable[None]], *, read_only: bool = False) -> None:
    async def run() -> None:
        async with user_simulation() as user:
            configure_context(engine.repo.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await scenario(user)

    asyncio.run(run())


def _request(engine: GroundControlEngine, title: str, revisions: dict[str, int] | None = None) -> str:
    return engine.approvals.create_request(
        category=ApprovalCategory.agent_decision_request,
        title=title,
        rationale="Check",
        action=ApprovalAction(operation="decision", expected_revisions=revisions or {}),
        diff=ApprovalDiff(),
    ).id


def _shown_page(user: Any) -> str:
    """Return the path of the wiki page whose list entry is marked as current."""
    return next(e.props["data-gc-item"] for e in user.find(kind=ui.column).elements if "aria-current" in e.props)


def test_unchanged_parts_are_not_rendered_again() -> None:
    shown = ShownParts()
    assert shown.changed("list", None)
    assert not shown.changed("list", None)
    assert shown.changed("list", [1])
    assert shown.changed("detail", [1])


def test_one_failing_panel_does_not_stop_the_live_refresh() -> None:
    calls: list[str] = []
    live = _LiveSyncHandle()
    live.on_change(lambda: 1 / 0)
    live.on_change(lambda: calls.append("second"))
    live.notify()
    assert calls == ["second"]


def test_missing_timestamps_stay_empty() -> None:
    assert local_time(None) == ""
    assert len(local_time("2026-12-29T14:10:00.000001Z")) == len("2026-12-29 14:10")


def test_read_only_freshness_check_does_not_change_the_request(engine: GroundControlEngine) -> None:
    key = _request(engine, "Old proposal", {"S001": 9})
    assert not engine.approvals.check_freshness(key, record=False)["fresh"]
    assert engine.approvals.get_request(key).status == ApprovalStatus.pending
    assert not engine.approvals.check_freshness(key)["fresh"]
    assert engine.approvals.get_request(key).status == ApprovalStatus.stale


def test_unknown_approval_shows_no_other_request(engine: GroundControlEngine) -> None:
    _request(engine, "Another request")

    async def scenario(user: Any) -> None:
        await user.open("/approvals/APR-999")
        await user.should_see("APR-999 does not exist.")
        await user.should_not_see("Approve and apply")

    _visit(engine, scenario)


def test_failed_decision_stays_on_the_same_request(engine: GroundControlEngine) -> None:
    key = _request(engine, "Decided elsewhere")
    _request(engine, "Another request")

    async def scenario(user: Any) -> None:
        await user.open(f"/approvals/{key}")
        await user.should_see("Approve and apply")
        engine.approvals.reject(key, reason="Decided in another tab")
        await decide(user, "Approve and apply")
        await user.should_see("Decided elsewhere")
        await user.should_see("Decided in another tab")

    _visit(engine, scenario)


def test_rule_removed_elsewhere_reports_an_error(engine: GroundControlEngine) -> None:
    engine.add_exclusion(kind=ExclusionKind.path_glob, pattern="gen/**", reason="Generated", bypass_approval=True)
    rule = engine.list_exclusions()[0]

    async def scenario(user: Any) -> None:
        await user.open("/exclusions")
        await user.should_see("gen/**")
        engine.remove_exclusion(rule.id, bypass_approval=True)
        user.find("Disable").click()
        await user.should_see(f"Exclusion rule '{rule.id}' not found.")

    _visit(engine, scenario)


def test_failed_long_actions_are_reported(engine: GroundControlEngine, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_options: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(SpecCompiler, "run", fail)
    monkeypatch.setattr(GroundControlEngine, "generate_docs", fail)

    async def scenario(user: Any) -> None:
        for route, button, message in (
            ("/verification", "Run Verification", "Verification could not finish: disk full"),
            ("/docs", "Generate Docs", "Documentation could not be generated: disk full"),
        ):
            await user.open(route)
            await user.should_see(button)
            user.find(button).click()
            await user.should_see(message)
            assert all(b.enabled for b in user.find(kind=ui.button, content=button).elements)

    _visit(engine, scenario)


def test_read_only_docs_generation_only_warns(engine: GroundControlEngine) -> None:
    async def scenario(user: Any) -> None:
        await user.open("/docs")
        await user.should_see("Generate Docs")
        # The button is disabled, so the handler is reached only by a forged event.
        user.find("Generate Docs").trigger("click")
        await user.should_see("Documentation generation is disabled in --read-only mode.")

    _visit(engine, scenario, read_only=True)
    assert not (engine.repo.project_root / "docs").exists()


def test_live_refresh_keeps_expansions_and_the_selected_wiki_page(engine: GroundControlEngine) -> None:
    engine.generate_docs(include_agents_md=False)

    async def scenario(user: Any) -> None:
        for route in ("/settings/prompts", "/docs"):
            await user.open(route)
            await user.should_see(kind=ui.expansion)
            if route == "/docs":
                assert _shown_page(user) == "index.md"
                entry = next(e for e in user.find(kind=ui.column).elements if e.props.get("data-gc-item") == "log.md")
                await next(e.handler for e in entry._event_listeners.values() if e.type == "click")()
                assert _shown_page(user) == "log.md"
            with user.client:
                before = user.find(kind=ui.expansion).elements
                (engine.repo.project_root / "docs" / "note.md").write_text(route, encoding="utf-8")
                await tick(user)
                assert user.find(kind=ui.expansion).elements == before
            if route == "/docs":
                assert _shown_page(user) == "log.md"

    _visit(engine, scenario)


def test_a_decision_is_shown_while_the_notifications_are_open(engine: GroundControlEngine) -> None:
    key = _request(engine, "Wanted")

    async def scenario(user: Any) -> None:
        await user.open("/approvals")
        await user.should_see("Approve and apply")
        with user.client:
            next(iter(user.find(kind=ui.toggle, content="Pending").elements)).set_value("notifications")
        await decide(user, "Approve and apply")
        await user.should_see("Approved")
        assert engine.approvals.get_request(key).status == ApprovalStatus.approved

    _visit(engine, scenario)


def test_a_decision_that_cannot_be_written_can_be_tried_again(
    engine: GroundControlEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _request(engine, "Wanted")

    async def scenario(user: Any) -> None:
        await user.open("/approvals")
        await user.should_see("Approve and apply")
        with monkeypatch.context() as patched:
            patched.setattr(ApprovalService, "approve", _refuse_writing)
            press(user, "Approve and apply")
            await user.should_see("Nothing was changed. The disk is full")
        await decide(user, "Approve and apply")
        await user.should_see("Approved")

    _visit(engine, scenario)


def _refuse_writing(*_: Any, **__: Any) -> None:
    raise OSError("The disk is full")


def test_a_live_refresh_keeps_unchanged_search_results(engine: GroundControlEngine) -> None:
    async def scenario(user: Any) -> None:
        await user.open("/search?q=Rule")
        await user.should_see("Open ->")

        def links() -> set[int]:
            with user.client:
                return {link.id for link in user.find(kind=ui.link, content="Open ->").elements}

        before = links()
        engine.approvals.emit_notification(kind="info", severity="info", title="News", message="Elsewhere")
        await tick(user)
        assert links() == before
        engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second rule")
        await tick(user)
        await user.should_see("Second rule")

    _visit(engine, scenario)


def test_a_specification_created_during_the_reading_does_not_break_the_page(
    engine: GroundControlEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = GraphService.effective_policies

    def earlier(self: GraphService) -> dict:
        policies = original(self)
        if self.repo.get_node("S002") is None:
            engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second rule")
        return policies

    async def scenario(user: Any) -> None:
        monkeypatch.setattr(GraphService, "effective_policies", earlier)
        await user.open("/specs")
        await user.should_see("Specifications Explorer")
        await user.should_not_see("Could not load this page.")

    _visit(engine, scenario)


def test_other_failed_actions_are_reported(engine: GroundControlEngine, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_options: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(WikiService, "lint_wiki", fail)
    monkeypatch.setattr(GroundControlEngine, "rebuild_indexes", fail)

    async def scenario(user: Any) -> None:
        for route, button, message in (
            ("/docs", "Lint Wiki", "The wiki could not be checked: disk full"),
            ("/search", "Rebuild RAG Index", "The index could not be rebuilt: disk full"),
        ):
            await user.open(route)
            await user.should_see(button)
            user.find(button).click()
            await user.should_see(message)
            assert all(b.enabled for b in user.find(kind=ui.button, content=button).elements)

    _visit(engine, scenario)


def test_a_failed_report_download_is_reported(engine: GroundControlEngine, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario(user: Any) -> None:
        await user.open("/docs")
        await user.should_see("On-Demand Report Generator")
        user.find("On-Demand Report Generator").click()
        await user.should_see("Download Export")

        def fail(*_args: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(docs, "_render_report", fail)
        user.find("Download Export").click()
        await user.should_see("The report could not be created: disk full")

    _visit(engine, scenario)


def test_a_live_refresh_keeps_unchanged_instructions_and_updates_their_count(engine: GroundControlEngine) -> None:
    def add(text: str) -> None:
        engine.create_instruction(category="coding_convention", instruction=text)

    add("First rule")

    async def scenario(user: Any) -> None:
        await user.open("/instructions")
        await user.should_see("First rule")
        count = len(engine.list_instructions())

        def card() -> set[int]:
            with user.client:
                return {label.id for label in user.find(kind=ui.label, content="First rule").elements}

        before = card()
        engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second rule")
        await tick(user)
        assert card() == before
        add("Another rule")
        await tick(user)
        await user.should_see("Another rule")
        await user.should_see(f"Instructions Catalog ({count + 1})")

    _visit(engine, scenario)
