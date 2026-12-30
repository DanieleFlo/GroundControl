"""Comprehensive service-layer tests covering graph, bindings, approvals, specs, instructions, workflows, compiler, renderer, and engine."""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalStatus,
    BindingRecord,
    BindingStatus,
    CheckStatus,
    EdgeType,
    InstructionPriority,
    NodeKind,
    PolicyConfig,
    PolicyMode,
    SpecEdge,
    WorkflowDefinition,
    WorkflowStage,
    WorkflowTransition,
)
from groundcontrol.services import compiler, lean_project
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.binding import signature_fingerprint
from groundcontrol.services.engine import GroundControlEngine


def _init(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="FullTest", description="Complete coverage test project")
    return eng


def test_graph_edge_cases(tmp_path: Path) -> None:
    eng = _init(tmp_path)
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="One", parent_id="PRJ001")
    eng.create_node(node_id="S002", kind=NodeKind.spec, title="Two", parent_id="S001")
    eng.create_node(node_id="S003", kind=NodeKind.spec, title="Three", parent_id="S002")

    assert eng.graph.parent_of("S001") == "PRJ001"
    assert eng.graph.parent_of("PRJ001") is None
    assert eng.graph.ancestors("S003") == ["S002", "S001", "PRJ001"]
    assert eng.graph.validate_hierarchy_edge("S001", "S001") is not None
    assert eng.graph.resolve_effective_policy("NONEXISTENT").source == "project.default"

    # Binding attached to transitive spec + truncated impact depth
    src = tmp_path / "a.py"
    src.write_text("def f():\n    return 1\n", encoding="utf-8")
    eng.bindings.register_binding("S002", "a.py", "a.f")
    imp = eng.graph.impact_analysis("PRJ001", depth=1)
    assert imp["truncated"] is True
    imp2 = eng.graph.impact_analysis("PRJ001", depth=4)
    assert any(x.startswith("B") for x in imp2["transitive"])

    # Force a pure cycle S001 -> S002 -> S003 -> S001 to test detect_hierarchy_cycles + ancestors cycle safety
    for e in eng.list_edges():
        if e.target == "S001" and e.type == EdgeType.parent_of:
            eng.remove_edge(e.id)
    eng.repo.save_edge(SpecEdge(id="E999", source="S003", target="S001", type=EdgeType.parent_of))
    assert len(eng.graph.detect_hierarchy_cycles()) >= 1
    assert eng.graph.ancestors("S001") == ["S003", "S002"]
    # Also test resolve_effective_policy when a node ID in ancestor chain is missing on disk
    eng.repo.delete_node("S003")
    assert eng.graph.resolve_effective_policy("S001").source == "project.default"
    tree = eng.graph.build_hierarchy_tree()
    assert len(tree) >= 1


