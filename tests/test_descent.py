"""From a specification in a flow to its code, one step at a time (S085)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from groundcontrol.dashboard.pages import flows as flows_page
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import BindingStatus, EdgeType, NodeKind, NodeStatus
from groundcontrol.services.engine import GroundControlEngine


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Descent")
    (tmp_path / "src/shop").mkdir(parents=True)
    (tmp_path / "src/shop/cart.py").write_text("LIMIT = 3\n\n\ndef add():\n    return LIMIT\n\n\ndef empty():\n    return 0\n", "utf-8")
    (tmp_path / "src/shop/style.css").write_text(".cart { color: red; }\n", encoding="utf-8")
    for spec_id, title in (("S001", "Cart"), ("S002", "Limit"), ("S003", "Rules"), ("S004", "Checkout"), ("S005", "Old")):
        engine.create_node(node_id=spec_id, kind=NodeKind.spec, title=title, payload={"intent": f"{title}."})
    engine.create_node(node_id="THM001", kind=NodeKind.theorem, title="Proof")
    for source, target, kind in (
        ("S001", "S002", EdgeType.parent_of), ("S001", "S005", EdgeType.parent_of), ("S003", "S001", EdgeType.refines),
        ("S001", "S004", EdgeType.depends_on), ("THM001", "S001", EdgeType.formalizes),
    ):
        engine.add_edge(source=source, target=target, edge_type=kind)
    old = engine.repo.get_node("S005")
    engine.repo.save_node(old.model_copy(update={"status": NodeStatus.deprecated}))
    for spec_id, path, symbol in (
        ("S001", "src/shop/cart.py", "shop.cart.empty"), ("S001", "src/shop/cart.py", "shop.cart.add"),
        ("S001", "src/shop/cart.py", "shop.cart:values"), ("S001", "src/shop/style.css", "src/shop/style.css"),
        ("S002", "src/shop/cart.py", "shop.cart.add"),
    ):
        engine.bindings.register_binding(spec_id, path, symbol)
    return engine


def test_a_step_holds_parts_refinements_and_code_but_no_dependency(engine) -> None:
    step = engine.descent.step("S001")
    assert (step["title"], step["intent"], step["proofs"]) == ("Cart", "Cart.", 1)
    assert step["specs"] == [
        {"id": "S002", "title": "Limit", "part": True, "count": 1},
        {"id": "S003", "title": "Rules", "part": False, "count": 0},
    ]
    assert [(file["path"], [link["name"] for link in file["links"]]) for file in step["files"]] == [
        ("src/shop/cart.py", ["Module values", "add", "empty"]), ("src/shop/style.css", ["Whole file"]),
    ]
    assert engine.descent.step("S003")["specs"] == []


def test_removed_specifications_and_proofs_are_not_steps(engine) -> None:
    assert engine.descent.step("S404") == {"id": "S404", "exists": False}
    assert engine.descent.step("THM001")["exists"] is False
    # An old flow can still name a specification that is no longer in use.
    assert engine.descent.step("S005")["status"] == "deprecated"


def test_a_cycle_does_not_stop_a_step(engine) -> None:
    engine.repo.save_edge(engine.repo.list_edges()[0].model_copy(update={"id": "E900", "source": "S002", "target": "S001"}))
    assert "S001" in [spec["id"] for spec in engine.descent.step("S002")["specs"]]


def test_the_source_of_a_link_or_the_reason_without_it(engine) -> None:
    [add] = [b for b in engine.repo.list_bindings() if b.spec_id == "S002"]
    assert "   5 |     return LIMIT" in engine.descent.source(add.id)["content"]
    assert engine.descent.source("B999") == {"ok": False, "error": "This link no longer exists."}
    engine.repo.save_binding(add.model_copy(update={"status": BindingStatus.missing}))
    assert engine.descent.source(add.id) == {"ok": False, "error": "The linked code was not found in src/shop/cart.py."}
    assert engine.descent.step("S002")["files"][0]["links"][0]["found"] is False
    engine.repo.save_binding(add.model_copy(update={"path": ".env"}))
    assert engine.descent.source(add.id)["ok"] is False


def test_the_page_reads_steps_also_in_read_only_mode(engine) -> None:
    configure_context(engine.project_root, read_only=True)
    [link] = [b for b in engine.repo.list_bindings() if b.spec_id == "S002"]
    assert flows_page._request({"action": "below", "id": "S001"}, flows_page._TOKEN)["title"] == "Cart"
    assert flows_page._request({"action": "source", "id": link.id}, flows_page._TOKEN)["ok"]
    with pytest.raises(HTTPException):
        flows_page._request({"action": "below", "id": "S001"}, "wrong")
