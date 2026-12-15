"""In-process NiceGUI tests covering all 11 dashboard pages, layout, notifications, and DiffViewer."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.assets.loader import (
    load_dashboard_head_html,
    load_script,
    render_html_template,
)
from groundcontrol.dashboard.components.diff_viewer import _pretty_value
from groundcontrol.dashboard.pages.search import _route_for_result
from groundcontrol.dashboard.state import configure_context
from groundcontrol.dashboard.styles import get_dashboard_css, get_dashboard_head
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalImpact,
    CheckStatus,
    Diagnostic,
    EdgeType,
    NodeKind,
    PolicyConfig,
    PolicyMode,
    RunRecord,
)
from groundcontrol.services.engine import GroundControlEngine


def _seed_rich_project(tmp_path: Path) -> dict[str, Any]:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="RichUIDemo", description="Rich seeded dashboard project")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_demo.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "mod.py").write_text("def can_read(active: bool) -> bool:\n    return active\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Rich Demo Docs\n\nDetailed architecture guide.\n", encoding="utf-8")

    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Rich Project", scope="rich")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Auth Contract",
        scope="rich.auth",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Security critical"),
        payload={
            "intent": "Enforce inactive user denial",
            "behavior": ["Keep rule A", "Old rule B", "Remove rule C"],
            "meta": {"tier": 1},
        },
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Secondary Spec",
        scope="rich.other",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={},
    )
    eng.create_node(
        node_id="S003",
        kind=NodeKind.invariant,
        title="Isolated Protected Invariant",
        scope="rich.isolated",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Always protected"),
        payload={"intent": "Stays protected and isolated"},
    )
    eng.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Auth Lean Model",
        scope="rich.auth",
        parent_id="PRJ001",
        payload={
            "path": "formal/Auth.lean",
            "module": "Auth",
            "assumptions": ["Boolean flags are exact"],
            "statement": "def canRead (a : Bool) : Bool := a",
            "proof": "rfl",
        },
    )
    b_ok = eng.bindings.register_binding("S001", "mod.py", "mod.can_read")
    b_miss = eng.bindings.register_binding("S002", "mod.py", "missing_symbol")
    b_nofile = eng.bindings.register_binding("S002", "no_such_file.py", "x")

    # Apply one revision so S001 has revision history
    eng.update_node("S001", {"scope": "rich.auth.v1"}, bypass_approval=True)

    # 1. Pending approval with pure insert, pure delete, equal, and replace list diffs + policy relaxation
    apr_approve = eng.update_node(
        "S001",
        {
            "policy": {"mode": "mutable", "reason": "Relax test"},
            "payload": {
                "behavior": ["Keep rule A", "Updated rule B"],
                "tags": ["base", "added_tag"],
            },
        },
        rationale="Demonstrate rich diff and relaxation warning",
    )["approval_id"]
    # Add pure-insert list entry onto apr_approve before-state so delete & insert opcodes both execute
    apr_obj = eng.approvals.get_request(apr_approve)
    assert apr_obj is not None
    apr_obj.diff.entries[0].before["payload"]["tags"] = ["base"]
    apr_obj.diff.entries[0].before["payload"]["removed_list"] = ["keep", "drop_me"]
    apr_obj.diff.entries[0].after["payload"]["removed_list"] = ["keep"]
    eng.repo.save_approval(apr_obj)

    # 2. Pending approval for Request Changes
    apr_changes = eng.update_node("S001", {"title": "Auth Contract Changes"}, rationale="For request changes")["approval_id"]

    # 3. Pending approval for Reject
    apr_reject = eng.update_node("S001", {"title": "Auth Contract Reject"}, rationale="For rejection")["approval_id"]

    # 4. Agent decision request with options + empty diff entries
    apr_decision = eng.approvals.create_request(
        category=ApprovalCategory.agent_decision_request,
        title="Select Caching Strategy",
        rationale="Need human decision between options",
        action=ApprovalAction(operation="agent.decision", target_ids=[], payload={"default_option": "opt1"}),
        diff=ApprovalDiff(
            entries=[],
            options=[
                {"id": "opt1", "label": "SQLite local", "description": "Local-first cache"},
                {"id": "opt2", "label": "Memory only", "description": "Ephemeral"},
            ],
        ),
        impact=ApprovalImpact(policy_relaxed=False),
    ).id

    # 5. Stale approval (expected revision mismatch)
    apr_stale = eng.approvals.create_request(
        category=ApprovalCategory.spec_modification,
        title="Stale Proposal",
        rationale="Outdated revision",
        action=ApprovalAction(
            operation="node.update",
            target_ids=["S001"],
            expected_revisions={"S001": 1},
            payload={"title": "Stale"},
        ),
        diff=ApprovalDiff(
            entries=[
                ApprovalDiffEntry(
                    entity_id="S001",
                    entity_kind="contract",
                    entity_title="Auth Contract",
                    before={"title": "Same"},
                    after={"title": "Same"},
                )
            ]
        ),
    ).id

    # Workflow task with transition & human gate + fresh task with zero history/approvals
    task = eng.workflows.start_task("feature", "Verify UI workflows", affected_specs=["S001"])
    eng.workflows.transition(task.id, to_stage="specification", reason="Scoped")
    eng.workflows.transition(task.id, to_stage="formalization", reason="Need design signoff", require_human_gate=True)
    task_fresh = eng.workflows.start_task("bugfix", "Fresh unstarted task")

    # Instructions
    eng.create_instruction(
        instruction="Write all code in English",
        category="coding_convention",
        scope={"language": "python"},
        stages=["implementation"],
        reason="Core standard",
        policy=PolicyMode.approval_required,
    )

    # Passing run + Failing run with counterexample diagnostic
    run_pass = eng.compiler.run()
    run_fail = RunRecord(
        id="R900",
        snapshot="deadbeef1234",
        ok=False,
        duration_seconds=1.2,
        checks={"structure": CheckStatus.passed, "application_tests": CheckStatus.failed},
        diagnostics=[
            Diagnostic(
                code="E405",
                severity="error",
                reason="MODEL_CODE_MISMATCH",
                message="Mismatch on inactive admin",
                location="mod.py",
                input_data=[False, True],
                expected=False,
                actual=True,
                suggested_action="Fix boolean precedence",
            )
        ],
        test_summary={"passed": 4, "failed": 1, "skipped": 0},
        test_output="FAILED test_demo.py::test_x\n",
    )
    eng.repo.save_run(run_fail)

    return {
        "apr_approve": apr_approve,
        "apr_changes": apr_changes,
        "apr_reject": apr_reject,
        "apr_decision": apr_decision,
        "apr_stale": apr_stale,
        "task_id": task.id,
        "task_fresh_id": task_fresh.id,
        "run_pass": run_pass.id,
        "run_fail": run_fail.id,
        "b_ok": b_ok.id,
        "b_miss": b_miss.id,
        "b_nofile": b_nofile.id,
    }


def test_dashboard_assets_helpers_and_runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert "@layer" in get_dashboard_css()
    assert "<script>" in get_dashboard_head()
    assert "shortcuts" in load_script("shortcuts.js").lower()
    assert "gc-udiff-container" in render_html_template("unified_diff.html", rows="ok")
    assert "<style>" in load_dashboard_head_html()
    assert _pretty_value(None) == "null"
    assert _pretty_value({"a": 1}).startswith("{")
    assert _pretty_value("hi") == "hi"

    assert _route_for_result({"entity_type": "node", "id": "L1", "kind": "formal_model"}) == "/lean/L1"
    assert _route_for_result({"entity_type": "node", "id": "S1", "kind": "spec"}) == "/specs/S1"
    assert _route_for_result({"entity_type": "instruction", "id": "I1"}) == "/instructions"
    assert _route_for_result({"entity_type": "workflow", "id": "W1"}) == "/workflows"
    assert _route_for_result({"entity_type": "task", "id": "T1"}) == "/tasks/T1"
    assert _route_for_result({"entity_type": "document", "id": "D1"}) == "/docs"
    assert _route_for_result({"entity_type": "other", "id": "X1"}) == "/"

    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(ui, "run", lambda **kw: calls.append(kw))
    dash_app.run_dashboard(project_root=tmp_path, port=8123, read_only=True, show=False)
    assert calls and calls[0]["port"] == 8123
    # Calling register_all_pages again without force hits early-return branch
    dash_app.register_all_pages(force=False)


def test_skeletons_match_route_before_handshake(tmp_path: Path) -> None:
    """Inspect the first response while page data is still unavailable."""
    import re

    from nicegui import Client

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            layouts = {
                "/": ["gc-kpi-grid", "gc-diff-grid", "gc-placeholder-activity"],
                "/approvals/A1": ["gc-master-pane", "gc-placeholder-approval", "gc-diff-grid"],
                "/specs": ["gc-fields-filters", "gc-master-pane", "gc-placeholder-specification"],
                "/bindings/B1": ["gc-kpi-grid", "w-96", "gc-placeholder-binding"],
                "/lean": ["gc-kpi-grid", "gc-fields-filters", "gc-placeholder-source"],
                "/graph": ["gc-fields-filters", "gc-placeholder-graph", "gc-placeholder-inspector"],
                "/verification": ["gc-placeholder-chart", "gc-master-pane", "gc-placeholder-run"],
                "/workflows": ["gc-fields-form", "gc-placeholder-tasks", "gc-placeholder-diagram"],
                "/tasks/T1": ["gc-placeholder-diagram", "gc-placeholder-activity"],
                "/docs": ["gc-fields-tabs", "gc-master-pane", "gc-placeholder-document"],
                "/search": ["gc-fields-search"],
                "/instructions": ["gc-fields-tabs", "gc-fields-filters", "gc-placeholder-records"],
                "/exclusions": ["gc-kpi-grid", "gc-fields-rule", "gc-fields-tabs"],
            }
            for detail, parent in {
                "/approvals": "/approvals/A1", "/specs/S1": "/specs",
                "/bindings": "/bindings/B1", "/lean/FM1": "/lean",
                "/runs/R1": "/verification",
            }.items():
                layouts[detail] = layouts[parent]
            for path, regions in layouts.items():
                response = await user.http_client.get(path)
                client = Client.instances[re.search(r"'client_id': '([^']+)'", response.text)[1]]
                classes = [name for element in client.elements.values() for name in element.classes]
                assert "gc-header" in classes and "gc-sidebar" in classes, path
                assert "gc-nav-active" in classes
                positions = [classes.index(region) for region in regions]
                assert positions == sorted(positions), path
                if "gc-kpi-grid" in regions:
                    assert classes.count("gc-placeholder-kpis") == 4
                if path == "/tasks/T1":
                    assert "gc-fields-form" not in classes
                client.delete()

    asyncio.run(scenario())


def test_dashboard_empty_project_and_read_only_pages(tmp_path: Path) -> None:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="EmptyUI", write_agents_md=False)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)

            for route in (
                "/",
                "/approvals",
                "/specs",
                "/specs/MISSING",
                "/graph",
                "/lean",
                "/bindings",
                "/workflows",
                "/tasks/MISSING",
                "/instructions",
                "/verification",
                "/runs/MISSING",
                "/search",
                "/docs",
            ):
                await user.open(route)
                if route == "/":
                    await user.should_see("Active Workflow Tasks", retries=50)

            # Empty notifications tab on /approvals
            await user.open("/approvals")
            with user.client:
                for tg in list(user.find(ui.toggle).elements):
                    if "notifications" in tg.options:
                        tg.set_value("notifications")

    asyncio.run(scenario())


def test_dashboard_rich_interactions_all_pages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ids = _seed_rich_project(tmp_path)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # 1. Overview (with pending banner, failing & passing runs, tasks, diagnostics)
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            await user.should_see("Project Overview")
            await user.should_see("awaiting your decision")

            # Trigger notification drawer & Mark all read + live poll_updates with new notification
            eng = GroundControlEngine(tmp_path)
            eng.approvals.emit_notification(kind="info", severity="error", title="Live Error Toast", run_id=ids["run_fail"])
            with user.client:
                for el in list(user.find(ui.timer).elements):
                    el.callback()
                # Trigger second poll with unchanged token (early return branch)
                for el in list(user.find(ui.timer).elements):
                    el.callback()
            user.find("Mark all read").click()
            for btn in list(user.find(ui.button).elements):
                if btn.props.get("icon") in ("notifications", "close"):
                    user.find(ui.button).elements = {btn}
            # Trigger notification & close buttons via NiceGUI event handler cleanly
            from nicegui import events as ng_events

            with user.client:
                for btn in list(user.find(ui.button).elements):
                    if btn.props.get("icon") in ("notifications", "close"):
                        for listener in btn._event_listeners.values():
                            ng_events.handle_event(
                                listener.handler,
                                ng_events.GenericEventArguments(sender=btn, client=user.client, args={}),
                            )
            # Quick search enter handler
            for inp in list(user.find(ui.input).elements):
                if "Quick search" in str(inp.props.get("placeholder", "")):
                    inp.value = "Auth"
            user.find(ui.input).trigger("keydown.enter")

            def click_button(label: str) -> None:
                with user.client:
                    for b in list(user.find(ui.button).elements):
                        if b.text == label:
                            for listener in list(b._event_listeners.values()):
                                ng_events.handle_event(
                                    listener.handler,
                                    ng_events.GenericEventArguments(sender=b, client=user.client, args={}),
                                )
                            return
                raise AssertionError(f"Button {label!r} not found")

            # Open /specs/S001 while a pending approval exists to verify pending proposal banner
            await user.open("/specs/S001")
            await user.should_see("Pending modification proposal")

            # Request Changes & Reject flows BEFORE approving S001 (so S001 stays at revision 2)
            await user.open(f"/approvals/{ids['apr_changes']}")
            click_button("Request Changes")
            await user.open(f"/approvals/{ids['apr_reject']}")
            click_button("Reject")

            # 2. Approvals page: switch diff modes, show unchanged, then Approve & Apply
            await user.open(f"/approvals/{ids['apr_approve']}")
            await user.should_see("Deterministic Before / After Comparison")
            with user.client:
                for sw in list(user.find(ui.switch).elements):
                    sw.set_value(True)
                    sw.set_value(False)
                for tg in list(user.find(ui.toggle).elements):
                    if "unified" in tg.options:
                        tg.set_value("unified")
                        tg.set_value("raw")
                        tg.set_value("side_by_side")
            user.find("Approve & Apply").click()

            # Open stale approval (no field changes + stale conflict banner)
            await user.open(f"/approvals/{ids['apr_stale']}")
            await user.should_see("Revision Conflict")

            # Open decision approval (options radio + empty diff entries)
            await user.open(f"/approvals/{ids['apr_decision']}")
            with user.client:
                for rad in list(user.find(ui.radio).elements):
                    rad.set_value("opt2")
            user.find("Approve & Apply").click()

            # Switch tabs on /approvals (History, All Notifications, Category filter)
            await user.open("/approvals")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    sel.set_value("spec_modification")
                    sel.set_value("all")
                for tg in list(user.find(ui.toggle).elements):
                    if "notifications" in tg.options:
                        tg.set_value("history")
                        tg.set_value("notifications")
                        tg.set_value("pending")

            # Also open resolved approval directly (auto-switches tab to history)
            await user.open(f"/approvals/{ids['apr_approve']}")
            await user.should_see("Resolution Recorded")

            # Trigger ApprovalError branches in UI (resolve behind the UI's back then click)
            apr_err_1 = eng.update_node("S003", {"title": "Err1"}, rationale="r1")["approval_id"]
            await user.open(f"/approvals/{apr_err_1}")
            eng.approvals.reject(apr_err_1, reason="Resolved externally")
            user.find("Approve & Apply").click()

            apr_err_2 = eng.update_node("S003", {"title": "Err2"}, rationale="r2")["approval_id"]
            await user.open(f"/approvals/{apr_err_2}")
            eng.approvals.reject(apr_err_2, reason="Resolved externally")
            user.find("Request Changes").click()

            apr_err_3 = eng.update_node("S003", {"title": "Err3"}, rationale="r3")["approval_id"]
            await user.open(f"/approvals/{apr_err_3}")
            eng.approvals.reject(apr_err_3, reason="Resolved externally")
            click_button("Reject")

            # 3. Specifications Explorer: tree, detail, isolated spec (no edges/bindings), filters
            await user.open("/specs/S001")
            await user.should_see("Auth Contract")
            await user.open("/specs/S003")
            await user.open("/specs/S002")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    opts = list(sel.options.keys()) if isinstance(sel.options, dict) else []
                    if "draft" in opts:
                        sel.set_value("draft")
                        sel.set_value("all")
                    elif "approval_required" in opts:
                        sel.set_value("approval_required")
                        sel.set_value("all")
                    elif "contract" in opts:
                        sel.set_value("contract")
                for inp in list(user.find(ui.input).elements):
                    if "Filter by ID" in str(inp.props.get("placeholder", "")):
                        inp.set_value("nomatch_xyz")
                        inp.set_value("Auth")

            # 4. Knowledge Graph Explorer + Impact Analysis
            await user.open("/graph?impact=S001")
            await user.should_see("Impact Summary (S001)")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    opts = list(sel.options.keys()) if isinstance(sel.options, dict) else []
                    if "contract" in opts:
                        sel.set_value("contract")
                        sel.set_value("all")
                    elif "depends_on" in opts:
                        sel.set_value("depends_on")
                        sel.set_value("all")
                for num in list(user.find(ui.number).elements):
                    num.set_value(2)
                for ch in list(user.find(ui.echart).elements):
                    for listener in ch._event_listeners.values():
                        listener.handler(
                            type(
                                "E",
                                (),
                                {
                                    "args": {
                                        "componentType": "series",
                                        "seriesType": "graph",
                                        "seriesIndex": 0,
                                        "seriesName": "Knowledge Graph",
                                        "name": "S002",
                                        "dataIndex": 0,
                                        "data": {"id": "S002", "name": "S002", "value": "Audit Logging"},
                                        "dataType": "node",
                                        "value": "Audit Logging",
                                    }
                                },
                            )()
                        )
            user.find("Run Impact").click()

            # 5. Lean & Formal Explorer (click card + missing model ID)
            await user.open("/lean/L001")
            await user.should_see("Auth Lean Model")
            with user.client:
                clicked = False
                for col in list(user.find(ui.column).elements):
                    for listener in list(col._event_listeners.values()):
                        ng_events.handle_event(
                            listener.handler,
                            ng_events.GenericEventArguments(sender=col, client=user.client, args={}),
                        )
                        clicked = True
                        break
                    if clicked:
                        break
            await user.open("/lean/MISSING_MODEL")
            await user.open("/lean")

            # 6. Code Bindings & Coverage (resolved, missing symbol, missing file, click card, missing ID)
            await user.open(f"/bindings/{ids['b_ok']}")
            await user.should_see("mod.can_read")
            with user.client:
                clicked = False
                for col in list(user.find(ui.column).elements):
                    for listener in list(col._event_listeners.values()):
                        ng_events.handle_event(
                            listener.handler,
                            ng_events.GenericEventArguments(sender=col, client=user.client, args={}),
                        )
                        clicked = True
                        break
                    if clicked:
                        break
            await user.open(f"/bindings/{ids['b_miss']}")
            await user.open(f"/bindings/{ids['b_nofile']}")
            await user.open("/bindings/MISSING_BIND")
            await user.open("/bindings")

            # 7. Workflows & Tasks (with history/approvals + fresh task with zero history/approvals)
            await user.open("/workflows")
            await user.should_see("Feature Development")
            await user.open(f"/tasks/{ids['task_id']}")
            await user.should_see("Transition Timeline")
            await user.open(f"/tasks/{ids['task_fresh_id']}")

            # 8. Instructions & Governance
            await user.open("/instructions")
            await user.should_see("Write all code in English")
            with user.client:
                for inp in list(user.find(ui.input).elements):
                    ph = str(inp.props.get("placeholder", ""))
                    if "Language" in ph:
                        inp.set_value("rust")
                        inp.set_value("python")
                    elif "Stage" in ph:
                        inp.set_value("implementation")
                    elif "Category" in ph:
                        inp.set_value("coding_convention")

            # 9. Verification & Runs + missing run + clean passing run (0 diagnostics, lock_updated=True)
            await user.open(f"/runs/{ids['run_fail']}")
            await user.should_see("MODEL_CODE_MISMATCH")
            await user.open("/runs/MISSING_RUN")
            clean_pass = RunRecord(
                id="R999",
                timestamp="2099-01-01T00:00:00Z",
                snapshot=eng.repo.compute_snapshot(),
                ok=True,
                duration_seconds=0.5,
                checks={"structure": CheckStatus.passed, "application_tests": CheckStatus.passed},
                diagnostics=[],
                test_summary={"passed": 5, "failed": 0, "skipped": 0},
                lock_updated=True,
            )
            eng.repo.save_run(clean_pass)
            await user.open("/runs/R999")
            await user.should_see("LOCK UPDATED")
            await user.open("/verification")
            run_btn = next(
                b for b in user.find(ui.button).elements if b.text == "Run Verification (`spec run`)"
            )
            user.find("Run Verification (`spec run`)").click()
            for _ in range(100):
                await asyncio.sleep(0.05)
                if run_btn.enabled:
                    break

            # Re-save R999 as newest run so Overview & Header render the clean PASS + 0 diagnostics state
            eng.repo.save_run(clean_pass)
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            await user.should_see("completed with 0 diagnostics")

            # 10. Unified Search & RAG + Rebuild RAG Index (fallback warning AND mocked semantic success)
            await user.open("/search?q=Auth")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    opts = list(sel.options.keys()) if isinstance(sel.options, dict) else []
                    if "semantic" in opts:
                        sel.set_value("semantic")
                        sel.set_value("lexical")
                        sel.set_value("hybrid")
                    elif "document" in opts:
                        sel.set_value("node")
                        sel.set_value("all")
                    elif "approval_required" in opts:
                        sel.set_value("approval_required")
                        sel.set_value("all")
            user.find("Rebuild RAG Index").click()
            await asyncio.sleep(0.2)

            # Cover positive semantic rebuild toast branch
            from groundcontrol.retrieval.semantic import RAGService

            monkeypatch.setattr(
                RAGService,
                "rebuild_index",
                lambda self, force=False: {
                    "ok": True,
                    "indexed": 3,
                    "skipped_unchanged": 1,
                    "model": "gemini-embedding-2-preview",
                },
            )
            user.find("Rebuild RAG Index").click()
            await asyncio.sleep(0.2)

            # 11. Documentation & LLM Wiki Explorer + Report Generator
            await user.open("/docs")
            click_button("Generate Docs & AGENTS.md")
            click_button("Lint Wiki")
            with user.client:
                clicked_wiki = False
                for row in list(user.find(ui.row).elements):
                    for listener in list(row._event_listeners.values()):
                        ng_events.handle_event(
                            listener.handler,
                            ng_events.GenericEventArguments(sender=row, client=user.client, args={}),
                        )
                        clicked_wiki = True
                        break
                    if clicked_wiki:
                        break
                for sel in list(user.find(ui.select).elements):
                    opts = list(sel.options.keys()) if isinstance(sel.options, dict) else []
                    if "mermaid" in opts:
                        sel.set_value("mermaid")
                        sel.set_value("dot")
                        sel.set_value("html")
                        sel.set_value("markdown")
                    elif "traceability" in opts:
                        sel.set_value("traceability")
            user.find("Download Export").click()

    asyncio.run(scenario())


def test_dashboard_read_only_approval_and_verification_guards(tmp_path: Path) -> None:
    ids = _seed_rich_project(tmp_path)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)

            await user.open(f"/approvals/{ids['apr_approve']}")
            user.find("Approve & Apply").trigger("click")
            user.find("Request Changes").trigger("click")
            user.find("Reject").trigger("click")

            await user.open("/verification")
            user.find("Run Verification (`spec run`)").trigger("click")

            await user.open("/search")
            user.find("Rebuild RAG Index").trigger("click")
            await asyncio.sleep(0.1)

            await user.open("/docs")
            user.find("Generate Docs & AGENTS.md").trigger("click")
            user.find("Lint Wiki").trigger("click")

    asyncio.run(scenario())
