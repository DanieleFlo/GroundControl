"""S023 checks: any number of levels, roles that match the tree, and advice that never blocks."""

from __future__ import annotations

import asyncio

import pytest
from nicegui.testing import user_simulation

import groundcontrol.dashboard.app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import EdgeType, NodeKind
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.levels import levels


@pytest.fixture
def chain(tmp_path):
    """Seven specifications, one below the other. Only the last has code."""
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Chain")
    (tmp_path / "shop.py").write_text("def pay_back():\n    pass\n\n\ndef other():\n    pass\n", encoding="utf-8")
    for n in range(7):
        engine.create_node(
            node_id=f"S10{n}", kind=NodeKind.spec, title=f"Level {n}", parent_id=f"S10{n - 1}" if n else None,
            payload={"intent": f"Behavior {n}"},
        )
    engine.bindings.register_binding("S106", "shop.py", "pay_back")
    return engine


def grounding(engine):
    return engine.graph.compute_grounding_report()["nodes"]


def test_seven_levels_are_grounded_and_numbered(chain):
    found = grounding(chain)
    assert [found[f"S10{n}"]["level"] for n in range(7)] == list(range(7))
    assert all(found[f"S10{n}"]["grounded"] for n in range(7))
    assert [found[f"S10{n}"]["role"] for n in range(7)] == ["branch"] * 6 + ["leaf"]
    tree = chain.tree()
    assert tree["spec_grounding"]["highest_level"] == 6 and tree["roots"][0]["grounding"]["level"] == 0


def test_code_of_its_own_does_not_make_a_leaf(chain):
    before = chain.graph.compute_grounding_report()["spec_grounding"]["grounding_pct"]
    chain.bindings.register_binding("S103", "shop.py", "other")
    report = chain.graph.compute_grounding_report()
    assert report["nodes"]["S103"]["role"] == "branch" and report["nodes"]["S103"]["binding_count"] == 1
    assert report["spec_grounding"]["leaf_specs"] == 1
    assert report["spec_grounding"]["grounding_pct"] == before == 100.0


def test_a_refinement_is_one_level_below_everything_above_it(chain):
    chain.create_node(node_id="S200", kind=NodeKind.spec, title="Detail", parent_id="S100")
    chain.add_edge(source="S200", target="S106", edge_type=EdgeType.refines)
    found = grounding(chain)
    assert found["S200"]["level"] == 7 and found["S106"]["role"] == "branch"


def test_a_cycle_ends():
    assert levels({"A": {"B"}, "B": {"C"}, "C": {"B"}}) == {"A": 0, "B": 1, "C": 0}


def test_high_specifications_that_name_code_get_an_advice(chain):
    for sid in ("S102", "S106"):
        chain.update_node(sid, {"payload": {"intent": "Call pay_back in shop.py; keep the other status."}})
    advice = [d for d in chain.inspect()["diagnostics"] if d["code"] == "W509"]
    assert [d["entity_refs"] for d in advice] == [["S102"]]
    assert advice[0]["severity"] == "info" and "pay_back, shop.py" in advice[0]["message"]

    async def scenario():
        async with user_simulation() as user:
            configure_context(chain.project_root, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/specs/S102")
            await user.should_see("Level 2 • 0 code bindings of its own", retries=50)
            await user.should_see("names code (pay_back, shop.py)")

    asyncio.run(scenario())
