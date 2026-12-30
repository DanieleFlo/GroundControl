"""Tests for `spec coverage`, `spec inspect`, `spec formal`, `spec bindings get`, `spec instructions update`, and `spec approvals request-changes`."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import EdgeType, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.workflows import default_workflows

runner = CliRunner()


def test_coverage_formal_inspect_bindings_get_and_cli_parity(tmp_path: Path) -> None:
    p = str(tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "core.py").write_text(
        "def alpha() -> int:\n    return 1\n\ndef beta() -> int:\n    return 2\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_pkg.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="CovDemo")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["pkg"]
    eng.repo.save_config(cfg)

    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Cov Project")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Alpha Contract",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required, reason="Critical"),
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Beta Spec",
        parent_id="PRJ001",
    )
    eng.create_node(
        node_id="L001",
        kind=NodeKind.formal_model,
        title="Alpha Lean Model",
        scope="pkg.core",
        parent_id="PRJ001",
        payload={"path": "formal/Alpha.lean", "module": "Alpha", "statement": "def alpha : Nat := 1"},
    )
    eng.create_node(
        node_id="P001",
        kind=NodeKind.theorem,
        title="Alpha Positive Theorem",
        scope="pkg.core",
        parent_id="PRJ001",
        payload={"path": "formal/Alpha.lean", "module": "Alpha", "statement": "theorem pos : 1 > 0 := by decide"},
    )
    eng.add_edge(source="L001", target="S001", edge_type=EdgeType.formalizes, reason="Models S001")
    eng.add_edge(source="P001", target="S001", edge_type=EdgeType.formalizes, reason="Proves S001")

    b1 = eng.bindings.register_binding("S001", "pkg/core.py", "pkg.core.alpha")

    # 1. Partial coverage (1/2 = 50.0%) -> `spec inspect` fails due to E501 uncovered symbol `beta`
    res_cov1 = runner.invoke(app, ["-p", p, "coverage"])
    assert res_cov1.exit_code == 0
    cov1 = json.loads(res_cov1.stdout)["data"]
    assert cov1["code"]["covered_required_symbols"] == 1
    assert cov1["code"]["total_required_symbols"] == 2
    assert cov1["code"]["coverage_pct"] == 50.0
    assert cov1["formal"]["formal_models"] == 1
    assert cov1["formal"]["theorems"] == 1
    assert cov1["formal"]["formalized_spec_ids"] == ["S001"]
    assert cov1["formal"]["formal_coverage_pct"] == 50.0

    res_insp_fail = runner.invoke(app, ["-p", p, "inspect"])
    assert res_insp_fail.exit_code == 1
    insp_fail = json.loads(res_insp_fail.stdout)["data"]
    assert insp_fail["ok"] is False
    assert insp_fail["replaces_spec_run"] is False
    assert any(d["code"] == "E501" for d in insp_fail["diagnostics"])

    # 2. Bind remaining symbol -> 100.0% spec-to-code coverage -> `spec inspect` passes!
    eng.bindings.register_binding("S002", "pkg/core.py", "pkg.core.beta")
    res_insp_ok = runner.invoke(app, ["-p", p, "inspect"])
    assert res_insp_ok.exit_code == 0
    assert json.loads(res_insp_ok.stdout)["data"]["coverage"]["coverage_pct"] == 100.0

    # 3. Lean static `sorry` detection in `spec inspect` (clean -> passed, with sorry -> E302 failed)
    formal_dir = tmp_path / "formal"
    formal_dir.mkdir()
    lean_file = formal_dir / "Alpha.lean"
    lean_file.write_text("theorem ok : True := trivial\n", encoding="utf-8")
    res_lean_ok = runner.invoke(app, ["-p", p, "inspect"])
    assert res_lean_ok.exit_code == 0
    assert json.loads(res_lean_ok.stdout)["data"]["checks"]["lean_static"] == "passed"

    lean_file.write_text("theorem bad : False := by sorry\n", encoding="utf-8")
    res_lean_sorry = runner.invoke(app, ["-p", p, "inspect"])
    assert res_lean_sorry.exit_code == 1
    lean_sorry_data = json.loads(res_lean_sorry.stdout)["data"]
    assert lean_sorry_data["checks"]["lean_static"] == "failed"
    assert any(d["code"] == "E302" for d in lean_sorry_data["diagnostics"])
    lean_file.write_text("theorem ok : True := trivial\n", encoding="utf-8")

    # 4. `spec formal list` (all + filtered by kind) and `spec formal get` (valid + non-formal + missing)
    res_flist = runner.invoke(app, ["-p", p, "formal", "list"])
    assert res_flist.exit_code == 0
    assert json.loads(res_flist.stdout)["data"]["count"] == 2

    res_flist_thm = runner.invoke(app, ["-p", p, "formal", "list", "--kind", "theorem"])
    assert res_flist_thm.exit_code == 0
    assert json.loads(res_flist_thm.stdout)["data"]["count"] == 1

    res_fget = runner.invoke(app, ["-p", p, "formal", "get", "L001"])
    assert res_fget.exit_code == 0
    assert json.loads(res_fget.stdout)["data"]["formalizes"] == ["S001"]

    assert runner.invoke(app, ["-p", p, "formal", "get", "S001"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "formal", "get", "MISSING"]).exit_code == 1

    # 5. `spec bindings get` (without preview, with preview, and missing)
    res_bget = runner.invoke(app, ["-p", p, "bindings", "get", b1.id])
    assert res_bget.exit_code == 0
    assert "source_preview" not in json.loads(res_bget.stdout)["data"]

    res_bget_prev = runner.invoke(app, ["-p", p, "bindings", "get", b1.id, "--preview"])
    assert res_bget_prev.exit_code == 0
    assert "def alpha" in json.loads(res_bget_prev.stdout)["data"]["source_preview"]["content"]

    assert runner.invoke(app, ["-p", p, "bindings", "get", "B999"]).exit_code == 1

    # 6. `spec instructions update` (mutable, protected with --wait timeout, empty patch error, missing error)
    i_mut = eng.create_instruction(instruction="Initial rule", policy=PolicyMode.mutable)
    i_prot = eng.create_instruction(instruction="Protected rule", policy=PolicyMode.approval_required)

    res_iu_ok = runner.invoke(
        app,
        ["-p", p, "instructions", "update", i_mut.id, "--text", "Updated rule", "--category", "testing", "--reason", "Clarified"],
    )
    assert res_iu_ok.exit_code == 0
    assert json.loads(res_iu_ok.stdout)["data"]["status"] == "applied"

    res_iu_wait = runner.invoke(
        app,
        ["-p", p, "instructions", "update", i_prot.id, "--text", "Proposed rule", "--rationale", "Update", "--wait", "--timeout", "0.01"],
    )
    assert res_iu_wait.exit_code == 0
    iu_wait_data = json.loads(res_iu_wait.stdout)["data"]
    assert iu_wait_data["status"] == "pending"
    apr_inst_id = iu_wait_data["approval_id"]

    assert runner.invoke(app, ["-p", p, "instructions", "update", i_mut.id]).exit_code == 2
    assert runner.invoke(app, ["-p", p, "instructions", "update", "I999", "--text", "x"]).exit_code == 1

    # 7. `spec approvals request-changes` (success + already-resolved error)
    res_rc = runner.invoke(
        app, ["-p", p, "approvals", "request-changes", apr_inst_id, "--feedback", "Add examples"]
    )
    assert res_rc.exit_code == 0
    assert json.loads(res_rc.stdout)["data"]["status"] == "changes_requested"

    res_rc_err = runner.invoke(
        app, ["-p", p, "approvals", "request-changes", apr_inst_id, "--feedback", "Twice"]
    )
    assert res_rc_err.exit_code == 1


def test_groundcontrol_repository_maintains_100_percent_spec_to_code_coverage() -> None:
    """Self-dogfooding gate: GroundControl's own `src/groundcontrol` MUST maintain 100.0% spec-to-code coverage."""
    repo_root = Path(__file__).resolve().parent.parent
    eng = GroundControlEngine(repo_root)
    cov = eng.coverage_report()["code"]
    assert cov["required_paths"] == ["src/groundcontrol"]
    assert cov["total_required_symbols"] > 0
    assert cov["uncovered_symbols"] == [], f"Uncovered required symbols: {cov['uncovered_symbols']}"
    assert cov["coverage_pct"] == 100.0
    assert cov["missing_bindings"] == 0
    assert cov["ambiguous_bindings"] == 0


