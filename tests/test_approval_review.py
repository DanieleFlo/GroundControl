"""An approval request in words: no difference is lost, and no stored data reaches the reader raw (S005, S006)."""

from __future__ import annotations

import asyncio
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from typer.testing import CliRunner

import groundcontrol.dashboard.app as dash_app
from groundcontrol.cli.app import app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalRequest,
    ApprovalStatus,
    NeighborAnswer,
    NodeKind,
)
from groundcontrol.services.approval_review import (
    ChangeKind,
    review_entry,
    review_request,
    revision_changes,
    revision_prompt,
    text_parts,
)
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine
from tests.approval_cases import ApprovalCase, seed_project, seed_requests
from tests.approval_ui import decide, press

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def bench(tmp_path: Path) -> tuple[GroundControlEngine, dict[str, ApprovalCase]]:
    engine = seed_project(tmp_path, dependents=2)
    return engine, seed_requests(engine)


def _entry(before: dict[str, Any], after: dict[str, Any]) -> ApprovalDiffEntry:
    return ApprovalDiffEntry(entity_id="S001", entity_kind="spec", entity_title="Export", before=before, after=after)


def _request(operation: str = "node.update", **fields: Any) -> ApprovalRequest:
    entries = fields.pop("entries", [_entry({"title": "A"}, {"title": "B"})])
    options = fields.pop("options", [])
    return ApprovalRequest(
        id="APR-001", category=ApprovalCategory.spec_modification, title="Request",
        action=ApprovalAction(operation=operation, target_ids=["S001"], payload=fields.pop("payload", {})),
        diff=ApprovalDiff(entries=entries, options=options), **fields,
    )


