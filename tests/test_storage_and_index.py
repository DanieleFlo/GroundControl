"""Comprehensive tests for SpecRepository, canonical serialization, and SearchIndex."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from groundcontrol.ir.models import (
    BindingRecord,
    EdgeType,
    InstructionRecord,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
    SpecEdge,
    SpecNode,
    TaskRecord,
    WorkflowDefinition,
)
from groundcontrol.storage.repository import SpecRepository


def test_repository_uninitialized_and_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = SpecRepository(tmp_path)
    assert repo.is_initialized is False
    assert repo.has_fts_index() is False
    assert repo.has_vector_index() is False
    assert repo.rebuild_index() == 0
    assert repo.compute_state_token() == "uninitialized"
    assert repo.list_nodes() == []
    assert repo.delete_node("MISSING") is False
    assert repo.delete_edge("MISSING") is False
    assert repo.delete_binding("MISSING") is False
    assert repo.get_edge("MISSING") is None
    assert repo.has_lakefile() is False
    assert repo.read_lean_toolchain() == "Not configured"
    assert repo.list_formal_files() == []
    assert repo.resolve_project_path("../../outside") is None

    # Formal root outside project root
    cfg = repo.load_config()
    cfg.formal_dir = "../../outside"
    repo.save_config(cfg)
    assert repo.has_lakefile() is False
    assert repo.read_lean_toolchain() == "Not configured"
    assert repo.list_formal_files() == []

    # Formal files inside project root
    cfg.formal_dir = "formal"
    repo.save_config(cfg)
    formal_dir = tmp_path / "formal"
    formal_dir.mkdir()
    (formal_dir / "lakefile.toml").write_text('name = "Demo"\n', encoding="utf-8")
    (formal_dir / "lean-toolchain").write_text("leanprover/lean4:v4.14.0\n", encoding="utf-8")
    (formal_dir / "Main.lean").write_text("def x := 1\n", encoding="utf-8")
    assert repo.has_lakefile() is True
    assert repo.read_lean_toolchain() == "leanprover/lean4:v4.14.0"
    assert len(repo.list_formal_files()) == 1

    # Save and delete edge/binding + compute_snapshot with formal & bound source
    src_file = tmp_path / "mod.py"
    src_file.write_text("def f():\n    return 1\n", encoding="utf-8")
    node = SpecNode(id="S001", kind=NodeKind.spec, title="T")
    repo.save_node(node)
    edge = SpecEdge(id="E001", source="S001", target="S001", type=EdgeType.depends_on)
    repo.save_edge(edge)
    assert repo.get_edge("E001") is not None
    binding = BindingRecord(id="B001", spec_id="S001", path="mod.py", qualified_name="mod.f")
    repo.save_binding(binding)
    snap1 = repo.compute_snapshot()
    assert len(snap1) == 12
    assert repo.compute_state_token() != "uninitialized"
    assert repo.delete_edge("E001") is True
    assert repo.delete_binding("B001") is True
    assert repo.delete_node("S001") is True

    # Snapshot & state token skip missing collection subdirs cleanly
    (repo.spec_dir / "workflows").rmdir()
    assert len(repo.compute_snapshot()) == 12
    assert len(repo.compute_state_token()) == 16

    # Non-numeric filename ignored by _next_id
    (repo.spec_dir / "nodes" / "Sabc.json").write_text("{}", encoding="utf-8")
    assert repo.next_node_id("S") == "S001"
    (repo.spec_dir / "nodes" / "Sabc.json").unlink()

    # Atomic write error cleans up temp file
    def boom(*_args, **_kwargs) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError, match="disk full"):
        repo.save_node(node)


def test_search_index_all_filters_and_fts_fallback(tmp_path: Path) -> None:
    repo = SpecRepository(tmp_path)
    repo.ensure_dirs()
    repo.save_config(repo.load_config())
    repo.save_node(
        SpecNode(
            id="S001",
            kind=NodeKind.contract,
            title="Transfer Funds",
            scope="wallet.transfer",
            status=NodeStatus.active,
            policy=PolicyConfig(mode=PolicyMode.approval_required),
            payload={"intent": "Move balance safely"},
        )
    )
    repo.save_instruction(
        InstructionRecord(
            id="I001",
            category="coding_convention",
            scope={"language": "python"},
            instruction="Use exact integer units",
        )
    )
    repo.save_workflow(WorkflowDefinition(id="wf1", title="Main Flow"))
    repo.save_task(TaskRecord(id="T001", goal="Build transfer", workflow_id="wf1", stage="guidance"))

    count = repo.rebuild_index()
    assert count == 4

    # Structured empty-query filters
    hits = repo.index.search(
        "",
        kind="contract",
        scope="wallet",
        status="active",
        policy="approval_required",
        entity_type="node",
    )
    assert len(hits) == 1 and hits[0]["id"] == "S001"

    # FTS5 query with all filters
    fts_hits = repo.index.search(
        "Transfer",
        kind="contract",
        scope="wallet",
        status="active",
        policy="approval_required",
        entity_type="node",
    )
    assert len(fts_hits) == 1 and fts_hits[0]["match_engine"] == "fts5"

    # Exact ID match filtered out when filter mismatches
    assert repo.index.search("S001", kind="invariant") == []
    assert repo.index.search("S001", scope="other") == []
    assert repo.index.search("S001", status="draft") == []
    assert repo.index.search("S001", policy="mutable") == []
    assert repo.index.search("S001", entity_type="task") == []

    # Punctuation-only query -> no tokens, exact miss
    assert repo.index.search('""') == []

    # Force FTS OperationalError to exercise LIKE substring fallback
    with repo.index._session() as conn:
        conn.execute("DROP TABLE entities_fts")
    fallback = repo.index.search("Transfer")
    assert len(fallback) == 2 and all(item["match_engine"] == "substring" for item in fallback)
