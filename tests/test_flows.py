"""Unit, CLI, clustering, sync drift, versioning, and governance tests for Project Flows (S054)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.flows import (
    FlowDiffStatus,
    FlowEdge,
    FlowEdgeKind,
    FlowNode,
    FlowNodeKind,
    FlowSyncStatus,
    get_flow_schema_info,
)
from groundcontrol.ir.models import EdgeType, NodeKind, NodeStatus, PolicyConfig, PolicyMode
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.flow_clustering import (
    DEFAULT_WEIGHTS,
    ClusteringWeights,
    _ancestor_chain,
    _cluster_label,
    _connected_components,
    _fallback_balanced_halves,
    _scope_similarity,
    _unique_cluster_labels,
    benchmark_weight_profiles,
    build_affinity_graph,
    build_cluster_hierarchy,
    compute_clustering_metrics,
    leiden_cpm_partition,
    render_flow_preview_svg,
)


def _seed_project(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="FlowsDemo", description="Project Flows test repo")
    (tmp_path / "mod_a.py").write_text("def step_a() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "mod_b.py").write_text("def step_b() -> int:\n    return 2\n", encoding="utf-8")
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    eng.create_node(node_id="DOM1", kind=NodeKind.domain, title="Core Domain", scope="demo.core")
    eng.create_node(
        node_id="S1",
        kind=NodeKind.spec,
        title="Ingest Input",
        scope="demo.core.ingest",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.create_node(
        node_id="S2",
        kind=NodeKind.spec,
        title="Validate Input",
        scope="demo.core.ingest",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.create_node(
        node_id="S3",
        kind=NodeKind.spec,
        title="Persist Result",
        scope="demo.core.store",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.create_node(
        node_id="S4",
        kind=NodeKind.spec,
        title="Notify User",
        scope="demo.notify",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.add_edge(source="S1", target="S2", edge_type=EdgeType.depends_on)
    eng.add_edge(source="S2", target="S3", edge_type=EdgeType.depends_on)
    eng.bind_module("S1", "mod_a.py")
    eng.bind_module("S3", "mod_b.py")
    return eng


def _sample_graph() -> tuple[list[dict], list[dict]]:
    nodes = [
        {"id": "n1", "label": "Start Ingest", "kind": "start", "description": "Entry", "spec_ids": ["S1"]},
        {"id": "n2", "label": "Validate Data", "kind": "decision", "description": "Check", "spec_ids": ["S1", "S2"]},
        {"id": "n3", "label": "Save Store", "kind": "store", "description": "DB", "spec_ids": ["S3"]},
        {"id": "n4", "label": "Send Alert", "kind": "io", "description": "Alert", "spec_ids": ["S4"]},
        {"id": "n5", "label": "Complete", "kind": "end", "description": "Done", "spec_ids": ["S4"]},
    ]
    edges = [
        {"id": "e1", "source": "n1", "target": "n2", "kind": "flow", "label": "raw"},
        {"id": "e2", "source": "n2", "target": "n3", "kind": "data", "label": "valid"},
        {"id": "e3", "source": "n3", "target": "n4", "kind": "flow"},
        {"id": "e4", "source": "n4", "target": "n5", "kind": "flow"},
        {"id": "e5", "source": "n2", "target": "n4", "kind": "error", "label": "invalid"},
    ]
    return nodes, edges


def test_flow_ir_schema_storage_and_snapshot_invariance(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    schema = get_flow_schema_info()
    assert schema["kind"] == "flow"
    assert "process" in schema["node_kinds"]
    assert "async" in schema["edge_kinds"]
    assert eng.schema_for("flow")["kind"] == "flow"

    # Empty list & missing flow edge cases
    assert eng.list_flows() == []
    assert eng.repo.get_flow("FLW-9999") is None
    assert eng.repo.delete_flow("FLW-9999") is False

    snap_before = eng.repo.compute_snapshot()
    tok_before = eng.state_token()

    nodes, edges = _sample_graph()
    rec = eng.create_flow("Ingest Pipeline", nodes, edges, description="Demo flow", tracked_roots=["DOM1"])
    assert rec.id == "FLW-0001"
    assert rec.current_version == 1
    assert eng.repo.next_flow_id() == "FLW-0002"
    # Non-digit suffix ignored in next_flow_id
    (eng.repo.spec_dir / "flows" / "FLW-custom.json").write_text("{}", encoding="utf-8")
    assert eng.repo.next_flow_id() == "FLW-0002"
    (eng.repo.spec_dir / "flows" / "FLW-custom.json").unlink()

    # Snapshot invariant, state token changes
    assert eng.repo.compute_snapshot() == snap_before
    assert eng.state_token() != tok_before

    # Favorites & prompt templates are snapshot-invariant
    assert eng.toggle_favorite_flow("FLW-0001") == ["FLW-0001"]
    assert eng.toggle_favorite_flow("FLW-0001") == []
    eng.update_ui_preferences(flow_prompt_sync="Sync {id}: {title}", favorite_flow_ids=["FLW-0001", "FLW-0001"])
    assert eng.get_ui_preferences().favorite_flow_ids == ["FLW-0001"]
    assert eng.repo.compute_snapshot() == snap_before

    # Validation errors
    with pytest.raises(ValueError, match="title"):
        eng.create_flow("   ", nodes, edges)
    with pytest.raises(ValueError, match="at least one node"):
        eng.create_flow("Bad", [], [])
    with pytest.raises(ValueError, match="non-empty"):
        eng.create_flow("Bad", [{"id": " ", "label": "X"}], [])
    with pytest.raises(ValueError, match="Duplicate flow node ID"):
        eng.create_flow("Bad", [{"id": "a", "label": "X"}, {"id": "a", "label": "Y"}], [])
    with pytest.raises(ValueError, match="Duplicate flow edge ID"):
        eng.create_flow(
            "Bad",
            [{"id": "a", "label": "X"}, {"id": "b", "label": "Y"}],
            [{"id": "e1", "source": "a", "target": "b"}, {"id": "e1", "source": "a", "target": "b"}],
        )
    with pytest.raises(ValueError, match="unknown node"):
        eng.create_flow("Bad", [{"id": "a", "label": "X"}], [{"id": "e1", "source": "a", "target": "z"}])
    with pytest.raises(ValueError, match="already exists"):
        eng.create_flow("Dup", nodes, edges, flow_id="FLW-0001")
    with pytest.raises(ValueError, match="not found"):
        eng.get_flow("FLW-9999")
    with pytest.raises(ValueError, match="Version v9"):
        eng.get_flow("FLW-0001", version=9)


def test_clustering_determinism_connectivity_metrics_and_svg(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    nodes_raw, edges_raw = _sample_graph()
    nodes = [FlowNode.model_validate(n) for n in nodes_raw]
    edges = [FlowEdge.model_validate(e) for e in edges_raw]
    spec_nodes = {n.id: n for n in eng.list_nodes()}
    spec_edges = eng.list_edges()

    # Helper edge cases
    assert _scope_similarity("", "a.b") == 0.0
    assert _scope_similarity("a.b", "a.c") == 0.5
    assert _ancestor_chain("S1", {"S1": "DOM1", "DOM1": "S1"}) == ["S1", "DOM1"]
    assert _cluster_label([nodes[0]], spec_nodes, {}) == "Start Ingest"
    # Fallback label without specs
    no_spec_a = FlowNode(id="x1", label="Alpha")
    no_spec_b = FlowNode(id="x2", label="Beta")
    assert _cluster_label([no_spec_a, no_spec_b], {}, {}) == "Alpha (+1)"
    # Scope fallback when specs have no shared parent
    orphan_a = FlowNode(id="o1", label="O1", spec_ids=["S1"])
    orphan_b = FlowNode(id="o2", label="O2", spec_ids=["S2"])
    assert "Ingest" in _cluster_label([orphan_a, orphan_b], spec_nodes, {})

    # Empty & singleton partitions
    assert leiden_cpm_partition([], {}, {}) == []
    assert leiden_cpm_partition(["only"], {}, {}) == [["only"]]
    assert compute_clustering_metrics([], [], {}, [], [])["clusters"] == 0
    assert compute_clustering_metrics([no_spec_a], [], {}, [], [["x1"]])["size_balance"] == 1.0
    assert _connected_components(["a", "b"], {}, {}) == [["a"], ["b"]]

    # Determinism across repeated runs
    h1 = build_cluster_hierarchy(nodes, edges, spec_nodes, spec_edges, weights=DEFAULT_WEIGHTS)
    h2 = build_cluster_hierarchy(nodes, edges, spec_nodes, spec_edges, weights=DEFAULT_WEIGHTS)
    assert h1 == h2
    assert h1["level_count"] >= 2

    # Force single-cluster fallback when no multi-cluster partition occurs
    tiny_h = build_cluster_hierarchy([no_spec_a, no_spec_b], [], {}, [])
    assert tiny_h["level_count"] >= 2

    # Balanced topological fallback (both 2-way and 3-way), project-root skip, and label disambiguation
    eng.create_node(node_id="PRJ_T", kind=NodeKind.project, title="TopProject", scope="demo")
    eng.add_edge(source="PRJ_T", target="DOM1", edge_type=EdgeType.parent_of)
    all_specs = {n.id: n for n in eng.list_nodes()}
    all_spec_edges = eng.list_edges()
    pmap = {e.target: e.source for e in all_spec_edges if e.type == EdgeType.parent_of}
    assert _cluster_label([FlowNode(id="p1", label="A", spec_ids=["S1"]), FlowNode(id="p2", label="B", spec_ids=["S4"])], all_specs, pmap) != "TopProject"
    uniq = _unique_cluster_labels(
        [
            [FlowNode(id="u1", label="Alpha Step", spec_ids=["S1"]), FlowNode(id="u2", label="Beta End", spec_ids=["S2"])],
            [FlowNode(id="u3", label="Alpha Step", spec_ids=["S1"]), FlowNode(id="u4", label="Beta End", spec_ids=["S2"])],
            [FlowNode(id="u5", label="Solo", spec_ids=["S1"])],
            [FlowNode(id="u6", label="Solo", spec_ids=["S1"])],
        ],
        all_specs,
        pmap,
    )
    assert len(uniq) == 4
    four_nodes = [FlowNode(id=f"f{i}", label=f"Step {i}", spec_ids=["S1"]) for i in range(4)]
    four_edges = [FlowEdge(id=f"fe{i}", source=f"f{i}", target=f"f{i + 1}") for i in range(3)]
    assert len(_fallback_balanced_halves(four_nodes, four_edges)) == 2
    eight_nodes = [FlowNode(id=f"g{i}", label=f"Step {i}", spec_ids=["S1"]) for i in range(8)]
    eight_edges = [FlowEdge(id=f"ge{i}", source=f"g{i}", target=f"g{i + 1}") for i in range(7)]
    assert len(_fallback_balanced_halves(eight_nodes, eight_edges)) == 3
    # Trigger fallback inside build_cluster_hierarchy with pure-hierarchy identical-spec nodes
    hub_h = build_cluster_hierarchy(
        four_nodes,
        four_edges,
        all_specs,
        all_spec_edges,
        weights=ClusteringWeights(hierarchy=1.0, spec_relations=0.0, flow_topology=0.0),
    )
    assert len(hub_h["levels"][0]["nodes"]) == 2
    trio_h = build_cluster_hierarchy(four_nodes[:3], four_edges[:2], all_specs, all_spec_edges)
    assert trio_h["level_count"] >= 2

    # Multi-edge aggregation & diff propagation
    aff, f_adj = build_affinity_graph(nodes, edges, spec_nodes, spec_edges)
    part = leiden_cpm_partition([n.id for n in nodes], aff, f_adj, resolution=0.42)
    # Every cluster must be internally connected
    for comp in part:
        assert len(_connected_components(comp, aff, f_adj)) == 1

    bench = benchmark_weight_profiles(nodes, edges, spec_nodes, spec_edges)
    assert len(bench["profiles"]) == 5

    # Theme-adaptive SVG thumbnail (zero hardcoded hex, XML escaping, curved paths & diamond)
    svg = render_flow_preview_svg(
        "<Unsafe & Title>",
        {
            "nodes": [
                {"id": "a", "label": "Alpha", "kind": "start", "sync_status": "out_of_sync"},
                {"id": "d", "label": "Check?", "kind": "decision", "sync_status": "in_sync"},
                {"id": "b", "label": "Beta", "kind": "process", "sync_status": "in_sync"},
            ],
            "edges": [{"source": "a", "target": "d"}, {"source": "d", "target": "b"}],
        },
        is_out_of_sync=True,
    )
    assert "&lt;Unsafe &amp; Title&gt;" in svg
    assert "<path " in svg
    assert "<polygon " in svg
    assert "var(--gc-danger)" in svg
    assert "#" not in svg


def test_sync_drift_detection_version_diffs_and_sorting(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    nodes, edges = _sample_graph()
    eng.create_flow("Flow A", nodes, edges, tracked_roots=["DOM1"])
    eng.create_flow("Flow B", nodes[:2], edges[:1], tracked_roots=[])
    eng.update_ui_preferences(favorite_flow_ids=["FLW-0002"])

    # Clean initial sync
    detail = eng.get_flow("FLW-0001")
    assert detail["sync"]["is_out_of_sync"] is False
    assert detail["sync"]["status"] == FlowSyncStatus.in_sync.value

    # Strip sorting pins favorites left; overview pins out-of-sync first then favorites
    strip_ids = [item["id"] for item in eng.list_flows(sort_mode="strip")]
    assert strip_ids == ["FLW-0002", "FLW-0001"]
    ov_ids = [item["id"] for item in eng.list_flows(sort_mode="overview")]
    assert ov_ids == ["FLW-0002", "FLW-0001"]

    # Mutate S1 (content/revision drift), deprecate S3 (removed), add S5 under DOM1 (added),
    # and add binding/edge change on S2
    s1 = eng.get_node("S1")
    eng.update_node("S1", {"title": "Ingest Input v2"}, expected_revision=s1.revision)
    s3 = eng.get_node("S3")
    eng.update_node("S3", {"status": NodeStatus.deprecated.value}, expected_revision=s3.revision)
    eng.create_node(
        node_id="S5",
        kind=NodeKind.spec,
        title="New Audit Spec",
        scope="demo.core.ingest",
        policy=PolicyConfig(mode=PolicyMode.mutable),
        parent_id="DOM1",
    )
    eng.add_edge(source="S2", target="S4", edge_type=EdgeType.constrains)
    # Trigger binding hash drift by modifying mod_a.py & re-resolving bindings, and status drift on S4
    (tmp_path / "mod_a.py").write_text("def step_a() -> int:\n    return 99\n", encoding="utf-8")
    for b in eng.list_bindings():
        eng.repo.save_binding(eng.bindings.resolve_binding(b))
    s4 = eng.get_node("S4")
    eng.update_node("S4", {"status": NodeStatus.draft.value}, expected_revision=s4.revision)
    # Drop S1 from FLW-0002's baseline fingerprints to cover missing-baseline branch
    stored_f2 = eng.repo.get_flow("FLW-0002")
    stored_f2.versions[0].baseline.spec_fingerprints.pop("S1", None)
    eng.repo.save_flow(stored_f2)
    # Also simulate missing spec in flow v2 reference
    eng.sync_flow(
        "FLW-0002",
        [
            {"id": "n1", "label": "Start Ingest v2", "kind": "start", "spec_ids": ["S1", "MISSING_SPEC"]},
            {"id": "n2", "label": "Validate Data", "kind": "process", "spec_ids": ["S2"]},
            {"id": "n6", "label": "Extra Node", "kind": "end", "spec_ids": ["S5"]},
        ],
        [
            {"id": "e1", "source": "n1", "target": "n2", "kind": "data", "label": "changed"},
            {"id": "e6", "source": "n2", "target": "n6", "kind": "flow"},
        ],
        summary="Synced with S5",
    )

    drifted_f2 = eng.get_flow("FLW-0002", version=1)
    assert drifted_f2["sync"]["spec_diffs"]["S1"] == FlowDiffStatus.added.value
    assert drifted_f2["comparison"] is None
    drifted = eng.get_flow("FLW-0001")
    assert drifted["sync"]["is_out_of_sync"] is True
    assert "S1" in drifted["sync"]["modified_specs"]
    assert any("AST hashes changed" in r for r in drifted["sync"]["drift_reasons"]["S1"])
    assert "S2" in drifted["sync"]["modified_specs"]
    assert "S3" in drifted["sync"]["removed_specs"]
    assert "S4" in drifted["sync"]["modified_specs"]
    assert "S5" in drifted["sync"]["added_specs"]
    assert drifted["spec_cards"]["S5"]["diff_status"] == FlowDiffStatus.added.value

    # Missing spec card handling
    d2 = eng.get_flow("FLW-0002", version=2, compare_to=1)
    assert d2["spec_cards"]["MISSING_SPEC"]["status"] == "missing"
    assert d2["comparison"]["summary"]["nodes_added"] == 1
    assert d2["comparison"]["summary"]["nodes_modified"] == 2
    assert d2["comparison"]["summary"]["edges_added"] == 1
    assert d2["comparison"]["summary"]["edges_modified"] == 1

    # Syncing FLW-0001 brings it back in sync with a new version
    updated_nodes = list(nodes)
    updated_nodes[2] = {**updated_nodes[2], "spec_ids": ["S5"]}
    eng.sync_flow("FLW-0001", updated_nodes, edges, title="Ingest Pipeline v2", description="Updated", summary="Re-synced")
    d1_v2 = eng.get_flow("FLW-0001", version=2, compare_to=1)
    assert d1_v2["title"] == "Ingest Pipeline v2"
    assert d1_v2["sync"]["is_out_of_sync"] is False
    assert d1_v2["comparison"]["summary"]["nodes_modified"] == 1

    # Force diff_status propagation on aggregated meta-edges
    d1_edge_diff = eng.get_flow("FLW-0001", version=2, compare_to=1)
    assert d1_edge_diff["comparison"]["summary"]["edges_added"] == 0
    # Exercise cluster hierarchy with explicit edge diff propagation
    nodes_f = [FlowNode.model_validate(n) for n in nodes]
    edges_f = [FlowEdge.model_validate(e) for e in edges]
    build_cluster_hierarchy(
        nodes_f,
        edges_f,
        {n.id: n for n in eng.list_nodes()},
        eng.list_edges(),
        edge_diffs={"e1": "modified", "e2": "added"},
    )
    # Removed node & edge case in version diff
    eng.sync_flow("FLW-0001", updated_nodes[:2], edges[:1], summary="Trimmed")
    d1_v3 = eng.get_flow("FLW-0001", version=3, compare_to=2)
    assert d1_v3["comparison"]["summary"]["nodes_removed"] == 3
    assert d1_v3["comparison"]["summary"]["edges_removed"] == 4

    # Overview priority now places out-of-sync FLW-0002 before in-sync FLW-0001
    ov_after = [item["id"] for item in eng.list_flows(sort_mode="overview")]
    assert ov_after[0] == "FLW-0002"


def test_asymmetric_delete_proposals_and_cli(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    nodes, edges = _sample_graph()
    flow_file = tmp_path / "flow.json"
    flow_file.write_text(
        json.dumps({"title": "CLI Flow", "nodes": nodes, "edges": edges, "tracked_roots": ["DOM1"]}),
        encoding="utf-8",
    )
    bad_file = tmp_path / "bad.json"
    bad_file.write_text("[]", encoding="utf-8")

    runner = CliRunner()
    # Create via CLI
    res = runner.invoke(app, ["-p", str(tmp_path), "flow", "create", "--file", str(flow_file)])
    assert res.exit_code == 0
    assert json.loads(res.output)["data"]["id"] == "FLW-0001"

    # Invalid create/sync/propose/show/delete/benchmark
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "create", "--file", str(bad_file)]).exit_code == 2
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "sync", "FLW-0001", "--file", str(bad_file)]).exit_code == 2
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "propose", "--file", str(bad_file), "--rationale", "bad"]).exit_code == 2
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "show", "FLW-9999"]).exit_code == 2
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "delete", "FLW-9999", "--rationale", "x"]).exit_code == 2
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "benchmark", "FLW-9999"]).exit_code == 2

    # List, show, sync, benchmark, schema
    assert runner.invoke(app, ["-p", str(tmp_path), "schema", "--kind", "flow"]).exit_code == 0
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", str(tmp_path), "flow", "show", "FLW-0001"]).exit_code == 0
    res_sync = runner.invoke(app, ["-p", str(tmp_path), "flow", "sync", "FLW-0001", "--file", str(flow_file)])
    assert res_sync.exit_code == 0
    assert json.loads(res_sync.output)["data"]["current_version"] == 2
    res_bench = runner.invoke(app, ["-p", str(tmp_path), "flow", "benchmark", "FLW-0001"])
    assert res_bench.exit_code == 0
    assert len(json.loads(res_bench.output)["data"]["profiles"]) == 5

    # Agent propose -> exit code 3, then approve -> creates FLW-0002
    prop_file = tmp_path / "prop.json"
    prop_file.write_text(
        json.dumps({"title": "Proposed Flow", "nodes": nodes[:2], "edges": edges[:1]}),
        encoding="utf-8",
    )
    res_prop = runner.invoke(
        app, ["-p", str(tmp_path), "flow", "propose", "--file", str(prop_file), "--rationale", "New flow"]
    )
    assert res_prop.exit_code == 3
    prop_apr_id = json.loads(res_prop.output)["data"]["approval"]["id"]
    eng.approvals.approve(prop_apr_id)
    assert eng.repo.get_flow("FLW-0002") is not None

    # Agent propose update to existing FLW-0002 -> approve -> bumps to v2
    res_prop_upd = runner.invoke(
        app,
        ["-p", str(tmp_path), "flow", "propose", "--id", "FLW-0002", "--file", str(prop_file), "--rationale", "Update"],
    )
    assert res_prop_upd.exit_code == 3
    eng.approvals.approve(json.loads(res_prop_upd.output)["data"]["approval"]["id"])
    assert eng.repo.get_flow("FLW-0002").current_version == 2

    # Agent delete -> exit code 3, flow preserved until approved
    res_del = runner.invoke(app, ["-p", str(tmp_path), "flow", "delete", "FLW-0002", "--rationale", "Cleanup"])
    assert res_del.exit_code == 3
    assert eng.repo.get_flow("FLW-0002") is not None
    del_apr_id = json.loads(res_del.output)["data"]["approval"]["id"]
    eng.approvals.approve(del_apr_id)
    assert eng.repo.get_flow("FLW-0002") is None

    # Human delete executes immediately
    human_res = eng.delete_flow("FLW-0001", actor="human")
    assert human_res["deleted"] is True
    assert eng.repo.get_flow("FLW-0001") is None

    # Ensure enum values usable cleanly
    assert FlowNodeKind.store.value == "store"
    assert FlowEdgeKind.async_msg.value == "async"


def _sync_changed_flow(eng: GroundControlEngine) -> None:
    """Create FLW-0001 with changed, added, removed, rerouted and relabeled elements in v2."""
    nodes, edges = _sample_graph()
    eng.create_flow("Ingest Pipeline", nodes, edges, tracked_roots=["DOM1"])
    now_nodes = [
        nodes[0],
        {**nodes[1], "label": "Check Data", "spec_ids": ["S2", "S3"]},
        {**nodes[2], "symbol_refs": ["mod_b.save"]},
        nodes[4],
        {"id": "n6", "label": "Audit", "kind": "process", "description": "Trace", "spec_ids": ["S4"]},
    ]
    now_edges = [
        {**edges[0], "label": "input"},
        edges[1],
        {**edges[2], "target": "n6"},
        {"id": "e6", "source": "n6", "target": "n5", "kind": "flow"},
    ]
    eng.sync_flow("FLW-0001", now_nodes, now_edges, summary="Changed")


def test_comparison_keeps_both_sides_of_every_change(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    _sync_changed_flow(eng)
    comparison = eng.get_flow("FLW-0001", compare_to=1)["comparison"]

    assert (comparison["before_version"], comparison["now_version"]) == (1, 2)
    assert comparison["summary"] == {
        "nodes_added": 1,
        "nodes_modified": 2,
        "nodes_removed": 1,
        "edges_added": 1,
        "edges_modified": 2,
        "edges_removed": 2,
        "has_structural_changes": True,
    }
    leaf = comparison["hierarchy"]["levels"][-1]
    nodes = {n["id"]: n for n in leaf["nodes"]}
    assert {nid: n["presence"] for nid, n in nodes.items()} == {
        "n1": "both", "n2": "both", "n3": "both", "n4": "before", "n5": "both", "n6": "now",
    }
    pair = nodes["n2"]
    assert pair["before_box"]["label"] == "Validate Data"
    assert pair["now_box"]["label"] == "Check Data"
    assert pair["before_box"]["width"] == pair["now_box"]["width"] < pair["width"]
    assert pair["before_box"]["height"] + pair["now_box"]["height"] < pair["height"]
    assert {s["id"]: s["diff_status"] for s in pair["before_box"]["specs"]} == {"S1": "removed", "S2": "unchanged"}
    assert {s["id"]: s["diff_status"] for s in pair["now_box"]["specs"]} == {"S2": "unchanged", "S3": "added"}
    assert "before_box" not in nodes["n1"]

    # The previous route of e3 stays next to the current one, and relabeled edges keep both labels.
    routes = {(e["source"], e["target"], e["presence"]): e["label"] for e in leaf["edges"]}
    assert ("n3", "n4", "before") in routes and ("n3", "n6", "now") in routes
    assert routes["n1", "n2", "before"] == "raw" and routes["n1", "n2", "now"] == "input"
    assert routes["n2", "n3", "both"] == "valid"

    changes = {(c["kind"], c["id"]): c for c in comparison["changes"]}
    assert set(changes) == {
        ("node", "n2"), ("node", "n3"), ("node", "n4"), ("node", "n6"),
        ("edge", "e1"), ("edge", "e3"), ("edge", "e4"), ("edge", "e5"), ("edge", "e6"),
    }
    assert changes["node", "n3"]["fields"] == [{"name": "Code symbols", "before": "", "now": "mod_b.save"}]
    assert changes["edge", "e3"]["fields"] == [
        {"name": "Route", "before": "Save Store → Send Alert", "now": "Save Store → Audit"}
    ]
    assert changes["edge", "e3"]["node_ids"] == ["n3", "n4", "n6"]
    assert changes["node", "n4"]["title"] == "Send Alert"


def test_comparison_is_symmetric_and_visible_at_every_level(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    _sync_changed_flow(eng)
    detail = eng.get_flow("FLW-0001", version=1, compare_to=2)
    comparison = detail["comparison"]
    assert detail["selected_version"] == 1
    assert comparison == eng.get_flow("FLW-0001", version=2, compare_to=1)["comparison"]

    clusters = []
    for level in comparison["hierarchy"]["levels"]:
        members = [m for n in level["nodes"] for m in n["member_ids"]]
        assert sorted(members) == ["n1", "n2", "n3", "n4", "n5", "n6"]
        clusters += [n for n in level["nodes"] if n["is_cluster"]]
    assert clusters
    for cluster in clusters:
        expected = [comparison["node_diffs"][m] for m in cluster["member_ids"]]
        assert cluster["diff_counts"] == {s: expected.count(s) for s in ("added", "modified", "removed")}


def test_comparison_accepts_any_other_version_and_rejects_invalid_ones(tmp_path: Path) -> None:
    eng = _seed_project(tmp_path)
    _sync_changed_flow(eng)
    nodes, edges = _sample_graph()
    eng.sync_flow("FLW-0001", nodes, edges, summary="Reverted")
    unchanged = eng.get_flow("FLW-0001", version=3, compare_to=1)["comparison"]
    assert unchanged["summary"]["has_structural_changes"] is False
    assert unchanged["changes"] == []
    assert eng.get_flow("FLW-0001", version=3, compare_to=2)["comparison"]["changes"]
    with pytest.raises(ValueError, match="cannot be compared with itself"):
        eng.get_flow("FLW-0001", version=3, compare_to=3)
    with pytest.raises(ValueError, match="Version v9 not found"):
        eng.get_flow("FLW-0001", compare_to=9)

    runner = CliRunner()
    base = ["--project", str(tmp_path), "flow", "show", "FLW-0001", "--compare-to"]
    shown = runner.invoke(app, [*base, "1"])
    assert shown.exit_code == 0
    assert json.loads(shown.stdout)["data"]["comparison"]["before_version"] == 1
    assert runner.invoke(app, [*base, "3"]).exit_code == 2


def test_comparison_views_and_favorite_split_match_lean_model(tmp_path: Path) -> None:
    """THM065 and THM066: views recover both versions, and favorites split the list exactly."""
    eng = _seed_project(tmp_path)
    _sync_changed_flow(eng)
    record = eng.flows.get_flow("FLW-0001")
    leaf = eng.get_flow("FLW-0001", compare_to=1)["comparison"]["hierarchy"]["levels"][-1]
    for version, hidden in zip(record.versions, ("now", "before"), strict=True):
        assert {n["id"] for n in leaf["nodes"] if n["presence"] != hidden} == {n.id for n in version.nodes}
        assert sorted((e["source"], e["target"], e["label"]) for e in leaf["edges"] if e["presence"] != hidden) == sorted(
            (e.source, e.target, e.label) for e in version.edges
        )

    nodes, edges = _sample_graph()
    eng.create_flow("Second", nodes, edges)
    eng.toggle_favorite_flow("FLW-0002")
    flows = eng.list_flows(sort_mode="strip")
    assert [f["id"] for f in flows if f["is_favorite"]] == ["FLW-0002"]
    assert [f["id"] for f in flows if not f["is_favorite"]] == ["FLW-0001"]


def test_flow_feed_grows_in_batches_and_matches_lean_model(tmp_path: Path) -> None:
    """THM070: growth keeps priority order and loaded flows, adds one batch, and never duplicates."""
    eng = _seed_project(tmp_path)
    assert eng.flow_feed() == {"favorites": [], "rows": [], "total": 0}
    nodes, edges = _sample_graph()
    for index in range(1, 8):
        eng.create_flow(f"Flow {index}", nodes, edges)
    favorites = ["FLW-0002"]
    ordered = [f"FLW-000{n}" for n in (1, 3, 4, 5, 6, 7)]

    def feed(loaded=(), **options):
        return eng.flows.flow_feed(favorites, sort_mode="strip", loaded_ids=loaded, limit=2, **options)

    first = feed()
    assert [f["id"] for f in first["rows"]] == ordered[:2]
    assert first["total"] == 6
    assert [f["id"] for f in first["favorites"]] == favorites
    assert first["favorites"][0]["preview_svg"] and not first["rows"][0]["preview_svg"]

    shown = [f["id"] for f in first["rows"]]
    for expected in (4, 6, 6):
        shown = [f["id"] for f in feed(shown, append=True)["rows"]]
        assert shown == ordered[:expected]
    # A refresh keeps loaded flows, drops unknown ones and always shows the first batch.
    assert [f["id"] for f in feed(["FLW-0006", "FLW-0099"])["rows"]] == [*ordered[:2], "FLW-0006"]
    # Overview mode keeps favorites inside the same table.
    overview = eng.flows.flow_feed(favorites, limit=2)
    assert [f["id"] for f in overview["rows"]] == ["FLW-0002", "FLW-0001"]
    assert overview["favorites"] == [] and overview["total"] == 7
