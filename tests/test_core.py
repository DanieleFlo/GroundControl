"""Core unit and integration tests for IR, graph, governance, bindings, HITL approvals, and compiler."""

from __future__ import annotations

from pathlib import Path

import pytest

from groundcontrol.ir.models import (
    ApprovalCategory,
    ApprovalStatus,
    BindingStatus,
    CheckStatus,
    EdgeType,
    NodeKind,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.storage.canonical import semantic_hash


def _make_project(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="demo", description="Demo project")
    return eng


def test_canonical_hash_is_order_independent() -> None:
    h1 = semantic_hash({"b": 2, "a": 1})
    h2 = semantic_hash({"a": 1, "b": 2})
    assert h1 == h2


def test_hierarchy_cycle_rejected_and_policy_inherited(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    eng.create_node(
        node_id="DOM001",
        kind=NodeKind.domain,
        title="Security Domain",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Critical security rules"),
    )
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Access Control Contract",
        parent_id="DOM001",
        policy=PolicyConfig(mode=PolicyMode.inherit),
    )

    pol = eng.graph.resolve_effective_policy("S001")
    assert pol.declared == PolicyMode.inherit
    assert pol.effective == PolicyMode.approval_required
    assert pol.source == "DOM001"

    with pytest.raises(ValueError, match="cycle"):
        eng.add_edge(source="S001", target="DOM001", edge_type=EdgeType.parent_of)


def test_protected_spec_update_gated_approved_and_rejected(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Can Read",
        payload={"behavior": ["Allow active admin"]},
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Protected rule"),
    )

    # Attempt update -> gated into pending ApprovalRequest + NotificationEvent
    res = eng.update_node(
        "S001",
        {"payload": {"behavior": ["Deny inactive user", "Allow active admin"]}},
        rationale="Add inactive user denial",
    )
    assert res["status"] == "pending_approval"
    apr_id = res["approval_id"]

    # Authoritative node must NOT have changed yet
    node_before = eng.repo.get_node("S001")
    assert node_before is not None
    assert node_before.revision == 1
    assert node_before.payload["behavior"] == ["Allow active admin"]

    # Notification was emitted
    notifs = eng.approvals.list_notifications(unread_only=True)
    assert any(n.approval_id == apr_id for n in notifs)

    # Before/After diff captured accurately
    req = eng.approvals.get_request(apr_id)
    assert req is not None
    assert req.category == ApprovalCategory.spec_modification
    assert req.diff.entries[0].before["payload"]["behavior"] == ["Allow active admin"]
    assert req.diff.entries[0].after["payload"]["behavior"] == [
        "Deny inactive user",
        "Allow active admin",
    ]

    # Approve via service (same path as frontend "Approve and apply")
    approved = eng.approvals.approve(apr_id, note="Looks good")
    assert approved.status == ApprovalStatus.approved
    node_after = eng.repo.get_node("S001")
    assert node_after is not None
    assert node_after.revision == 2
    assert node_after.payload["behavior"] == ["Deny inactive user", "Allow active admin"]
    assert len(node_after.history) == 1
    assert node_after.history[0].approval_id == apr_id

    # Second update -> Reject preserves state
    res2 = eng.update_node("S001", {"title": "Weakened Title"}, rationale="Simplify")
    rejected = eng.approvals.reject(res2["approval_id"], reason="Do not weaken contract")
    assert rejected.status == ApprovalStatus.rejected
    assert eng.repo.get_node("S001").title == "Can Read"  # type: ignore[union-attr]


def test_stale_approval_blocked_on_revision_conflict(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    eng.create_node(
        node_id="S010",
        kind=NodeKind.contract,
        title="Original",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    req1 = eng.update_node("S010", {"title": "Proposal A"}, rationale="Change A")
    req2 = eng.update_node("S010", {"title": "Proposal B"}, rationale="Change B")

    eng.approvals.approve(req1["approval_id"])
    with pytest.raises(ApprovalError) as exc_info:
        eng.approvals.approve(req2["approval_id"])
    assert exc_info.value.code == "REVISION_CONFLICT"
    stale_req = eng.approvals.get_request(req2["approval_id"])
    assert stale_req is not None
    assert stale_req.status == ApprovalStatus.stale


def test_workflow_human_approval_gate(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    task = eng.workflows.start_task("feature", "Add approval notifications")
    eng.workflows.transition(task.id, to_stage="specification")
    res = eng.workflows.transition(
        task.id, to_stage="formalization", reason="Ready for Lean formalization", require_human_gate=True
    )
    assert res["status"] == "pending_approval"
    t_blocked = eng.repo.get_task(task.id)
    assert t_blocked is not None and t_blocked.state == "blocked_on_approval"

    eng.approvals.approve(res["approval_id"], note="Design approved")
    t_after = eng.repo.get_task(task.id)
    assert t_after is not None
    assert t_after.stage == "formalization"
    assert t_after.state == "active"


def test_static_ast_binding_and_path_traversal_protection(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    src_dir = tmp_path / "src" / "pkg"
    src_dir.mkdir(parents=True)
    src_file = src_dir / "auth.py"
    src_file.write_text(
        "def can_read(active: bool, admin: bool) -> bool:\n    return active and admin\n",
        encoding="utf-8",
    )

    eng.create_node(node_id="S042", kind=NodeKind.contract, title="Auth Read")
    binding = eng.bindings.register_binding("S042", "src/pkg/auth.py", "pkg.auth.can_read")
    assert binding.status == BindingStatus.resolved
    assert binding.ast_hash
    assert binding.line_start == 1

    # Path traversal must be rejected
    outside = eng.bindings.read_source_preview("../../etc/passwd")
    assert outside["ok"] is False


def test_spec_run_always_executes_application_tests_even_when_ir_fails(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    marker = tmp_path / "tests_ran.txt"
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_sample.py").write_text(
        f"from pathlib import Path\n\ndef test_ok():\n    Path({str(marker)!r}).write_text('ran')\n    assert True\n",
        encoding="utf-8",
    )
    # Deliberately create a broken edge pointing to a non-existent node
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Valid Node")
    broken_edge_path = eng.repo.spec_dir / "edges" / "E999.json"
    broken_edge_path.write_text(
        '{"id":"E999","source":"S001","target":"MISSING","type":"depends_on","origin":"declared","reason":"","revision":1,"created_at":"2026-12-14T00:00:00Z"}',
        encoding="utf-8",
    )

    run_record = eng.compiler.run()
    assert marker.is_file(), "Application tests MUST still execute even when IR validation fails"
    assert run_record.checks["application_tests"] == CheckStatus.passed
    assert run_record.checks["structure"] == CheckStatus.failed
    assert run_record.ok is False
    assert run_record.lock_updated is False

    # Fix broken edge -> run passes and updates lockfile
    broken_edge_path.unlink()
    clean_run = eng.compiler.run()
    assert clean_run.ok is True
    assert clean_run.lock_updated is True
    assert eng.status()["is_verified"] is True


def test_renderer_escapes_html_script_tags(tmp_path: Path) -> None:
    eng = _make_project(tmp_path)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="<script>alert('xss')</script>",
    )
    rendered = eng.renderer.render(view="specifications", fmt="html")
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
