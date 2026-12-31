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
from groundcontrol.services.lean_source import lean_code, scan_lean_files
from groundcontrol.services.workflows import BROWSER_RED_INSTRUCTION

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
    assert len(eng.repo.list_formal_files()) >= 9
    assert scan_lean_files(eng.repo) == []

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
    eng.update_ui_preferences(dark_mode=True, search_mode="lexical", diff_mode="unified")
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
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Browser workflow")
    workflow = engine.workflows
    legacy_definition = workflow.get_workflow("feature")
    legacy_stage = legacy_definition.stages["spec_compile_red"]
    legacy_stage.instructions = [item for item in legacy_stage.instructions if item != BROWSER_RED_INSTRUCTION]
    workflow.save_workflow(legacy_definition)
    record = workflow.start_task("feature", "Change dashboard CSS")
    evidence = {
        "frontend_only": True,
        "scenario": "Mobile menu",
        "command": "browser test",
        "exit_code": 1,
        "failure": "Menu is covered",
    }
    with pytest.raises(ValueError):
        workflow.transition(record.id, browser_red_evidence=evidence)
    for stage in ("specification", "formalization", "spec_compile_red"):
        workflow.transition(record.id, to_stage=stage)
    assert BROWSER_RED_INSTRUCTION in workflow.get_current(record.id)["instructions"]
    for invalid in (
        {**evidence, "exit_code": 0},
        {**evidence, "frontend_only": False},
        {**evidence, "failure": "  "},
    ):
        with pytest.raises(ValueError):
            workflow.transition(record.id, browser_red_evidence=invalid)
        assert workflow.get_task(record.id).stage == "spec_compile_red"
    result = workflow.transition(record.id, browser_red_evidence=evidence)
    assert result["to_stage"] == "test_authoring"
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
            await user.should_see("Show New", retries=50)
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


def test_overview_todo_feed_conformance_matches_lean(tmp_path: Path) -> None:
    """THM057: Show New filter, section order new < inProgress < completed, and 45-item prefix retention."""
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Overview Todo Feed Conformance")
    empty_loaded = engine.todo_feed(loaded_ids=[], limit=45)
    assert empty_loaded["total"] == 0 and empty_loaded["retained"] == []
    empty_offset = engine.todo_feed(offset=0, limit=45)
    assert empty_offset["total"] == 0 and empty_offset["items"] == []

    def make_plan(key: str, *, status: str = "pending", done: bool = False) -> dict:
        return {
            "problem": f"P {key}",
            "outcome": f"O {key}",
            "tasks": [
                {
                    "id": f"{key}-T1",
                    "title": f"Task {key}",
                    "description": "",
                    "workflow_id": "feature",
                    "status": status,
                    "acceptance": ["ok"],
                    "verification": ["ok"],
                    "notes": "",
                    "subtasks": [{"id": f"{key}-T1-S1", "title": "S1", "done": done}],
                }
            ],
        }

    # Mark snapshot verified so done plans auto-complete (THM058)
    from groundcontrol.ir.models import Lockfile

    engine.repo.save_lockfile(
        Lockfile(
            verified_run="R001",
            verified_snapshot=engine.repo.compute_snapshot(),
            verification_digest=engine.repo.verification_digest(),
        )
    )

    # THM058 conformance: cancelled excluded, unverified never completed
    from groundcontrol.services.todos import derive_todo_state

    assert derive_todo_state({"tasks": [{"status": "done"}, {"status": "cancelled"}]}, verified=True) == "completed"
    assert derive_todo_state({"tasks": [{"status": "done"}, {"status": "cancelled"}]}, verified=False) == "planned"
    assert derive_todo_state({"tasks": [{"status": "cancelled"}]}, verified=True) == "planned"
    assert derive_todo_state({"tasks": [{"status": "done"}, {"status": "failed"}]}, verified=True) == "failed"

    # 10 new, 50 planned/failed, 50 completed (110 total; 100 excluding new)
    for i in range(110):
        t = engine.todos.create(f"Todo {i}")
        key = t["id"]
        if i < 10:
            continue
        if i < 60:
            status = "failed" if i % 10 == 0 else ("in_progress" if i % 2 == 0 else "pending")
            engine.todos.change(key, "publish", 1, plan=make_plan(key, status=status))
        else:
            engine.todos.change(key, "publish", 1, plan=make_plan(key, status="done", done=True))

    # Default include_new=False hides 'new'
    hidden = engine.todo_feed(loaded_ids=[], limit=45, include_new=False)
    assert hidden["new_count"] == 10
    assert hidden["total"] == 100
    assert all(item["section"] != "new" for item in hidden["head"])

    # include_new=True places new < in_progress < completed strictly
    rank = {"new": 0, "in_progress": 1, "completed": 2}
    all_items = engine.todo_feed(offset=0, limit=200, include_new=True)["items"]
    assert len(all_items) == 110
    ranks = [rank[item["section"]] for item in all_items]
    assert ranks == sorted(ranks)
    assert ranks[0] == 0 and ranks[-1] == 2

    # 45-item prefix-retaining batching
    loaded: list[str] = []
    for expected_size in (45, 90, 110, 110):
        res = engine.todo_feed(loaded_ids=loaded, limit=45, include_new=True)
        assert [item["id"] for item in res["retained"]] == loaded
        batch = [item["id"] for item in res["items"]]
        assert len(batch) <= 45 and not set(loaded).intersection(batch)
        loaded.extend(batch)
        assert len(loaded) == expected_size == len(set(loaded))


