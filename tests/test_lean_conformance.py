"""Differential and exhaustive Python-to-Lean 4 conformance tests (`T001`, `S014`, `S023`)."""

from __future__ import annotations

import itertools
import re
import subprocess
from pathlib import Path

import pytest

from groundcontrol.dashboard.accessibility import audit_dashboard_contrast
from groundcontrol.ir.models import BindingStatus, EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine

_POLICY_RANK = {
    PolicyMode.mutable: 0,
    PolicyMode.inherit: 0,
    PolicyMode.approval_required: 1,
    PolicyMode.immutable: 2,
}


def test_groundcontrol_repository_maintains_100_percent_lean_formal_coverage() -> None:
    """Self-dogfooding gate: 100.0% of GroundControl specs MUST be backed by real, sorry-free Lean 4 theorems."""
    repo_root = Path(__file__).resolve().parent.parent
    eng = GroundControlEngine(repo_root)
    cov = eng.coverage_report()["formal"]

    assert cov["lean_configured"] is True
    assert cov["require_lean"] is True
    assert cov["toolchain"] != "Not configured"
    assert cov["formal_models"] >= 8
    assert cov["theorems"] >= 23
    assert cov["leaf_specs"] >= 23
    assert cov["formal_coverage_pct"] == 100.0

    # Verify every Lean source file under formal/ has zero `sorry` and zero custom `axiom` declarations
    lean_files = eng.repo.list_formal_files()
    assert len(lean_files) >= 9
    for lf in lean_files:
        text = lf.read_text(encoding="utf-8")
        assert not re.search(r"\bsorry\b", text), f"Incomplete `sorry` proof found in {lf}"
        assert not re.search(r"^\s*axiom\b", text, re.MULTILINE), f"Custom axiom declared in {lf}"

    # Verify every registered theorem node maps to an actual Lean 4 `theorem` declaration in its file
    for node in eng.list_nodes():
        if node.kind == NodeKind.theorem:
            rel_path = node.payload["path"]
            fq_thm = node.payload.get("lean_theorem", "")
            if fq_thm:
                short_name = fq_thm.rsplit(".", 1)[-1]
            else:
                m = re.search(r"\btheorem\s+([A-Za-z0-9_']+)", str(node.payload.get("statement", "")))
                assert m is not None, f"Missing theorem name in {node.id}"
                short_name = m.group(1)
            target_file = repo_root / rel_path
            assert target_file.is_file(), f"Missing Lean file '{rel_path}' for {node.id}"
            content = target_file.read_text(encoding="utf-8")
            assert re.search(rf"\btheorem\s+{re.escape(short_name)}\b", content), (
                f"Lean theorem '{short_name}' not found in '{rel_path}' for {node.id}"
            )


def _compare_rank(case, actual, expected):
    assert actual == expected, f"Policy counterexample {case}: Python={actual}, Lean={expected}"


def test_policy_counterexample_identifies_inputs():
    with pytest.raises(AssertionError, match="immutable.*Python=0, Lean=2"):
        _compare_rank(("immutable", "mutable", "inherit"), 0, 2)


