"""S044 R28 / THM069: a task blocked on an approved request resumes in any order of events."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import ApprovalStatus
from groundcontrol.services.engine import GroundControlEngine


@pytest.fixture
def engine(tmp_path):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Release", write_docs=False, write_skills=False)
    return eng


def _request(engine):
    return engine.approvals.submit_suggestion(
        title="Decision", problem="Waiting", proposal="Decide", request_approval=True
    )["approval_id"]


def _approve(engine, approval_id):
    engine.approvals.approve(approval_id, selected_option="backlog")


def _plan(key, *, status="pending", approval_id=None):
    return {
        "problem": "Work needs a decision",
        "outcome": "Work resumes after it",
        "tasks": [
            {
                "id": f"{key}-T{number}",
                "title": f"Task {number}",
                "workflow_id": "bugfix",
                "status": status if number == 1 else "pending",
                "approval_id": approval_id if number == 1 else None,
                "acceptance": ["Resumes"],
                "verification": ["Check status"],
            }
            for number in (1, 2)
        ],
    }


def _planned(engine, **task):
    key = engine.todos.create("Waiting work")["id"]
    return engine.todos.change(key, "publish", 1, plan=_plan(key, **task))


def _block(engine, todo, approval_id, **options):
    return engine.todos.change(
        todo["id"],
        "task_status",
        todo["revision"],
        task_ids=[f"{todo['id']}-T1"],
        status="blocked",
        approval_id=approval_id,
        **options,
    )


def _first_task(todo):
    task = todo["plan"]["tasks"][0]
    return task["status"], task["approval_id"]


def _actions(todo):
    return [entry["action"] for entry in todo["activity"]]


def test_blocking_after_approval_resumes_in_same_revision(engine):
    approval_id = _request(engine)
    todo = _planned(engine)
    _approve(engine, approval_id)
    snapshot = engine.repo.compute_snapshot()

    preview = _block(engine, todo, approval_id, dry_run=True)
    assert _first_task(preview) == ("in_progress", None)
    assert _first_task(engine.todos.show(todo["id"])) == ("pending", None)

    saved = _block(engine, todo, approval_id)
    assert _first_task(saved) == ("in_progress", None)
    assert saved["plan"]["tasks"][1]["status"] == "pending"
    assert saved["revision"] == todo["revision"] + 1
    assert _actions(saved)[-2:] == ["task_status", "auto_unblock"]
    assert saved["activity"][-1]["actor"] == "approval"
    assert engine.repo.compute_snapshot() == snapshot


def test_publishing_a_blocked_task_after_approval_resumes(engine):
    approval_id = _request(engine)
    _approve(engine, approval_id)
    published = _planned(engine, status="blocked", approval_id=approval_id)
    assert _first_task(published) == ("in_progress", None)
    assert _actions(published)[-2:] == ["publish", "auto_unblock"]


def test_next_save_releases_a_task_already_stuck(engine):
    """Records saved before the fix heal on any later change, without a manual status update."""
    approval_id = _request(engine)
    stuck = _block(engine, _planned(engine), approval_id)
    request = engine.approvals.get_request(approval_id)
    request.status = ApprovalStatus.approved
    engine.repo.save_approval(request)
    assert _first_task(engine.todos.show(stuck["id"])) == ("blocked", approval_id)

    renamed = engine.todos.change(stuck["id"], "edit", stuck["revision"], title="Renamed")
    assert _first_task(renamed) == ("in_progress", None)


@pytest.mark.parametrize(
    "status", [status for status in ApprovalStatus if status != ApprovalStatus.approved]
)
def test_other_decisions_keep_the_task_blocked(engine, status):
    approval_id = _request(engine)
    request = engine.approvals.get_request(approval_id)
    request.status = status
    engine.repo.save_approval(request)
    saved = _block(engine, _planned(engine), approval_id)
    assert _first_task(saved) == ("blocked", approval_id)
    assert "auto_unblock" not in _actions(saved)


@pytest.mark.parametrize("approval_id", [None, "APR-999"])
def test_missing_approval_keeps_the_task_blocked(engine, approval_id):
    saved = _block(engine, _planned(engine), approval_id)
    assert _first_task(saved) == ("blocked", approval_id)


def test_cli_reports_the_resumed_task(engine):
    approval_id = _request(engine)
    todo = _planned(engine)
    _approve(engine, approval_id)
    key = todo["id"]
    result = CliRunner().invoke(
        app,
        ["--project", str(engine.project_root), "todo", "plan", "task-status", key, f"{key}-T1"]
        + ["--status", "blocked", "--approval", approval_id]
        + ["--if-revision", str(todo["revision"])],
    )
    assert result.exit_code == 0, result.stdout
    updated = json.loads(result.stdout)["data"]["updated_tasks"][0]
    assert (updated["status"], updated["approval_id"]) == ("in_progress", None)


def test_simultaneous_block_and_approval_always_resume(engine):
    for _ in range(8):
        approval_id = _request(engine)
        todo = _planned(engine)
        with ThreadPoolExecutor(2) as pool:
            jobs = [
                pool.submit(_block, engine, todo, approval_id),
                pool.submit(_approve, engine, approval_id),
            ]
            for job in jobs:
                job.result()
        assert _first_task(engine.todos.show(todo["id"])) == ("in_progress", None)