def test_thm063_backward_chaining_traceability_conformance(tmp_path: Path):
    """THM063 conformance: E504 backward-chaining traceability gate matches Lean 4 theorem."""
    from groundcontrol.ir.models import NodeKind, ProjectConfig
    from groundcontrol.services.compiler import SpecCompiler

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="TraceConf", write_agents_md=False)
    src = tmp_path / "src" / "app.js"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("export function hello() { return 1; }\n", encoding="utf-8")

    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="App asset spec",
        scope="app.js",
        payload={
            "spec_schema": "sdd-v1",
            "intent": "Cover app.js.",
            "requirements": [
                {
                    "id": "R01",
                    "pattern": "ubiquitous",
                    "statement": "The system SHALL bind app.js.",
                }
            ],
            "scenarios": [
                {
                    "name": "Bound asset",
                    "given": "app.js exists",
                    "when": "spec run executes",
                    "then": "lock updates",
                }
            ],
        },
    )
    eng.bindings.register_binding("S001", "src/app.js", "src/app.js", kind="asset")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["src"]
    cfg.required_coverage_extensions = [".py", ".js", ".css", ".html"]
    cfg.require_todo_traceability = False
    cfg.testing.command = [
        "python",
        "-c",
        "print('1 passed')",
    ]
    cfg.testing.require_nonempty_suite = False
    eng.repo.save_config(cfg)

    # 1. No verified baseline yet -> E504 never blocks even when enabled
    cfg.require_todo_traceability = True
    eng.repo.save_config(cfg)
    assert all(d["code"] != "E504" for d in eng.compiler.inspect()["diagnostics"])

    # First clean run establishes verified spec.lock baseline (with spec_hashes)
    first_run = eng.compiler.run()
    assert first_run.ok is True
    assert first_run.lock_updated is True
    assert "S001" in eng.repo.load_lockfile().spec_hashes
    assert eng.compiler.inspect()["checks"]["todo_traceability"] == "passed"

    # 2. Modify web asset without any open Todo (and before Todo DB exists) -> E504 blocks inspect and run
    src.write_text("export function hello() { return 2; }\n", encoding="utf-8")
    no_db_compiler = SpecCompiler(eng.repo, eng.graph, eng.bindings, eng.approvals)
    insp_untracked = no_db_compiler.inspect()
    assert insp_untracked["ok"] is False
    assert insp_untracked["checks"]["todo_traceability"] == "failed"
    assert any(d["code"] == "E504" and "S001" in d["entity_refs"] for d in insp_untracked["diagnostics"])

    # Disabled flag suppresses E504
    disabled_cfg = ProjectConfig(**{**cfg.model_dump(), "require_todo_traceability": False})
    eng.repo.save_config(disabled_cfg)
    assert eng.compiler.inspect()["checks"]["todo_traceability"] == "not_required"
    eng.repo.save_config(cfg)

    # 3. `new` Todo and non-active task states (pending/blocked/failed/cancelled) do NOT clear E504
    todo = eng.todos.create("Fix app.js")
    tid = todo["id"]
    rev = todo["revision"]
    for non_active in ("pending", "blocked", "failed", "cancelled"):
        plan = {
            "problem": "Change app.js",
            "outcome": "Updated return value",
            "tasks": [
                {
                    "id": f"{tid}-T1",
                    "title": "Update app.js",
                    "workflow_id": "feature",
                    "status": non_active,
                    "spec_ids": ["S001"],
                    "acceptance": ["Updated"],
                    "verification": ["Inspect"],
                }
            ],
        }
        updated = eng.todos.change(tid, "publish", rev, plan=plan)
        rev = updated["revision"]
        assert eng.compiler.inspect()["checks"]["todo_traceability"] == "failed"

    # 4. Run while E504 fails MUST NOT update spec.lock
    blocked_run = eng.compiler.run()
    assert blocked_run.ok is False
    assert blocked_run.lock_updated is False
    assert blocked_run.checks["todo_traceability"].value == "failed"

    # 5. Active task (`in_progress`) in open Todo clears E504 (also verify fallback provider)
    eng.todos.change(tid, "task_status", rev, task_ids=[f"{tid}-T1"], status="in_progress")
    fallback_compiler = SpecCompiler(eng.repo, eng.graph, eng.bindings, eng.approvals)
    insp_tracked = fallback_compiler.inspect()
    assert insp_tracked["ok"] is True
    assert insp_tracked["checks"]["todo_traceability"] == "passed"

    # 6. `done` task in open Todo also satisfies E504 while spec run updates lockfile
    rev = eng.todos.show(tid)["revision"]
    eng.todos.change(tid, "task_status", rev, task_ids=[f"{tid}-T1"], status="done")
    passing_run = eng.compiler.run()
    assert passing_run.ok is True
    assert passing_run.lock_updated is True
    assert passing_run.checks["todo_traceability"].value == "passed"

    # 7. Spec-only change (new active spec) & removal trigger E504 until tracked
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Trunk spec",
        scope="trunk",
        payload={
            "spec_schema": "sdd-v1",
            "intent": "Spec delta test.",
            "requirements": [
                {"id": "R01", "pattern": "ubiquitous", "statement": "The system SHALL track specs."}
            ],
            "scenarios": [
                {"name": "Delta", "given": "baseline", "when": "spec added", "then": "E504"}
            ],
        },
    )
    diags_spec_add = eng.compiler.inspect()["diagnostics"]
    assert any(d["code"] == "E504" and "S002" in d["entity_refs"] for d in diags_spec_add)

    # Remove S001 from active specs while untracked (revert T1 to pending) to test removed/deactivated path + newly added binding
    completed = eng.todos.show(tid)
    assert completed["state"] == "completed"  # The passing run above completed it.
    rev = eng.todos.change(tid, "reopen", completed["revision"])["revision"]
    eng.todos.change(tid, "task_status", rev, task_ids=[f"{tid}-T1"], status="pending")
    s001 = eng.repo.get_node("S001")
    s001.status = s001.status.deprecated
    eng.repo.save_node(s001)
    eng.bindings.register_binding("S002", "src/app.js", "src/app.js", kind="asset")
    diags_rm = eng.compiler.inspect()["diagnostics"]
    assert any(
        d["code"] == "E504"
        and "S001" in d["entity_refs"]
        and "removed or deactivated" in d["message"]
        for d in diags_rm
    )
    assert any(d["code"] == "E504" and "S002" in d["entity_refs"] for d in diags_rm)