def test_conformance_policy_inheritance_matches_lean_model_exhaustively(tmp_path: Path) -> None:
    """Exhaustive conformance (64 cases): Python `resolve_effective_policy` matches Lean `Graph.resolveEffectivePolicy` (`THM003`)."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="PolicyConf")
    modes = [PolicyMode.mutable, PolicyMode.inherit, PolicyMode.approval_required, PolicyMode.immutable]
    formal = Path(__file__).resolve().parents[1] / "formal"
    subprocess.run(["lake", "build", "GroundControl.Graph"], cwd=formal, check=True, timeout=120)
    oracle = subprocess.run(
        ["lake", "env", "lean", "--run", "PolicyOracle.lean"], cwd=formal,
        check=True, capture_output=True, text=True, timeout=60,
    )
    ranks = [int(line) for line in oracle.stdout.splitlines()]
    assert len(ranks) == 64

    for idx, (gp_mode, p_mode, c_mode) in enumerate(itertools.product(modes, repeat=3)):
        gp_id, p_id, c_id = f"GP{idx}", f"P{idx}", f"C{idx}"
        eng.create_node(node_id=gp_id, kind=NodeKind.project, title=gp_id, policy=PolicyConfig(mode=gp_mode))
        eng.create_node(
            node_id=p_id,
            kind=NodeKind.domain,
            title=p_id,
            parent_id=gp_id,
            policy=PolicyConfig(mode=p_mode),
        )
        eng.create_node(
            node_id=c_id,
            kind=NodeKind.spec,
            title=c_id,
            parent_id=p_id,
            policy=PolicyConfig(mode=c_mode),
        )
        eff = eng.graph.resolve_effective_policy(c_id)
        _compare_rank((gp_mode, p_mode, c_mode), _POLICY_RANK[eff.effective], ranks[idx])
        assert _POLICY_RANK[eff.effective] >= _POLICY_RANK[c_mode]
        assert _POLICY_RANK[eff.effective] >= _POLICY_RANK[p_mode]
        assert _POLICY_RANK[eff.effective] >= _POLICY_RANK[gp_mode]

    batch = eng.graph.effective_policies()
    for idx, rank in enumerate(ranks):
        assert _POLICY_RANK[batch[f"C{idx}"].effective] == rank

    # Acyclic parent_of irreflexivity (`THM003`)
    with pytest.raises(ValueError, match="cycle"):
        eng.add_edge(source="C0", target="GP0", edge_type=EdgeType.parent_of)


def test_conformance_hitl_gates_workflow_bindings_and_ui_prefs_match_lean(tmp_path: Path) -> None:
    """Differential conformance for `THM004`, `THM005`, `THM006`, `THM012`, `THM013`, `THM021`, `THM022`."""
    (tmp_path / "pkg.py").write_text("def unique_fn() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Conformance")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    eng.create_node(
        node_id="S_PROT",
        kind=NodeKind.contract,
        title="Protected Spec",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )

    # THM004: Static AST binding unique match & missing symbol
    b_ok = eng.bindings.register_binding("S_PROT", "pkg.py", "pkg.unique_fn")
    assert b_ok.status == BindingStatus.resolved
    b_miss = eng.bindings.register_binding("S_PROT", "pkg.py", "pkg.does_not_exist")
    assert b_miss.status == BindingStatus.missing

    # THM005 & THM006: Protected mutation requires approval; revision drift fails with REVISION_CONFLICT
    res = eng.update_node("S_PROT", {"title": "New Title"}, rationale="Test gate")
    assert res["status"] == "pending_approval"
    apr_id = res["approval_id"]
    # Simulate revision drift
    eng.update_node("S_PROT", {"title": "Drifted"}, bypass_approval=True)
    with pytest.raises(ApprovalError) as exc_info:
        eng.approvals.approve(apr_id)
    assert exc_info.value.code == "REVISION_CONFLICT"

    # THM013: Workflow state machine non-bypassable gates
    task = eng.workflows.start_task("commit_and_push", "Verify workflow conformance")
    eng.workflows.transition(task.id, to_stage="full_verification")
    with pytest.raises(ValueError, match="Verified gate unsatisfied"):
        eng.workflows.transition(task.id, to_stage="stage_and_commit")
    # Remove missing binding so `spec run` passes
    eng.repo.delete_binding(b_miss.id)
    assert eng.compiler.run().ok is True
    eng.workflows.transition(task.id, to_stage="stage_and_commit")
    eng.workflows.transition(task.id, to_stage="push_approval")
    gate = eng.workflows.transition(task.id, to_stage="push")
    assert gate["status"] == "pending_approval"
    with pytest.raises(ValueError, match="blocked awaiting human approval"):
        eng.workflows.transition(task.id, to_stage="push")

    # THM021: UI preferences update strictly preserves authoritative snapshot
    snap_before = eng.repo.compute_snapshot()
    eng.update_ui_preferences(dark_mode=True, graph_depth=6, diff_mode="unified")
    assert eng.repo.compute_snapshot() == snap_before

    # THM022: Suggestions always reach frontend via notification or approval queue
    assert eng.submit_suggestion(
        title="T1", problem="P1", proposal="Q1", request_approval=False
    )["status"] == "notified"
    assert eng.submit_suggestion(
        title="T2", problem="P2", proposal="Q2", request_approval=True
    )["status"] == "pending_approval"

    # THM012: Real dashboard EU EN 301 549 / WCAG 2.1 AA contrast passes both Light and Dark (>= 4.50:1)
    a11y = audit_dashboard_contrast()
    assert a11y["ok"] is True
    assert a11y["failed_count"] == 0
    assert a11y["total_checks"] >= 70
    for theme_name in ("light", "dark"):
        theme_checks = [c for c in a11y["checks"] if c.theme == theme_name]
        assert theme_checks
        assert all(c.passed and c.ratio >= c.min_ratio for c in theme_checks)
        normal_text = [c for c in theme_checks if c.min_ratio >= 4.5]
        assert normal_text and min(c.ratio for c in normal_text) >= 4.5

    # THM026: Exclusions conservation law (`required + excluded == discovered`) & `.spec/` protection
    from groundcontrol.ir.models import ExclusionKind, ExclusionScope

    assert eng.exclusions.matches_path(".spec/config.json", scope=ExclusionScope.all) is None
    cov_26 = eng.bindings.coverage_summary()
    assert cov_26["total_required_symbols"] + cov_26["excluded_symbols_count"] == (
        cov_26["total_discovered_symbols"]
    )
    added_26 = eng.add_exclusion(
        kind=ExclusionKind.symbol_pattern,
        pattern="pkg.unique_fn",
        reason="Conformance test",
        bypass_approval=True,
    )
    eng.toggle_exclusion(added_26["rule"]["id"], enabled=False, bypass_approval=True)
    # Disabled rule must never exclude any symbol
    assert eng.exclusions.match_symbol_exclusion("pkg.py", "pkg.unique_fn", "unique_fn", 1, 2) is None

    # THM027: SDD v1 schema validation rejects incomplete active specs while allowing drafts
    from groundcontrol.ir.models import NodeStatus
    from groundcontrol.ir.spec_schema import validate_node_payload

    assert validate_node_payload(NodeKind.spec, {"intent": "WIP"}, status=NodeStatus.draft)["intent"] == "WIP"
    with pytest.raises(ValueError, match="E101 INVALID_SCHEMA"):
        validate_node_payload(NodeKind.spec, {"intent": "Incomplete active"}, status=NodeStatus.active)


def test_dx_utf8_json_wire_roundtrip(monkeypatch) -> None:
    import io
    import json
    import sys

    from groundcontrol.cli.output import emit_json

    payload = {"text": "Cafe\u0301 \u2192 \U0001f600"}
    for pretty in (False, True):
        binary = io.BytesIO()
        with io.TextIOWrapper(binary, encoding="cp1252") as stream:
            with monkeypatch.context() as patch:
                patch.setattr(sys, "stdout", stream)
                emit_json(payload, pretty=pretty)
            assert json.loads(binary.getvalue().decode("utf-8")) == payload
            assert payload["text"].encode("utf-8") in binary.getvalue()
    text = io.StringIO()
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", text)
        emit_json(payload)
    assert json.loads(text.getvalue()) == payload


def test_dx_wiki_retry_preserves_compile_failure(tmp_path, monkeypatch) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Wiki failure evidence")
    snapshot = engine.repo.compute_snapshot()
    for method, phase in (
        ("_stage_pages", "stage_pages"),
        ("rebuild_index_md", "index"),
        ("compile_agents_md", "agents"),
        ("_publish_pages", "publish"),
    ):

        def fail(*args, **kwargs):
            raise OSError("Transient file lock")

        with monkeypatch.context() as patch:
            patch.setattr(engine.wiki, method, fail)
            with pytest.raises(OSError, match="Transient file lock"):
                engine.wiki.compile_wiki()
        engine.wiki.compile_wiki()
        evidence = [
            entry for entry in engine.wiki.read_log() if entry["action"] == "compile_failed"
        ]
        assert snapshot in evidence[0]["title"]
        assert f"Phase: {phase}" in evidence[0]["details"]
        assert "Cause: OSError: Transient file lock" in evidence[0]["details"]
    assert len(evidence) == 4
    with monkeypatch.context() as patch:
        patch.setattr(engine.wiki, "_stage_pages", fail)
        patch.setattr(engine.wiki, "append_log", fail)
        with pytest.raises(OSError, match="Transient file lock") as error:
            engine.wiki.compile_wiki()
        assert any("Could not record" in note for note in error.value.__notes__)


def test_dx_browser_red_evidence_is_validated_and_persisted(tmp_path) -> None:
    import json

    from typer.testing import CliRunner

    from groundcontrol.cli.app import app

    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Browser workflow")
    workflow = engine.workflows
    legacy_definition = workflow.get_workflow("feature")
    legacy_stage = legacy_definition.stages["spec_compile_red"]
    legacy_stage.instructions = [item for item in legacy_stage.instructions if "browser-red-evidence" not in item]
    workflow.save_workflow(legacy_definition)
    record = workflow.start_task("feature", "Change dashboard CSS")
    evidence = {
        "frontend_only": True,
        "scenario": "Mobile menu",
        "command": "browser test",
        "exit_code": 1,
        "failure": "Menu is covered",
    }
    report = tmp_path / "browser-red.json"
    report.write_text(json.dumps(evidence), encoding="utf-8")
    runner = CliRunner()
    args = [
        "-p",
        str(tmp_path),
        "workflow",
        "next",
        "--task",
        record.id,
        "--browser-red-evidence",
        str(report),
    ]
    assert runner.invoke(app, args).exit_code != 0
    for stage in ("specification", "formalization", "spec_compile_red"):
        workflow.transition(record.id, to_stage=stage)
    assert any(
        "browser-red-evidence" in instruction
        for instruction in workflow.get_current(record.id)["instructions"]
    )
    for invalid in (
        {**evidence, "exit_code": 0},
        {**evidence, "frontend_only": False},
        {**evidence, "failure": "  "},
    ):
        report.write_text(json.dumps(invalid), encoding="utf-8")
        assert runner.invoke(app, args).exit_code != 0
        assert workflow.get_task(record.id).stage == "spec_compile_red"
    report.write_text("null", encoding="utf-8")
    assert runner.invoke(app, args).exit_code != 0
    report.write_text(json.dumps(evidence), encoding="utf-8")
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    task = engine.get_task(record.id)
    assert task.stage == "test_authoring"
    assert task.history[-1].browser_red_evidence.model_dump() == evidence
    assert workflow.get_current(record.id)["stage"] == "test_authoring"

    import asyncio

    from nicegui.testing import user_simulation

    from groundcontrol.dashboard.app import register_all_pages
    from groundcontrol.dashboard.state import configure_context

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            register_all_pages(force=True)
            await user.open(f"/tasks/{task.id}")
            await user.should_see("Browser red: Mobile menu (exit 1)", retries=50)
            await user.should_see("Menu is covered")
    asyncio.run(scenario())


def test_dx_named_navigation_and_mobile_first_shell(tmp_path) -> None:
    import asyncio
    import re

    from nicegui import Client, ui
    from nicegui.testing import user_simulation

    from groundcontrol.dashboard.app import register_all_pages
    from groundcontrol.dashboard.layout import loading_page
    from groundcontrol.dashboard.state import configure_context

    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Mobile UI")

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            register_all_pages(force=True)

            @ui.page("/shell-failure-dx")
            @loading_page
            def fail():
                raise OSError("Load failed")

            response = await user.http_client.get("/")
            failed = await user.http_client.get("/shell-failure-dx")
            for page in (response, failed):
                client = Client.instances[re.search(r"'client_id': '([^']+)'", page.text)[1]]
                shell = client.storage["gc_navigation"]
                assert shell.header in client.elements.values()
                assert shell.drawer.props["show-if-above"] is True
                # THM055: responsive opening belongs to the browser. The explicit
                # initial model avoids NiceGUI's connect-time JavaScript state query.
                assert shell.drawer.value is False
                assert len(client.connect_handlers) == 1
                assert any(
                    e.props.get("aria-label") == "Toggle navigation"
                    for e in client.elements.values()
                )
                client.delete()
            client = await user.open("/")
            await user.should_see("Workflow Tasks", retries=50)
            shell = client.storage["gc_navigation"]
            assert shell.header in client.elements.values()
            assert shell.drawer in client.elements.values()
            assert shell.sync_label.text == "Sync: Live"
            client = await user.open("/shell-failure-dx")
            await user.should_see("Could not load this page.")
            shell = client.storage["gc_navigation"]
            assert shell.header in client.elements.values()
            assert shell.drawer in client.elements.values()
            assert shell.sync_label.text == "Load failed"

    asyncio.run(scenario())


def test_dx_verification_skill_includes_windows_fallback() -> None:
    from groundcontrol.services.skills import SkillService

    skills = SkillService.list_bundled_skills()
    content = next(
        item["content"] for item in skills if item["name"] == "groundcontrol-review-release"
    )
    assert "UV_CACHE_DIR" in content
    assert ".venv\\Scripts\\spec.exe" in content
    assert ".venv\\Scripts\\pytest.exe" in content
    assert ".venv\\Scripts\\ruff.exe" in content


def test_workflow_tones_match_injective_lean_model() -> None:
    import asyncio

    from nicegui import ui
    from nicegui.testing import user_simulation

    from groundcontrol.dashboard.layout import workflow_state_badge

    expected = {
        "proposed": "mutable",
        "active": "info",
        "blocked_on_approval": "warning",
        "completed": "positive",
        "cancelled": "neutral",
    }

    async def scenario() -> None:
        async with user_simulation() as user:
            @ui.page("/workflow-tone-conformance")
            def page() -> None:
                for state in expected:
                    workflow_state_badge(state)

            await user.open("/workflow-tone-conformance")
            actual = {
                badge.text.lower().replace(" ", "_"): next(
                    name.removeprefix("gc-badge-") for name in badge.classes
                    if name.startswith("gc-badge-")
                )
                for badge in user.find(ui.badge).elements
            }
            assert actual == expected
            for left, right in itertools.product(expected, repeat=2):
                assert (actual[left] == actual[right]) == (left == right)

    asyncio.run(scenario())


def test_workflow_history_batches_preserve_prefix(tmp_path: Path) -> None:
    """THM056: each batch preserves the loaded prefix and adds at most 45 unseen IDs."""
    from groundcontrol.ir.models import TaskRecord

    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Continuous history")
    for i in range(137):
        engine.repo.save_task(TaskRecord(id=f"TSK-{i:03}", goal=f"Task {i}",
                                         workflow_id="feature", stage="guidance"))
    loaded: list[str] = []
    for expected_size in (45, 90, 135, 137, 137):
        result = engine.task_feed(loaded_ids=loaded, limit=45)
        assert [task.id for task in result["retained"]] == loaded
        batch = [task.id for task in result["items"]]
        assert len(batch) <= 45 and not set(loaded).intersection(batch)
        previous = loaded.copy()
        loaded.extend(batch)
        assert loaded[:len(previous)] == previous
        assert len(loaded) == expected_size == len(set(loaded))
    assert loaded == [task.id for task in engine.task_feed(offset=0, limit=137)["items"]]
    anchored = engine.task_feed(offset=0, limit=45, anchor=loaded[45])
    assert anchored["offset"] == 45
    assert [task.id for task in anchored["items"]] == loaded[45:90]