def test_binding_service_all_branches(tmp_path: Path) -> None:
    eng = _init(tmp_path)
    # signature_fingerprint across FunctionDef, AsyncFunctionDef, ClassDef, and other AST nodes
    mod = ast.parse("async def af(x: int) -> int:\n    return x\nclass C(object):\n    pass\nx = 1\n")
    assert signature_fingerprint(mod.body[0])
    assert signature_fingerprint(mod.body[1])
    assert signature_fingerprint(mod.body[2]) == ""

    # Missing file and syntax error discovery
    assert eng.bindings.discover_file_symbols("missing.py") == []
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(:\n", encoding="utf-8")
    assert eng.bindings.discover_file_symbols("bad.py") == []
    async_f = tmp_path / "async_mod.py"
    async_f.write_text("async def run_async():\n    return 1\n", encoding="utf-8")
    assert eng.bindings.discover_file_symbols("async_mod.py")[0]["name"] == "run_async"

    # File with __init__.py, class, method, async func, and duplicate symbol names (ambiguous)
    pkg = tmp_path / "src" / "pkg"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("def init_fn():\n    return 1\n", encoding="utf-8")
    (pkg / "dup.py").write_text(
        "class A:\n    def m(self):\n        return 1\nclass B:\n    def m(self):\n        return 2\n",
        encoding="utf-8",
    )
    (pkg / "_private.py").write_text("def hidden():\n    pass\n", encoding="utf-8")
    (pkg / "cov.py").write_text("def _priv():\n    pass\ndef pub():\n    return 1\n", encoding="utf-8")

    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Init")
    b_init = eng.bindings.register_binding("S001", "src/pkg/__init__.py", "init_fn")
    assert b_init.status == BindingStatus.resolved
    # Update existing binding + explicit binding_id
    b_again = eng.bindings.register_binding("S001", "src/pkg/__init__.py", "init_fn")
    assert b_again.id == b_init.id
    b_local = eng.bindings.register_binding("S001", "src/pkg/dup.py", "A.m", binding_id="B099")
    assert b_local.status == BindingStatus.resolved
    b_amb = eng.bindings.register_binding("S001", "src/pkg/dup.py", "m")
    assert b_amb.status == BindingStatus.ambiguous
    b_miss_sym = eng.bindings.register_binding("S001", "src/pkg/dup.py", "does_not_exist")
    assert b_miss_sym.status == BindingStatus.missing and b_miss_sym.candidates
    b_miss_file = eng.bindings.register_binding("S001", "src/pkg/missing.py", "x")
    assert b_miss_file.status == BindingStatus.missing
    b_syntax = eng.bindings.register_binding("S001", "bad.py", "broken")
    assert b_syntax.status == BindingStatus.error

    # Source preview hit + missing file
    assert eng.bindings.read_source_preview("src/pkg/cov.py", 1, 4)["ok"] is True
    assert eng.bindings.read_source_preview("src/pkg/nope.py")["ok"] is False

    # Coverage summary across missing path, directory, and single file
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["nonexistent_dir", "src/pkg", "src/pkg/cov.py"]
    eng.repo.save_config(cfg)
    cov = eng.bindings.coverage_summary()
    assert cov["total_required_symbols"] >= 2
    assert any(u["qualified_name"].endswith("pub") for u in cov["uncovered_symbols"])


def test_specifications_instructions_and_approvals_all_branches(tmp_path: Path) -> None:
    eng = _init(tmp_path)
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Base",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Protected"),
    )
    with pytest.raises(ValueError, match="already exists"):
        eng.create_node(node_id="S001", kind=NodeKind.spec, title="Dup")
    assert eng.get_node_detail("MISSING") is None

    # Update error branches & dry_run & bypass_approval with policy relaxation
    with pytest.raises(ValueError, match="not found"):
        eng.update_node("MISSING", {"title": "X"})
    with pytest.raises(ValueError, match="Revision conflict"):
        eng.update_node("S001", {"title": "X"}, expected_revision=99)

    dry = eng.update_node(
        "S001",
        {"title": "Base2", "status": "draft", "scope": "new.scope", "policy": {"mode": "mutable"}},
        dry_run=True,
    )
    assert dry["dry_run"] is True and dry["policy_relaxed"] is True

    bypassed = eng.update_node(
        "S001",
        {"title": "Base2", "status": "draft", "scope": "new.scope", "policy": {"mode": "mutable"}},
        bypass_approval=True,
    )
    assert bypassed["status"] == "applied"
    assert {w["code"] for w in bypassed["warnings"]} == {"W601", "W603"}

    # Delete node (protected + mutable with cleanup of edges & bindings)
    with pytest.raises(ValueError, match="not found"):
        eng.delete_node("MISSING")
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Protected Delete",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    src = tmp_path / "m.py"
    src.write_text("def g():\n    return 1\n", encoding="utf-8")
    eng.bindings.register_binding("S002", "m.py", "m.g")
    eng.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    # Duplicate edge is idempotent
    eng.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    with pytest.raises(ValueError, match="Source node"):
        eng.add_edge(source="NOPE", target="S001", edge_type=EdgeType.depends_on)
    with pytest.raises(ValueError, match="Target node"):
        eng.add_edge(source="S001", target="NOPE", edge_type=EdgeType.depends_on)

    del_req = eng.delete_node("S002", rationale="Remove obsolete spec")
    assert del_req["status"] == "pending_approval"
    approved_del = eng.approvals.approve(del_req["approval_id"])
    assert approved_del.resolution is not None
    assert len(approved_del.resolution.execution_result["removed_bindings"]) == 1
    assert eng.get_node("S002") is None

    # Mutable delete directly
    eng.create_node(node_id="S003", kind=NodeKind.spec, title="Temp")
    assert eng.delete_node("S003")["status"] == "deleted"

    # Batch apply edge cases
    with pytest.raises(ValueError, match="empty"):
        eng.apply_batch([])
    with pytest.raises(ValueError, match="Unsupported"):
        eng.apply_batch([{"op": "bad.op"}])
    with pytest.raises(ValueError, match="not found"):
        eng.apply_batch([{"op": "node.update", "id": "NOPE", "patch": {}}])
    with pytest.raises(ValueError, match="Revision conflict"):
        eng.apply_batch([{"op": "node.update", "id": "S001", "expected_revision": 99, "patch": {}}])
    assert eng.apply_batch([{"op": "node.update", "id": "S001", "patch": {"title": "Dry"}}], dry_run=True)["dry_run"] is True
    assert eng.apply_batch([{"op": "node.update", "id": "S001", "patch": {"title": "Applied"}}])["status"] == "applied"
    # Policy relaxation in batch
    eng.create_node(node_id="S004", kind=NodeKind.spec, title="Prot", policy=PolicyConfig(mode=PolicyMode.approval_required))
    dry_batch = eng.apply_batch(
        [{"op": "node.update", "id": "S004", "patch": {"policy": {"mode": "mutable"}}}],
        dry_run=True,
    )
    assert dry_batch["policy_relaxed"] is True

    # Formal model update uses formal_modification category
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Model",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    f_upd = eng.update_node("L001", {"title": "Model v2"})
    assert eng.approvals.get_request(f_upd["approval_id"]).category == ApprovalCategory.formal_modification  # type: ignore[union-attr]

    # Instructions CRUD & approval gating & scoped queries
    inst_mut = eng.create_instruction(
        instruction="Use pytest",
        category="testing_rule",
        scope={"language": "python", "component": "core"},
        stages=["verification"],
        priority=InstructionPriority.preference,
        policy=PolicyMode.mutable,
    )
    assert eng.instructions.update_instruction(
        inst_mut.id,
        {
            "instruction": "Use pytest always",
            "policy": "approval_required",
            "status": "active",
            "priority": "required",
        },
    )["status"] == "applied"
    with pytest.raises(ValueError, match="not found"):
        eng.instructions.update_instruction("NOPE", {"instruction": "x"})
    gated_inst = eng.instructions.update_instruction(inst_mut.id, {"instruction": "Updated via approval"})
    assert gated_inst["status"] == "pending_approval"
    eng.approvals.approve(gated_inst["approval_id"])
    assert eng.instructions.get_instruction(inst_mut.id).instruction == "Updated via approval"  # type: ignore[union-attr]

    assert eng.query_instructions(language="rust") == []
    assert eng.query_instructions(component="other") == []
    assert eng.query_instructions(stage="guidance") == []
    assert eng.query_instructions(category="other") == []
    assert len(eng.query_instructions(language="python", component="core", stage="verification", category="testing_rule")) == 1

    # ApprovalService notifications, request_changes, wait, errors, agent.decision, unknown op
    notifs = eng.approvals.list_notifications()
    assert eng.approvals.mark_notification_read("MISSING") is None
    assert eng.approvals.mark_notification_read(notifs[0].id).read is True  # type: ignore[union-attr]
    assert eng.approvals.mark_all_notifications_read() >= 1
    assert eng.approvals.check_freshness("MISSING")["fresh"] is False

    dec_req = eng.approvals.create_request(
        category=ApprovalCategory.agent_decision_request,
        title="Pick option",
        rationale="Need choice",
        action=ApprovalAction(operation="agent.decision", target_ids=[], payload={"default_option": "optA"}),
        diff=ApprovalDiff(options=[{"id": "optA", "label": "A"}]),
    )
    assert eng.approvals.list_requests(category=ApprovalCategory.agent_decision_request, task_id="NOPE") == []
    assert eng.approvals.list_requests(entity_id="NOPE") == []
    assert eng.approvals.wait_for_resolution(dec_req.id, timeout_seconds=0.02, poll_interval=0.01).status == ApprovalStatus.pending
    assert eng.approvals.approve(dec_req.id, selected_option="optA").resolution.execution_result["selected_option"] == "optA"  # type: ignore[union-attr]

    with pytest.raises(ApprovalError):
        eng.approvals.approve("MISSING")
    with pytest.raises(ApprovalError):
        eng.approvals.approve(dec_req.id)
    with pytest.raises(ApprovalError):
        eng.approvals.wait_for_resolution("MISSING")

    ch_req = eng.approvals.create_request(
        category=ApprovalCategory.high_impact_action,
        title="Custom op",
        rationale="Test changes",
        action=ApprovalAction(operation="custom.op", target_ids=["NOPE_TARGET"], expected_revisions={"NOPE_TARGET": 1}),
        diff=ApprovalDiff(),
    )
    assert eng.approvals.request_changes(ch_req.id, feedback="Revise").status == ApprovalStatus.changes_requested
    # Custom unregistered op approval + stale missing target check
    cust_req = eng.approvals.create_request(
        category=ApprovalCategory.high_impact_action,
        title="Unregistered",
        rationale="Custom",
        action=ApprovalAction(operation="custom.op"),
        diff=ApprovalDiff(),
    )
    assert eng.approvals.approve(cust_req.id).resolution.execution_result["applied"] is True  # type: ignore[union-attr]

    # Missing target fails freshness check
    missing_req = eng.approvals.create_request(
        category=ApprovalCategory.spec_modification,
        title="Missing target",
        rationale="Gone",
        action=ApprovalAction(operation="node.update", target_ids=["GONE"], expected_revisions={"GONE": 1}),
        diff=ApprovalDiff(),
    )
    assert eng.approvals.check_freshness(missing_req.id)["fresh"] is False

    # Direct executor KeyError paths
    with pytest.raises(KeyError):
        eng.specs.execute_node_update("GONE", {})
    with pytest.raises(KeyError):
        eng.specs.execute_batch_apply([{"id": "GONE", "patch": {}}])
    with pytest.raises(KeyError):
        eng.instructions.execute_instruction_update("GONE", {})
    with pytest.raises(KeyError):
        eng.workflows.execute_approved_transition("GONE", to_stage="completed", approval_id="APR-1")
    # Dispatch converting KeyError into ApprovalError
    bad_exec = eng.approvals.create_request(
        category=ApprovalCategory.spec_modification,
        title="No expected rev missing target",
        rationale="Test",
        action=ApprovalAction(operation="node.update", target_ids=["GONE"], expected_revisions={}),
        diff=ApprovalDiff(),
    )
    with pytest.raises(ApprovalError) as exc_nf:
        eng.approvals.approve(bad_exec.id)
    assert exc_nf.value.code == "NOT_FOUND"