def test_thm064_auto_unblock_on_approval_conformance(tmp_path: Path):
    """THM064 conformance: approving APR-### auto-unblocks matching blocked PlanTasks only."""
    from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="UnblockConf", write_agents_md=False)

    # Missing Todo DB returns empty list cleanly
    assert eng.todos.unblock_for_approval("APR-001") == []

    spec_payload = {
        "spec_schema": "sdd-v1",
        "intent": "Protected contract for auto-unblock test.",
        "requirements": [
            {
                "id": "R01",
                "pattern": "ubiquitous",
                "statement": "The system SHALL gate protected updates.",
            }
        ],
        "scenarios": [
            {
                "name": "Gated update",
                "given": "S001 is protected",
                "when": "agent proposes update",
                "then": "approval queued",
            }
        ],
    }
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Protected S001",
        scope="unblock",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Protected"),
        payload=spec_payload,
    )

    apr1 = eng.update_node("S001", {"title": "Protected v2"}, rationale="Change 1")["approval_id"]
    apr2 = eng.update_node("S001", {"title": "Protected v3"}, rationale="Change 2")["approval_id"]
    apr3 = eng.update_node("S001", {"title": "Protected v4"}, rationale="Change 3")["approval_id"]

    # Create a Todo with matching & non-matching tasks, plus a second unrelated open Todo
    todo = eng.todos.create("Blocked workflow")
    tid = todo["id"]
    eng.todos.change(
        tid,
        "publish",
        1,
        plan={
            "problem": "Wait on HITL approvals",
            "outcome": "Resume automatically on approval",
            "tasks": [
                {
                    "id": f"{tid}-T1",
                    "title": "Blocked on APR-1",
                    "workflow_id": "feature",
                    "status": "blocked",
                    "approval_id": apr1,
                    "spec_ids": ["S001"],
                    "acceptance": ["Unblocked on approve"],
                    "verification": ["Check status"],
                },
                {
                    "id": f"{tid}-T2",
                    "title": "Blocked on APR-2",
                    "workflow_id": "feature",
                    "status": "blocked",
                    "approval_id": apr2,
                    "spec_ids": ["S001"],
                    "acceptance": ["Stays blocked on reject"],
                    "verification": ["Check status"],
                },
                {
                    "id": f"{tid}-T3",
                    "title": "Pending task",
                    "workflow_id": "feature",
                    "status": "pending",
                    "acceptance": ["Stays pending until blocked"],
                    "verification": ["Check status"],
                },
            ],
        },
    )
    other = eng.todos.create("Unrelated Todo")
    oid = other["id"]
    eng.todos.change(
        oid,
        "publish",
        1,
        plan={
            "problem": "Other work",
            "outcome": "Untouched",
            "tasks": [
                {
                    "id": f"{oid}-T1",
                    "title": "Active other task",
                    "workflow_id": "feature",
                    "status": "in_progress",
                    "acceptance": ["Unchanged"],
                    "verification": ["Check"],
                }
            ],
        },
    )

    snap_before = eng.repo.compute_snapshot()
    assert eng.todos.unblock_for_approval("APR-999") == []
    assert eng.repo.compute_snapshot() == snap_before

    # Approving apr1 auto-unblocks T1 -> in_progress (approval_id cleared), leaves T2/T3/other untouched
    eng.approvals.approve(apr1, note="LGTM")
    snap_after_unblock = eng.repo.compute_snapshot()
    shown = eng.todos.show(tid)
    by_id = {t["id"]: t for t in shown["plan"]["tasks"]}
    assert by_id[f"{tid}-T1"]["status"] == "in_progress"
    assert by_id[f"{tid}-T1"]["approval_id"] is None
    assert by_id[f"{tid}-T2"]["status"] == "blocked"
    assert by_id[f"{tid}-T2"]["approval_id"] == apr2
    assert by_id[f"{tid}-T3"]["status"] == "pending"
    assert shown["activity"][-1]["action"] == "auto_unblock"
    feed_row = next(r for r in eng.todo_feed()["items"] if r["id"] == tid)
    assert apr1 not in feed_row["blocked_approvals"]
    assert apr2 in feed_row["blocked_approvals"]

    # Idempotent: calling unblock_for_approval again does nothing and preserves snapshot
    rev_after = shown["revision"]
    assert eng.todos.unblock_for_approval(apr1) == []
    assert eng.todos.show(tid)["revision"] == rev_after
    assert eng.repo.compute_snapshot() == snap_after_unblock

    # Rejecting apr2 MUST NOT unblock T2
    eng.approvals.reject(apr2, reason="Needs revision")
    by_id = {t["id"]: t for t in eng.todos.show(tid)["plan"]["tasks"]}
    assert by_id[f"{tid}-T2"]["status"] == "blocked"
    assert by_id[f"{tid}-T2"]["approval_id"] == apr2

    # Requesting changes on apr3 MUST NOT unblock T3
    eng.todos.change(
        tid,
        "task_status",
        eng.todos.show(tid)["revision"],
        task_ids=[f"{tid}-T3"],
        status="blocked",
        approval_id=apr3,
    )
    eng.approvals.request_changes(apr3, feedback="Clarify scope")
    by_id = {t["id"]: t for t in eng.todos.show(tid)["plan"]["tasks"]}
    assert by_id[f"{tid}-T3"]["status"] == "blocked"
    assert by_id[f"{tid}-T3"]["approval_id"] == apr3


