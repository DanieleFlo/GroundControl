"""Comprehensive multi-step End-to-End UX/UI workflow tests across CLI, Services, and NiceGUI."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from nicegui import events as ng_events
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app as cli_app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.pages.search import _route_for_result
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import ApprovalStatus, EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def _cli_json(root: Path, *args: str) -> dict[str, Any]:
    result = runner.invoke(cli_app, ["-p", str(root), *args])
    assert result.exit_code == 0, f"CLI failed ({args}): {result.output}"
    payload = json.loads(result.stdout)
    return payload["data"]


def _setup_workspace(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="E2EProject", description="End-to-end UX verification workspace")
    (tmp_path / "auth.py").write_text(
        "def authorize(active: bool) -> bool:\n    return active\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_auth.py").write_text(
        "from auth import authorize\n\ndef test_authorize():\n    assert authorize(True) is True\n",
        encoding="utf-8",
    )
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="E2E Project", scope="e2e")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Authorization Contract",
        scope="e2e.auth",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Security contract"),
        payload={
            "intent": "Only active users may access protected endpoints.",
            "rules": ["Deny inactive users", "Log denial events"],
        },
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Audit Logging",
        scope="e2e.audit",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={"intent": "Record authorization events."},
    )
    eng.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    eng.bindings.register_binding("S001", "auth.py", "auth.authorize")
    return eng


def _find_by_text(user: Any, text: str, cls: type = ui.label) -> list[Any]:
    return [el for el in user.find(cls).elements if getattr(el, "text", None) == text]


def _click_button(user: Any, label: str) -> None:
    with user.client:
        for b in list(user.find(ui.button).elements):
            if getattr(b, "text", None) == label:
                for listener in list(b._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=b, client=user.client, args={}),
                    )
                return
    raise AssertionError(f"Button '{label}' not found on page")


def _trigger_live_pollers(user: Any) -> None:
    with user.client:
        for timer in list(user.find(ui.timer).elements):
            cb = getattr(timer, "callback", None)
            if callable(cb):
                cb()


def test_e2e_protected_spec_approval_revision_and_live_verification_journey(tmp_path: Path) -> None:
    """Full HITL spec lifecycle: CLI propose -> UI request changes -> CLI revise -> live poller -> UI approve -> spec run -> live header VERIFIED."""
    eng = _setup_workspace(tmp_path)

    # Step 1: Agent runs `spec guide` and proposes protected update via CLI
    guide = _cli_json(tmp_path, "guide")
    assert guide["project"] == "E2EProject"

    patch1_file = tmp_path / "patch1.json"
    patch1_file.write_text(
        json.dumps(
            {
                "title": "Authorization Contract v2",
                "replace_payload": True,
                "payload": {
                    "spec_schema": "sdd-v1",
                    "intent": "Authorize active users with MFA.",
                    "requirements": [
                        {
                            "id": "REQ-01",
                            "pattern": "event_driven",
                            "statement": "When an inactive user requests access, the system SHALL deny access and enforce MFA.",
                        }
                    ],
                    "scenarios": [
                        {
                            "name": "Enforce MFA",
                            "given": "An active user without MFA",
                            "when": "Access is requested",
                            "then": "The system requires MFA verification",
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    prop1 = _cli_json(
        tmp_path,
        "node",
        "update",
        "S001",
        "--file",
        str(patch1_file),
        "--rationale",
        "Add MFA requirement",
    )
    assert prop1["status"] == "pending_approval"
    apr1 = prop1["approval_id"]
    assert eng.get_node("S001").revision == 1
    assert any(
        n.approval_id == apr1 and n.kind == "approval_requested" and not n.read
        for n in eng.approvals.list_notifications()
    )

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # Step 2: User checks Overview -> sees pending banner & STALE header badge
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            await user.should_see("1 approval request(s) awaiting your decision")
            badges = [getattr(b, "text", "") for b in user.find(ui.badge).elements]
            assert any("(STALE)" in b for b in badges)

            # Step 3: User inspects proposal in /approvals/{apr1}, switches diff modes, and requests changes
            await user.open(f"/approvals/{apr1}")
            await user.should_see("Authorization Contract v2")
            await user.should_see("Add MFA requirement")

            # Switch diff viewer modes (Unified -> Raw JSON -> Side-by-Side)
            with user.client:
                toggles = list(user.find(ui.toggle).elements)
                diff_toggle = next(t for t in toggles if "side_by_side" in t.options)
                diff_toggle.set_value("unified")
                diff_toggle.set_value("raw")
                diff_toggle.set_value("side_by_side")

                note_box = next(iter(user.find(ui.textarea).elements))
                note_box.set_value("Please also include a rate-limit rule.")
            _click_button(user, "Request Changes")

            # Verify resolution moved UI to History tab and cleared original unread request alert
            await user.should_see("Resolution Recorded")
            await user.should_see("Please also include a rate-limit rule.")
            tab_toggle = next(t for t in toggles if "pending" in t.options)
            assert tab_toggle.value == "history"

            req1_after = eng.approvals.get_request(apr1)
            assert req1_after is not None and req1_after.status == ApprovalStatus.changes_requested
            assert eng.get_node("S001").revision == 1
            assert not any(
                n.approval_id == apr1 and n.kind == "approval_requested" and not n.read
                for n in eng.approvals.list_notifications()
            )

            # Step 4: Agent submits revised proposal via CLI while user stays on /approvals
            patch2_file = tmp_path / "patch2.json"
            patch2_file.write_text(
                json.dumps(
                    {
                        "title": "Authorization Contract v2 (Rate-Limited)",
                        "replace_payload": True,
                        "payload": {
                            "spec_schema": "sdd-v1",
                            "intent": "Authorize active users with MFA and rate limiting.",
                            "requirements": [
                                {
                                    "id": "REQ-01",
                                    "pattern": "event_driven",
                                    "statement": "When requests exceed threshold, the system SHALL enforce rate limits and MFA.",
                                }
                            ],
                            "scenarios": [
                                {
                                    "name": "Enforce rate limits",
                                    "given": "A user exceeds request quota",
                                    "when": "Another request arrives",
                                    "then": "The system rejects with 429",
                                }
                            ],
                        },
                    }
                ),
                encoding="utf-8",
            )
            prop2 = _cli_json(
                tmp_path,
                "node",
                "update",
                "S001",
                "--file",
                str(patch2_file),
                "--rationale",
                "Incorporated user feedback with rate limits",
            )
            apr2 = prop2["approval_id"]

            # Live poller detects new proposal and updates badges & lists
            _trigger_live_pollers(user)
            with user.client:
                tab_toggle.set_value("pending")
            await user.should_see("Authorization Contract v2 (Rate-Limited)")
            await user.should_see("Incorporated user feedback with rate limits")

            with user.client:
                note_box2 = next(iter(user.find(ui.textarea).elements))
                note_box2.set_value("Looks complete, approved.")
            _click_button(user, "Approve & Apply")

            assert tab_toggle.value == "history"
            assert eng.get_node("S001").revision == 2
            assert eng.get_node("S001").title == "Authorization Contract v2 (Rate-Limited)"

            # Step 5: Verify /specs/S001 shows updated spec & approval audit trail
            await user.open("/specs/S001")
            await user.should_see("Authorization Contract v2 (Rate-Limited)")
            await user.should_see(f"Approval {apr2}")

            # Step 6: Run `spec run` via CLI and verify live header badge updates STALE -> VERIFIED
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            badges_before = [getattr(b, "text", "") for b in user.find(ui.badge).elements]
            assert any("(STALE)" in b for b in badges_before)

            run_res = _cli_json(tmp_path, "run")
            assert run_res["ok"] is True
            assert run_res["lock_updated"] is True

            _trigger_live_pollers(user)
            badges_after = [getattr(b, "text", "") for b in user.find(ui.badge).elements]
            assert any("(VERIFIED)" in b for b in badges_after)
            assert any(f"Last run: {run_res['id']} PASS" in b for b in badges_after)

    asyncio.run(scenario())


def test_e2e_concurrent_proposal_staleness_and_tab_sync(tmp_path: Path) -> None:
    """Concurrent proposals on the same revision: approving A marks B stale and blocks overwrite; tab switching syncs selection."""
    eng = _setup_workspace(tmp_path)

    apr_a = eng.update_node("S001", {"title": "Proposal A Title"}, rationale="Change A")["approval_id"]
    apr_b = eng.update_node("S001", {"title": "Proposal B Title"}, rationale="Change B")["approval_id"]

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # Approve A via UI
            await user.open(f"/approvals/{apr_a}")
            _click_button(user, "Approve & Apply")
            assert eng.get_node("S001").title == "Proposal A Title"

            # Open B -> must detect revision conflict (stale) and hide Approve button
            await user.open(f"/approvals/{apr_b}")
            await user.should_see("Revision Conflict (Stale)")
            approve_btns = [
                b for b in user.find(ui.button).elements if getattr(b, "text", None) == "Approve & Apply"
            ]
            assert not approve_btns
            assert eng.approvals.get_request(apr_b).status == ApprovalStatus.stale
            assert eng.get_node("S001").title == "Proposal A Title"

            # Switch tab to Pending (now empty!) -> detail pane must clear instead of keeping History item
            with user.client:
                toggles = list(user.find(ui.toggle).elements)
                tab_toggle = next(t for t in toggles if "pending" in t.options)
                tab_toggle.set_value("pending")
            await user.should_see("No approval requests in this view.")
            await user.should_see("Select an approval request to inspect its Before/After diff.")

            # Switch back to History -> automatically selects first history item (newest: APR-002 stale)
            with user.client:
                tab_toggle.set_value("history")
            await user.should_see("Revision Conflict (Stale)")
            await user.should_see(apr_a)

    asyncio.run(scenario())


def test_e2e_workflow_human_gate_reject_revise_approve_and_verified_gate(tmp_path: Path) -> None:
    """Full workflow task lifecycle including human-gate bypass prevention, reject/changes recovery, approval, and verified gate."""
    eng = _setup_workspace(tmp_path)

    # Start task and enter specification stage
    task = eng.workflows.start_task("feature", "Implement OAuth PKCE", affected_specs=["S001"])
    eng.workflows.transition(task.id)  # guidance -> specification

    # Request human-gated transition specification -> formalization
    gate1 = eng.workflows.transition(
        task.id, to_stage="formalization", reason="Ready for design review", require_human_gate=True
    )
    assert gate1["status"] == "pending_approval"
    apr1 = gate1["approval_id"]
    assert eng.get_task(task.id).state == "blocked_on_approval"

    # Idempotent inspection MUST still work while blocked; advancing MUST fail (BUG #14)
    cur_blocked = eng.workflows.get_current(task.id)
    assert cur_blocked["state"] == "blocked_on_approval"
    with pytest.raises(ValueError, match="blocked awaiting human approval"):
        eng.workflows.transition(task.id, to_stage="formalization")

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # Inspect blocked task in UI
            await user.open(f"/tasks/{task.id}")
            await user.should_see("Implement OAuth PKCE")
            await user.should_see("BLOCKED ON APPROVAL")

            # Reject gate1 in UI -> task MUST automatically unblock back to `active` in `specification` (BUG #15)
            await user.open(f"/approvals/{apr1}")
            with user.client:
                note_box = next(iter(user.find(ui.textarea).elements))
                note_box.set_value("Specify PKCE code verifier entropy first.")
            _click_button(user, "Reject")

            unblocked = eng.get_task(task.id)
            assert unblocked is not None
            assert unblocked.state == "active"
            assert unblocked.stage == "specification"
            assert unblocked.history[-1].outcome == "rejected"
            assert unblocked.history[-1].approval_id == apr1

            # Request changes on a second human gate -> also unblocks cleanly
            gate2 = eng.workflows.transition(
                task.id, to_stage="formalization", reason="Attempt 2", require_human_gate=True
            )
            apr2 = gate2["approval_id"]
            await user.open(f"/approvals/{apr2}")
            _click_button(user, "Request Changes")
            unblocked2 = eng.get_task(task.id)
            assert unblocked2 is not None and unblocked2.state == "active"
            assert unblocked2.history[-1].outcome == "changes_requested"

            # No-op edge case: handle_rejected_transition on already-active / missing task
            eng.workflows.handle_rejected_transition(
                task.id, approval_id="A999", decision="rejected", reason="already active"
            )
            eng.workflows.handle_rejected_transition(
                "T999", approval_id="A999", decision="rejected", reason="missing"
            )

            # Third human gate -> User approves in UI -> task advances into `formalization`
            gate3 = eng.workflows.transition(
                task.id, to_stage="formalization", reason="Attempt 3 with entropy spec", require_human_gate=True
            )
            apr3 = gate3["approval_id"]
            await user.open(f"/approvals/{apr3}")
            _click_button(user, "Approve & Apply")

            active_formal = eng.get_task(task.id)
            assert active_formal is not None
            assert active_formal.stage == "formalization"
            assert active_formal.state == "active"

            # Walk through Lean -> Red Spec Compile -> Test Authoring -> Red Test Run -> Implementation -> Verification
            eng.workflows.transition(task.id, to_stage="spec_compile_red")
            eng.workflows.transition(task.id, to_stage="test_authoring")
            eng.workflows.transition(task.id, to_stage="test_run_red")
            eng.workflows.transition(task.id, to_stage="implementation")
            eng.workflows.transition(task.id, to_stage="verification")
            assert eng.get_task(task.id).stage == "verification"
            with pytest.raises(ValueError, match="Verified gate unsatisfied"):
                eng.workflows.transition(task.id, to_stage="review")

            # Run `spec run` -> verified gate succeeds -> review (contains Clean Code review prompt!) -> completed
            rec = eng.compiler.run()
            assert rec.ok is True
            eng.workflows.transition(task.id, to_stage="review")
            review_cur = eng.workflows.get_current(task.id)
            assert any("Law of Demeter" in inst for inst in review_cur["instructions"])
            eng.workflows.transition(task.id, to_stage="completed")
            final_task = eng.get_task(task.id)
            assert final_task is not None and final_task.state == "completed"

            # Verify final task page renders timeline & completed badge
            await user.open(f"/tasks/{task.id}")
            await user.should_see("COMPLETED")
            await user.should_see("review -> completed")

    asyncio.run(scenario())


def test_e2e_wiki_link_rewriting_search_graph_specs_xss_and_readonly(tmp_path: Path) -> None:
    """Verify wiki link rewriting, XSS neutralization, document search routing, graph impact persistence, spec filter sync, not-found pages, and read-only enforcement."""
    eng = _setup_workspace(tmp_path)
    (tmp_path / "README.md").write_text("# Root Guide\n\nOutside docs directory.\n", encoding="utf-8")

    # Seed spec containing XSS tags and a Lean formal model so /lean/MISSING can be tested
    eng.create_node(
        node_id="S003",
        kind=NodeKind.invariant,
        title="Security Invariant",
        scope="e2e.security",
        parent_id="PRJ001",
        payload={"intent": "Never execute <script>alert('xss')</script> raw scripts."},
    )
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Auth Formal Model",
        scope="e2e.auth",
        parent_id="PRJ001",
        payload={"statement": "theorem ok : True := trivial"},
    )
    eng.wiki.compile_wiki()
    eng.rebuild_indexes(semantic=False)

    # Verify WikiService.rewrite_links_for_ui directly for all edge cases
    sample_md = (
        "See [Overview](wiki/overviews/project-overview.md#top) and "
        "[External](https://example.com/doc) and [Escape](../../outside.md) "
        "and <script>alert(1)</script><iframe src='x'></iframe>\n"
        "```markdown\n[InsideCode](wiki/overviews/project-overview.md)\n```\n"
    )
    rewritten = eng.wiki.rewrite_links_for_ui("index.md", sample_md)
    assert "(/docs?page=wiki/overviews/project-overview.md#top)" in rewritten
    assert "(https://example.com/doc)" in rewritten
    assert "(../../outside.md)" in rewritten  # outside docs_root left untouched
    assert "[InsideCode](wiki/overviews/project-overview.md)" in rewritten  # fenced code untouched
    assert "<script" not in rewritten.lower()
    assert "<iframe" not in rewritten.lower()

    # Verify _route_for_result deep-links docs/ documents directly to /docs?page=...
    assert (
        _route_for_result(
            {"entity_type": "document", "id": "DOC:1", "source_path": "docs/wiki/entities/s001-authorization-contract.md"},
            docs_dir="docs",
        )
        == "/docs?page=wiki/entities/s001-authorization-contract.md"
    )
    assert (
        _route_for_result({"entity_type": "document", "id": "DOC:2", "source_path": "README.md"}, docs_dir="docs")
        == "/docs"
    )

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # 1. /docs renders rewritten wiki links and strips raw <script> tags
            await user.open("/docs?page=index.md")
            md_elems = list(user.find(ui.markdown).elements)
            assert any("/docs?page=wiki/overviews/project-overview.md" in m.content for m in md_elems)

            await user.open("/docs?page=wiki/concepts/s003-security-invariant.md")
            md_s003 = list(user.find(ui.markdown).elements)
            assert any("/docs?page=index.md" in m.content for m in md_s003)
            assert all("<script" not in m.content.lower() for m in md_s003)

            # 2. /graph?impact=S001: clicking another node preserves Impact Summary (BUG #6)
            await user.open("/graph?impact=S001")
            await user.should_see("Impact Summary (S001)")
            with user.client:
                for ch in list(user.find(ui.echart).elements):
                    for listener in list(ch._event_listeners.values()):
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
            await user.should_see("Audit Logging")
            await user.should_see("Impact Summary (S001)")

            # 3. /specs/S001: filtering to non-matching search hides stale S001 (BUG #8)
            await user.open("/specs/S001")
            await user.should_see("Authorization Contract")
            with user.client:
                spec_search = next(
                    inp for inp in user.find(ui.input).elements if "Filter by ID" in (inp.props.get("placeholder") or "")
                )
                spec_search.set_value("nomatch_xyz_999")
            await user.should_see("No matching specifications.")
            await user.should_see("Select a specification node to inspect details.")

            # 4. /bindings/MISSING and /lean/MISSING show explicit not-found messages (BUG #10)
            await user.open("/bindings/MISSING")
            await user.should_see("Binding 'MISSING' not found.")
            await user.open("/lean/MISSING")
            await user.should_see("Formal artifact 'MISSING' not found.")

            # 5. Header quick search URL-encodes special characters like `C++ & auth` (BUG #1)
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            with user.client:
                quick_search = next(
                    inp for inp in user.find(ui.input).elements if "Quick search" in (inp.props.get("placeholder") or "")
                )
                quick_search.value = "C++ & auth"
            user.find(ui.input).trigger("keydown.enter")
            await user.should_see("Unified Search & Documentation RAG", retries=50)
            assert any(field.value == "C++ & auth" for field in user.find(ui.input).elements)

            # 6. --read-only mode disables `Mark all read` and notifies warning if invoked (BUG #2)
            configure_context(tmp_path, read_only=True)
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            mark_btn = next(
                b for b in user.find(ui.button).elements if getattr(b, "text", None) == "Mark all read"
            )
            assert mark_btn.enabled is False
            _click_button(user, "Mark all read")

    asyncio.run(scenario())


def test_e2e_persistent_frontend_preferences_across_sessions(tmp_path: Path) -> None:
    """Verify S021: theme, diff viewer, search, graph, and report preferences persist across browser/server restarts without invalidating snapshots."""
    eng = _setup_workspace(tmp_path)
    apr_id = eng.update_node("S001", {"title": "Auth Contract Persisted"}, rationale="Test diff prefs")[
        "approval_id"
    ]
    rec = eng.compiler.run()
    assert rec.ok is True
    snap_before = eng.status()["current_snapshot"]
    assert eng.status()["is_verified"] is True

    # Session 1: User changes dark mode + diff + search + graph + report preferences
    async def session_one() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            dm = next(iter(user.find(ui.dark_mode).elements))
            assert dm.value is False

            # Click theme toggle button (dark_mode icon)
            with user.client:
                theme_btn = next(
                    b for b in user.find(ui.button).elements if b.props.get("icon") == "dark_mode"
                )
                for listener in list(theme_btn._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=theme_btn, client=user.client, args={}),
                    )
            assert dm.value is True

            # Persist diff viewer preferences
            await user.open(f"/approvals/{apr_id}")
            with user.client:
                diff_tg = next(t for t in user.find(ui.toggle).elements if "unified" in t.options)
                diff_tg.set_value("unified")
                sw = next(iter(user.find(ui.switch).elements))
                sw.set_value(True)

            # Persist search mode
            await user.open("/search")
            with user.client:
                mode_sel = next(
                    s for s in user.find(ui.select).elements if isinstance(s.options, dict) and "lexical" in s.options
                )
                mode_sel.set_value("lexical")

            # Persist graph depth
            await user.open("/graph")
            with user.client:
                depth_num = next(iter(user.find(ui.number).elements))
                depth_num.set_value(5)

            # Persist report view & format
            await user.open("/docs")
            with user.client:
                for sel in user.find(ui.select).elements:
                    if isinstance(sel.options, dict):
                        if "governance" in sel.options:
                            sel.set_value("governance")
                        elif "mermaid" in sel.options:
                            sel.set_value("mermaid")

    asyncio.run(session_one())

    # Snapshot MUST remain untouched and VERIFIED after changing UI viewing preferences
    assert eng.status()["current_snapshot"] == snap_before
    assert eng.status()["is_verified"] is True

    # Session 2: Brand-new browser/server simulation (even in --read-only mode!) must restore EVERY setting
    async def session_two() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)

            await user.open("/specs/S001")
            dm = next(iter(user.find(ui.dark_mode).elements))
            assert dm.value is True

            await user.open(f"/approvals/{apr_id}")
            assert next(iter(user.find(ui.dark_mode).elements)).value is True
            diff_tg = next(t for t in user.find(ui.toggle).elements if "unified" in t.options)
            assert diff_tg.value == "unified"
            assert next(iter(user.find(ui.switch).elements)).value is True

            await user.open("/search")
            mode_sel = next(
                s for s in user.find(ui.select).elements if isinstance(s.options, dict) and "lexical" in s.options
            )
            assert mode_sel.value == "lexical"

            await user.open("/graph")
            assert int(next(iter(user.find(ui.number).elements)).value) == 5

            await user.open("/docs")
            sels = list(user.find(ui.select).elements)
            view_sel = next(s for s in sels if isinstance(s.options, dict) and "governance" in s.options)
            fmt_sel = next(s for s in sels if isinstance(s.options, dict) and "mermaid" in s.options)
            assert view_sel.value == "governance"
            assert fmt_sel.value == "mermaid"

            # Toggle back to light mode even in --read-only mode -> persists cleanly
            with user.client:
                theme_btn = next(
                    b for b in user.find(ui.button).elements if b.props.get("icon") == "light_mode"
                )
                for listener in list(theme_btn._event_listeners.values()):
                    ng_events.handle_event(
                        listener.handler,
                        ng_events.GenericEventArguments(sender=theme_btn, client=user.client, args={}),
                    )
            assert eng.get_ui_preferences().dark_mode is False

    asyncio.run(session_two())

    # Corrupt preference file gracefully falls back to defaults without crashing
    eng.repo.ui_preferences_path.write_text("{corrupt json", encoding="utf-8")
    fallback = eng.get_ui_preferences()
    assert fallback.dark_mode is False
    assert fallback.diff_mode == "side_by_side"


def test_e2e_knowledge_graph_click_displays_node_knowledge(tmp_path: Path) -> None:
    """Verify clicking a Knowledge Graph node displays its full knowledge (payload, edges, bindings, approvals)."""
    eng = _setup_workspace(tmp_path)
    eng.create_node(
        node_id="DOM001",
        kind=NodeKind.domain,
        title="Core Domain",
        scope="e2e.core",
        parent_id="PRJ001",
        payload={},
    )
    eng.create_node(
        node_id="S010",
        kind=NodeKind.contract,
        title="Rate Limiter Sliding Window Contract",
        scope="e2e.ratelimit",
        parent_id="DOM001",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
        payload={
            "intent": "Enforce bounded request throughput per tenant.",
            "rules": [
                "Reject bursts above configured quota with HTTP 429.",
                {"window_seconds": 60, "max_requests": 120},
            ],
            "limits": {"burst": 20, "sustained": 10},
        },
    )
    eng.add_edge(
        source="S010",
        target="S002",
        edge_type=EdgeType.depends_on,
        reason="Log every throttled request to the audit trail",
    )
    eng.add_edge(
        source="S001",
        target="S010",
        edge_type=EdgeType.constrains,
        reason="Authorization checks run before rate limiting",
    )
    eng.bindings.register_binding("S010", "auth.py", "auth.authorize")
    apr = eng.update_node("S010", {"title": "Rate Limiter Contract v2"}, rationale="Raise burst quota")
    apr_id = apr["approval_id"]

    def _emit_chart_click(chart: ui.echart, *, name: str, data_type: str, value: str) -> None:
        listeners = list(chart._event_listeners.values())
        assert any(listener.type == "componentClick" for listener in listeners)
        for listener in listeners:
            if listener.type == "componentClick":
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
                                "name": name,
                                "dataIndex": 0,
                                "data": {"id": name, "name": name, "value": value},
                                "dataType": data_type,
                                "value": value,
                            }
                        },
                    )()
                )

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            await user.open("/graph")
            await user.should_see("Select a node or focus by ID or title to inspect its connections.")

            # Verify graph nodes use descriptive human-readable labels (`Title\n(ID)`) + rich tooltips
            chart = next(iter(user.find(ui.echart).elements))
            chart_nodes_by_id = {
                n["id"]: n for n in chart.options["series"][0]["data"]
            }
            assert chart_nodes_by_id["S002"]["label"]["formatter"] == "Audit Logging\n(S002)"
            assert chart_nodes_by_id["S010"]["label"]["formatter"].endswith("…\n(S010)")
            assert "Rate Limiter Sliding Window" in chart_nodes_by_id["S010"]["label"]["formatter"]
            assert "Rate Limiter Sliding Window Contract" in chart_nodes_by_id["S010"]["tooltip"]["formatter"]

            # Clicking an edge is ignored and keeps the placeholder prompt
            with user.client:
                _emit_chart_click(chart, name="S010 > S002", data_type="edge", value="depends_on")
            await user.should_see("Select a node or focus by ID or title to inspect its connections.")

            # Clicking S010 displays full node knowledge in the Node Inspector
            with user.client:
                _emit_chart_click(
                    chart,
                    name="S010",
                    data_type="node",
                    value="Rate Limiter Sliding Window Contract",
                )

            await user.should_see("Rate Limiter Sliding Window Contract")
            await user.should_see(f"Pending proposal: {apr_id}")
            await user.should_see("Node Knowledge")
            await user.should_see("Enforce bounded request throughput per tenant.")
            await user.should_see("Reject bursts above configured quota with HTTP 429.")
            await user.should_see("Log every throttled request to the audit trail")
            await user.should_see("Authorization checks run before rate limiting")
            await user.should_see("auth.authorize")

            # Clicking an outgoing neighbor button (`Title (ID)`) selects that node right in the inspector
            _click_button(user, "Audit Logging (S002)")
            await user.should_see("Audit Logging")

            # Clicking incoming neighbors switches to S010 then DOM001 (empty payload fallback)
            _click_button(user, "Rate Limiter Sliding Window Contract (S010)")
            await user.should_see("Rate Limiter Sliding Window Contract")
            _click_button(user, "Core Domain (DOM001)")
            await user.should_see("Core Domain")
            await user.should_see("No structured knowledge payload recorded.")

            # Open Spec button navigates cleanly
            _click_button(user, "Open Spec")

    asyncio.run(scenario())


def test_e2e_approvals_stay_on_pending_when_more_pending_remain(tmp_path: Path) -> None:
    """Verify resolving an approval keeps the UI on Pending and advances to the next pending request until the queue is empty."""
    eng = _setup_workspace(tmp_path)
    apr1 = eng.submit_suggestion(
        title="Pending Suggestion One",
        problem="P1",
        proposal="Q1",
        category="dx",
        request_approval=True,
    )["approval_id"]
    apr2 = eng.submit_suggestion(
        title="Pending Suggestion Two",
        problem="P2",
        proposal="Q2",
        category="cli",
        request_approval=True,
    )["approval_id"]
    apr3 = eng.submit_suggestion(
        title="Pending Suggestion Three",
        problem="P3",
        proposal="Q3",
        category="ui",
        request_approval=True,
    )["approval_id"]

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            await user.open("/approvals")
            tabs_tg = next(
                tg
                for tg in user.find(ui.toggle).elements
                if isinstance(tg.options, dict) and "pending" in tg.options and "history" in tg.options
            )
            assert tabs_tg.value == "pending"

            # 1. Approve first pending item -> stays on `pending` tab and shows next pending item
            _click_button(user, "Approve & Apply")
            assert tabs_tg.value == "pending"
            assert len(eng.approvals.list_requests(status=ApprovalStatus.pending)) == 2
            await user.should_see(apr2)

            # 2. Reject second pending item -> still stays on `pending` tab and shows third item
            _click_button(user, "Reject")
            assert tabs_tg.value == "pending"
            assert len(eng.approvals.list_requests(status=ApprovalStatus.pending)) == 1
            await user.should_see(apr1)
            assert eng.approvals.get_request(apr3).status == ApprovalStatus.approved

            # 3. Request Changes on last remaining pending item -> queue now empty, switches cleanly to `history`
            _click_button(user, "Request Changes")
            assert tabs_tg.value == "history"
            assert len(eng.approvals.list_requests(status=ApprovalStatus.pending)) == 0
            await user.should_see("Resolution Recorded")

    asyncio.run(scenario())