def test_workflow_service_all_branches(tmp_path: Path) -> None:
    eng = _init(tmp_path)
    custom = WorkflowDefinition(
        id="mini",
        title="Mini",
        initial_stage="start",
        terminal_stages=["completed", "cancelled"],
        stages={
            "start": WorkflowStage(
                title="Start",
                transitions=[
                    WorkflowTransition(to="completed", when="done", gate="human_approval"),
                    WorkflowTransition(to="cancelled", when="abort", gate="advisory"),
                ],
            ),
            "completed": WorkflowStage(title="Done"),
            "cancelled": WorkflowStage(title="Cancelled"),
        },
    )
    eng.workflows.save_workflow(custom)
    assert "style start" in eng.workflows.render_mermaid(custom, active_stage="start")
    assert "verified" in eng.workflows.render_mermaid(eng.get_workflow("feature"))  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="not found"):
        eng.workflows.start_task("missing", "goal")
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.get_current("missing")
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.transition("missing")
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.go_back("missing", to_stage="guidance")
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.cancel_task("missing")

    # Task pointing to missing workflow
    t_mini = eng.workflows.start_task("mini", "Approve completion")
    assert eng.workflows.get_current(t_mini.id)["stage"] == "start"
    with pytest.raises(ValueError, match="Invalid target"):
        eng.workflows.transition(t_mini.id, to_stage="nonexistent")

    # Default first transition (human_approval) -> approves into terminal `completed`
    gated = eng.workflows.transition(t_mini.id)
    assert gated["status"] == "pending_approval"
    eng.approvals.approve(gated["approval_id"])
    assert eng.get_task(t_mini.id).state == "completed"  # type: ignore[union-attr]
    with pytest.raises(ValueError, match="No transitions"):
        eng.workflows.transition(t_mini.id)

    # Second mini task directly into `cancelled`
    t_cancel = eng.workflows.start_task("mini", "Cancel path")
    res_c = eng.workflows.transition(t_cancel.id, to_stage="cancelled")
    assert res_c["state"] == "cancelled"
    with pytest.raises(ValueError, match="does not exist"):
        eng.workflows.go_back(t_cancel.id, to_stage="nonexistent")

    # Feature workflow full Spec -> Lean -> Red Compile -> TDD -> Code -> Verify -> Review cycle
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_one.py").write_text("def test_pass():\n    assert 1 == 1\n", encoding="utf-8")
    t_feat = eng.workflows.start_task("feature", "Build feat")
    for stg in (
        "specification",
        "formalization",
        "spec_compile_red",
        "test_authoring",
        "test_run_red",
        "implementation",
        "verification",
    ):
        eng.workflows.transition(t_feat.id, to_stage=stg)
    with pytest.raises(ValueError, match="Verified gate"):
        eng.workflows.transition(t_feat.id, to_stage="review")
    eng.compiler.run()
    assert eng.workflows.transition(t_feat.id, to_stage="review")["to_stage"] == "review"
    # Second transition to already-visited stage & completion via human_approval into cancelled
    eng.workflows.transition(t_feat.id, to_stage="implementation")
    t_cancel_gate = eng.workflows.start_task("mini", "Gate into cancelled")
    gate_c = eng.workflows.transition(t_cancel_gate.id, to_stage="cancelled", require_human_gate=True)
    eng.approvals.approve(gate_c["approval_id"])
    assert eng.get_task(t_cancel_gate.id).state == "cancelled"  # type: ignore[union-attr]

    # Missing workflow lookup on existing task
    (eng.repo.spec_dir / "workflows" / "mini.json").unlink()
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.get_current(t_mini.id)
    with pytest.raises(ValueError, match="not found"):
        eng.workflows.transition(t_mini.id)