def test_todo_section_loading_conformance_matches_lean(tmp_path: Path) -> None:
    """THM110: loading more keeps the shown rows first, adds at most 45, and never mixes states."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Sections", write_docs=False, write_skills=False)
    keys = [eng.todos.create(f"New {index}")["id"] for index in range(100)]
    for key in keys[::3]:
        eng.todos.set_priority(key, "low")

    def rows(state: str, shown: int) -> list[str]:
        sections = eng.todos.inbox(limits={state: shown})["sections"]
        found = next(section for section in sections if section["state"] == state)
        assert all(row["state"] == state for row in found["items"])
        return [row["id"] for row in found["items"]]

    for shown in (1, 45, 90, 100):
        before, after = rows("new", shown), rows("new", shown + 45)
        assert after[: len(before)] == before
        assert len(after) <= len(before) + 45
    assert sorted(rows("new", len(keys))) == sorted(keys)
    assert rows("completed", 45) == []


def test_todo_inbox_conformance_matches_lean(tmp_path: Path) -> None:
    """THM071/THM072: page order and filter match the model; the agent view ignores priorities."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Inbox", write_docs=False, write_skills=False)
    levels = ("normal", "low")
    expected_level: dict[str, str | None] = {}
    for index in range(6):
        key = eng.todos.create(f"New {index}")["id"]
        expected_level[key] = levels[index % 2]
    for status in ("pending", "failed"):
        key = eng.todos.create(status)["id"]
        expected_level[key] = None
        plan = {
            "problem": "P",
            "outcome": "O",
            "tasks": [
                {
                    "id": "T1",
                    "title": "Task",
                    "workflow_id": "feature",
                    "status": status,
                    "acceptance": ["A"],
                    "verification": ["V"],
                }
            ],
        }
        eng.todos.change(key, "publish", 1, plan=plan)

    agent_view = eng.todos.search()
    for key, level in expected_level.items():
        if level:
            eng.todos.set_priority(key, level)
    assert eng.todos.search() == agent_view

    def rank(row: dict) -> int:
        if row["state"] == "new":
            return int(row["priority"] == "low")
        return {"planned": 2, "failed": 3, "completed": 4}[row["state"]]

    for size in range(len(levels) + 1):
        for chosen in itertools.combinations(levels, size):
            sections = eng.todos.inbox(priorities=list(chosen))["sections"]
            rows = [row for section in sections for row in section["items"]]
            shown = [
                r["id"]
                for r in agent_view["items"]
                if r["state"] != "new" or not chosen or expected_level[r["id"]] in chosen
            ]
            assert sorted(r["id"] for r in rows) == sorted(shown)
            assert [rank(r) for r in rows] == sorted(rank(r) for r in rows)
            for block in range(5):
                ids = [r["id"] for r in rows if rank(r) == block]
                assert ids == [key for key in shown if key in ids]
            assert {r["id"]: r.get("priority") for r in rows} == {
                key: expected_level[key] for key in shown
            }