def test_all_default_best_practice_workflows_and_commit_push_gates(tmp_path: Path) -> None:
    """Verify all 7 built-in workflows have valid graphs, verified gates, and commit_and_push enforces pre-push checks + human gate."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="WorkflowCatalog")

    workflows = {w.id: w for w in eng.list_workflows()}
    expected_ids = {
        "feature",
        "bugfix",
        "commit_and_push",
        "refactor",
        "hotfix",
        "release",
        "security_audit",
    }
    assert expected_ids.issubset(workflows.keys())

    # Validate structural soundness of every workflow state machine & Mermaid rendering
    for wf_id in expected_ids:
        wf = workflows[wf_id]
        assert wf.initial_stage in wf.stages
        has_verified_gate = False
        for stage in wf.stages.values():
            for tr in stage.transitions:
                assert tr.to in wf.stages, f"Broken transition in {wf_id}: -> {tr.to}"
                if tr.gate == "verified":
                    has_verified_gate = True
        assert has_verified_gate, f"Workflow {wf_id} must enforce at least one verified `spec run` gate"
        assert eng.workflows.render_mermaid(wf).startswith("flowchart TD")

    # End-to-end `commit_and_push` lifecycle: preflight -> full_verification (verified gate) -> commit -> push_approval (human gate) -> push -> completed
    task = eng.workflows.start_task("commit_and_push", "Commit and push verified feature")
    eng.workflows.transition(task.id, to_stage="full_verification")

    # Cannot stage/commit before `spec run` passes on current snapshot
    with pytest.raises(ValueError, match="Verified gate unsatisfied"):
        eng.workflows.transition(task.id, to_stage="stage_and_commit")

    rec = eng.compiler.run()
    assert rec.ok is True
    eng.workflows.transition(task.id, to_stage="stage_and_commit")
    eng.workflows.transition(task.id, to_stage="push_approval")

    # Remote push requires human approval gate
    gate = eng.workflows.transition(task.id, to_stage="push")
    assert gate["status"] == "pending_approval"
    assert eng.get_task(task.id).state == "blocked_on_approval"

    eng.approvals.approve(gate["approval_id"], note="Approved remote push")
    assert eng.get_task(task.id).stage == "push"
    eng.workflows.transition(task.id, to_stage="completed")
    assert eng.get_task(task.id).state == "completed"


def test_workflow_instructions_name_only_existing_commands() -> None:
    """Verify S071: agents never read a command or option that the CLI does not have."""
    items = json.loads(runner.invoke(app, ["schema", "--kind", "commands"]).stdout)["data"]["items"]
    options = {item["command"]: {opt for opts in item["options"] for opt in opts} for item in items}

    def command_in(text: str) -> str:
        words = text.split()
        depth = next((n for n in range(len(words), 0, -1) if " ".join(words[:n]) in options), 0)
        return " ".join(words[:depth])

    checked = 0
    for workflow in default_workflows():
        for stage_id, stage in workflow.stages.items():
            for instruction in stage.instructions:
                for text in re.findall(r"`(spec [^`]+)`", instruction):
                    # `create/update` names two commands of the same group.
                    prefix, _, last = text.partition("/")
                    texts = [prefix, f"{prefix.rsplit(' ', 1)[0]} {last}"] if last else [text]
                    for candidate in texts:
                        command = command_in(candidate)
                        assert command, (workflow.id, stage_id, candidate)
                        assert set(re.findall(r"--[a-z-]+", candidate)) <= options[command], (stage_id, candidate)
                        checked += 1
                assert "spec " not in re.sub(r"`[^`]*`", "", instruction), (workflow.id, stage_id, instruction)
    assert checked > 40


def test_agent_suggestions_and_fe_notifications(tmp_path: Path) -> None:
    """Verify S022: `spec suggest` delivers live FE notifications, and optional HITL decision requests."""
    p = str(tmp_path)
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="SuggestDemo")

    # 1. Info notification via CLI (emits NotificationEvent, leaves docs/log.md to the wiki)
    res_info = runner.invoke(
        app,
        [
            "-p",
            p,
            "suggest",
            "--title",
            "Add inline --patch flag",
            "--problem",
            "Updating nodes via CLI requires creating temporary JSON files.",
            "--proposal",
            "Support `--patch '{...}'` directly on `spec node update`.",
            "--category",
            "cli",
        ],
    )
    assert res_info.exit_code == 0
    info_data = json.loads(res_info.stdout)["data"]
    assert info_data["status"] == "notified"
    assert any(n.kind == "agent_suggestion" for n in eng.approvals.list_notifications())
    assert not any(e["action"] == "suggest" for e in eng.wiki.read_log())

    # 2. Actionable approval-gated suggestion via CLI (`--request-approval`)
    res_apr = runner.invoke(
        app,
        [
            "-p",
            p,
            "suggest",
            "--title",
            "Hot-reload dashboard CSS assets",
            "--problem",
            "LRU cache in loader.py requires restarting dashboard after CSS edits.",
            "--proposal",
            "Key asset cache by file mtime instead of unbounded lru_cache.",
            "--category",
            "ui",
            "--entity",
            "S010",
            "--request-approval",
        ],
    )
    assert res_apr.exit_code == 0
    apr_data = json.loads(res_apr.stdout)["data"]
    assert apr_data["status"] == "pending_approval"
    req = eng.approvals.get_request(apr_data["approval_id"])
    assert req is not None
    assert len(req.diff.options) == 3

    # Approve with selected option
    resolved = eng.approvals.approve(req.id, selected_option="implement", note="Good catch")
    assert resolved.resolution is not None
    assert resolved.resolution.execution_result["selected_option"] == "implement"

    # 3. The next compile lists both suggestions
    eng.wiki.compile_wiki()
    report = eng.wiki.read_page("wiki/overviews/agent-suggestions.md")["content"]
    assert "Add inline --patch flag" in report and "Hot-reload dashboard CSS assets" in report