def test_compiler_all_check_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    eng = _init(tmp_path)

    # 1. Empty test command -> E701
    cfg = eng.get_config()
    cfg.testing.command = []
    eng.repo.save_config(cfg)
    r_empty_cmd = eng.compiler.run()
    assert r_empty_cmd.checks["application_tests"] == CheckStatus.not_configured

    # 2. Timeout & OSError on test runner
    cfg.testing.command = ["python", "-c", "print('ok')"]
    eng.repo.save_config(cfg)

    def raise_timeout(*_a, **_kw):
        raise subprocess.TimeoutExpired(cmd="pytest", timeout=1)

    monkeypatch.setattr(compiler, "run_captured", raise_timeout)
    assert eng.compiler.run().checks["application_tests"] == CheckStatus.error

    def raise_oserror(*_a, **_kw):
        raise OSError("missing binary")

    monkeypatch.setattr(compiler, "run_captured", raise_oserror)
    assert eng.compiler.run().checks["application_tests"] == CheckStatus.error

    # 3. Empty pytest suite (returncode 5) with require_nonempty_suite False vs True, and failing suite (returncode 1)
    monkeypatch.setattr(
        compiler,
        "run_captured",
        lambda *_a, **_kw: SimpleNamespace(returncode=5, stdout="no tests ran", stderr=""),
    )
    cfg.testing.command = ["python", "-m", "pytest"]
    cfg.testing.require_nonempty_suite = False
    eng.repo.save_config(cfg)
    assert eng.compiler.run().checks["application_tests"] == CheckStatus.passed

    cfg.testing.require_nonempty_suite = True
    eng.repo.save_config(cfg)
    assert eng.compiler.run().checks["application_tests"] == CheckStatus.failed

    monkeypatch.setattr(
        compiler,
        "run_captured",
        lambda *_a, **_kw: SimpleNamespace(returncode=1, stdout="1 failed", stderr="err"),
    )
    assert eng.compiler.run().checks["application_tests"] == CheckStatus.failed

    # 4. Structure cycle, binding to missing spec, missing/ambiguous symbols, W201/W202, E501, conformance
    monkeypatch.setattr(
        compiler,
        "run_captured",
        lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="1 passed", stderr=""),
    )
    src = tmp_path / "code.py"
    src.write_text("def ok():\n    return 1\nclass A:\n    def x(self): pass\nclass B:\n    def x(self): pass\n", encoding="utf-8")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Spec 1")
    eng.create_node(node_id="S002", kind=NodeKind.spec, title="Spec 2", parent_id="S001")
    b_ok = eng.bindings.register_binding("S001", "code.py", "code.ok")
    # Clean run populates lockfile
    assert eng.compiler.run().ok is True

    # Mutate spec and code -> W201 & W202 warnings (and errors under check_locked=True)
    eng.update_node("S001", {"title": "Spec 1 Changed"})
    src.write_text("def ok():\n    return 2\nclass A:\n    def x(self): pass\nclass B:\n    def x(self): pass\n", encoding="utf-8")
    r_locked = eng.compiler.run(check_locked=True)
    eng.create_node(node_id="TST001", kind=NodeKind.test, title="Diff Test", payload={"method": "differential"})
    assert any(d.code == "W201" and d.severity == "error" for d in r_locked.diagnostics)
    assert any(d.code == "W202" and d.severity == "error" for d in r_locked.diagnostics)

    # Add cycle, missing spec binding, missing symbol, ambiguous symbol, uncovered path
    eng.repo.save_edge(SpecEdge(id="ECYC", source="S002", target="S001", type=EdgeType.parent_of))
    eng.repo.save_binding(BindingRecord(id="B901", spec_id="NOPE", path="code.py", qualified_name="code.ok"))
    eng.bindings.register_binding("S001", "code.py", "missing_fn")
    eng.bindings.register_binding("S001", "code.py", "x")
    cfg.required_coverage_paths = ["code.py"]
    eng.repo.save_config(cfg)
    r_issues = eng.compiler.run()
    codes = {d.code for d in r_issues.diagnostics}
    assert {"E103", "E102", "E205", "E206", "E501"} <= codes
    assert r_issues.checks["conformance"] == CheckStatus.failed
    assert any(d.reason == "CONFORMANCE_MISSING" for d in r_issues.diagnostics)
    eng.repo.delete_node("TST001")

    # Clean up structure issues to test Lean checks & snapshot drift (E702)
    eng.repo.delete_edge("ECYC")
    eng.repo.delete_binding("B901")
    for b in eng.list_bindings():
        if b.id != b_ok.id:
            eng.repo.delete_binding(b.id)
    cfg.required_coverage_paths = []
    eng.create_node(node_id="L001", kind=NodeKind.formal_model, title="Lean Model")
    cfg.require_lean = False
    eng.repo.save_config(cfg)
    assert eng.compiler.run().checks["lean_build"] == CheckStatus.not_configured

    cfg.require_lean = True
    eng.repo.save_config(cfg)
    assert eng.compiler.run().checks["lean_build"] == CheckStatus.not_configured

    # Create lakefile and test missing lake, OSError, failed build, sorry proof, and clean pass
    formal_dir = tmp_path / "formal"
    formal_dir.mkdir()
    (formal_dir / "lakefile.toml").write_text('name = "Demo"\n', encoding="utf-8")
    lean_f = formal_dir / "Demo.lean"
    lean_f.write_text("theorem t : True := by sorry\n", encoding="utf-8")

    monkeypatch.setattr(shutil, "which", lambda _name: None)
    assert eng.compiler.run().checks["lean_build"] == CheckStatus.error

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/lake")

    def fake_run_lean(cmd, **_kw):
        if "lake" in str(cmd[0]):
            raise OSError("lake crashed")
        return SimpleNamespace(returncode=0, stdout="1 passed", stderr="")

    monkeypatch.setattr(lean_project, "run_captured", fake_run_lean)
    assert eng.compiler.run().checks["lean_build"] == CheckStatus.error

    def fake_run_lean_fail(cmd, **_kw):
        if "lake" in str(cmd[0]):
            return SimpleNamespace(returncode=1, stdout="", stderr="type mismatch")
        return SimpleNamespace(returncode=0, stdout="1 passed", stderr="")

    monkeypatch.setattr(lean_project, "run_captured", fake_run_lean_fail)
    assert eng.compiler.run().checks["lean_build"] == CheckStatus.failed

    def fake_run_lean_ok(cmd, **_kw):
        incomplete = ["sorryAx"] if "sorry" in lean_f.read_text(encoding="utf-8") else []
        theorem = dict(id="t", name="t", module="Demo", kind="theorem", lines=[1, 1], type_uses=[])
        theorem |= dict(value_uses=[], type_hash="1", value_hash="2", axioms=incomplete)
        read = {"modules": {"Demo": []}, "constants": [theorem], "axioms": incomplete}
        return SimpleNamespace(returncode=0, stdout=json.dumps(read), stderr="")

    monkeypatch.setattr(lean_project, "run_captured", fake_run_lean_ok)
    r_sorry = eng.compiler.run()
    assert r_sorry.checks["required_proofs"] == CheckStatus.failed

    lean_f.write_text("theorem t : True := by trivial\n", encoding="utf-8")
    r_lean_pass = eng.compiler.run()
    assert r_lean_pass.ok is True and r_lean_pass.checks["required_proofs"] == CheckStatus.passed

    # Simulate snapshot changing during run -> E702 + lockfile skipping binding with deleted spec
    eng.repo.save_binding(BindingRecord(id="B998", spec_id="DELETED_SPEC", path="code.py", qualified_name="code.ok"))
    eng.compiler._update_lockfile("R999", "snap_x")
    eng.repo.delete_binding("B998")
    snaps = iter(["snap_a", "snap_b"])
    monkeypatch.setattr(eng.repo, "compute_snapshot", lambda: next(snaps))
    r_drift = eng.compiler.run()
    assert any(d.code == "E702" for d in r_drift.diagnostics)