def test_audit_reminder_timer_conformance_matches_lean(tmp_path: Path) -> None:
    """THM074-THM077: the due rule, its monotonicity, reset isolation and snapshot invariance."""
    from datetime import UTC, datetime, timedelta
    from itertools import product

    from groundcontrol.ir.audits import POINT, AuditReminder

    start = datetime(2027, 1, 1, tzinfo=UTC)

    def model_due(days, points, postponed, elapsed, changed):
        reached = (days is not None and days * 86400 <= elapsed) or (
            points is not None and points * POINT <= changed
        )
        return reached and not (postponed is not None and elapsed < postponed)

    times = (0, 86399, 86400, 172800)
    totals = (0, 99, 100, 250)
    for days, points, postponed in product((None, 1, 2), (None, 1, 2), (None, 86400, 100000)):
        if days is None and points is None:
            continue
        reminder = AuditReminder(
            id="AUD-0001", title="T", prompt="P", workflow_ids=["bugfix"],
            every_days=days, every_points=points, created_at=start, updated_at=start, reset_at=start,
            reset_total=500, postponed_until=start + timedelta(seconds=postponed) if postponed else None,
        )
        due = {
            (elapsed, changed): reminder.is_due(start + timedelta(seconds=elapsed), 500 + changed)
            for elapsed, changed in product(times, totals)
        }
        for (elapsed, changed), actual in due.items():
            assert actual == model_due(days, points, postponed, elapsed, changed)
            later = [value for (e, c), value in due.items() if e >= elapsed and c >= changed]
            assert not actual or all(later)

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Timers", write_docs=False, write_skills=False)
    snapshot = eng.repo.compute_snapshot()
    for title in ("First", "Second"):
        eng.audits.create({"title": title, "prompt": "P", "workflow_ids": ["bugfix"], "every_days": 1})
    eng.audits.clock = lambda now=eng.audits.clock() + timedelta(days=2): now
    other = eng.audits.show("AUD-0002")
    row = eng.audits.reset("AUD-0001", 1)
    assert (row["elapsed_days"], row["points"], row["postponed_until"]) == (0, 0, None)
    assert eng.audits.show("AUD-0002") == other
    assert eng.repo.compute_snapshot() == snapshot


