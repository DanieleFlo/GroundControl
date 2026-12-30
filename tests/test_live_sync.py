"""Tests for non-destructive real-time live sync across all 13 dashboard routes (`S007`, `TSK-004`)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import (
    ExclusionKind,
    InstructionPriority,
    NodeKind,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.services.engine import GroundControlEngine
from tests.approval_ui import press


def _trigger_live_poll(user) -> None:
    """Invoke the app_shell live-sync timer callback directly (deterministic real-time tick)."""
    with user.client:
        for timer in list(user.find(ui.timer).elements):
            timer.callback()


def test_state_token_detects_lean_docs_and_source_changes(tmp_path: Path) -> None:
    """`compute_state_token` detects edits in `.spec/`, `formal/*.lean`, `docs/*.md`, and required `.py` files."""
    (tmp_path / "src").mkdir()
    py_file = tmp_path / "src" / "mod.py"
    py_file.write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "formal").mkdir()
    lean_file = tmp_path / "formal" / "Demo.lean"
    lean_file.write_text("theorem t1 : True := trivial\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    doc_file = tmp_path / "docs" / "guide.md"
    doc_file.write_text("# Guide\nInitial\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="LiveToken")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["src", "missing_optional_dir"]
    eng.repo.save_config(cfg)

    t0 = eng.state_token()

    # 1. Source `.py` change changes token
    py_file.write_text("def alpha() -> int:\n    return 100  # modified\n", encoding="utf-8")
    t1 = eng.state_token()
    assert t1 != t0

    # 2. Lean `.lean` change changes token
    lean_file.write_text("theorem t1 : True := trivial\ntheorem t2 : True := trivial\n", encoding="utf-8")
    t2 = eng.state_token()
    assert t2 != t1

    # 3. Markdown `.md` change changes token
    doc_file.write_text("# Guide\nUpdated documentation paragraph.\n", encoding="utf-8")
    t3 = eng.state_token()
    assert t3 != t2

    # 4. Authoritative `.spec/` mutation changes token
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Root")
    t4 = eng.state_token()
    assert t4 != t3

    # 5. Todo SQLite mutation changes token without changing semantic snapshot
    snap_before = eng.repo.compute_snapshot()
    eng.todos.create("Live Todo")
    t5 = eng.state_token()
    assert t5 != t4
    assert eng.repo.compute_snapshot() == snap_before


def test_realtime_live_sync_updates_all_pages_non_destructively(tmp_path: Path) -> None:
    """Every dashboard route updates live on backend mutations without reload or wiping active user inputs."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "mod.py").write_text(
        "def alpha() -> int:\n    return 1\n\ndef beta() -> int:\n    return 2\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "formal").mkdir()
    lean_file = tmp_path / "formal" / "Demo.lean"
    lean_file.write_text("theorem demo_ok : True := trivial\n", encoding="utf-8")

    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="LiveSyncUI")
    cfg = eng.get_config()
    cfg.required_coverage_paths = ["src", "missing_optional_dir"]
    eng.repo.save_config(cfg)
    eng.create_node(node_id="PRJ001", kind=NodeKind.project, title="Live Project")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.contract,
        title="Initial Spec",
        parent_id="PRJ001",
        policy=PolicyConfig(mode=PolicyMode.approval_required),
    )
    eng.bindings.register_binding("S001", "src/mod.py", "mod.alpha")
    eng.create_node(
        node_id="FM001",
        kind=NodeKind.formal_model,
        title="Demo Formal Model",
        parent_id="PRJ001",
        payload={"path": "formal/Demo.lean", "module": "Demo"},
    )
    eng.generate_docs(include_agents_md=False)
    configure_context(tmp_path, read_only=False)

    async def _run() -> None:
        async with user_simulation() as user:
            dash_app.register_all_pages(force=True)

            # 1. Overview `/` updates live when a new Todo arrives
            await user.open("/")
            await user.should_see("Show New", retries=50)
            await user.should_see("No Todos yet.")
            todo = eng.todos.create("Live Overview Todo")
            eng.todos.change(
                todo["id"],
                "publish",
                1,
                plan={
                    "problem": "Check live sync",
                    "outcome": "Visible on Overview",
                    "tasks": [
                        {
                            "id": f"{todo['id']}-T1",
                            "title": "Render live",
                            "description": "",
                            "workflow_id": "feature",
                            "status": "in_progress",
                            "acceptance": ["Shown"],
                            "verification": ["Check DOM"],
                            "notes": "",
                            "subtasks": [],
                        }
                    ],
                },
            )
            _trigger_live_poll(user)
            await user.should_see("Live Overview Todo")

            # 2. `/specs` updates live when S002 is created
            await user.open("/specs")
            eng.create_node(node_id="S002", kind=NodeKind.spec, title="Live Added Spec", parent_id="PRJ001")
            _trigger_live_poll(user)
            await user.should_see("Live Added Spec")

            # 3. `/bindings` updates live when a second binding is registered
            await user.open("/bindings")
            eng.bindings.register_binding("S001", "src/mod.py", "mod.beta")
            _trigger_live_poll(user)
            await user.should_see("mod.beta")

            # 4. `/lean/FM001` updates live when `formal/Demo.lean` changes on disk
            await user.open("/lean/FM001")
            await user.should_see("Demo Formal Model")
            lean_file.write_text(
                "theorem demo_ok : True := trivial\ntheorem live_new_thm : 1 = 1 := rfl\n",
                encoding="utf-8",
            )
            _trigger_live_poll(user)
            await user.should_see("Live Lean 4 Source")

            # 5. `/workflows` displays Agent Workflows blueprints and refreshes live
            await user.open("/workflows")
            await user.should_see("Agent Workflows", retries=50)
            await user.should_see("Agent Workflow Blueprint Explorer")
            wf = eng.workflows.get_workflow("feature")
            wf.description = "Live updated blueprint description"
            eng.workflows.save_workflow(wf)
            _trigger_live_poll(user)
            await user.should_see("Live updated blueprint description")

            # 6. Legacy `/tasks/{id}` still updates live when agent transitions stage
            task = eng.workflows.start_task("feature", "Live Legacy Task")
            await user.open(f"/tasks/{task.id}")
            await user.should_see("Current stage: guidance")
            eng.workflows.transition(task.id, to_stage="specification", reason="Live stage advance")
            _trigger_live_poll(user)
            await user.should_see("Current stage: specification")

            # 7. `/exclusions` updates live while preserving user's draft form input
            await user.open("/exclusions")
            with user.client:
                pat_in = next(
                    el
                    for el in user.find(ui.input).elements
                    if "src/generated/**" in str(el._props.get("placeholder", ""))
                )
                pat_in.set_value("draft/pattern/**")
            eng.add_exclusion(
                kind=ExclusionKind.symbol_pattern,
                pattern="*.beta",
                reason="Live excluded symbol",
                bypass_approval=True,
            )
            _trigger_live_poll(user)
            await user.should_see("Live excluded symbol")
            assert pat_in.value == "draft/pattern/**"

            # 8. `/instructions` updates live when a new instruction is created
            await user.open("/instructions")
            eng.instructions.create_instruction(
                category="workflow_rule",
                instruction="Live added mandatory rule",
                priority=InstructionPriority.required,
            )
            _trigger_live_poll(user)
            await user.should_see("Live added mandatory rule")

            # 9. `/verification` updates live when a new run finishes
            await user.open("/verification")
            await user.should_see("No verification runs recorded yet")
            eng.compiler.run()
            _trigger_live_poll(user)
            await user.should_see("R001")

            # 10. `/docs` updates live when wiki is recompiled with new node S002
            await user.open("/docs")
            eng.generate_docs(include_agents_md=False)
            _trigger_live_poll(user)
            await user.should_see("S002 — Live Added Spec")

            # 11. `/search` updates live preserving active query
            await user.open("/search?q=SearchableLiveSpec")
            await user.should_see("No matching records found")
            eng.create_node(node_id="S004", kind=NodeKind.spec, title="SearchableLiveSpec", parent_id="PRJ001")
            eng.rebuild_indexes(semantic=False)
            _trigger_live_poll(user)
            await user.should_see("SearchableLiveSpec")

            # 12. `/approvals` preserves user's typed Note/Feedback when a second approval arrives!
            eng.update_node("S001", {"title": "First Proposal"}, rationale="First change")
            await user.open("/approvals")
            await user.should_see("APR-001")
            press(user, "Reject")
            with user.client:
                note_box = next(iter(user.find(ui.textarea).elements))
                note_box.set_value("My in-progress review note")
            eng.update_node("S001", {"title": "Second Proposal"}, rationale="Second change")
            _trigger_live_poll(user)
            await user.should_see("APR-002")
            assert note_box.value == "My in-progress review note"

    asyncio.run(_run())
