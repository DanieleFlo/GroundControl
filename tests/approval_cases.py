"""A project whose approval queue holds one complex request of every kind (TD-0046)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

from groundcontrol.ir.models import (
    EdgeType,
    ExclusionKind,
    NeighborAnswer,
    NeighborVerdict,
    NodeKind,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.services.engine import GroundControlEngine

BATCH_SIZE = 22
DEPENDENTS = 120


class ApprovalCase(NamedTuple):
    """One pending request, with texts that a reader must find on its page without raw JSON."""

    approval_id: str
    answers: tuple[str, ...]


def _requirement(key: str, statement: str, pattern: str = "ubiquitous") -> dict[str, str]:
    return {"id": key, "pattern": pattern, "statement": statement}


def _scenario(name: str, then: str) -> dict[str, Any]:
    return {"name": name, "given": "a stored invoice", "when": "the export runs", "then": then, "and_also": []}


def _contract_payload() -> dict[str, Any]:
    return {
        "spec_schema": "sdd-v1",
        "intent": "Export invoices without losing a line.",
        "inputs": ["invoice_id: str"],
        "outputs": ["CSV file"],
        "preconditions": ["The invoice exists."],
        "postconditions": ["The file holds every line of the invoice.", "The export is logged."],
        "requirements": [
            _requirement("REQ-01", "The system SHALL export every line of the invoice."),
            _requirement("REQ-02", "The system SHALL write amounts with two decimals."),
            _requirement("REQ-03", "The system SHALL keep exported files for 30 days."),
        ],
        "scenarios": [_scenario("Export an invoice", "the file holds every line")],
    }


def _long_payload() -> dict[str, Any]:
    return {
        "spec_schema": "sdd-v1",
        "intent": "Describe the whole billing journey.",
        "requirements": [
            _requirement(f"R{n:02}", f"The system SHALL complete billing step {n} before step {n + 1} starts.")
            for n in range(1, 31)
        ],
        "scenarios": [_scenario(f"Billing step {n}", f"step {n} is complete") for n in range(1, 11)],
    }


def search_by_words(engine: GroundControlEngine) -> None:
    """Leave the local model alone: its process is shared, and it would index every temporary project (S080)."""
    config = engine.get_config()
    config.embedding.enabled = False
    engine.repo.save_config(config)


def seed_project(root: Path, *, dependents: int = DEPENDENTS) -> GroundControlEngine:
    """Create the protected and dependent entities that the requests are about."""
    engine = GroundControlEngine(root)
    engine.init_project(project_name="Approval bench", write_docs=False, write_skills=False)
    search_by_words(engine)
    (root / "billing.py").write_text("def export(invoice_id):\n    return invoice_id\n", encoding="utf-8")
    protected = PolicyConfig(mode=PolicyMode.approval_required, reason="Billing rules")
    engine.create_node(node_id="PRJ001", kind=NodeKind.project, title="Billing")
    engine.create_node(
        node_id="S001", kind=NodeKind.contract, title="Export invoices", scope="billing.export",
        parent_id="PRJ001", policy=protected, payload=_contract_payload(),
    )
    engine.create_node(
        node_id="S002", kind=NodeKind.spec, title="Billing journey", parent_id="PRJ001", payload=_long_payload(),
        policy=protected,
    )
    engine.create_node(
        node_id="THM001", kind=NodeKind.theorem, title="Totals never lose a cent", policy=protected,
        payload={"statement": "The total equals the sum of the lines.", "lean_theorem": "total_eq_sum"},
    )
    engine.create_node(
        node_id="DOM001", kind=NodeKind.domain, title="Protected billing area",
        policy=PolicyConfig(mode=PolicyMode.immutable, reason="Audited area"),
    )
    engine.create_node(node_id="S003", kind=NodeKind.spec, title="Refund rules", parent_id="DOM001")
    for number in range(BATCH_SIZE):
        engine.create_node(
            node_id=f"S1{number:02}", kind=NodeKind.spec, title=f"Report column {number}", policy=protected,
            payload={
                "spec_schema": "sdd-v1", "intent": f"Show column {number}.",
                "requirements": [_requirement("R01", f"The report SHALL show column {number}.")],
                "scenarios": [_scenario("Open the report", f"column {number} is visible")],
            },
        )
    for number in range(dependents):
        node_id = f"S5{number:03}"
        engine.create_node(node_id=node_id, kind=NodeKind.spec, title=f"Consumer {number}")
        engine.add_edge(source=node_id, target="S001", edge_type=EdgeType.depends_on)
    return engine


def _update_contract(engine: GroundControlEngine) -> dict[str, Any]:
    payload = _contract_payload()
    payload["requirements"] = [
        payload["requirements"][0],
        _requirement("REQ-02", "The system SHALL write amounts with four decimals."),
        *(_requirement(f"REQ-{n:02}", f"The system SHALL write export column {n}.") for n in range(4, 10)),
    ]
    payload["postconditions"] = ["The file holds every line of the invoice."]
    payload["scenarios"].append(_scenario("Export twice", "both files are equal"))
    return engine.update_node("S001", {"payload": payload}, rationale="Accounting needs four decimals.")


def _update_long_spec(engine: GroundControlEngine) -> dict[str, Any]:
    payload = _long_payload()
    payload["requirements"][16]["statement"] = "The system SHALL complete billing step 17 in any order."
    return engine.update_node("S002", {"payload": payload}, rationale="Step 17 is independent.")


def _update_batch(engine: GroundControlEngine) -> dict[str, Any]:
    operations: list[dict[str, Any]] = []
    for number in range(BATCH_SIZE):
        node = engine.get_node(f"S1{number:02}")
        assert node is not None
        requirements = [_requirement("R01", f"The report SHALL show column {number}.")]
        if number == 13:
            requirements = [_requirement("R01", "The report SHALL hide column 13.")]
        operations.append({
            "op": "node.update", "id": node.id, "expected_revision": node.revision,
            "patch": {"payload": {**node.payload, "intent": f"Show column {number} to managers.",
                                  "requirements": requirements}},
        })
    return engine.apply_batch(operations, rationale="Managers read these reports.")


def _relax_policy(engine: GroundControlEngine) -> dict[str, Any]:
    return engine.update_node("S100", {"policy": {"mode": "mutable"}}, rationale="Edit this column faster.")


def _go_stale(engine: GroundControlEngine) -> dict[str, Any]:
    result = engine.update_node("S101", {"title": "Report column one"}, rationale="Clearer name.")
    engine.update_node("S101", {"scope": "billing.reports"}, bypass_approval=True)
    return result


def _suggest(engine: GroundControlEngine) -> dict[str, Any]:
    return engine.submit_suggestion(
        title="Warn before a large export", problem="A large export blocks the queue for minutes.",
        proposal="Show a warning above 10,000 lines.", category="dx", request_approval=True,
    )


def _remove_edge(engine: GroundControlEngine) -> dict[str, Any]:
    edge = next(e for e in engine.list_edges() if e.source == "DOM001" and e.target == "S003")
    return engine.remove_edge(edge.id, rationale="Refunds move to another area.")


def _remove_binding(engine: GroundControlEngine) -> dict[str, Any]:
    binding = engine.bindings.register_binding("S001", "billing.py", "billing.export")
    return engine.remove_binding(binding.id, reason="The function moves to another module.")


def _pass_workflow_gate(engine: GroundControlEngine) -> dict[str, Any]:
    task = engine.workflows.start_task("feature", "Add the export button")
    return engine.workflows.transition(task.id, to_stage="specification", reason="Ready.", require_human_gate=True)


def _update_instruction(engine: GroundControlEngine) -> dict[str, Any]:
    instruction = engine.create_instruction(
        category="testing_rule", instruction="Test every export.", policy=PolicyMode.approval_required,
    )
    return engine.instructions.update_instruction(
        instruction.id, {"instruction": "Test every export twice."}, rationale="Exports were flaky.",
    )


def _add_exclusion(engine: GroundControlEngine) -> dict[str, Any]:
    return engine.add_exclusion(kind=ExclusionKind.path_glob, pattern="vendor/**", reason="Third-party code.")


def _active_rule(engine: GroundControlEngine, pattern: str) -> str:
    added = engine.add_exclusion(
        kind=ExclusionKind.path_glob, pattern=pattern, reason="Generated.", bypass_approval=True,
    )
    return added["rule"]["id"]


def _toggle_exclusion(engine: GroundControlEngine) -> dict[str, Any]:
    rule_id = _active_rule(engine, "build/**")
    return engine.toggle_exclusion(rule_id, enabled=False)


def _remove_exclusion(engine: GroundControlEngine) -> dict[str, Any]:
    rule_id = _active_rule(engine, "cache/**")
    return engine.remove_exclusion(rule_id)


def _propose_flow(engine: GroundControlEngine) -> dict[str, Any]:
    request = engine.propose_flow(
        title="Export journey", nodes=[{"id": "a", "label": "Open", "kind": "start"}, {"id": "b", "label": "Save"}],
        edges=[{"id": "ab", "source": "a", "target": "b"}], rationale="Show the export.",
    )
    return {"approval_id": request.id}


def _delete_flow(engine: GroundControlEngine) -> dict[str, Any]:
    flow = engine.create_flow("Old journey", [{"id": "a", "label": "Start", "kind": "start"}], [])
    result = engine.delete_flow(flow.id, actor="agent", rationale="Replaced.")
    return {"approval_id": result["approval"]["id"]}


def _dispute(engine: GroundControlEngine) -> dict[str, Any]:
    """Add a specification that asks for the opposite of an existing one."""
    payload = _contract_payload()
    payload["requirements"][2] = _requirement("REQ-03", "The system SHALL delete exported files after one day.")
    _require_reviews(engine, True)
    created = engine.create_node(
        node_id="S130", kind=NodeKind.contract, title="Export invoices for a day", scope="billing.export",
        parent_id="PRJ001", payload=payload,
    )
    answers = [
        NeighborAnswer(
            neighbor_id=neighbor["id"],
            verdict=NeighborVerdict.conflict if neighbor["id"] in ("S001", "S002") else NeighborVerdict.distinct,
            note="It keeps files for 30 days, the new text for one.",
        )
        for neighbor in created["warnings"][0]["neighbors"]
    ]
    result = engine.review_decisions.answer("S130", answers)
    _require_reviews(engine, False)
    return result


def _require_reviews(engine: GroundControlEngine, required: bool) -> None:
    config = engine.repo.load_config()
    config.require_neighbor_review = required
    engine.repo.save_config(config)


def _update_twice(engine: GroundControlEngine) -> dict[str, Any]:
    """Queue the second version of a proposal that came back with feedback, for a Todo."""
    first = engine.update_node("S120", {"title": "Amount column"}, rationale="Clearer name.")
    engine.approvals.request_changes(first["approval_id"], feedback="Name the currency too.")
    todo = engine.todos.create("Clear report names")
    with engine.approvals.linked(revises=first["approval_id"], todo_id=todo["id"]):
        return engine.update_node("S120", {"title": "Amount column in euro"}, rationale="Names the currency.")


def _update_for_the_same_todo(engine: GroundControlEngine) -> dict[str, Any]:
    todo_id = next(r.source.todo_id for r in engine.approvals.list_requests() if r.source.todo_id)
    with engine.approvals.linked(todo_id=todo_id):
        return engine.update_node("S119", {"title": "Date column"}, rationale="Clearer name.")


# Name, how the agent queues the request, and what the reader must find on the page.
_CASES: tuple[tuple[str, Callable[[GroundControlEngine], dict[str, Any]], tuple[str, ...]], ...] = (
    # First: it raises the revision of a specification that the batch also changes.
    ("stale", _go_stale, ("S101", "revision")),
    ("contract", _update_contract, ("REQ-03", "REQ-09", "four decimals", "The export is logged.")),
    ("long_spec", _update_long_spec, ("R17", "in any order")),
    ("batch", _update_batch, ("S113", "S121")),
    ("suggestion", _suggest, ("A large export blocks the queue", "Show a warning above 10,000 lines.")),
    ("conflict", _dispute, ("S130 disagrees with", "for 30 days", "after one day", "Existing S001", "New S130", "The same in both: Intent")),
    ("theorem_deletion", lambda e: e.delete_node("THM001", rationale="Duplicate."), ("THM001",)),
    ("policy_relaxation", _relax_policy, ("approval_required", "mutable")),
    ("edge_removal", _remove_edge, ("S003", "immutable")),
    ("binding_removal", _remove_binding, ("billing.export",)),
    ("workflow_gate", _pass_workflow_gate, ("guidance", "specification")),
    ("instruction", _update_instruction, ("Test every export twice.",)),
    ("exclusion_addition", _add_exclusion, ("vendor/**",)),
    ("exclusion_toggle", _toggle_exclusion, ("build/**",)),
    ("exclusion_removal", _remove_exclusion, ("cache/**",)),
    ("flow_proposal", _propose_flow, ("Export journey",)),
    ("flow_deletion", _delete_flow, ("Old journey",)),
    ("revision", _update_twice, ("Name the currency too.", "in euro", "New version of")),
    ("same_todo", _update_for_the_same_todo, ("Date",)),
)


def seed_requests(engine: GroundControlEngine) -> dict[str, ApprovalCase]:
    """Queue every case through the public operations that an agent uses."""
    return {name: ApprovalCase(queue(engine)["approval_id"], answers) for name, queue, answers in _CASES}