def test_renderer_and_engine_utilities(tmp_path: Path) -> None:
    eng = _init(tmp_path)
    # Empty formal / verification / specs views
    assert "No verification runs" in eng.renderer.render(view="verification", fmt="markdown")
    assert "No formal models" in eng.renderer.render(view="formal", fmt="markdown")
    assert "No specifications match" in eng.renderer.render(view="specifications", scope="none")
    assert "Unknown report view" in eng.renderer.render(view="unknown_view")

    eng.create_node(
        node_id="DOM001",
        kind=NodeKind.domain,
        title="Payments",
        scope="payments",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
        payload={"intent": "Handle payments", "rationale": "Core domain", "rules": ["No negative"]},
    )
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Payments Model",
        scope="payments",
        parent_id="DOM001",
        payload={"module": "Payments"},
    )
    eng.update_node("DOM001", {"title": "Payments v2"}, rationale="Demo")
    eng.create_instruction(instruction="Check invariants")
    src = tmp_path / "pay.py"
    src.write_text("def pay():\n    return 1\n", encoding="utf-8")
    b1 = eng.bindings.register_binding("DOM001", "pay.py", "pay.pay")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_p.py").write_text("def test_p():\n    assert True\n", encoding="utf-8")
    run_rec = eng.compiler.run()

    for view in ("overview", "specifications", "architecture", "traceability", "governance", "verification", "workflows", "formal"):
        out = eng.renderer.render(view=view, fmt="markdown")
        assert "FullTest" in out
    assert "flowchart TD" in eng.renderer.render(fmt="mermaid", scope="payments")
    assert "digraph GroundControl" in eng.renderer.render(fmt="dot", scope="payments")
    assert "<!DOCTYPE html>" in eng.renderer.render(view="verification", fmt="html", run_id=run_rec.id)

    # Run with diagnostic to cover renderer verification diagnostics loop
    eng.repo.save_edge(SpecEdge(id="EBAD", source="DOM001", target="MISSING", type=EdgeType.depends_on))
    bad_run = eng.compiler.run()
    assert "E102" in eng.renderer.render(view="verification", run_id=bad_run.id)
    eng.repo.delete_edge("EBAD")

    # Engine context, diff, audit, schema, state_token, lean_toolchain, get_binding, and semantic search
    assert eng.state_token()
    assert eng.lean_toolchain() == "Not configured"
    assert eng.get_binding(b1.id) is not None
    assert eng.search_advanced("Payments", mode="semantic")["mode"] == "semantic"
    assert eng.search_advanced("Payments", mode="lexical")["mode"] == "lexical"
    # Audit detecting missing binding
    eng.repo.save_binding(BindingRecord(id="B997", spec_id="DOM001", path="missing.py", qualified_name="missing.fn"))
    assert "B997" in eng.audit()["missing_or_ambiguous_bindings"]
    eng.repo.delete_binding("B997")
    ctx_res = eng.build_context(symbol="pay.pay", stage="implementation", max_tokens=10)
    assert ctx_res["truncated"] is True

    # Mutate spec & binding, add new binding, remove old binding to hit all diff branches
    eng.update_node("DOM001", {"title": "Payments v3"}, bypass_approval=True)
    src.write_text("def pay():\n    return 2\n", encoding="utf-8")
    b2 = eng.bindings.register_binding("L001", "pay.py", "pay.pay")
    diff1 = eng.diff_against_verified()
    assert diff1["changed_specs"] and diff1["changed_bindings"] and b2.id in diff1["new_bindings"]
    eng.repo.delete_binding(b1.id)
    assert b1.id in eng.diff_against_verified()["removed_bindings"]

    # Audit detects stale approval
    assert len(eng.audit()["stale_approvals"]) >= 1
    assert eng.schema_for("node")["kind"] == "node"
    with pytest.raises(ValueError, match="Unknown schema"):
        eng.schema_for("invalid")

    # Search rebuilds missing FTS index automatically
    (eng.repo.cache_dir / "index.db").unlink()
    assert eng.search("Payments")