def _visit(engine: GroundControlEngine, scenario: Any, *, read_only: bool = False) -> None:
    async def run() -> None:
        async with user_simulation() as user:
            configure_context(engine.repo.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await scenario(user)

    asyncio.run(run())


def _cli(engine: GroundControlEngine, *arguments: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, ["--project", str(engine.repo.project_root), *arguments])
    return result.exit_code, json.loads(result.stdout)["data"]


# --- The review model ---


def test_every_list_entry_is_reviewed_exactly_once() -> None:
    """Conformance of `review_shows_every_entry_once` (THM092): random lists lose and invent nothing."""
    rng = random.Random(46)
    words = ["export", "every", "line", "amount", "two", "decimals"]

    def clause() -> Any:
        text = " ".join(rng.choices(words, k=rng.randint(1, 4)))
        return rng.choice([text, {"id": f"R{rng.randint(1, 4)}", "pattern": "ubiquitous", "statement": text}])

    def shown(value: Any) -> str:
        return value["statement"] if isinstance(value, dict) else value

    for _ in range(400):
        old, new = ([clause() for _ in range(rng.randint(0, 6))] for _ in range(2))
        items = review_entry(_entry({"requirements": old}, {"requirements": new})).items
        assert Counter(i.before.split("\n")[-1].split(" (")[0] for i in items if i.kind != ChangeKind.added) == Counter(map(shown, old))
        assert Counter(i.after.split("\n")[-1].split(" (")[0] for i in items if i.kind != ChangeKind.removed) == Counter(map(shown, new))
        changed = [i for i in items if i.kind != ChangeKind.unchanged]
        assert bool(changed) == (old != new)
        assert all(i.before != i.after for i in changed)


@pytest.mark.parametrize(
    "before,after",
    [
        ("5", 5), (None, ""), ([], None), ({}, {"a": ""}), ({"a": None}, {"a": ""}), (["a", "b"], ["b", "a"]),
        (["a"], "a"), ({"id": "R1", "statement": "x", "pattern": "optional"}, {"id": "R2", "statement": "x", "pattern": "optional"}),
        ([{"name": "n", "given": "g", "when": "w", "then": "t", "and_also": ["a"], "extra": 1}], []),
        ([{"id": "R1", "statement": "x", "note": "kept"}], [{"id": "R1", "statement": "x", "note": "lost"}]),
        (["text"], [{"id": "R1", "statement": "text"}]), (True, False), ([""], []),
    ],
)
def test_every_kind_of_difference_is_visible(before: Any, after: Any) -> None:
    changed = [i for i in review_entry(_entry({"payload": {"field": before}}, {"payload": {"field": after}})).items
               if i.kind != ChangeKind.unchanged]
    assert changed and all(item.before != item.after for item in changed)


def test_payload_field_with_the_name_of_a_node_field_is_kept() -> None:
    entry = review_entry(_entry({"title": "A", "payload": {"title": "x"}}, {"title": "A", "payload": {"title": "y"}}))
    assert [(item.field, item.after) for item in entry.changes] == [("payload title", "y")]


def test_text_parts_rebuild_both_texts() -> None:
    rng = random.Random(5)
    for _ in range(300):
        old, new = ("".join(rng.choices(["a", "b", " ", ", ", "word"], k=rng.randint(0, 12))) for _ in range(2))
        parts = text_parts(old, new)
        if (ChangeKind.unchanged, "\n") not in parts:  # Unrelated texts stand one after the other.
            assert "".join(text for kind, text in parts if kind != ChangeKind.added) == old
            assert "".join(text for kind, text in parts if kind != ChangeKind.removed) == new
    assert text_parts("before step 18 starts", "in any order")[0] == (ChangeKind.removed, "before step 18 starts")


def test_summary_counts_and_names_what_changed() -> None:
    fields = {f"field_{n}": [str(n)] for n in range(6)}
    review = review_request(_request(entries=[_entry({"title": "A"}, {"title": "A", **fields})]))
    assert review.summary.endswith("and 2 other values added; nothing removed")
    five = review_request(_request(entries=[_entry({"title": "A"}, {"title": "A", **dict(list(fields.items())[:5])})]))
    assert "1 other value added" in five.summary
    same = review_request(_request(entries=[_entry({"title": "A"}, {"title": "A"})]))
    assert same.summary == "No visible change"


def test_old_notice_is_not_shown_as_the_words_of_the_agent() -> None:
    notice = (
        "Requirement review: verify each removed or edited clause and its destination. "
        "Boundary test coverage is unverified. Check regression evidence before approval. "
    )
    assert review_request(_request(rationale=notice + "Clearer.")).rationale == "Clearer."


def test_unknown_operation_and_options_have_words() -> None:
    assert review_request(_request("future.operation", entries=[])).headline == "Request"
    choice = review_request(_request("agent.decision", options=[{"id": "a"}, {"id": "b"}], entries=[]))
    assert choice.question == "Choose one of the options"


def test_revision_prompt_and_comparison() -> None:
    first, second = _request(), _request(entries=[_entry({"title": "A"}, {"title": "C"})])
    assert "Entity S001 changed." in revision_prompt(first, ["Entity S001 changed."])
    (entry,) = revision_changes(first, second)
    assert (entry.changes[0].before, entry.changes[0].after) == ("B", "C")
    assert revision_changes(first, first) == ()


def test_every_stored_request_of_this_project_has_words() -> None:
    for path in (ROOT / ".spec/approvals").glob("*.json"):
        review = review_request(ApprovalRequest.model_validate_json(path.read_text(encoding="utf-8")))
        assert review.headline and review.question and review.effect, path.name


# --- The service and the command line ---


@pytest.mark.parametrize("command,option", [("reject", "--reason"), ("request-changes", "--feedback")])
def test_a_refusal_needs_a_text(bench: Any, command: str, option: str) -> None:
    engine, cases = bench
    key = cases["contract"].approval_id
    code, data = _cli(engine, "approvals", command, key, option, "  ")
    assert code != 0 and data["error_code"] == "VALIDATION_ERROR"
    assert engine.approvals.get_request(key).status == ApprovalStatus.pending
    assert _cli(engine, "approvals", command, key, option, " Too long. ")[0] == 0
    assert engine.approvals.get_request(key).resolution.note == "Too long."


def test_dismissing_refuses_and_other_options_must_exist(bench: Any) -> None:
    engine, cases = bench
    released: list[str] = []
    engine.approvals.register_approved_listener(lambda request: released.append(request.id))
    nodes, key = len(engine.list_nodes()), cases["suggestion"].approval_id
    code, data = _cli(engine, "approvals", "approve", key, "--option", "later")
    assert code != 0 and "backlog, dismiss, implement" in data["message"]
    with pytest.raises(ApprovalError, match="Options: none"):
        engine.approvals.approve(cases["contract"].approval_id, selected_option="implement")
    request = engine.approvals.approve(key, selected_option="dismiss")
    assert (request.status, request.resolution.selected_option) == (ApprovalStatus.rejected, "dismiss")
    assert released == [] and len(engine.list_nodes()) == nodes


def test_a_revision_must_exist_and_share_a_target(bench: Any) -> None:
    engine, cases = bench
    earlier = cases["contract"].approval_id
    engine.approvals.request_changes(earlier, feedback="Keep the log.")
    todo_id = engine.todos.create("Exports")["id"]
    update = ("node", "update", "S001", "--title", "Export every invoice", "--rationale", "Clearer.")

    code, data = _cli(engine, *update, "--revises", "APR-999")
    assert (code, data["error_code"]) == (1, "NOT_FOUND")
    code, data = _cli(engine, *update, "--todo", "TD-9999")
    assert (code, data["error_code"]) == (1, "NOT_FOUND")
    code, data = _cli(engine, *update, "--revises", cases["long_spec"].approval_id)
    assert (code, data["error_code"]) == (2, "VALIDATION_ERROR")

    code, data = _cli(engine, *update, "--revises", earlier, "--todo", todo_id)
    assert code == 3
    request = engine.approvals.get_request(data["approval_id"])
    assert (request.revises, request.source.todo_id) == (earlier, todo_id)
    # The links end with the command.
    later = engine.update_node("S001", {"title": "Other"}, rationale="Next.")["approval_id"]
    assert engine.approvals.get_request(later).revises is None


# --- The page ---


def test_every_operation_reads_without_stored_syntax(bench: Any) -> None:
    engine, cases = bench

    async def scenario(user: Any) -> None:
        for name, case in cases.items():
            await user.open(f"/approvals/{case.approval_id}")
            await user.should_see("Technical details", retries=50)
            texts = [e.text for e in user.find(kind=ui.label).elements]
            texts += [e.text + (e.props.get("caption") or "") for e in user.find(kind=ui.expansion).elements]
            page = "\n".join(texts + [e.content for e in user.client.elements.values() if isinstance(e, ui.html)])
            assert not re.search(r"""[{\[]['"]|\bnull\b|\bNone\b""", page), name

    _visit(engine, scenario)


def test_sections_open_and_the_form_keeps_its_text(bench: Any) -> None:
    engine, cases = bench

    async def scenario(user: Any) -> None:
        await user.open(f"/approvals/{cases['contract'].approval_id}")
        await user.should_see("Impact", retries=50)
        with user.client:
            for section in user.find(kind=ui.expansion).elements:
                section.set_value(True)
                section.set_value(False)
                section.set_value(True)
        await user.should_see("Rule that asked for approval")
        await user.should_see("Linked directly")
        press(user, "Reject")
        with user.client:
            next(iter(user.find(kind=ui.textarea).elements)).set_value("Half a thought")
        press(user, "Cancel")
        press(user, "Request changes")
        assert next(iter(user.find(kind=ui.textarea).elements)).value == "Half a thought"
        await user.open(f"/approvals/{cases['batch'].approval_id}")
        await user.should_see("S113 Report column 13", retries=50)
        with user.client:
            next(e for e in user.find(kind=ui.expansion).elements if e.text.startswith("S113")).set_value(True)
        await user.should_see("show")

    _visit(engine, scenario)


def test_a_failed_approval_keeps_the_request_and_says_why(bench: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    engine, cases = bench

    def fail(*_args: Any, **_options: Any) -> None:
        raise ApprovalError("INVALID_STATE", "The disk is full.")

    async def scenario(user: Any) -> None:
        await user.open(f"/approvals/{cases['long_spec'].approval_id}")
        await user.should_see("Approve and apply", retries=50)
        monkeypatch.setattr(type(engine.approvals), "approve", fail)
        press(user, "Approve and apply")
        await user.should_see("Nothing was changed. The disk is full.", retries=50)
        with user.client:
            assert all(b.enabled for b in user.find(kind=ui.button).elements if b.text in ("Reject", "Approve and apply"))

    _visit(engine, scenario)


def test_result_revision_and_navigation(bench: Any) -> None:
    engine, cases = bench
    same = engine.approvals.get_request(cases["revision"].approval_id)
    with engine.approvals.linked(revises=same.id, todo_id="TD-9999"):
        again = engine.update_node("S120", {"title": "Amount column in euro"}, rationale="Again.")["approval_id"]
    batch = [
        {"op": "node.update", "id": node, "expected_revision": 1, "patch": {"title": f"New {node}"}} for node in ("S116", "S117")
    ]
    first = engine.apply_batch(batch, rationale="Names.")["approval_id"]
    for operation in batch:
        operation["patch"]["title"] += "!"
    with engine.approvals.linked(revises=first, todo_id="TD-9999"):
        second = engine.apply_batch(batch, rationale="Names.")["approval_id"]

    async def scenario(user: Any) -> None:
        await user.open(f"/approvals/{again}")
        await user.should_see("It proposes the same as before.", retries=50)
        await user.should_see("TD-9999")
        await user.open(f"/approvals/{second}")
        await user.should_see(f"What differs from {first}", retries=50)
        with user.client:
            next(e for e in user.find(kind=ui.expansion).elements if "differs" in e.text).set_value(True)
        await user.should_see("S117 ")
        # A suggestion that is implemented links to its new specification.
        await user.open(f"/approvals/{cases['suggestion'].approval_id}")
        await decide(user, "Implement")
        await user.should_see("Open the new specification")
        # A request that came back offers a prompt; the queue pages and the way back work.
        await user.open(f"/approvals/{cases['contract'].approval_id}")
        await decide(user, "Request changes", "Keep the log.")
        press(user, "Copy prompt for the agent")
        await user.should_see("Prompt copied")
        press(user, "All requests")
        press(user, "Previous")
        with user.client:
            tabs = next(t for t in user.find(kind=ui.toggle).elements if "history" in t.options)
            tabs.set_value("notifications")
        press(user, "Mark all read")
        assert not engine.approvals.list_notifications(unread_only=True)
        with user.client:
            tabs.set_value("history")
        await user.should_see("Next request")
        next_button = next(b.text for b in user.find(kind=ui.button).elements if b.text.startswith("Next request"))
        press(user, next_button)
        assert tabs.value == "pending"

    _visit(engine, scenario)


def test_a_conflict_is_decided_on_its_page(bench: Any) -> None:
    engine, cases = bench
    request = cases["conflict"].approval_id
    existing = engine.approvals.get_request(request).action.payload["existing_ids"]
    assert existing == ["S001", "S002"]

    async def scenario(user: Any) -> None:
        await user.open(f"/approvals/{request}")
        await user.should_see("Approve new", retries=50)
        with user.client:
            labels = [b.text for b in user.find(kind=ui.button).elements]
        assert {"Reject new", "Change existing", "Approve new"} <= set(labels)
        assert not {"Reject", "Request changes", "Approve and apply"} & set(labels)
        press(user, "Change existing")
        with user.client:
            send = next(b for b in user.find(kind=ui.button).elements if b.text == "Send to the agent")
            next(iter(user.find(kind=ui.textarea).elements)).set_value("Keep them for one day.")
            assert not send.enabled
            box = next(b for b in user.find(kind=ui.checkbox).elements if b.text.startswith("S001"))
            box.set_value(True)
            assert send.enabled
            box.set_value(False)
            assert not send.enabled
            box.set_value(True)
        press(user, "Send to the agent")
        await user.should_see("Existing text must change", retries=50)
        await user.should_see("To change: S001")
        await user.open("/specs/S130")
        await user.should_see("Close specifications", retries=50)
        await user.should_see("You asked to change S001 first: Keep them for one day.")
        change = engine.update_node("S001", {"title": "Export invoices for one day"}, rationale="As you asked.")
        await user.open(f"/approvals/{change['approval_id']}")
        await user.should_see("You asked for this change to solve the conflict with S130.", retries=50)

    _visit(engine, scenario)
    assert engine.repo.get_review("S130").changing_ids == ["S001"]


def test_the_page_of_a_specification_shows_the_verdicts_before_its_last_change(bench: Any) -> None:
    engine, _ = bench
    engine.update_node("S130", {"title": "Keep every export for one hour"})

    async def scenario(user: Any) -> None:
        await user.open("/specs/S130")
        await user.should_see("No answer yet", retries=50)
        await user.should_see("Before the last change: They disagree.")

    _visit(engine, scenario)


def test_a_conflict_can_be_refused_and_read_when_out_of_date(bench: Any) -> None:
    engine, cases = bench
    request = engine.approvals.get_request(cases["conflict"].approval_id)
    assert "spec node review S130" in revision_prompt(request, ["S001 changed."])

    async def scenario(user: Any) -> None:
        await user.open("/specs/S130")
        await user.should_see("becomes active only after you decide about a conflict", retries=50)
        await user.open(f"/approvals/{request.id}")
        await decide(user, "Reject new", "Files stay for 30 days.")
        await user.should_see("New text rejected", retries=50)

    _visit(engine, scenario)
    assert engine.approvals.get_request(request.id).status == "rejected"
    assert engine.repo.get_review("S130") is None


def test_the_page_of_a_specification_shows_its_review(bench: Any) -> None:
    engine, _ = bench
    engine.create_node(node_id="S140", kind=NodeKind.spec, title="qqq zzz", payload={"intent": "www"})
    engine.review_decisions.start("S140")
    engine.create_node(node_id="S141", kind=NodeKind.spec, title="qqq zzz", payload={"intent": "www"})
    waiting = engine.review_decisions.start("S141")["warnings"][0]
    engine.review_decisions.answer(
        "S141", [NeighborAnswer(neighbor_id=sid, verdict="distinct", note="Other words.") for sid in waiting["unanswered"]]
    )

    async def scenario(user: Any) -> None:
        await user.open("/specs/S141")
        await user.should_see("Different subject", retries=50)
        await user.should_see("Other words.")
        await user.open("/specs/S140")
        await user.should_see("No specification is close to this one.", retries=50)
        # With one existing specification there is nothing to choose.
        node = engine.get_node("S140")
        node.title = "qqq zzz again"
        engine.repo.save_node(node)
        engine.review_decisions.start("S141")
        disputed = [NeighborAnswer(neighbor_id="S140", verdict="conflict", note="Opposite.")]
        request = engine.review_decisions.answer("S141", disputed)["approval_id"]
        await user.open(f"/approvals/{request}")
        await user.should_see("Change existing", retries=50)
        press(user, "Change existing")
        with user.client:
            assert [box.value for box in user.find(kind=ui.checkbox).elements] == [True]

    _visit(engine, scenario)
