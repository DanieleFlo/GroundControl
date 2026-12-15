"""Comprehensive tests for S022/S023 Grounding Engine, approve('implement') auto-spec, Agent-First CLI, APR-001..005, and Tree Dashboard UX/UI."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.assets import loader as asset_loader
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import EdgeType, NodeKind
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def test_approve_implement_drops_grounding_coverage_and_triggers_e502(tmp_path: Path) -> None:
    """Verify S022+S023: approving an agent suggestion with 'implement' creates an ungrounded active spec, dropping grounding < 100% and firing E502 until bound."""
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "mod.py").write_text(
        "def core_fn() -> int:\n    return 1\n\ndef _helper() -> int:\n    return 0\n\ndef extra_fn() -> int:\n    return 2\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="AutoSpecDemo")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["pkg"]
    eng.repo.save_config(cfg)

    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root Project")
    eng.create_node(node_id="DOM001", kind=NodeKind.domain, title="Core Domain", parent_id="PRJ001")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Core Spec", parent_id="DOM001")
    eng.bindings.register_binding("S001", "pkg/mod.py", "pkg.mod.core_fn")
    eng.bindings.register_binding("S001", "pkg/mod.py", "pkg.mod.extra_fn")

    # Baseline: 100% Code->Spec AND 100% Spec->Code Grounding
    cov_before = eng.coverage_report()
    assert cov_before["overall_ok"] is True
    assert cov_before["spec_grounding"]["grounding_pct"] == 100.0
    assert cov_before["spec_grounding"]["ungrounded_specs"] == []

    # Agent submits improvement suggestion requesting approval
    sug = eng.submit_suggestion(
        title="Add caching helper",
        problem="Repeated recomputation",
        proposal="Cache computed result cleanly",
        category="dx",
        entity_id="DOM001",
        request_approval=True,
    )
    apr_id = sug["approval_id"]

    # Approving with 'implement' auto-materializes a new active ungrounded leaf spec
    resolved = eng.approvals.approve(apr_id, selected_option="implement", note="Build it")
    assert resolved.resolution is not None
    new_spec_id = resolved.resolution.execution_result["created_spec_id"]
    assert new_spec_id is not None

    # Coverage immediately drops below 100%, audit/inspect/run fail with E502!
    cov_after = eng.coverage_report()
    assert cov_after["overall_ok"] is False
    assert cov_after["spec_grounding"]["grounding_pct"] < 100.0
    assert new_spec_id in cov_after["spec_grounding"]["ungrounded_specs"]

    audit = eng.audit()
    assert audit["ok"] is False
    assert new_spec_id in audit["ungrounded_specifications"]

    insp = eng.inspect()
    assert insp["ok"] is False
    assert any(d["code"] == "E502" and new_spec_id in d["entity_refs"] for d in insp["diagnostics"])

    run_fail = eng.compiler.run()
    assert run_fail.ok is False
    assert any(d.code == "E502" for d in run_fail.diagnostics)

    # Approving another suggestion with 'backlog' does NOT create an ungrounded active spec
    sug2 = eng.submit_suggestion(
        title="Later nice-to-have",
        problem="Minor",
        proposal="Defer",
        category="dx",
        request_approval=True,
    )
    res_backlog = eng.approvals.approve(sug2["approval_id"], selected_option="backlog")
    assert res_backlog.resolution is not None
    assert res_backlog.resolution.execution_result["created_spec_id"] is None

    # Also test fallback parent resolution when no target_id exists
    sug3 = eng.submit_suggestion(
        title="Unlinked suggestion",
        problem="P",
        proposal="Q",
        category="cli",
        entity_id="NONEXISTENT",
        request_approval=True,
    )
    res_unlinked = eng.approvals.approve(sug3["approval_id"], selected_option="implement")
    extra_spec_id = res_unlinked.resolution.execution_result["created_spec_id"]
    assert extra_spec_id is not None

    # Bind code to new specs -> grounding returns to 100.0% and `spec run` passes!
    eng.bindings.register_binding(new_spec_id, "pkg/mod.py", "pkg.mod.extra_fn")
    eng.add_edge(source=extra_spec_id, target="S001", edge_type=EdgeType.constrains)
    cov_fixed = eng.coverage_report()
    assert cov_fixed["overall_ok"] is True
    assert cov_fixed["spec_grounding"]["grounding_pct"] == 100.0
    assert eng.compiler.run().ok is True


def test_agent_first_cli_grounding_tree_formal_create_and_aprs(tmp_path: Path) -> None:
    """Exercise APR-001, APR-003, APR-004, APR-005, spec bootstrap, spec tree, spec formal create, --fields, and E503."""
    p = str(tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "alpha.py").write_text(
        "def fn_one() -> int:\n    return 1\n\ndef _priv() -> int:\n    return 0\n\nclass AlphaSvc:\n    pass\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="AgentCli")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["pkg"]
    eng.repo.save_config(cfg)

    # 1. `spec node create` with --dry-run, inline --payload, linking flags, and --bind
    r_dry = runner.invoke(
        app,
        ["-p", p, "node", "create", "--id", "PRJ001", "--kind", "project", "--title", "Root", "--dry-run"],
    )
    assert r_dry.exit_code == 0
    assert json.loads(r_dry.stdout)["data"]["status"] == "dry_run"

    assert runner.invoke(
        app,
        ["-p", p, "node", "create", "--id", "PRJ001", "--kind", "project", "--title", "Root", "--payload", '{"intent":"Root"}'],
    ).exit_code == 0

    # Invalid inline payload JSON fails cleanly with exit 2
    assert runner.invoke(
        app, ["-p", p, "node", "create", "--title", "Bad", "--payload", "{bad json"]
    ).exit_code == 2

    # Create S001 with atomic --bind (conforming to SDD v1 schema)
    sdd_flags = [
        "--intent", "Ensure alpha behavior conforms to contract.",
        "--req", "REQ-01|ubiquitous|The module SHALL execute deterministically.",
        "--scenario", "Nominal|Given valid input|When called|Then returns expected value",
    ]
    r_s1 = runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "S001", "--kind", "spec", "--title", "Alpha Spec",
            "--parent", "PRJ001",
            "--bind", "pkg/alpha.py:pkg.alpha.fn_one",
            *sdd_flags,
        ],
    )
    assert r_s1.exit_code == 0
    s1_data = json.loads(r_s1.stdout)["data"]
    assert s1_data["grounding"]["role"] == "leaf"
    assert len(s1_data["bindings"]) == 1

    # Invalid --bind format fails cleanly
    assert runner.invoke(
        app, ["-p", p, "node", "create", "--title", "BadBind", "--bind", "no_colon", *sdd_flags]
    ).exit_code == 2

    # Create high-level specs using --refines, --constrains, --applies-to, --depends-on, --status draft
    assert runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "S002", "--kind", "contract", "--title", "High Contract",
            "--parent", "PRJ001", "--constrains", "S001", "--depends-on", "S001",
            *sdd_flags,
        ],
    ).exit_code == 0
    assert runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "DEC001", "--kind", "decision", "--title", "Arch Decision",
            "--parent", "PRJ001", "--applies-to", "S002",
        ],
    ).exit_code == 0
    assert runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "S003", "--kind", "spec", "--title", "Refining Leaf",
            "--parent", "PRJ001", "--refines", "S002",
            *sdd_flags,
        ],
    ).exit_code == 0
    assert runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "S_DRAFT", "--kind", "spec", "--title", "Draft Spec",
            "--parent", "PRJ001", "--status", "draft",
        ],
    ).exit_code == 0

    # 2. APR-001: inline --patch on `node update` & inline --ops on `apply`
    r_upd = runner.invoke(
        app, ["-p", p, "node", "update", "S002", "--patch", '{"title":"High Contract v2"}']
    )
    assert r_upd.exit_code == 0
    assert json.loads(r_upd.stdout)["data"]["status"] == "applied"
    assert runner.invoke(app, ["-p", p, "node", "update", "S002", "--patch", "[]"]).exit_code == 2
    assert runner.invoke(app, ["-p", p, "node", "update", "S002", "--patch", "{bad"]).exit_code == 2

    r_ops = runner.invoke(
        app,
        ["-p", p, "apply", "--ops", '[{"op":"node.update","id":"S002","patch":{"scope":"pkg.high"}}]'],
    )
    assert r_ops.exit_code == 0
    assert runner.invoke(app, ["-p", p, "apply", "--ops", "{bad"]).exit_code == 2

    # 3. APR-003: `spec coverage --suggest`, `bootstrap` uncovered hint, & `spec bind --module`
    r_cov = runner.invoke(app, ["-p", p, "coverage", "--suggest"])
    assert r_cov.exit_code == 0
    cov_data = json.loads(r_cov.stdout)["data"]
    assert any("AlphaSvc" in s["qualified_name"] for s in cov_data["suggested_commands"])
    assert "spec coverage --suggest" in eng.bootstrap()["next_actions"]

    r_bulk = runner.invoke(app, ["-p", p, "bind", "S003", "--module", "pkg/alpha.py"])
    assert r_bulk.exit_code == 0
    assert json.loads(r_bulk.stdout)["data"]["count"] == 1
    assert runner.invoke(app, ["-p", p, "bind", "S003"]).exit_code == 2
    assert runner.invoke(app, ["-p", p, "bind", "MISSING", "--module", "pkg/alpha.py"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "bind", "S003", "--module", "pkg/missing.py"]).exit_code == 1

    # 4. Dual Lean 4 formal authoring: `spec formal create` + E503 ungrounded formal island + --used-by
    assert runner.invoke(
        app, ["-p", p, "formal", "create", "--title", "BadKind", "--kind", "spec"]
    ).exit_code == 2
    assert runner.invoke(
        app, ["-p", p, "formal", "create", "--title", "Floating", "--kind", "theorem"]
    ).exit_code == 2  # Active formal requires --formalizes or --used-by!

    # Create active theorem formalizing S001, then foundational model --used-by that theorem
    r_thm = runner.invoke(
        app,
        [
            "-p", p, "formal", "create",
            "--id", "THM001", "--kind", "theorem", "--title", "Alpha Theorem",
            "--path", "formal/A.lean", "--module", "A", "--statement", "theorem ok : True := trivial",
            "--parent", "PRJ001", "--formalizes", "S001",
        ],
    )
    assert r_thm.exit_code == 0
    assert json.loads(r_thm.stdout)["data"]["grounding"]["role"] == "spec_grounded"

    r_fm = runner.invoke(
        app,
        [
            "-p", p, "formal", "create",
            "--id", "FM001", "--kind", "formal_model", "--title", "Core Lean Model",
            "--path", "formal/Core.lean", "--module", "Core",
            "--parent", "PRJ001", "--used-by", "THM001", "--depends-on", "FM001",
        ],
    )
    # Self depends-on or valid depends-on: test valid --depends-on with FM002
    assert r_fm.exit_code == 0
    assert json.loads(r_fm.stdout)["data"]["grounding"]["role"] == "supporting"

    r_thm2 = runner.invoke(
        app,
        [
            "-p", p, "formal", "create",
            "--id", "THM002", "--kind", "theorem", "--title", "Second Theorem",
            "--parent", "FM001", "--formalizes", "S002", "--depends-on", "FM001",
        ],
    )
    assert r_thm2.exit_code == 0

    # Create a floating active formal_model directly via node create -> triggers E503!
    r_float = runner.invoke(
        app,
        [
            "-p", p, "node", "create",
            "--id", "FM_FLOAT", "--kind", "formal_model", "--title", "Floating Model",
            "--parent", "PRJ001", "--formalizes", "S_DRAFT", "--used-by", "THM001",
        ],
    )
    assert r_float.exit_code == 0
    # Create genuinely disconnected active formal_model to trigger E503
    eng.create_node(node_id="FM_DEAD", kind=NodeKind.formal_model, title="Dead Model", parent_id="PRJ001")
    assert eng.graph.node_grounding("FM_DEAD")["grounded"] is False
    assert eng.graph.node_grounding("UNKNOWN_ID")["role"] == "unknown"

    insp_e503 = eng.inspect()
    assert insp_e503["ok"] is False
    assert any(d["code"] == "E503" and "FM_DEAD" in d["entity_refs"] for d in insp_e503["diagnostics"])

    # Create an ungrounded active spec with a long >140-char intent + pending approval + stale wiki
    eng.create_node(
        node_id="S_FLOAT",
        kind=NodeKind.spec,
        title="Floating Spec",
        parent_id="PRJ001",
        payload={
            "intent": (
                "This is a deliberately long specification intent exceeding one hundred and forty "
                "characters so that the LLM Wiki index summary truncation respects word boundaries cleanly."
            )
        },
    )
    eng.wiki.compile_wiki()
    eng.submit_suggestion(title="Pending", problem="P", proposal="Q", request_approval=True)
    # Mutate a spec to make compiled wiki stale (`APR-005`)
    eng.update_node("S_FLOAT", {"title": "Floating Spec Updated"})
    assert eng.status()["wiki_stale_pages"] > 0

    # Also test invalid stdin JSON on `node update`
    assert runner.invoke(app, ["-p", p, "node", "update", "S001"], input="{bad stdin json").exit_code == 2

    r_boot = runner.invoke(app, ["-p", p, "bootstrap"])
    assert r_boot.exit_code == 0
    boot_data = json.loads(r_boot.stdout)["data"]
    assert boot_data["wiki_stale_pages"] > 0
    assert "spec approvals list --status pending" in boot_data["next_actions"]
    assert "spec tree --ungrounded-only" in boot_data["next_actions"]
    assert "spec tree --kind formal --ungrounded-only" in boot_data["next_actions"]
    assert "spec wiki compile" in boot_data["next_actions"]
    assert "spec run" in boot_data["next_actions"]

    # 5. `spec tree` (all, spec, formal, root, ungrounded-only)
    for extra in ([], ["--kind", "spec"], ["--kind", "formal"], ["--root", "PRJ001"], ["--ungrounded-only"]):
        rt = runner.invoke(app, ["-p", p, "tree", *extra])
        assert rt.exit_code == 0

    # 6. APR-004 & CLI schema introspection (`--kind enums` & `--kind commands`) + global `--fields`
    r_enums = runner.invoke(app, ["-p", p, "schema", "--kind", "enums"])
    assert r_enums.exit_code == 0
    assert "EdgeType" in json.loads(r_enums.stdout)["data"]["enums"]

    r_cmds = runner.invoke(app, ["-p", p, "-f", "command", "schema", "--kind", "commands"])
    assert r_cmds.exit_code == 0
    cmds_items = json.loads(r_cmds.stdout)["data"]["items"]
    assert any(item == {"command": "spec bootstrap"} for item in cmds_items)

    r_fields_dict = runner.invoke(app, ["-p", p, "--fields", "project,is_verified", "status"])
    assert r_fields_dict.exit_code == 0
    assert set(json.loads(r_fields_dict.stdout)["data"].keys()) == {"project", "is_verified"}

    # Missing file JSON read error
    assert runner.invoke(
        app, ["-p", p, "node", "update", "S001", "--file", str(tmp_path / "missing.json")]
    ).exit_code == 2

    # Error on formal create when target does not exist
    assert runner.invoke(
        app, ["-p", p, "formal", "create", "--title", "BadRef", "--formalizes", "MISSING_SPEC"]
    ).exit_code == 2


def test_dashboard_asset_mtime_live_reload_and_tree_ui(tmp_path: Path) -> None:
    """Verify APR-002 mtime asset caching and S007/S023 Tree & Grounding UX/UI across /, /specs, /graph, /lean."""
    # APR-002: asset cache hit & mtime invalidation
    asset_loader._ASSET_CACHE.clear()
    first = asset_loader.load_stylesheet("tokens.css")
    second = asset_loader.load_stylesheet("tokens.css")
    assert first == second
    # Simulate stale cached mtime -> forces reload from disk
    asset_loader._ASSET_CACHE[("css", "tokens.css")] = (-1, "stale")
    reloaded = asset_loader.load_stylesheet("tokens.css")
    assert reloaded == first

    (tmp_path / "mod.py").write_text("def run_job() -> int:\n    return 1\n", encoding="utf-8")
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="TreeUIDemo")
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Tree Project")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Grounded Leaf", parent_id="PRJ001")
    eng.create_node(node_id="S_UNGR", kind=NodeKind.spec, title="Ungrounded Spec", parent_id="PRJ001")
    eng.bindings.register_binding("S001", "mod.py", "mod.run_job")
    eng.create_node(
        node_id="FM001",
        kind=NodeKind.formal_model,
        title="Foundational Model",
        parent_id="PRJ001",
        payload={"path": "formal/Core.lean", "module": "Core"},
    )
    eng.create_node(
        node_id="THM001",
        kind=NodeKind.theorem,
        title="Leaf Theorem",
        parent_id="FM001",
        payload={"path": "formal/Core.lean", "module": "Core", "statement": "theorem t : True := trivial"},
    )
    eng.add_edge(source="THM001", target="FM001", edge_type=EdgeType.depends_on)
    eng.add_edge(source="THM001", target="S001", edge_type=EdgeType.formalizes)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            # 1. Overview `/` shows Ungrounded Alert Banner + Spec Tree Grounding KPI
            await user.open("/")
            await user.should_see("Active Workflow Tasks", retries=50)
            await user.should_see("Ungrounded Knowledge Tree Nodes Detected (E502 / E503)")
            await user.should_see("Spec Tree Grounding")

            # 2. `/specs` grounding filter + ungrounded detail warning + grounded leaf chain
            await user.open("/specs/S_UNGR")
            await user.should_see("Ungrounded active node")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    if isinstance(sel.options, dict) and "ungrounded" in sel.options:
                        sel.set_value("ungrounded")
                        sel.set_value("all")
            await user.open("/specs/S001")
            await user.should_see("Grounded via code leaves: S001")

            # 3. `/graph` Hierarchical Tree layout (persisted in UiPreferences), Dual Lean toggle, Highlight Ungrounded
            await user.open("/graph")
            with user.client:
                for sel in list(user.find(ui.select).elements):
                    if isinstance(sel.options, dict) and "tree" in sel.options:
                        sel.set_value("tree")
                for sw in list(user.find(ui.switch).elements):
                    if getattr(sw, "text", "") == "Highlight Ungrounded":
                        sw.set_value(True)
                    elif getattr(sw, "text", "") == "Dual Lean Layer":
                        sw.set_value(False)
                        sw.set_value(True)
                # Inspect FM001 (`Used by Lean`) and S_UNGR (`Ungrounded node`) in Node Inspector
                chart = next(iter(user.find(ui.echart).elements))
                for nid in ("FM001", "S_UNGR", "S001"):
                    for listener in list(chart._event_listeners.values()):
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
                                            "name": nid,
                                            "dataIndex": 0,
                                            "data": {"id": nid, "name": nid, "value": nid},
                                            "dataType": "node",
                                            "value": nid,
                                        }
                                    },
                                )()
                            )
            assert eng.get_ui_preferences().graph_layout == "tree"

            # 4. `/lean` shows Dual-Tree Grounding, Formalizes links, and clickable Used By buttons
            await user.open("/lean/FM001")
            await user.should_see("Used By Downstream Lean Artifacts")
            await user.open("/lean/THM001")
            await user.should_see("Formalizes Specifications")

    asyncio.run(scenario())
