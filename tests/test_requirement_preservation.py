"""Regression cases for requirement loss, binding contention and portable evidence."""

import json
from pathlib import Path

import pytest

from groundcontrol.ir.models import NodeKind
from groundcontrol.services.approval_review import review_request
from groundcontrol.services.engine import GroundControlEngine


def test_replay_dashboard_migration(tmp_path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Demo")
    original = json.loads(
        (Path(__file__).parents[1] / ".spec/nodes/S007.json").read_text(encoding="utf8")
    )
    versions = {entry["revision"]: entry["payload"] for entry in original["history"]}
    engine.create_node(node_id="S007", kind=NodeKind.spec, title="Dashboard", payload=versions[6])
    patch = {"payload": versions[7], "replace_payload": True}
    preview = engine.update_node("S007", patch, dry_run=True)
    assert preview["requires_approval"]
    review = preview["diff"]["entries"][0]["after"]["requirement_review"]
    assert any("Title (ID)" in str(r["clause"]) and not r["destination_ids"] for r in review)
    with pytest.raises(ValueError, match="rationale"):
        engine.update_node("S007", patch)
    proposal = engine.update_node("S007", patch, rationale="Review missing behavior")
    assert proposal["status"] == "pending_approval"
    assert engine.get_node("S007").revision == 1
    request = engine.repo.get_approval(proposal["approval_id"])
    assert request.rationale == "Review missing behavior"
    assert "tests still cover" in " ".join(review_request(request).warnings)
    engine.approvals.approve(request.id, decided_by="human")
    assert engine.get_node("S007").revision == 2

    updated = dict(versions[7])
    updated["requirements"] = updated["requirements"][1:]
    operations = [{"op": "node.update", "id": "S007", "patch": {"payload": updated}}]
    assert engine.apply_batch(operations, dry_run=True)["requires_approval"]
    with pytest.raises(ValueError, match="rationale"):
        engine.apply_batch(operations)
    assert (
        engine.apply_batch(operations, rationale="Retire a clause")["status"] == "pending_approval"
    )
    assert engine.get_node("S007").revision == 2


def test_portable_snapshot_and_binding_writes(tmp_path, monkeypatch):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Portable")
    eng.create_node(node_id="S001", kind=NodeKind.spec, title="Order")
    code = tmp_path / "order.py"
    lean = tmp_path / "formal/Order.lean"
    lean.parent.mkdir(exist_ok=True)
    code.write_bytes(b"def order(): return 1\n")
    lean.write_bytes(b"def order := 1\n")
    eng.bindings.register_binding("S001", "order.py", "order")
    test = tmp_path / "test_order.py"
    test.write_bytes(b"def test_order(): pass\n")
    eng.inspect()
    snapshot = eng.repo.compute_snapshot()
    digest = eng.repo.verification_digest()
    for path in (code, lean, test):
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert eng.repo.compute_snapshot() == snapshot
    assert eng.repo.verification_digest() == digest
    writes = []
    monkeypatch.setattr(eng.repo, "save_binding", writes.append)
    eng.inspect()
    assert not writes
    code.write_bytes(b"def order(): return 2\n")
    assert eng.repo.compute_snapshot() != snapshot
    eng.inspect()
    assert len(writes) == 1


@pytest.mark.parametrize("winerror,failures,attempts", [(32, 1, 2), (5, 9, 6), (13, 1, 1)])
def test_retry_windows_contention(tmp_path, monkeypatch, winerror, failures, attempts):
    import os

    repo = GroundControlEngine(tmp_path).repo
    target = tmp_path / "sample.json"
    replace = os.replace
    calls = []

    def busy(src, dst):
        calls.append(dst)
        if len(calls) <= failures:
            exc = PermissionError("locked")
            exc.winerror = winerror
            raise exc
        replace(src, dst)

    monkeypatch.setattr(os, "replace", busy)
    if failures >= attempts:
        with pytest.raises(PermissionError):
            repo._atomic_write_text(target, "new")
    else:
        repo._atomic_write_text(target, "new")
        assert target.read_text() == "new"
    assert len(calls) == attempts
    assert not list(tmp_path.glob(".tmp_*"))