def test_thm078_thm079_skill_writes_conformance(tmp_path: Path) -> None:
    """THM078, THM079: rejected skill writes change nothing; accepted ones change one key."""
    from groundcontrol.services.skill_library import compose_skill

    def model_write(library: dict, digests: dict, kind: str, key: tuple, seen: str, content: str) -> dict:
        if kind == "add":
            return library if key in library else {**library, key: content}
        if key not in library or digests[key] != seen:
            return library
        rest = {k: v for k, v in library.items() if k != key}
        return {**rest, key: content} if kind == "edit" else rest

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Skills", write_docs=False, write_skills=False)
    service = eng.skill_library

    def installed() -> dict:
        return {(r["target"], r["folder"]): service.show(r["target"], r["folder"])["source"] for r in service.list_skills()}

    keys = [(target, name) for target in ("agents", "claude") for name in ("one", "two")]
    model: dict = {}
    for step, (kind, key, fresh) in enumerate(
        itertools.product(("edit", "add", "add", "edit", "delete", "add", "delete"), keys, (False, True))
    ):
        target, name = key
        digests = {k: service.show(*k)["digest"] for k in model}
        seen = digests.get(key, "none") if fresh else "outdated"
        content = compose_skill(name, f"Step {step}", "Body")
        expected = model_write(model, digests, kind, key, seen, content)
        try:
            if kind == "add":
                service.create(target, name, f"Step {step}", "Body")
            elif kind == "edit":
                service.edit(target, name, seen, content)
            else:
                service.delete(target, name, seen)
        except ValueError:
            assert expected == model
        assert installed() == expected
        assert {k: v for k, v in expected.items() if k != key} == {k: v for k, v in model.items() if k != key}
        model = expected


def test_thm086_thm087_folder_statistics_conformance() -> None:
    """THM086, THM087: counts add up over folders, shrink with a higher limit, and bound the mean."""
    from groundcontrol.services.complexity import _folder_statistics, files_above

    def measured(path: str, lines: int, specs: int, branches: int) -> dict:
        cost = 3 * lines + 180 * specs + 10 * branches
        row = {"logical_lines": lines, "distinct_specifications": specs, "cyclomatic_complexity": branches}
        return {"path": path, "score": round(cost / 60, 2), "cost": cost, **row}

    shapes = list(itertools.product((0, 17, 20, 400), (0, 1), (1, 6)))
    files = [measured(f"src/{'a' if n % 3 else 'b/c'}/f{n}.py", *shape) for n, shape in enumerate(shapes)]
    previous = len(files)
    for limit in range(1, 27):
        folders = _folder_statistics(files, limit)
        count = files_above(files, limit)
        assert count == sum(file["cost"] > limit * 60 for file in files) <= previous
        assert folders["src"]["exceeded"] == folders["src/a"]["exceeded"] + folders["src/b"]["exceeded"] == count
        previous = count
    for row in folders.values():
        assert row["minimum"] <= row["mean"] <= row["maximum"]


