"""End-to-end task tests spanning CLI, Services, Approvals, Todos, Verification, and NiceGUI Dashboard for Project Flows (S054)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from nicegui import ui
from nicegui.testing.user_simulation import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app as cli_app
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.accessibility import _FORBIDDEN_CLASS_RE
from groundcontrol.dashboard.pages import flows as flows_page
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.flows import FlowDiffStatus
from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def _cli_json(root: Path, *args: str, expected_code: int = 0) -> dict[str, Any]:
    res = runner.invoke(cli_app, ["-p", str(root), *args])
    assert res.exit_code == expected_code, f"CLI failed ({args}): {res.output}"
    return json.loads(res.stdout)["data"]


def _setup_e2e_repo(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="FlowE2E", description="End-to-end Project Flows task tests")
    (tmp_path / "svc.py").write_text("def handle(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_svc.py").write_text(
        "from svc import handle\n\ndef test_handle():\n    assert handle(1) == 2\n",
        encoding="utf-8",
    )
    eng.create_node(node_id="DOM1", kind=NodeKind.domain, title="Core", scope="e2e.core")
    eng.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Request Handler",
        scope="e2e.core",
        parent_id="DOM1",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={"intent": "Handle integer requests."},
    )
    eng.create_node(
        node_id="S002",
        kind=NodeKind.spec,
        title="Audit Log",
        scope="e2e.core",
        parent_id="DOM1",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={"intent": "Log handled requests."},
    )
    eng.bind_module("S001", "svc.py")
    return eng


def test_e2e_task_flow_lifecycle_drift_sync_and_todo_completion(tmp_path: Path) -> None:
    """Full developer/agent task: Todo plan -> flow v1 -> spec drift -> zero-warning run -> sync v2 -> inline diff -> Todo completed."""
    eng = _setup_e2e_repo(tmp_path)

    # 1. Create Todo & publish v2 plan
    todo = _cli_json(tmp_path, "todo", "create", "--title", "Document request pipeline")
    plan_file = tmp_path / "plan.json"
    plan_file.write_text(
        json.dumps(
            {
                "problem": "Missing Project Flow for request handler.",
                "outcome": "Verified flow v2 synced with S001-S003.",
                "tasks": [
                    {
                        "id": f"{todo['id']}-T1",
                        "title": "Create and sync request pipeline flow",
                        "description": "Author base graph and verify drift/re-sync.",
                        "workflow_id": "feature",
                        "status": "in_progress",
                        "acceptance": ["FLW-0001 v2 is in_sync."],
                        "verification": ["spec run passes."],
                        "notes": "",
                        "subtasks": [
                            {"id": f"{todo['id']}-T1-S1", "title": "Create v1 flow", "done": False},
                            {"id": f"{todo['id']}-T1-S2", "title": "Sync v2 flow", "done": False},
                        ],
                    }
                ],
                "evidence": [],
            }
        ),
        encoding="utf-8",
    )
    pub = _cli_json(
        tmp_path, "todo", "plan", "publish", todo["id"], "--file", str(plan_file), "--if-revision", str(todo["revision"])
    )

    # 2. Author FLW-0001 v1 via CLI
    v1_file = tmp_path / "flw_v1.json"
    v1_file.write_text(
        json.dumps(
            {
                "title": "Request Pipeline",
                "tracked_roots": ["DOM1"],
                "nodes": [
                    {"id": "start", "label": "Receive", "kind": "start", "spec_ids": ["S001"]},
                    {"id": "old_cache", "label": "Old Cache", "kind": "store", "spec_ids": ["S002"]},
                    {"id": "exec", "label": "Process", "kind": "process", "spec_ids": ["S001"]},
                    {"id": "end", "label": "Respond", "kind": "end", "spec_ids": ["S001"]},
                ],
                "edges": [
                    {"id": "e1", "source": "start", "target": "old_cache", "kind": "flow"},
                    {"id": "e2", "source": "old_cache", "target": "exec", "kind": "data"},
                    {"id": "e3", "source": "exec", "target": "end", "kind": "flow"},
                ],
            }
        ),
        encoding="utf-8",
    )
    flw_v1 = _cli_json(tmp_path, "flow", "create", "--file", str(v1_file))
    assert flw_v1["id"] == "FLW-0001"
    assert flw_v1["current_version"] == 1

    # 3. Mutate S001 and add S003 under DOM1 -> spec run stays green without flow warnings
    s1 = eng.get_node("S001")
    eng.update_node("S001", {"title": "Request Handler v2"}, expected_revision=s1.revision)
    eng.create_node(
        node_id="S003",
        kind=NodeKind.spec,
        title="Audit Sink",
        scope="e2e.core",
        parent_id="DOM1",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        payload={"intent": "Persist audit entries."},
    )
    run_res = eng.compiler.run()
    assert run_res.ok is True
    assert not any("FLW-" in d.message for d in run_res.diagnostics)

    drifted = _cli_json(tmp_path, "flow", "show", "FLW-0001")
    assert drifted["sync"]["is_out_of_sync"] is True
    assert "S001" in drifted["sync"]["modified_specs"]
    assert "S003" in drifted["sync"]["added_specs"]

    # 4. Sync FLW-0001 to v2 with unchanged + modified + removed + added nodes/specs
    v2_file = tmp_path / "flw_v2.json"
    v2_file.write_text(
        json.dumps(
            {
                "title": "Request Pipeline",
                "tracked_roots": ["DOM1"],
                "nodes": [
                    {"id": "start", "label": "Receive", "kind": "start", "spec_ids": ["S001"]},
                    {"id": "exec", "label": "Process v2", "kind": "process", "spec_ids": ["S001", "S003"]},
                    {"id": "audit", "label": "Emit Audit", "kind": "io", "spec_ids": ["S002", "S003"]},
                    {"id": "end", "label": "Respond", "kind": "end", "spec_ids": ["S001"]},
                ],
                "edges": [
                    {"id": "e1", "source": "start", "target": "exec", "kind": "flow"},
                    {"id": "e4", "source": "exec", "target": "audit", "kind": "data"},
                    {"id": "e5", "source": "audit", "target": "end", "kind": "flow"},
                ],
            }
        ),
        encoding="utf-8",
    )
    flw_v2 = _cli_json(tmp_path, "flow", "sync", "FLW-0001", "--file", str(v2_file), "--summary", "v2 synced")
    assert flw_v2["current_version"] == 2

    # 5. Compare v1 with v2 -> every node and spec is classified
    hist = _cli_json(tmp_path, "flow", "show", "FLW-0001", "--version", "1", "--compare-to", "2")
    assert hist["comparison"]["now_version"] == 2
    diffs = hist["comparison"]["node_diffs"]
    assert diffs["start"] == FlowDiffStatus.unchanged.value
    assert diffs["end"] == FlowDiffStatus.unchanged.value
    assert diffs["exec"] == FlowDiffStatus.modified.value
    assert diffs["old_cache"] == FlowDiffStatus.removed.value
    assert diffs["audit"] == FlowDiffStatus.added.value
    # Spec cards include BOTH v1 and v2 specs (including newly added S003)
    assert "S003" in hist["spec_cards"]
    assert "S002" in hist["spec_cards"]
    assert _cli_json(tmp_path, "flow", "show", "FLW-0001")["sync"]["is_out_of_sync"] is False

    # 6. Complete Todo after verified run
    rev = pub["revision"]
    t_sub = _cli_json(
        tmp_path,
        "todo",
        "plan",
        "subtask",
        todo["id"],
        f"{todo['id']}-T1-S1",
        f"{todo['id']}-T1-S2",
        "--done",
        "--if-revision",
        str(rev),
    )
    linked = _cli_json(tmp_path, "todo", "link", todo["id"], "--spec", "S001", "--if-revision", str(t_sub["revision"]))
    assert linked["state"] == "completed"
    assert "S001" in linked["specs"]


def test_e2e_task_agent_propose_and_delete_hitl_approvals_in_dashboard(tmp_path: Path) -> None:
    """Agent propose & delete MUST route through HITL /approvals while human delete runs directly when writable."""
    eng = _setup_e2e_repo(tmp_path)
    prop_file = tmp_path / "proposed.json"
    prop_file.write_text(
        json.dumps(
            {
                "title": "Proposed Pipeline",
                "nodes": [{"id": "n1", "label": "Entry", "kind": "start", "spec_ids": ["S001"]}],
                "edges": [],
            }
        ),
        encoding="utf-8",
    )

    # Agent propose -> exit code 3, no flow created yet
    prop = _cli_json(
        tmp_path, "flow", "propose", "--file", str(prop_file), "--rationale", "Propose E2E flow", expected_code=3
    )
    apr_prop_id = prop["approval"]["id"]
    assert eng.list_flows() == []

    # Human approves via /approvals dashboard route
    async def approve_in_ui(apr_id: str) -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open(f"/approvals/{apr_id}")
            await user.should_see("Approve & Apply", retries=30)
            user.find("Approve & Apply").click()
            await asyncio.sleep(0.1)

    asyncio.run(approve_in_ui(apr_prop_id))
    assert len(eng.list_flows()) == 1
    created_id = eng.list_flows()[0]["id"]

    # Agent delete -> exit code 3, flow preserved until human approves
    del_req = _cli_json(
        tmp_path, "flow", "delete", created_id, "--rationale", "Cleanup E2E flow", expected_code=3
    )
    assert eng.repo.get_flow(created_id) is not None
    asyncio.run(approve_in_ui(del_req["approval"]["id"]))
    assert eng.repo.get_flow(created_id) is None

    # Create another flow -> human deletes directly via writable /gc-flow, blocked when read-only
    second = eng.create_flow(
        "Direct Delete Flow",
        [{"id": "a", "label": "A", "kind": "start", "spec_ids": ["S001"]}],
        [],
    )
    configure_context(tmp_path, read_only=True)
    try:
        flows_page._request({"action": "delete", "id": second.id}, token=flows_page._TOKEN)
        raise AssertionError("Expected HTTP 403 in read-only mode")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 403
    configure_context(tmp_path, read_only=False)
    res = flows_page._request({"action": "delete", "id": second.id}, token=flows_page._TOKEN)
    assert res["deleted"] is True


def test_e2e_task_overview_priority_settings_prompts_and_dark_mode(tmp_path: Path) -> None:
    """Verify Overview priority order (Out of Sync -> Favorite -> Other), /flows, /settings prompts, and Dark Mode A11y."""
    eng = _setup_e2e_repo(tmp_path)
    eng.create_flow("Normal Flow", [{"id": "n", "label": "N", "spec_ids": ["S001"]}], [], tracked_roots=[])
    fav = eng.create_flow("Favorite Flow", [{"id": "f", "label": "F", "spec_ids": ["S001"]}], [], tracked_roots=[])
    stale = eng.create_flow("Stale Flow", [{"id": "s", "label": "S", "spec_ids": ["S002"]}], [], tracked_roots=[])
    eng.toggle_favorite_flow(fav.id)

    # Drift S002 so Stale Flow moves to top priority above Favorite Flow
    s2 = eng.get_node("S002")
    eng.update_node("S002", {"title": "Audit Log v2"}, expected_revision=s2.revision)
    overview_order = [item["id"] for item in eng.list_flows(sort_mode="overview")]
    assert overview_order[0] == stale.id
    assert overview_order[1] == fav.id

    snap_before = eng.repo.compute_snapshot()

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)

            await user.open("/")
            await user.should_see("Project Flows", retries=30)
            await user.should_see("Stale Flow")
            await user.should_see("Favorite Flow")
            await user.should_see("Normal Flow")

            await user.open(f"/flows/{stale.id}")
            with user.client:
                for dm in list(user.find(ui.dark_mode).elements):
                    dm.enable()
                for el in user.client.elements.values():
                    cls_str = " ".join(getattr(el, "_classes", []))
                    assert not _FORBIDDEN_CLASS_RE.findall(cls_str)

            await user.open("/settings")
            with user.client:
                for ta in user.find(ui.textarea).elements:
                    if ta.props.get("label") == "Sync flow prompt":
                        ta.set_value("Sync {id} now")
            assert eng.get_ui_preferences().flow_prompt_sync == "Sync {id} now"

    asyncio.run(scenario())
    assert eng.repo.compute_snapshot() == snap_before
