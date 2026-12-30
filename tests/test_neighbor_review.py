"""S075 and S005 checks: nothing becomes active before its author has compared it with the close ones."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import (
    EdgeType,
    NeighborAnswer,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine
from tests.test_neighbors import payload

NEEDS = "Refunds SHALL need a receipt"
FREE = "Refunds SHALL be paid without a receipt"


@pytest.fixture
def shop(tmp_path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")
    config = engine.repo.load_config()
    config.require_neighbor_review = True
    engine.repo.save_config(config)
    (tmp_path / "shop.py").write_text("def refund():\n    pass\n", encoding="utf-8")
    create(engine, "S001", NEEDS)
    return engine


def create(engine, sid, statement, **options):
    return engine.create_node(
        node_id=sid, kind=NodeKind.spec, title=statement, payload=payload(statement), **options
    )


def verdicts(**answers):
    return [NeighborAnswer(neighbor_id=sid, verdict=verdict, note="Compared.") for sid, verdict in answers.items()]


def decide(engine, spec_id, **answers):
    return engine.review_decisions.answer(spec_id, verdicts(**answers))


def problems(engine):
    return {d["entity_refs"][0]: d["message"] for d in engine.inspect()["diagnostics"] if d["code"] == "E507"}


def status(engine, sid):
    return engine.get_node(sid).status


def restate(engine, sid, statement, **options):
    return engine.update_node(sid, {"title": statement, "payload": payload(statement)}, rationale="New rule", **options)


def conflict(engine, sid="S002", **others):
    create(engine, sid, FREE)
    return decide(engine, sid, S001="conflict", **others)["approval_id"]


def plan_blocked_on(engine, request):
    todo = engine.todos.create("Refunds")["id"]
    plan = {
        "problem": "p", "outcome": "o", "tasks": [{
            "id": "T1", "title": "t", "description": "d", "workflow_id": "feature", "spec_ids": ["S001"],
            "acceptance": ["a"], "verification": ["v"], "status": "blocked", "approval_id": request,
        }],
    }
    return engine.todos.change(todo, "publish", 1, plan=plan)


def cli(engine, *arguments):
    result = CliRunner().invoke(app, ["--project", str(engine.project_root), *arguments])
    return result.exit_code, json.loads(result.output)


def test_a_near_copy_waits_until_every_neighbor_is_answered(shop):
    created = create(shop, "S002", FREE)
    warning = created["warnings"][0]
    assert created["node"]["status"] == "draft" and warning["unanswered"] == ["S001"]
    assert warning["neighbors"][0]["requirements"][0]["statement"] == NEEDS
    assert "S001" in problems(shop)["S002"]
    with pytest.raises(ValueError, match="neighbor review"):
        shop.bindings.register_binding("S002", "shop.py", "refund")
    assert decide(shop, "S002", S001="distinct")["status"] == "active"
    assert status(shop, "S002") == NodeStatus.active and not problems(shop)
    assert shop.bindings.register_binding("S002", "shop.py", "refund").spec_id == "S002"


def test_a_specification_without_neighbors_is_active_at_once(shop):
    assert status(shop, "S001") == NodeStatus.active and not problems(shop)
    assert not create(shop, "S002", "zzz SHALL qqq", status=NodeStatus.draft)["warnings"]
    assert not problems(shop)


@pytest.mark.parametrize(
    "answers, message",
    [
        ([], "No answer about S001, S002"),
        (verdicts(S001="distinct"), "No answer about S002"),
        (verdicts(S001="distinct", S002="distinct", S009="distinct"), "S009 is not a neighbor"),
        ([NeighborAnswer(neighbor_id="S001", verdict="distinct", note=" ")], "own words for S001"),
    ],
)
def test_incomplete_answers_are_refused_and_not_stored(shop, answers, message):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    create(shop, "S003", FREE)
    with pytest.raises(ValueError, match=message):
        shop.review_decisions.answer("S003", answers)
    assert all(answer.verdict is None for answer in shop.repo.get_review("S003").answers)
    assert status(shop, "S003") == NodeStatus.draft


def test_verdicts_add_the_missing_links_once(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="refines")
    create(shop, "S003", FREE, linked_ids=["S001"])
    shop.add_edge(source="S003", target="S001", edge_type=EdgeType.depends_on)
    decide(shop, "S003", S001="depends", S002="refines")
    links = sorted((e.source, e.target, e.type.value) for e in shop.list_edges())
    assert links == [("S002", "S001", "refines"), ("S003", "S001", "depends_on"), ("S003", "S002", "refines")]


def test_a_duplicate_is_discarded_and_names_what_to_update(shop):
    create(shop, "S002", FREE)
    result = decide(shop, "S002", S001="duplicate")
    assert result["deleted"] and result["update_instead"] == ["S001"]
    assert shop.get_node("S002") is None and shop.repo.get_review("S002") is None


def test_an_active_text_stays_in_force_until_the_verdicts(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    held = restate(shop, "S002", FREE)
    assert held["status"] == "review_required" and shop.get_node("S002").title == "Refunds SHALL be fast"
    assert "S002" in problems(shop)
    pending = decide(shop, "S002", S001="distinct")
    assert pending["status"] == "pending_approval"  # A changed requirement still needs the user (S005).
    shop.approvals.approve(pending["approval_id"])
    assert shop.get_node("S002").title == FREE and "S002" not in problems(shop)


def test_a_held_text_can_be_given_up_or_called_a_duplicate(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    restate(shop, "S002", FREE)
    assert shop.review_decisions.discard("S002") == {"status": "discarded", "id": "S002", "deleted": False}
    with pytest.raises(ValueError, match="nothing that waits"):
        shop.review_decisions.discard("S002")
    restate(shop, "S002", FREE)
    assert decide(shop, "S002", S001="duplicate")["deleted"] is False
    assert shop.get_node("S002").title == "Refunds SHALL be fast"
    create(shop, "S003", FREE)
    assert shop.review_decisions.discard("S003")["deleted"] and shop.get_node("S003") is None


def test_a_changed_neighbor_makes_the_review_out_of_date(shop):
    create(shop, "S002", FREE)
    node = shop.get_node("S001")
    node.title = "Refunds SHALL need two receipts"
    shop.repo.save_node(node)
    again = decide(shop, "S002", S001="distinct")
    assert again["status"] == "review_required" and status(shop, "S002") == NodeStatus.draft
    assert again["warnings"][0]["unanswered"] == again["warnings"][0]["changed_neighbors"] == ["S001"]
    decide(shop, "S002", S001="distinct")
    node.title = NEEDS
    shop.repo.save_node(node)
    assert "neighbors that changed after the review: S001" in problems(shop)["S002"]
    assert shop.review_decisions.start("S002")["status"] == "review_required"
    decide(shop, "S002", S001="distinct")
    assert "S002" not in problems(shop) and shop.review_decisions.start("S002")["status"] == "reviewed"


def test_a_review_that_starts_again_keeps_the_answers_that_still_hold(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    create(shop, "S003", FREE)
    decide(shop, "S003", S001="distinct", S002="distinct")
    node = shop.get_node("S001")
    node.title = "Refunds SHALL need two receipts"
    shop.repo.save_node(node)
    assert shop.review_decisions.start("S003")["warnings"][0]["unanswered"] == ["S001"]


def test_a_draft_that_waits_shows_its_neighbors_again_after_an_edit(shop):
    create(shop, "S002", FREE)
    assert restate(shop, "S002", "Refunds SHALL be free")["warnings"][0]["unanswered"] == ["S001"]
    assert not shop.update_node("S002", {"policy": {"mode": "mutable"}})["warnings"]
    assert decide(shop, "S002", S001="distinct")["status"] == "active"


def test_a_draft_becomes_active_only_through_the_review(shop):
    create(shop, "S002", FREE, status=NodeStatus.draft)
    assert not problems(shop)
    assert shop.update_node("S002", {"status": "active"})["status"] == "review_required"
    decide(shop, "S002", S001="distinct")
    assert status(shop, "S002") == NodeStatus.active


def test_texts_written_in_other_ways_are_found_before_the_verified_run(shop):
    request = shop.approvals.submit_suggestion(
        title="Receipts", problem="Refunds need receipts", proposal=FREE, request_approval=True
    )["approval_id"]
    created = shop.approvals.approve(request, selected_option="implement").resolution.execution_result
    sid = created["created_spec_id"]
    assert status(shop, sid) == NodeStatus.active and "never compared" in problems(shop)[sid]
    assert shop.review_decisions.start(sid)["status"] == "review_required"
    assert decide(shop, sid, S001="duplicate")["next_command"] == f"spec node delete {sid}"
    assert sid in problems(shop)
    shop.review_decisions.start(sid)
    assert decide(shop, sid, S001="distinct")["status"] == "reviewed" and sid not in problems(shop)
    lock = shop.repo.load_lockfile()
    lock.spec_hashes = {node.id: shop.specs.node_semantic_hash(node) for node in shop.list_nodes()}
    shop.repo.save_lockfile(lock)
    shop.repo.delete_review(sid)
    assert not problems(shop)  # Verified and unchanged.


def test_a_batch_changes_everything_or_nothing(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    operations = [
        {"op": "node.update", "id": "S002", "patch": {"title": "Fast refunds"}},
        {"op": "node.update", "id": "S001", "patch": {"scope": "shop"}},
    ]
    first = shop.apply_batch(operations)
    assert first["status"] == "review_required" and len(first["warnings"]) == 2
    assert shop.get_node("S002").title == "Refunds SHALL be fast"
    assert "apply" in decide(shop, "S002", S001="distinct")["next"]
    decide(shop, "S001", S002="distinct")
    assert shop.apply_batch(operations)["status"] == "applied"
    assert shop.get_node("S002").title == "Fast refunds" and shop.get_node("S001").scope == "shop"


def test_the_rule_is_off_until_a_project_turns_it_on(tmp_path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shop")
    create(engine, "S001", NEEDS)
    created = create(engine, "S002", FREE)
    assert created["node"]["status"] == "active" and created["warnings"][0]["code"] == "W508"
    assert restate(engine, "S002", "Refunds SHALL be free")["status"] == "pending_approval"
    updated = engine.update_node("S002", {"title": "Free refunds"})
    assert updated["status"] == "applied" and updated["warnings"][0]["code"] == "W508"
    assert not problems(engine) and engine.inspect()["checks"]["neighbor_review"] == "not_required"


def test_a_new_text_without_open_neighbors_goes_on_at_once(shop):
    assert shop.update_node("S001", {"title": "Money back"})["status"] == "applied"
    shop.create_node(node_id="S002", kind=NodeKind.spec, title="zzz", payload={"intent": "qqq"})
    assert shop.update_node("S002", {"title": "www"})["status"] == "applied"
    assert not problems(shop)


def test_an_answered_text_is_not_asked_about_twice(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    create(shop, "S003", "Refunds SHALL be polite")
    decide(shop, "S003", S001="distinct", S002="distinct")
    restate(shop, "S003", FREE)
    assert decide(shop, "S003", S001="distinct", S002="distinct")["status"] == "pending_approval"
    node = shop.get_node("S002")
    node.title, node.payload = "zzz", {"intent": "qqq"}
    shop.repo.save_node(node)  # No longer close, so the other answers are enough.
    assert restate(shop, "S003", FREE)["status"] == "pending_approval"


def test_nothing_else_can_be_reviewed(shop):
    shop.create_node(node_id="DOM001", kind=NodeKind.domain, title="Refunds")
    create(shop, "S002", FREE, status=NodeStatus.draft)
    assert not problems(shop)
    for sid in ("DOM001", "S002"):
        with pytest.raises(ValueError, match="waits for no review"):
            shop.review_decisions.start(sid)
    with pytest.raises(ValueError, match="not found"):
        shop.review_decisions.start("S099")


# --- Only what changed is asked again (S078) ---


@pytest.fixture
def three(shop):
    """S003 waits as a draft, with the neighbors S001 and S002."""
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    create(shop, "S003", FREE)
    return shop


def retitle(engine, sid, title):
    """Change a specification in a way that does not pass through a review."""
    node = engine.get_node(sid)
    node.title = title
    engine.repo.save_node(node)


def neighbors_in(warning):
    return {neighbor["id"]: neighbor for neighbor in warning["neighbors"]}


def test_answers_about_unchanged_neighbors_are_kept(three):
    retitle(three, "S002", "Refunds SHALL be very fast")
    warning = decide(three, "S003", S001="distinct", S002="depends")["warnings"][0]
    assert warning["unanswered"] == warning["changed_neighbors"] == ["S002"]
    shown = neighbors_in(warning)
    assert shown["S002"]["title"] == "Refunds SHALL be very fast" and shown["S002"]["requirements"]
    assert (shown["S002"]["earlier_verdict"], shown["S002"]["earlier_note"]) == ("depends", "Compared.")
    assert shown["S001"]["verdict"] == "distinct" and "requirements" not in shown["S001"]
    assert shown["S001"]["full_text"] == "spec get S001"
    assert "changes_since_earlier_verdicts" not in warning
    assert decide(three, "S003", S002="distinct")["status"] == "active"
    review = three.repo.get_review("S003")
    assert review.text is None and all(answer.earlier_verdict is None for answer in review.answers)


def test_a_wrong_answer_records_nothing_when_a_neighbor_changed(three):
    retitle(three, "S002", "Refunds SHALL be very fast")
    with pytest.raises(ValueError, match="S009 is not a neighbor"):
        decide(three, "S003", S001="distinct", S009="distinct")
    assert not any(answer.verdict for answer in three.repo.get_review("S003").answers)


def test_a_conflict_with_an_unchanged_neighbor_waits_for_the_other_answers(three):
    retitle(three, "S002", "Refunds SHALL be very fast")
    assert decide(three, "S003", S001="conflict")["status"] == "review_required"
    assert not three.approvals.list_requests()
    assert three.review_decisions.start("S003")["warnings"][0]["unanswered"] == ["S002"]
    assert decide(three, "S003", S002="distinct")["status"] == "pending_approval"


def test_a_changed_neighbor_that_is_no_longer_close_needs_no_answer(three):
    node = three.get_node("S002")
    node.title, node.payload = "zzz", {"intent": "qqq"}
    three.repo.save_node(node)
    assert decide(three, "S003", S001="distinct")["status"] == "active"


def test_a_changed_text_shows_the_earlier_verdicts_and_needs_new_ones(shop):
    create(shop, "S002", FREE)
    decide(shop, "S002", S001="distinct")
    warning = restate(shop, "S002", "Refunds SHALL be free")["warnings"][0]
    shown = neighbors_in(warning)["S001"]
    assert warning["unanswered"] == ["S001"] and shown["earlier_verdict"] == "distinct"
    assert shown["requirements"]  # The earlier review is over, so the whole text is delivered again.
    changes = warning["changes_since_earlier_verdicts"]
    assert changes["title"] == {"before": FREE, "after": "Refunds SHALL be free"}
    assert [item["statement"] for item in changes["requirements"]["before"]] == [FREE]
    # A second edit is still compared with the text that the verdicts were about.
    warning = restate(shop, "S002", "Refunds SHALL cost nothing")["warnings"][0]
    assert warning["changes_since_earlier_verdicts"]["title"]["before"] == FREE
    assert neighbors_in(warning)["S001"]["earlier_verdict"] == "distinct"
    with pytest.raises(ValueError, match="No answer about S001"):
        shop.review_decisions.answer("S002", [])
    assert decide(shop, "S002", S001="distinct")["status"] == "pending_approval"


def test_a_held_text_that_is_applied_leaves_no_copy_in_its_review(shop):
    create(shop, "S002", FREE)
    decide(shop, "S002", S001="distinct")
    shop.update_node("S002", {"title": "Free refunds"})
    assert decide(shop, "S002", S001="distinct")["status"] == "applied"
    review = shop.repo.get_review("S002")
    assert review.text is None and review.earlier_text is None


def test_an_edit_between_two_partial_answers_keeps_the_first_comparison(three):
    decide(three, "S003", S001="distinct", S002="distinct")
    three.update_node("S003", {"title": "Free refunds"})
    retitle(three, "S002", "Refunds SHALL be very fast")
    decide(three, "S003", S001="distinct")
    warning = three.update_node("S003", {"title": "Refunds for nothing"})["warnings"][0]
    assert warning["unanswered"] == ["S001", "S002"]
    assert warning["changes_since_earlier_verdicts"]["title"] == {"before": FREE, "after": "Refunds for nothing"}


def test_a_text_is_delivered_once_unless_the_author_asks_for_it(shop):
    assert neighbors_in(create(shop, "S002", FREE)["warnings"][0])["S001"]["requirements"]
    warning = restate(shop, "S002", "Refunds SHALL be free")["warnings"][0]
    assert neighbors_in(warning)["S001"] == {
        "id": "S001", "why": ["similar text"], "title": NEEDS, "full_text": "spec get S001",
    }
    assert cli(shop, "get", "S001")[0] == 0
    assert "changes_since_earlier_verdicts" not in warning  # Nobody had answered about the first text.
    assert neighbors_in(shop.review_decisions.start("S002")["warnings"][0])["S001"]["requirements"]


def test_answers_for_an_earlier_text_say_which_one_changed(shop):
    shop.repo.delete_review("S001")
    with pytest.raises(ValueError, match="S001 were never delivered"):
        decide(shop, "S001", S002="distinct")
    create(shop, "S002", FREE)
    retitle(shop, "S002", "Free refunds")
    with pytest.raises(ValueError, match="S002 were delivered for an earlier text"):
        decide(shop, "S002", S001="distinct")
    shop.review_decisions.start("S002")
    decide(shop, "S002", S001="distinct")
    retitle(shop, "S002", FREE)
    assert problems(shop)["S002"].endswith("S002 changed after the review.")


# --- Conflicts, decided by the user ---


def test_the_user_accepts_the_new_specification(shop):
    request = conflict(shop)
    entry = shop.approvals.get_request(request).diff.entries[0]
    assert (entry.entity_id, entry.before["title"], entry.after["title"]) == ("S001", NEEDS, FREE)
    assert request in problems(shop)["S002"]
    for action in (shop.review_decisions.start, shop.review_decisions.discard):
        with pytest.raises(ValueError, match=request):
            action("S002")
    shop.approvals.approve(request, selected_option="approve_new")
    assert status(shop, "S002") == NodeStatus.active and not problems(shop)
    assert [(e.source, e.target, e.type) for e in shop.list_edges()] == [("S002", "S001", EdgeType.supersedes)]
    shop.wiki.compile_wiki()
    assert not shop.wiki.lint_wiki()["contradictions"]


def test_the_user_accepts_the_new_text_of_an_active_specification(shop):
    create(shop, "S002", "Refunds SHALL be fast")
    decide(shop, "S002", S001="distinct")
    restate(shop, "S002", FREE)
    request = decide(shop, "S002", S001="conflict")["approval_id"]
    shop.approvals.approve(request, selected_option="approve_new")
    node = shop.get_node("S002")
    assert node.title == FREE and node.history[-1].approval_id == request and "S002" not in problems(shop)


def test_the_user_rejects_with_a_reason_and_nothing_changes(shop):
    request = conflict(shop)
    with pytest.raises(ApprovalError, match="reason"):
        shop.approvals.approve(request, selected_option="reject_new")
    decided = shop.approvals.approve(request, note="Receipts stay.", selected_option="reject_new")
    assert decided.status == "rejected" and decided.resolution.selected_option == "reject_new"
    assert status(shop, "S002") == NodeStatus.draft and not problems(shop)
    assert shop.update_node("S002", {"status": "active"})["status"] == "review_required"


def test_the_user_has_an_existing_specification_changed(shop):
    create(shop, "S003", "Refunds SHALL need a receipt and a card")
    decide(shop, "S003", S001="distinct")
    request = conflict(shop, S003="conflict")
    refused = [({}, "Select at least one"), ({"selected_ids": ["S009"]}, "S009"), ({"selected_ids": ["S001"]}, "must change")]
    for options, message in refused:
        with pytest.raises(ApprovalError, match=message):
            shop.approvals.approve(request, selected_option="change_existing", **options)
    decided = shop.approvals.approve(
        request, selected_option="change_existing", selected_ids=["S001"], note="Only above 50 euros."
    )
    result = decided.resolution.execution_result
    assert result["change"] == ["S001"] and result["instruction"] == "Only above 50 euros."
    assert status(shop, "S002") == NodeStatus.draft
    # A title alone would not need the user here. The conflict makes it a request.
    shop.update_node("S001", {"title": "Receipts above 50 euros"})
    change = decide(shop, "S001", S003="distinct")
    linked = shop.approvals.get_request(change["approval_id"])
    assert linked.trigger.policy_source == "S002" and shop.get_node("S001").title == NEEDS
    shop.approvals.approve(change["approval_id"])
    assert shop.get_node("S001").title == "Receipts above 50 euros"
    assert shop.review_decisions.start("S002")["warnings"][0]["unanswered"] == ["S001", "S003"]
    assert decide(shop, "S002", S001="distinct", S003="distinct")["status"] == "active"
    assert shop.reviews.conflict_over("S001") is None


def test_a_conflict_has_exactly_three_decisions(shop):
    request = conflict(shop)
    options = [option["id"] for option in shop.approvals.get_request(request).diff.options]
    assert options == ["approve_new", "reject_new", "change_existing"]
    with pytest.raises(ApprovalError, match="Choose one decision"):
        shop.approvals.approve(request)
    with pytest.raises(ApprovalError, match="three decisions"):
        shop.approvals.request_changes(request, feedback="Shorter")


def test_a_stale_conflict_starts_again(shop):
    request = conflict(shop)
    node = shop.get_node("S001")
    node.title, node.revision = "Refunds SHALL need two receipts", 2
    shop.repo.save_node(node)
    assert shop.review_decisions.start("S002")["status"] == "review_required"
    with pytest.raises(ApprovalError, match="stale"):
        shop.approvals.approve(request, selected_option="approve_new")
    with pytest.raises(ValueError, match="replaced"):
        shop.review_decisions.decide_conflict(shop.approvals.get_request(request), "approve_new", "")
    shop.review_decisions.reject_conflict(shop.approvals.get_request(request))
    assert shop.repo.get_review("S002") is not None


@pytest.mark.parametrize(
    "option, more",
    [("approve_new", {}), ("reject_new", {"note": "No."}), ("change_existing", {"note": "Less.", "selected_ids": ["S001"]})],
)
def test_every_decision_releases_the_blocked_task(shop, option, more):
    request = conflict(shop)
    todo = plan_blocked_on(shop, request)["id"]
    shop.approvals.approve(request, selected_option=option, **more)
    assert shop.todos.show(todo)["plan"]["tasks"][0]["status"] == "in_progress"


def test_protected_specifications_are_reviewed_before_the_user_reads_them(shop):
    create(shop, "S002", "Refunds SHALL be fast", policy=PolicyConfig(mode=PolicyMode.approval_required))
    assert decide(shop, "S002", S001="distinct")["status"] == "active"
    assert shop.update_node("S002", {"title": "Fast refunds"})["status"] == "review_required"
    assert not shop.approvals.list_requests()
    assert decide(shop, "S002", S001="distinct")["status"] == "pending_approval"


def test_the_commands_follow_the_whole_path(shop, tmp_path):
    file = tmp_path / "new.json"
    file.write_text(json.dumps({"id": "S002", "title": FREE, "payload": payload(FREE)}), encoding="utf-8")
    code, answer = cli(shop, "node", "create", "--file", str(file), "--bind", "shop.py:refund")
    assert code == 0 and answer["warnings"][0]["next_command"].startswith("spec node review S002")
    assert answer["data"]["node"]["status"] == "draft" and answer["data"]["bind_after_review"] == ["shop.py:refund"]
    assert cli(shop, "bind", "S002", "--path", "shop.py", "--symbol", "refund")[0] == 1
    for wrong in ("S001", "S001|maybe|x"):
        assert cli(shop, "node", "review", "S002", "--answer", wrong)[0] == 2
    file.write_text("{}", encoding="utf-8")
    assert cli(shop, "node", "review", "S002", "--file", str(file))[0] == 2
    assert cli(shop, "node", "review", "S002")[1]["warnings"][0]["neighbors"][0]["id"] == "S001"
    code, answer = cli(shop, "node", "review", "S002", "--answer", "S001|conflict|One needs a receipt | one not")
    request = answer["data"]["approval_id"]
    assert code == 3 and "receipt | one not" in shop.approvals.get_request(request).rationale
    assert cli(shop, "approvals", "approve", request)[0] == 1
    code, answer = cli(
        shop, "approvals", "approve", request, "--option", "change_existing", "--select", "S001", "--note", "Less."
    )
    assert code == 0 and answer["data"]["resolution"]["selected_ids"] == ["S001"]
    assert cli(shop, "node", "review", "S002", "--discard")[1]["data"]["deleted"]


def test_a_task_blocked_after_the_rejection_goes_on_too(shop):
    request = conflict(shop)
    shop.approvals.reject(request, reason="Keep the receipt")
    todo = plan_blocked_on(shop, request)
    assert todo["plan"]["tasks"][0]["status"] == "in_progress"


@pytest.mark.parametrize("drop", [
    lambda engine: decide(engine, "S002", S001="duplicate"),
    lambda engine: engine.review_decisions.discard("S002"),
])
def test_a_draft_that_protects_itself_is_discarded_only_by_the_user(shop, drop):
    create(shop, "S002", FREE, policy=PolicyConfig(mode=PolicyMode.approval_required))
    result = drop(shop)
    assert result["status"] == "pending_approval" and shop.get_node("S002") is not None
    shop.approvals.approve(result["approval_id"])
    assert shop.get_node("S002") is None and shop.repo.get_review("S002") is None


def test_an_approved_proposal_is_active_and_still_needs_its_review(shop):
    request = shop.submit_suggestion(title="Refunds", problem="Slow", proposal=FREE, request_approval=True)
    shop.approvals.approve(request["approval_id"], selected_option="implement")
    assert status(shop, "S002") == NodeStatus.active and "S001" in problems(shop)["S002"]