def test_commit_workflow_names_the_browser_scripts() -> None:
    """S062: this repository's commit gate asks for the live scripts, which pytest does not collect."""
    repo_root = Path(__file__).resolve().parent.parent
    workflow = GroundControlEngine(repo_root).workflows.get_workflow("commit_and_push")
    assert workflow is not None
    instructions = " ".join(workflow.stages["full_verification"].instructions)
    assert "tests/live_*.py" in instructions
    assert list((repo_root / "tests").glob("live_*.py"))


def test_thm088_edge_removal_conformance(tmp_path: Path) -> None:
    """THM088: an edge goes at once exactly when the node keeps its rank, and always once approved."""
    modes = (PolicyMode.mutable, PolicyMode.approval_required, PolicyMode.immutable)
    for number, (own, kept, lost) in enumerate(itertools.product(modes, repeat=3)):
        eng = GroundControlEngine(tmp_path / str(number))
        eng.init_project(project_name="Edges", write_docs=False, write_skills=False)
        for key, mode in (("CHILD", own), ("KEPT", kept), ("LOST", lost)):
            eng.create_node(node_id=key, kind=NodeKind.domain, title=key, policy=PolicyConfig(mode=mode))
        eng.add_edge(source="KEPT", target="CHILD", edge_type=EdgeType.parent_of)
        edge = eng.add_edge(source="LOST", target="CHILD", edge_type=EdgeType.parent_of)["id"]
        result = eng.remove_edge(edge)
        relaxes = _POLICY_RANK[lost] > max(_POLICY_RANK[own], _POLICY_RANK[kept])
        assert (result["status"] == "pending_approval") == relaxes
        assert (eng.repo.get_edge(edge) is not None) == relaxes
        if relaxes:
            eng.approvals.approve(result["approval_id"])
            assert eng.repo.get_edge(edge) is None


def test_thm089_lean_scan_conformance() -> None:
    """THM089: ignored text never changes the words of code, whatever it contains."""
    ignored = ("-- sorry axiom x\n", "/- a /- sorry -/ axiom x -/", '"sorry /- axiom"', 'r#"a" sorry"#')
    code = ("sorry", "axiom", "theorem")
    for before, content, after in itertools.product(code, ignored, code):
        assert lean_code(f"{before} {content} {after}").split() == [before, after]


def test_thm091_independent_verification_diagnostics(tmp_path: Path) -> None:
    """THM091: a file above the limit and an untracked change each have their own code."""
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Diagnostics", write_docs=False, write_skills=False)
    source = tmp_path / "example.py"
    source.write_text("def value(): return 1\n")
    (tmp_path / "test_example.py").write_text("from example import value\ndef test_value(): assert value() > 0\n")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Positive value")
    eng.bindings.register_binding("S001", "example.py", "value")
    cfg = eng.get_config()
    cfg.require_todo_traceability = True
    eng.repo.save_config(cfg)
    assert eng.compiler.run().ok

    for changed, exceeded in itertools.product((False, True), repeat=2):
        source.write_text(f"def value(): return {2 if changed else 1}\n")
        # Two statements, one bound spec and one execution path cost 3.27 points.
        eng.set_complexity_limit(3 if exceeded else 4)
        expected = set()
        if changed:
            expected.add(("E504", "UNTRACKED_CODE_OR_SPEC_CHANGE"))
        if exceeded:
            expected.add(("E506", "FILE_COMPLEXITY_EXCEEDED"))
        errors = {(d["code"], d["reason"]) for d in eng.inspect()["diagnostics"] if d["severity"] == "error"}
        assert errors == expected
        assert eng.complexity_report()["exceeded"] == int(exceeded)
