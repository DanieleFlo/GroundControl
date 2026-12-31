"""S044 / THM044 conformance and integration checks."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard.pages import todos as api
from groundcontrol.retrieval.provider import EmbeddingProvider
from groundcontrol.services.engine import GroundControlEngine

PLAN = dict(
    problem="Keyboard overlaps Save",
    outcome="Reachable",
    tasks=[
        dict(
            id="TD-0001-T1",
            title="Adjust footer",
            description="Keep footer clear of mobile keyboard",
            workflow_id="feature",
            status="pending",
            acceptance=["Save visible"],
            verification=["Check phone"],
            notes="Check 390 px",
            subtasks=[
                dict(id="TD-0001-T1-S1", title="Measure viewport", done=False),
            ],
        )
    ],
)


def _mark_verified(engine):
    from groundcontrol.ir.models import Lockfile

    engine.repo.save_lockfile(
        Lockfile(
            verified_run="R001",
            verified_snapshot=engine.repo.compute_snapshot(),
            verification_digest=engine.repo.verification_digest(),
        )
    )


@pytest.fixture
def engine(tmp_path):
    e = GroundControlEngine(tmp_path)
    e.init_project(project_name="Todo", write_docs=False, write_skills=False)
    _mark_verified(e)
    return e


def test_transitions(engine):
    todos = engine.todos
    first = todos.create("Mobile")
    key = first["id"]

    def change(action, **data):
        return todos.change(key, action, todos.show(key)["revision"], **data)

    assert first["state"] == "new" and not todos.show(key, plan_only=True)["plan"]
    for field in ("problem", "outcome", "tasks"):
        with pytest.raises(ValueError):
            change("publish", plan={**PLAN, field: " "})
    assert change("draft", plan={"problem": "Working"})["state"] == "new"
    # Invalid actions from new
    for action in ("withdraw", "complete", "reopen", "task_status", "subtask_toggle"):
        with pytest.raises(ValueError):
            change(action, plan=PLAN)
    # Publishing a pending plan enters planned
    pub = change("publish", plan=PLAN)
    assert pub["state"] == "planned" and pub["version"] == 1
    # Manual complete is rejected while tasks/subtasks are incomplete
    with pytest.raises(ValueError, match="All non-cancelled plan tasks must be done"):
        change("complete")
    # Marking a task failed automatically transitions Todo to failed
    failed = change("task_status", task_id="TD-0001-T1", status="failed")
    assert failed["state"] == "failed" and failed["completed_at"] is None
    # Clearing failure transitions back to planned
    recovered = change("task_status", task_id="TD-0001-T1", status="in_progress")
    assert recovered["state"] == "planned"
    # Checking the final subtask auto-marks the task done AND auto-completes the Todo
    auto = change("subtask_toggle", subtask_id="TD-0001-T1-S1", done=True)
    assert auto["plan"]["tasks"][0]["status"] == "done"
    assert auto["state"] == "completed" and auto["completed_at"] is not None
    # Reopen moves completed -> planned (clearing completed_at); complete succeeds when all tasks are done
    reopened = change("reopen")
    assert reopened["state"] == "planned" and reopened["completed_at"] is None
    assert change("complete")["state"] == "completed"
    change("reopen")
    assert change("publish", plan=PLAN)["version"] == 2
    assert change("withdraw")["state"] == "new"
    assert not todos.show(key)["plan"]
    # Withdrawing from failed returns to new
    change("publish", plan=PLAN)
    assert change("task_status", task_id="TD-0001-T1", status="failed")["state"] == "failed"
    assert change("withdraw")["state"] == "new"


def test_concurrency_and_order(engine):
    t = engine.todos
    with ThreadPoolExecutor(4) as pool:
        ids = [r["id"] for r in pool.map(t.create, ["Title"] * 6)]
    assert len(set(ids)) == 6
    key = ids[0]
    blocks = [dict(id="first", text="Hello"), dict(id="next", text="World")]
    t.change(key, "edit", 1, blocks=blocks)
    with pytest.raises(ValueError, match="revision"):
        t.change(key, "edit", 1, title="lost")
    t.change(key, "edit", 2, blocks=blocks[::-1])
    assert t.show(key)["blocks"][0]["text"] == "World"


def test_cli(engine):
    def call(*args, code=0):
        result = CliRunner().invoke(app, ["--project", str(engine.project_root), "todo", *args])
        assert result.exit_code == code, (result.stdout, result.exception)
        return json.loads(result.stdout)["data"]

    key = call("create", "--title", "Mobile")["id"]
    assert call("list", "--state", "new")["count"] == 1
    call("plan", "publish", key, "--payload", json.dumps(PLAN), "--if-revision", "1")
    assert "blocks" not in call("plan", "show", key)
    # Manual complete before tasks are done fails
    call("complete", key, "--if-revision", "2", code=2)
    # Checking the subtask auto-completes both the task and the Todo
    auto = call("plan", "subtask", key, "TD-0001-T1-S1", "--done", "--if-revision", "2")
    assert auto["state"] == "completed"
    assert call("show", key)["state"] == "completed"
    assert call("search", "Mobile", "--state", "planned")["items"] == []
    call("reopen", key, "--if-revision", "3")
    call("plan", "withdraw", key, "--if-revision", "4")
    call("complete", key, "--if-revision", "5", code=2)
    for data in ([], {"state": "completed"}, {"blocks": None}):
        call("edit", key, "--if-revision", "5", "--payload", json.dumps(data), code=2)
    call("edit", key, "--if-revision", "5", "--payload", '{"title":"Test"}')
    file = engine.project_root / "test.mp3"
    file.write_bytes(b"ID3test")
    assert call("attach", key, "--file", str(file), "--if-revision", "6")["blocks"]
    call("plan", "save", key, "--payload", "{}", "--if-revision", "7")


def test_cli_rendered_evidence(engine):
    """THM046. Changing stroke samples alone cannot change projected evidence."""
    from io import BytesIO

    def call(*args):
        result = CliRunner().invoke(app, ["--project", str(engine.project_root), "todo", *args])
        assert result.exit_code == 0, result.stdout
        return json.loads(result.stdout)["data"]

    todos = engine.todos
    key = call("create", "--title", "Layer test")["id"]
    img = b"\xff\xd8\xfftest"
    original = todos.upload(key, 1, "image", "before.jpg", BytesIO(img))
    source = original["blocks"][0]["path"]
    rendered = todos.upload(key, 2, "edited", "after.jpg", BytesIO(img), replace="image")
    mark = {"points": [[0.1, 0.2]], "ink": "#ff0000"}
    block = rendered["blocks"][0]
    block.update(
        alt="Screen caption",
        annotations=[
            {**mark, "tool": "Pin", "number": 3, "text": "Here"},
            {**mark, "tool": "Pin", "number": 4},
            {**mark, "tool": "Pen"},
            {**mark, "tool": "Text", "text": "A label"},
        ],
    )
    before = todos.change(key, "edit", 3, blocks=[block, {"id": "note", "text": "Second"}])
    view = call("show", key)
    assert view == todos.agent_view(before)
    assert view["assets"] == {block["path"]: "image/jpeg"}
    assert view["blocks"][0]["alt"] == "Screen caption"
    assert view["blocks"][0]["pins"] == [
        {"number": 3, "text": "Here", "ref": f"[Pin 3](#pin-{block['id']}-3)"},
        {"number": 4, "text": "", "ref": f"[Pin 4](#pin-{block['id']}-4)"},
    ]
    assert view["blocks"][1]["text"] == "Second"
    assert source not in json.dumps(view)
    before["blocks"][0]["annotations"][2]["points"] *= 1000
    assert todos.agent_view(before) == view
    view["blocks"][0]["alt"] = "Updated caption"
    edited = call(
        "edit", key, "--if-revision", "4", "--payload", json.dumps({"blocks": view["blocks"]})
    )
    saved = todos.show(key)["blocks"][0]
    assert saved["source"] == source and len(saved["annotations"]) == 4
    published = call("plan", "publish", key, "--if-revision", "5", "--payload", json.dumps(PLAN))
    for data in [view, edited, published]:
        for field in ("activity", "uploads", "versions", "annotations", "source", "points"):
            assert f'"{field}"' not in json.dumps(data)


def test_links_and_media(engine, monkeypatch):
    from io import BytesIO

    from groundcontrol.ir.models import NodeKind
    from groundcontrol.ir.todos import TodoRecord
    from groundcontrol.services import todo_media

    t = engine.todos
    assert t.backlinks("S001") == []
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Mobile")
    task = engine.workflows.start_task("feature", "Testing")
    _mark_verified(engine)
    original = engine.repo.compute_snapshot()
    record = t.create("Evidence")
    key = record["id"]
    with pytest.raises(ValueError, match="Invalid publication state"):
        TodoRecord.model_validate(
            {**{k: v for k, v in record.items() if k not in ("progress", "completion_blocked")}, "state": "planned"}
        )
    with pytest.raises(ValueError):
        t.show("TD-missing")
    with pytest.raises(ValueError):
        t.change(key, "edit", 1, blocks=[{"id": "a"}, {"id": "a"}])
    with pytest.raises(ValueError):
        t.change(key, "edit", 1, blocks=[{"id": "a", "path": "../outside"}])
    img = b"\xff\xd8\xfftest"

    def send(op, rev=1, name="a.jpeg", data=img, **kwargs):
        return t.upload(key, rev, op, name, BytesIO(data), **kwargs)

    for op, rev, name in [
        ("/", 1, "a.jpeg"),
        ("x", 2, "a.jpeg"),
        ("x", 1, "a.exe"),
        ("x", 1, "a.wav"),
    ]:
        with pytest.raises(ValueError):
            send(op, rev, name)
    with monkeypatch.context() as m:
        m.setattr(todo_media, "MAX_BYTES", 2)
        with pytest.raises(ValueError):
            send("big")
        assert not list(t.store.folder.rglob("*.jpg"))
    first = send("image")
    assert first == send("image")
    for payload in ("not JSON", '[{"tool":"Text","font_size":0}]'):
        with pytest.raises(ValueError):
            send("invalid-layer", 2, replace="image", layers=payload)
        assert t.show(key) == first
        assert len(list(t.store.folder.rglob("*.jpg"))) == 1
    with pytest.raises(ValueError):
        send("bad", 2, replace="missing")
    second = send("revision", 2, replace="image")
    assert second["blocks"][0]["source"] == first["blocks"][0]["path"]
    path = second["blocks"][0]["path"]
    send("video", 3, "v.mp4", b"1234ftypmp42")
    for ref in (
        dict(path="../arbitrary"),
        dict(path=path, step=5),
        dict(path=path, task_id="TD-0001-T99"),
    ):
        with pytest.raises(ValueError):
            t.change(key, "publish", 4, plan={**PLAN, "evidence": [ref]})
    plan = {**PLAN, "evidence": [dict(path=path, caption="Save", task_id="TD-0001-T1")]}
    t.change(key, "publish", 4, plan=plan, dry_run=True)
    t.change(key, "publish", 4, plan=plan)
    assert t.show(key, plan_only=True)["assets"] == {path: "image/jpeg"}
    assert t.change(key, "edit", 5, blocks=[])["review_changes"]
    with pytest.raises(ValueError):
        t.change(key, "complete", 6, tasks=[task.id], specs=["S999"])
    assert t.show(key)["tasks"] == []
    # Completing with unfinished tasks is rejected
    with pytest.raises(ValueError, match="All non-cancelled plan tasks must be done"):
        t.change(key, "complete", 6, tasks=[task.id], specs=["S001"])
    # Check subtask -> auto-completes task and Todo, then reopen/re-complete with evidence and link work
    done_todo = t.change(key, "subtask_toggle", 6, subtask_id="TD-0001-T1-S1", done=True)
    assert done_todo["state"] == "completed"
    t.change(key, "reopen", 7)
    t.change(key, "complete", 8, tasks=[task.id, task.id], specs=["S001"])
    assert t.backlinks(task.id) == t.backlinks("S001") == [key]
    assert not t.change(key, "unlink", 9, tasks=[task.id])["tasks"]
    assert original == engine.repo.compute_snapshot()
    assert engine.repo.get_task(task.id) == task


def test_storage_failures(engine, monkeypatch):
    from io import BytesIO

    from groundcontrol.services import todos

    t = engine.todos
    key = t.create("Conflict")["id"]
    real = todos.store_upload

    def race(*args):
        t.change(key, "edit", 1, title="Updated")
        return real(*args)

    with monkeypatch.context() as m:
        m.setattr(todos, "store_upload", race)
        with pytest.raises(ValueError, match="revision"):
            t.upload(key, 1, "item", "voice.mp3", BytesIO(b"ID3"))
    with monkeypatch.context() as m:
        m.setattr(type(t.store.folder), "is_symlink", lambda self: True)
        with pytest.raises(ValueError, match="storage"):
            t.show(key)
        m.setattr(type(t.store.folder), "resolve", lambda self: self.parent)
        with pytest.raises(ValueError, match="directory"):
            real(engine.project_root, key, "test.mp3", BytesIO(b"ID3"))


def test_hybrid(engine, monkeypatch):
    class Fake(EmbeddingProvider):
        dimensions = 2
        model_name = "fake"
        calls = []

        def is_available(self):
            return True, ""

        def embed_texts(self, texts, task=None):
            self.calls.append(texts)
            return [[1.0, 0.0] for s in texts]

    provider = Fake()
    t = GroundControlEngine(engine.project_root, embedding_provider=provider).todos
    for _ in range(20):
        t.create("Keyboard Keyboard Keyboard")
    key = t.create("Footer")["id"]
    t.change(key, "publish", 1, plan=PLAN)
    with pytest.raises(ValueError):
        t.search(states=["invalid"])
    monkeypatch.delenv("GROUNDCONTROL_TODO_EMBEDDINGS", raising=False)
    assert t.search("keyboard")["mode"] == "lexical"
    assert not provider.calls
    assert t.search(key, states=["new"])["count"] == 0
    assert t.search(key)["count"] == 1
    monkeypatch.setenv("GROUNDCONTROL_TODO_EMBEDDINGS", "1")
    assert t.search("keyboard", states=["planned"], limit=1)["items"][0]["id"] == key
    assert "Keyboard Keyboard" not in str(provider.calls)
    assert t.search("synonym", states=["planned"], mode="semantic")["count"] == 1
    assert provider.calls[-1] == ["synonym"]
    t.change(key, "subtask_toggle", 2, subtask_id="TD-0001-T1-S1", done=True)
    assert not t.search("keyboard", states=["planned"])["items"]
    assert t.search("keyboard", states=["completed"])["count"] == 1
    provider.is_available = lambda: (False, "offline")
    assert t.search("keyboard")["fallback_reason"] == "offline"


def test_preview(tmp_path, monkeypatch):
    from unittest.mock import MagicMock

    from groundcontrol.services import todo_preview as p

    monkeypatch.setenv(
        "GROUNDCONTROL_PREVIEWS",
        json.dumps(
            {
                "bad": {"argv": [], "url": "file:///x"},
                "local": {"argv": ["app"], "url": "http://127.0.0.1:9988"},
            }
        ),
    )
    assert p.previews(tmp_path)
    with pytest.raises(ValueError):
        p.previews(tmp_path, "start", "bad")
    with monkeypatch.context() as m:
        m.setattr(p.socket, "create_connection", MagicMock(side_effect=[OSError(), MagicMock()]))
        assert not p._ready(1) and p._ready(1)
    proc = MagicMock()
    proc.poll.return_value = None
    monkeypatch.setattr(p.subprocess, "Popen", MagicMock(return_value=proc))
    monkeypatch.setattr(p, "_ready", MagicMock(side_effect=[False, True]))
    assert p.previews(tmp_path, "start", "local")["owned"]
    p._cleanup()
    proc.terminate.assert_called_once()
    monkeypatch.setattr(p, "_ready", lambda _: False)
    monkeypatch.setattr(p.time, "sleep", lambda _: None)
    with pytest.raises(ValueError):
        p.previews(tmp_path, "start", "local")
    assert p.previews(tmp_path, "stop", "local") == {}


def test_dashboard(engine):
    import asyncio
    from io import BytesIO
    from types import SimpleNamespace

    from fastapi import HTTPException
    from nicegui import ui
    from nicegui.testing.user_simulation import user_simulation

    from groundcontrol.dashboard import app as dashboard
    from groundcontrol.dashboard.pages.search import _route_for_result
    from groundcontrol.dashboard.state import configure_context
    from groundcontrol.ir.models import NodeKind

    configure_context(engine.project_root)

    def run(action, **data):
        return api._request(dict(action=action, **data), api._TOKEN)

    key = run("create", title="Test todo")["id"]
    assert run("list")["count"] == 1
    assert run("show", id=key)["state"] == "new"
    assert isinstance(run("profiles"), list)
    run("edit", id=key, title="Testing", revision=1)
    with pytest.raises(HTTPException):
        run("complete", id=key, revision=2)
    file = SimpleNamespace(filename="sound.wav", file=BytesIO(b"RIFF1234WAVE"))
    saved = api._upload(key, 2, "voice", file, api._TOKEN)
    path = saved["blocks"][0]["path"]
    assert api._media(key, path.split("/")[-1]).media_type == "audio/wav"
    with pytest.raises(HTTPException):
        api._media(key, "missing")
    with pytest.raises(HTTPException):
        api._upload(key, 2, "stale", file, api._TOKEN)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Mobile")
    task = engine.workflows.start_task("feature", "Testing")
    run("link", id=key, revision=3, specs=["S001"], tasks=[task.id])
    assert (
        _route_for_result({"entity_type": "todo", "id": key, "anchor": "plan"})
        == f"/todos/{key}#plan"
    )
    configure_context(engine.project_root, read_only=True)
    with pytest.raises(HTTPException):
        run("create", title="Denied")

    async def scenario():
        async with user_simulation() as user:
            dashboard.register_all_pages(force=True)
            for route in ["/todos", f"/todos/{key}"]:
                await user.open(route)
                element = next(iter(user.find(api._Todos).elements))
                assert element.props["readonly"]
            await user.open("/search")
            with user.client:
                combo = next(s for s in user.find(ui.select).elements if "todo" in s.options)
                combo.set_value("todo")
                await user.should_see("Testing")
            for url in ("/specs/S001", f"/tasks/{task.id}"):
                await user.open(url)
                await user.should_see(key)

    asyncio.run(scenario())


@pytest.mark.parametrize("state", ["new", "planned", "failed", "completed"])
def test_deletion_guard(engine, state):
    """THM045. Only current revisions of editable records can be removed."""
    from groundcontrol.ir.models import NodeKind

    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Linked spec")
    _mark_verified(engine)
    todos = engine.todos
    key = todos.create("UniqueNeedle")["id"]
    record = todos.change(key, "link", 1, specs=["S001"])
    if state != "new":
        record = todos.change(key, "publish", record["revision"], plan=PLAN)
    if state == "failed":
        record = todos.change(
            key, "task_status", record["revision"], task_id="TD-0001-T1", status="failed"
        )
    if state == "completed":
        record = todos.change(
            key, "subtask_toggle", record["revision"], subtask_id="TD-0001-T1-S1", done=True
        )
    rev = record["revision"]
    for invalid in [rev - 1, rev + 1]:
        with pytest.raises(ValueError, match="Conflict"):
            todos.change(key, "delete", invalid)
        assert todos.show(key) == record
    if state == "completed":
        with pytest.raises(ValueError, match="Reopen"):
            todos.change(key, "delete", rev)
        assert todos.show(key) == record
        return
    assert todos.change(key, "delete", rev, dry_run=True)["id"] == key
    assert todos.show(key) == record
    todos.change(key, "delete", rev)
    assert todos.search("UniqueNeedle")["count"] == 0
    assert todos.backlinks("S001") == []
    with pytest.raises(ValueError, match="Unknown Todo"):
        todos.show(key)
    assert todos.create("Replacement")["id"] != key


def test_work_choices(engine):
    from groundcontrol.dashboard.state import configure_context
    from groundcontrol.ir.models import NodeKind

    configure_context(engine.project_root)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Mobile")
    task = engine.workflows.start_task("feature", "Mobile layout")
    choices = api._request({"action": "link_options"}, api._TOKEN)
    assert {"id": task.id, "name": "Mobile layout", "kind": "tasks"} in choices
    assert {"id": "S001", "name": "Mobile", "kind": "specs"} in choices
    configure_context(engine.project_root, read_only=True)
    with pytest.raises(api.HTTPException) as exc:
        api._request({"action": "delete", "id": "TD-0001", "revision": 1}, api._TOKEN)
    assert exc.value.status_code == 403


def test_plan_v2_validation_and_legacy_migration(engine):
    import sqlite3
    from contextlib import closing

    from groundcontrol.ir.todos import PlanSubtask, PlanTask, TodoPlan, migrate_legacy_plan

    base_task = PLAN["tasks"][0]
    assert PlanSubtask(id="T1-S1", title="Sub").done is False
    # Duplicate task IDs
    with pytest.raises(ValueError, match="Task IDs must be unique"):
        TodoPlan.model_validate({**PLAN, "tasks": [base_task, base_task]})
    # Invalid subtask prefix and empty suffix
    for bad_id in ("OTHER-S1", "T1-"):
        with pytest.raises(ValueError, match="prefix"):
            PlanTask.model_validate({**base_task, "id": "T1", "subtasks": [{"id": bad_id, "title": "x"}]})
    # Duplicate subtask IDs inside task
    with pytest.raises(ValueError, match="Subtask IDs must be unique"):
        PlanTask.model_validate(
            {
                **base_task,
                "id": "T1",
                "subtasks": [
                    {"id": "T1-S1", "title": "a"},
                    {"id": "T1-S1", "title": "b"},
                ],
            }
        )
    # Cannot mark a task done while subtasks are unchecked
    with pytest.raises(ValueError, match="subtasks remain unchecked"):
        PlanTask.model_validate({**base_task, "status": "done"})
    # Invalid task status and empty per-task acceptance/verification
    with pytest.raises(ValueError):
        PlanTask.model_validate({**base_task, "status": "unknown"})
    for field in ("acceptance", "verification"):
        with pytest.raises(ValueError):
            PlanTask.model_validate({**base_task, field: []})
    # TodoRecord state invariants
    from groundcontrol.ir.todos import TodoRecord

    sample = engine.todos.create("InvariantCheck")
    sample_base = {k: v for k, v in sample.items() if k not in ("progress", "completion_blocked")}
    with pytest.raises(ValueError, match="All non-cancelled plan tasks must be done"):
        TodoRecord.model_validate({**sample_base, "state": "completed", "plan": PLAN})
    with pytest.raises(ValueError, match="at least one failed task"):
        TodoRecord.model_validate({**sample_base, "state": "failed", "plan": PLAN})
    failed_plan = {**PLAN, "tasks": [{**base_task, "status": "failed"}]}
    with pytest.raises(ValueError, match="must be in the failed state"):
        TodoRecord.model_validate({**sample_base, "state": "planned", "plan": failed_plan})
    # Duplicate subtask ID across two tasks with overlapping prefix
    with pytest.raises(ValueError, match="Subtask IDs must be unique"):
        TodoPlan.model_validate(
            {
                **PLAN,
                "tasks": [
                    {**base_task, "id": "T1", "subtasks": [{"id": "T1-2-S1", "title": "a"}]},
                    {**base_task, "id": "T1-2", "subtasks": [{"id": "T1-2-S1", "title": "b"}]},
                ],
            }
        )
    # Non-dict / already-v2 passthrough and non-dict evidence item
    assert migrate_legacy_plan(None) is None
    assert migrate_legacy_plan(PLAN) == PLAN
    raw_with_bad_ev = {"problem": "p", "outcome": "o", "steps": ["s"], "evidence": ["keep"]}
    assert migrate_legacy_plan(raw_with_bad_ev)["evidence"] == ["keep"]
    from groundcontrol.ir.todos import TodoRecord

    with pytest.raises(ValueError):
        TodoRecord.model_validate("not-a-dict")
    # Legacy v1 plan row in SQLite migrates losslessly for show() and search()
    legacy_plan = {
        "problem": "Legacy problem",
        "outcome": "Legacy outcome",
        "steps": ["First legacy step", "Second legacy step"],
        "acceptance": ["Legacy acceptance"],
        "verification": ["Legacy verification"],
        "evidence": [{"path": ".spec/todos/TD-0001/media/x.png", "step": 2, "caption": "Ref"}],
        "notes": "Legacy note",
    }
    key = engine.todos.create("LegacyTodo")["id"]
    with closing(sqlite3.connect(engine.todos.store.path)) as db, db:
        row = json.loads(db.execute("SELECT body FROM records WHERE id=?", (key,)).fetchone()[0])
        row.update(state="planned", plan=legacy_plan, draft=legacy_plan, versions=[legacy_plan], version=1)
        db.execute("UPDATE records SET state='planned', body=? WHERE id=?", (json.dumps(row), key))
    loaded = engine.todos.show(key)
    assert loaded["plan"]["tasks"][0]["id"] == "T1"
    assert loaded["plan"]["tasks"][1]["title"] == "Second legacy step"
    assert loaded["plan"]["evidence"][0]["task_id"] == "T2"
    assert loaded["progress"]["total_tasks"] == 2
    assert loaded["progress"]["progress_pct"] == 0
    # Re-save via service to verify FTS5 search indexes migrated v2 fields (assign workflow_id)
    repub = {
        **loaded["plan"],
        "tasks": [{**t, "workflow_id": "feature"} for t in loaded["plan"]["tasks"]],
        "evidence": [],
    }
    engine.todos.change(key, "publish", loaded["revision"], plan=repub)
    assert engine.todos.search("Second legacy step", states=["planned"])["count"] == 1
    # Legacy completed v1 row migrates tasks as done (100%)
    done_key = engine.todos.create("LegacyDone")["id"]
    with closing(sqlite3.connect(engine.todos.store.path)) as db, db:
        row = json.loads(db.execute("SELECT body FROM records WHERE id=?", (done_key,)).fetchone()[0])
        row.update(state="completed", plan=legacy_plan, version=1)
        db.execute("UPDATE records SET state='completed', body=? WHERE id=?", (json.dumps(row), done_key))
    done_loaded = engine.todos.show(done_key)
    assert done_loaded["state"] == "completed"
    assert all(t["status"] == "done" for t in done_loaded["plan"]["tasks"])
    assert done_loaded["progress"]["progress_pct"] == 100


def test_progress_math_and_fast_cli(engine):
    from groundcontrol.services.todos import derive_todo_state, plan_progress, task_progress

    assert derive_todo_state(None) == "new"

    t_empty = dict(id="T1", title="No sub", status="pending", subtasks=[])
    assert task_progress(t_empty)["progress_pct"] == 0
    assert task_progress({**t_empty, "status": "in_progress"})["progress_pct"] == 0
    assert task_progress({**t_empty, "status": "failed"})["progress_pct"] == 0
    assert task_progress({**t_empty, "status": "done"})["progress_pct"] == 100
    t_part = dict(
        id="T2",
        title="Two of three",
        status="in_progress",
        subtasks=[
            dict(id="T2-S1", title="a", done=True),
            dict(id="T2-S2", title="b", done=True),
            dict(id="T2-S3", title="c", done=False),
        ],
    )
    tp = task_progress(t_part)
    assert tp["done_subtasks"] == 2 and tp["total_subtasks"] == 3 and tp["progress_pct"] == 67

    p_done = plan_progress(dict(tasks=[{**t_empty, "status": "done"}]))
    assert p_done["execution_state"] == "done" and p_done["progress_pct"] == 100
    p_fail = plan_progress(dict(tasks=[{**t_empty, "status": "failed"}]))
    assert p_fail["execution_state"] == "failed" and p_fail["has_failures"] is True
    p_pend = plan_progress(dict(tasks=[t_empty]))
    assert p_pend["execution_state"] == "pending" and p_pend["progress_pct"] == 0

    def call(*args, code=0):
        result = CliRunner().invoke(app, ["--project", str(engine.project_root), "todo", *args])
        assert result.exit_code == code, (result.stdout, result.exception)
        return json.loads(result.stdout)["data"]

    assert engine.todos.active_plans() == []
    key = call("create", "--title", "Macro")["id"]
    call("plan", "tasks", key, code=2)  # No published plan yet
    call("plan", "next", key, code=2)  # No published plan yet
    multi_plan = {
        "problem": "Macro problem",
        "outcome": "Macro outcome",
        "tasks": [
            {
                "id": f"{key}-T1",
                "title": "First task",
                "description": "Details 1",
                "workflow_id": "feature",
                "status": "pending",
                "acceptance": ["AC 1"],
                "verification": ["VF 1"],
                "notes": "Initial note",
                "subtasks": [
                    {"id": f"{key}-T1-S1", "title": "Sub 1", "done": False},
                    {"id": f"{key}-T1-S2", "title": "Sub 2", "done": False},
                ],
            },
            {
                "id": f"{key}-T2",
                "title": "Second task",
                "description": "Details 2",
                "workflow_id": "bugfix",
                "status": "pending",
                "acceptance": ["AC 2"],
                "verification": ["VF 2"],
                "notes": "",
                "subtasks": [],
            },
        ],
    }
    call("plan", "publish", key, "--payload", json.dumps(multi_plan), "--if-revision", "1")
    listing = call("plan", "tasks", key)
    assert len(listing["tasks"]) == 2
    assert "tasks" not in listing["progress"]
    assert "acceptance" not in listing["tasks"][0]
    full_listing = call("plan", "tasks", key, "--full")
    assert full_listing["tasks"][0]["acceptance"] == ["AC 1"]
    single = call("plan", "tasks", key, "--task", f"{key}-T2", "--full")
    assert [t["id"] for t in single["tasks"]] == [f"{key}-T2"]
    assert single["tasks"][0]["acceptance"] == ["AC 2"]
    call("plan", "tasks", key, "--task", "NO-SUCH-TASK", code=2)
    call("plan", "tasks", key, "--status", "bogus", code=2)
    assert call("plan", "tasks", key, "--status", "in_progress")["tasks"] == []
    assert engine.todos.active_plans() == []

    # `plan next` picks the first pending task when none is in_progress
    nxt0 = call("plan", "next", key)
    assert nxt0["next_task"]["id"] == f"{key}-T1"
    assert nxt0["next_task"]["acceptance"] == ["AC 1"]
    assert "tasks" not in nxt0["progress"]

    # Dry-run does not mutate and returns compact payload without blocks/assets
    dry = call(
        "plan", "task-status", key, f"{key}-T1", "--status", "in_progress",
        "--if-revision", "2", "--notes", "Working", "--dry-run",
    )
    assert dry["progress"]["execution_state"] == "in_progress"
    assert "blocks" not in dry and "assets" not in dry
    assert engine.todos.show(key)["revision"] == 2

    # Real task status update + --append-note
    updated = call(
        "plan", "task-status", key, f"{key}-T1", "--status", "in_progress",
        "--if-revision", "2", "--notes", "Working", "--append-note", "Step A",
    )
    assert updated["revision"] == 3
    assert "blocks" not in updated and "assets" not in updated
    assert updated["updated_tasks"][0]["notes"] == "Working\nStep A"
    assert len(call("plan", "tasks", key, "--status", "in_progress")["tasks"]) == 1
    assert call("plan", "next", key)["next_task"]["id"] == f"{key}-T1"

    # Stale revision and unknown task/subtask fail
    call("plan", "task-status", key, f"{key}-T1", "--status", "done", "--if-revision", "2", code=2)
    call("plan", "task-status", key, "MISSING", "--status", "done", "--if-revision", "3", code=2)
    call("plan", "task-status", key, f"{key}-T1", "--status", "bogus", "--if-revision", "3", code=2)
    call("plan", "subtask", key, "MISSING-S1", "--done", "--if-revision", "3", code=2)

    # Batch subtask check updates both task % (100%), auto-marks T1 done, and global % (50%)
    checked = call("plan", "subtask", key, f"{key}-T1-S1", f"{key}-T1-S2", "--done", "--if-revision", "3")
    assert checked["revision"] == 4
    assert "blocks" not in checked and "assets" not in checked
    assert {s["id"]: s["done"] for s in checked["updated_subtasks"]} == {
        f"{key}-T1-S1": True,
        f"{key}-T1-S2": True,
    }
    assert checked["progress"]["tasks"][0]["progress_pct"] == 100
    assert checked["progress"]["tasks"][0]["status"] == "done"
    assert checked["progress"]["progress_pct"] == 50

    # Uncheck both subtasks in one revision -> T1 automatically reverts to in_progress
    unchecked = call("plan", "subtask", key, f"{key}-T1-S1", f"{key}-T1-S2", "--undone", "--if-revision", "4")
    assert unchecked["revision"] == 5
    assert unchecked["progress"]["tasks"][0]["status"] == "in_progress"
    assert unchecked["progress"]["progress_pct"] == 0

    # Active plans returns this macro-task (now T1 is in_progress)
    active = engine.todos.active_plans()
    assert len(active) == 1 and active[0]["id"] == key
    assert active[0]["progress"]["progress_pct"] == 0
    assert active[0]["active_tasks"][0]["id"] == f"{key}-T1"

    # Marking done without --check-subtasks fails while subtasks remain unchecked
    call("plan", "task-status", key, f"{key}-T1", "--status", "done", "--if-revision", "5", code=2)

    # Batch task-status with --check-subtasks completes all tasks AND auto-completes Todo
    finished = call(
        "plan", "task-status", key, f"{key}-T1", f"{key}-T2",
        "--status", "done", "--check-subtasks", "--append-note", "Verified",
        "--if-revision", "5",
    )
    assert finished["revision"] == 6
    assert finished["state"] == "completed"
    assert finished["progress"]["progress_pct"] == 100
    assert all(t["unchecked_subtasks"] == 0 for t in finished["updated_tasks"])
    assert finished["updated_tasks"][1]["notes"] == "Verified"
    assert call("plan", "next", key)["next_task"] is None

    # Reopen, test failed state and automatic recovery
    call("reopen", key, "--if-revision", "6")
    failed = call("plan", "task-status", key, f"{key}-T2", "--status", "failed", "--if-revision", "7")
    assert failed["state"] == "failed"
    recovered = call("plan", "task-status", key, f"{key}-T2", "--status", "pending", "--if-revision", "8")
    assert recovered["state"] == "planned"
    # Revert for dashboard API checks
    call("plan", "task-status", key, f"{key}-T1", "--status", "in_progress", "--if-revision", "9")
    call("plan", "subtask", key, f"{key}-T1-S1", f"{key}-T1-S2", "--undone", "--if-revision", "10")

    # Dashboard API endpoints honor read-only and mutate when writable
    from groundcontrol.dashboard.state import configure_context

    configure_context(engine.project_root)
    res = api._request(
        {"action": "subtask_toggle", "id": key, "revision": 11, "subtask_id": f"{key}-T1-S1", "done": True},
        api._TOKEN,
    )
    assert res["progress"]["progress_pct"] == 25
    res2 = api._request(
        {"action": "task_status", "id": key, "revision": 12, "task_id": f"{key}-T2", "status": "done"},
        api._TOKEN,
    )
    assert res2["progress"]["progress_pct"] == 75
    configure_context(engine.project_root, read_only=True)
    with pytest.raises(api.HTTPException) as exc:
        api._request(
            {"action": "task_status", "id": key, "revision": 13, "task_id": f"{key}-T2", "status": "failed"},
            api._TOKEN,
        )
    assert exc.value.status_code == 403


def test_workflow_id_blocked_cancelled_and_spec_run_gate(engine):
    from groundcontrol.dashboard.state import configure_context
    from groundcontrol.ir.models import Lockfile

    def call(*args, code=0):
        result = CliRunner().invoke(app, ["--project", str(engine.project_root), "todo", *args])
        assert result.exit_code == code, (result.stdout, result.exception)
        return json.loads(result.stdout)["data"]

    key = call("create", "--title", "Gated Todo")["id"]
    bad_plan = {
        "problem": "Missing workflow",
        "outcome": "Rejected",
        "tasks": [
            {
                "id": f"{key}-T1",
                "title": "No workflow",
                "status": "pending",
                "acceptance": ["AC"],
                "verification": ["VF"],
                "subtasks": [],
            }
        ],
    }
    call("plan", "publish", key, "--payload", json.dumps(bad_plan), "--if-revision", "1", code=2)

    valid_plan = {
        "problem": "Gated execution",
        "outcome": "Verified completion",
        "tasks": [
            {
                "id": f"{key}-T1",
                "title": "Primary task",
                "workflow_id": "feature",
                "status": "pending",
                "acceptance": ["AC"],
                "verification": ["VF"],
                "subtasks": [{"id": f"{key}-T1-S1", "title": "Step", "done": False}],
            },
            {
                "id": f"{key}-T2",
                "title": "Obsolete task",
                "workflow_id": "refactor",
                "status": "pending",
                "acceptance": ["AC"],
                "verification": ["VF"],
                "subtasks": [],
            },
        ],
    }
    call("plan", "publish", key, "--payload", json.dumps(valid_plan), "--if-revision", "1")

    # Blocked with valid/invalid approval ID, surfaced by `plan next`
    call("plan", "task-status", key, f"{key}-T1", "--status", "blocked", "--approval", "BAD", "--if-revision", "2", code=2)
    blocked = call("plan", "task-status", key, f"{key}-T1", "--status", "blocked", "--approval", "APR-054", "--if-revision", "2")
    assert blocked["progress"]["execution_state"] == "blocked"
    assert blocked["updated_tasks"][0]["approval_id"] == "APR-054"
    nxt = call("plan", "next", key)
    assert nxt["next_task"]["id"] == f"{key}-T1"
    assert nxt["next_task"]["approval_id"] == "APR-054"

    # Cancel T2 -> excluded from active denominator (total_tasks = 1)
    cancelled = call("plan", "task-status", key, f"{key}-T2", "--status", "cancelled", "--if-revision", "3")
    assert cancelled["progress"]["total_tasks"] == 1
    assert cancelled["progress"]["status_counts"]["cancelled"] == 1

    # Unverified snapshot blocks auto-completion and manual complete!
    engine.repo.save_lockfile(Lockfile())
    still_planned = call("plan", "subtask", key, f"{key}-T1-S1", "--done", "--if-revision", "4")
    assert still_planned["state"] == "planned"
    assert "spec run" in still_planned["completion_blocked"]
    assert still_planned["progress"]["tasks"][0]["status"] == "done"
    assert call("plan", "show", key)["completion_blocked"]
    assert call("plan", "tasks", key)["completion_blocked"]
    call("complete", key, "--if-revision", "5", code=2)

    # Once snapshot is verified, manual complete succeeds
    _mark_verified(engine)
    completed = call("complete", key, "--if-revision", "5")
    assert completed["state"] == "completed"

    # Dashboard workflows endpoint returns blueprint IDs
    configure_context(engine.project_root, read_only=True)
    wfs = api._request({"action": "workflows"}, api._TOKEN)
    assert "feature" in wfs


def test_find_todos_and_overview_entry_metadata_and_prompt_prefs(engine):
    """TD-0021: find_todos/overview_feed expose progress & timestamps; UiPreferences persists prompts."""
    _mark_verified(engine)
    unplanned = engine.todos.create("Unplanned item")
    planned = engine.todos.create("Planned item")
    engine.todos.change(planned["id"], "publish", 1, plan={
        "problem": "P",
        "outcome": "O",
        "tasks": [
            {
                "id": f"{planned['id']}-T1",
                "title": "Done task",
                "workflow_id": "feature",
                "status": "done",
                "acceptance": ["A"],
                "verification": ["V"],
                "subtasks": [],
            },
            {
                "id": f"{planned['id']}-T2",
                "title": "Pending task",
                "workflow_id": "feature",
                "status": "pending",
                "acceptance": ["A"],
                "verification": ["V"],
                "subtasks": [],
            },
        ],
    })
    completed = engine.todos.create("Completed item")
    engine.todos.change(completed["id"], "publish", 1, plan={
        "problem": "P",
        "outcome": "O",
        "tasks": [
            {
                "id": f"{completed['id']}-T1",
                "title": "Only task",
                "workflow_id": "feature",
                "status": "done",
                "acceptance": ["A"],
                "verification": ["V"],
                "subtasks": [],
            }
        ],
    })

    by_id = {row["id"]: row for row in engine.todos.search()["items"]}
    assert by_id[unplanned["id"]]["has_plan"] is False
    assert by_id[unplanned["id"]]["total_tasks"] == 0
    assert by_id[unplanned["id"]]["done_tasks"] == 0
    assert by_id[unplanned["id"]]["progress_pct"] == 0
    assert by_id[unplanned["id"]]["created_at"]

    assert by_id[planned["id"]]["has_plan"] is True
    assert by_id[planned["id"]]["total_tasks"] == 2
    assert by_id[planned["id"]]["done_tasks"] == 1
    assert by_id[planned["id"]]["progress_pct"] == 50
    assert by_id[planned["id"]]["created_at"]

    assert by_id[completed["id"]]["has_plan"] is True
    assert by_id[completed["id"]]["progress_pct"] == 100

    feed_by_id = {
        row["id"]: row
        for row in engine.todo_feed(include_new=True, limit=50)["items"]
    }
    assert feed_by_id[unplanned["id"]]["created_at"]
    assert feed_by_id[unplanned["id"]]["completed_at"] is None
    assert feed_by_id[completed["id"]]["completed_at"] is not None

    snap_before = engine.status()["current_snapshot"]
    prefs = engine.get_ui_preferences()
    assert "{id}" in prefs.todo_prompt_create
    assert prefs.todo_prompt_modify.rstrip().endswith(":")
    assert prefs.todo_prompt_implement.startswith("Proceed with implementing")
    assert "{id}" in prefs.todo_prompt_implement
    updated = engine.update_ui_preferences(
        todo_prompt_create="Create {id}",
        todo_prompt_modify="Modify {id}: ",
        todo_prompt_implement="Implement {id}",
    )
    assert updated.todo_prompt_create == "Create {id}"
    assert engine.get_ui_preferences().todo_prompt_modify == "Modify {id}: "
    assert engine.get_ui_preferences().todo_prompt_implement == "Implement {id}"
    assert engine.status()["current_snapshot"] == snap_before


def test_plan_task_spec_ids_validation_and_tracking(engine):
    from groundcontrol.ir.models import NodeKind
    from groundcontrol.ir.todos import migrate_legacy_plan

    engine.create_node(
        node_id="S001",
        kind=NodeKind.spec,
        title="Tracked spec",
        scope="todos",
        payload={
            "spec_schema": "sdd-v1",
            "intent": "Test spec_ids.",
            "requirements": [
                {"id": "R01", "pattern": "ubiquitous", "statement": "The system SHALL track S001."}
            ],
            "scenarios": [
                {"name": "Track", "given": "S001 exists", "when": "published", "then": "accepted"}
            ],
        },
    )

    # Missing Todo DB yields empty tracked spec set
    assert engine.todos.tracked_spec_ids() == set()

    # Legacy migration sets spec_ids=[]
    migrated = migrate_legacy_plan(
        {"problem": "P", "outcome": "O", "steps": ["Step 1"]}
    )
    assert migrated["tasks"][0]["spec_ids"] == []

    # Unknown spec_id rejected on publish
    todo = engine.todos.create("Track specs")
    tid = todo["id"]
    with pytest.raises(ValueError, match="unknown specification ID"):
        engine.todos.change(
            tid,
            "publish",
            1,
            plan={
                "problem": "P",
                "outcome": "O",
                "tasks": [
                    {
                        "id": f"{tid}-T1",
                        "title": "Bad spec ref",
                        "workflow_id": "feature",
                        "status": "pending",
                        "spec_ids": ["S999"],
                        "acceptance": ["A"],
                        "verification": ["V"],
                    }
                ],
            },
        )

    # Deduplication and projection across plan_tasks / next_plan_task / compact_plan_update
    pub = engine.todos.change(
        tid,
        "publish",
        1,
        plan={
            "problem": "P",
            "outcome": "O",
            "tasks": [
                {
                    "id": f"{tid}-T1",
                    "title": "Track S001",
                    "workflow_id": "feature",
                    "status": "pending",
                    "spec_ids": ["S001", "S001"],
                    "acceptance": ["A"],
                    "verification": ["V"],
                }
            ],
        },
    )
    assert pub["plan"]["tasks"][0]["spec_ids"] == ["S001"]
    assert engine.todos.plan_tasks(tid)["tasks"][0]["spec_ids"] == ["S001"]
    assert engine.todos.next_plan_task(tid)["next_task"]["spec_ids"] == ["S001"]
    assert engine.todos.tracked_spec_ids() == set()

    upd = engine.todos.compact_plan_update(
        engine.todos.change(tid, "task_status", 2, task_ids=[f"{tid}-T1"], status="in_progress"),
        task_ids=[f"{tid}-T1"],
    )
    assert upd["updated_tasks"][0]["spec_ids"] == ["S001"]
    assert engine.todos.tracked_spec_ids() == {"S001"}


def _stored_body(engine, key):
    with engine.todos.store.session() as db:
        return db.execute("SELECT body FROM records WHERE id=?", (key,)).fetchone()[0]


def _inbox_rows(engine, *args, **kwargs):
    return [row for section in engine.todos.inbox(*args, **kwargs)["sections"] for row in section["items"]]


def _inbox_levels(engine, **kwargs):
    return [(r["id"], r.get("priority")) for r in _inbox_rows(engine, **kwargs)]


def test_priority_is_stored_apart_from_the_record(engine):
    """TD-0032: a level applies to new Todos only and leaves the record untouched."""
    todos = engine.todos
    key = todos.create("Idea")["id"]
    before = _stored_body(engine, key)
    assert _inbox_levels(engine) == [(key, "normal")]
    for level in ("low", "normal", "low"):
        assert todos.set_priority(key, level) == {"id": key, "priority": level}
        assert _inbox_levels(engine) == [(key, level)]
    assert _stored_body(engine, key) == before

    for bad_key, level, message in (
        (key, "high", "Invalid priority"),
        (key, None, "Invalid priority"),
        ("TD-9999", "low", "Unknown Todo"),
    ):
        with pytest.raises(ValueError, match=message):
            todos.set_priority(bad_key, level)
    assert _inbox_levels(engine) == [(key, "low")]

    # Publishing suspends the level; withdrawing the plan applies it again.
    todos.change(key, "publish", 1, plan=PLAN)
    assert _inbox_levels(engine) == [(key, None)]
    with pytest.raises(ValueError, match="only while a Todo is new"):
        todos.set_priority(key, "normal")
    todos.change(key, "withdraw", 2)
    assert _inbox_levels(engine) == [(key, "low")]

    todos.change(key, "delete", 3)
    with todos.store.session() as db:
        assert todos.store.priorities(db) == {}


def test_priority_in_existing_database(engine):
    """TD-0032: databases created before priorities keep working."""
    key = engine.todos.create("Old")["id"]
    with engine.todos.store.session(write=True) as db:
        db.execute("DROP TABLE priorities")
    assert _inbox_levels(engine) == [(key, "normal")]
    engine.todos.set_priority(key, "low")
    assert _inbox_levels(engine) == [(key, "low")]
    # A level that is no longer offered counts as Normal.
    with engine.todos.store.session(write=True) as db:
        engine.todos.store.save_priority(db, key, "high")
    assert _inbox_levels(engine, priorities=["normal"]) == [(key, "normal")]


def test_inbox_order_filter_and_sections(engine):
    """Low closes the New section; filter and order apply before a section is cut."""
    todos = engine.todos
    empty = todos.inbox()
    assert empty["count"] == 0
    assert [s["state"] for s in empty["sections"]] == ["new", "planned", "failed", "completed"]
    keys = [todos.create(f"Note {i}")["id"] for i in range(51)]
    planned = todos.create("Note planned")["id"]
    todos.change(planned, "publish", 1, plan=PLAN)
    recent = keys[50]
    todos.set_priority(recent, "low")

    found = todos.inbox()
    new, plans = found["sections"][:2]
    assert found["count"] == 52
    assert (new["count"], new["low_count"], len(new["items"])) == (51, 1, 45)
    assert (plans["count"], plans["low_count"]) == (1, 0)
    assert [r["id"] for r in plans["items"]] == [planned]
    whole = todos.inbox(limits={"new": 90})["sections"][0]["items"]
    assert [r["id"] for r in whole] == [*keys[49::-1], recent]
    assert new["items"] == whole[:45]

    # A Todo that leaves the state between two loads makes no other one repeat or disappear.
    todos.change(keys[49], "publish", 1, plan=PLAN)
    after = todos.inbox(limits={"new": 90})["sections"]
    assert [r["id"] for r in after[0]["items"]] == [*keys[48::-1], recent]
    assert {r["id"] for r in after[1]["items"]} == {keys[49], planned}

    assert _inbox_levels(engine, priorities=["low"], states=["new"]) == [(recent, "low")]
    assert todos.inbox(priorities=["normal"])["count"] == 51
    rows = _inbox_rows(engine, "Note 50", mode="lexical", priorities=["low"], states=["new"])
    assert [r["id"] for r in rows] == [recent]
    for invalid in (
        {"priorities": ["urgent"]},
        {"limits": {"new": 0}},
        {"limits": {"new": "9"}},
        {"limits": {"new": True}},
        {"limits": {"x": 9}},
        {"states": ["x"]},
    ):
        with pytest.raises(ValueError, match="Invalid"):
            todos.inbox(**invalid)


def test_priority_is_hidden_from_agents(engine, monkeypatch):
    """TD-0032: every agent-facing output is identical whatever the user chooses."""
    monkeypatch.chdir(engine.project_root)
    first = engine.todos.create("First idea")["id"]
    engine.todos.create("Second idea")
    planned = engine.todos.create("Planned idea")["id"]
    engine.todos.change(planned, "publish", 1, plan=PLAN)
    commands = (
        ["todo", "list"],
        ["todo", "list", "--state", "new"],
        ["todo", "search", "idea"],
        ["todo", "show", first],
        ["todo", "plan", "show", planned],
        ["schema", "--kind", "todo"],
        ["bootstrap"],
    )

    def outputs():
        results = [CliRunner().invoke(app, command) for command in commands]
        assert all(r.exit_code == 0 for r in results)
        return [r.output for r in results]

    before = outputs()
    assert "priorit" not in "".join(before[:-1]).lower()
    for level in ("low", "normal"):
        engine.todos.set_priority(first, level)
        assert outputs() == before


def test_priority_dashboard_transport(engine):
    """TD-0032: the page reads and writes levels; read-only and stale pages cannot write."""
    from groundcontrol.dashboard.state import configure_context

    configure_context(engine.project_root)
    key = engine.todos.create("Idea")["id"]

    def run(action, token=api._TOKEN, **data):
        return api._request(dict(action=action, **data), token)

    assert run("priority", id=key, priority="low") == {"id": key, "priority": "low"}
    assert run("list")["sections"][0]["items"][0]["priority"] == "low"
    assert run("list", priorities=["normal"])["count"] == 0
    for payload, status in (
        ({"id": key, "priority": "urgent"}, 422),
        ({"id": key}, 422),
        ({"id": key, "priority": "normal", "token": "stale"}, 403),
    ):
        with pytest.raises(api.HTTPException) as exc:
            run("priority", **payload)
        assert exc.value.status_code == status
    configure_context(engine.project_root, read_only=True)
    with pytest.raises(api.HTTPException) as exc:
        run("priority", id=key, priority="normal")
    assert exc.value.status_code == 403
    assert run("list")["sections"][0]["items"][0]["priority"] == "low"


def _publish_tasks(engine, title, *statuses):
    todo = engine.todos.create(title)
    tasks = [
        {
            "id": f"{todo['id']}-T{n}", "title": f"Task {n}", "workflow_id": "feature", "status": status,
            "acceptance": ["AC"], "verification": ["VF"], "subtasks": [],
        }
        for n, status in enumerate(statuses, 1)
    ]
    plan = {"problem": "P", "outcome": "O", "tasks": tasks}
    return engine.todos.change(todo["id"], "publish", 1, plan=plan)["id"]


def _finish_run(engine, monkeypatch, status):
    """Run the real pipeline with a fixed result for the application tests."""
    monkeypatch.setattr(
        engine.compiler, "_run_application_tests", lambda *_: (status, {"passed": 1}, ["pytest"], "", [])
    )
    return engine.compiler.run()


def test_one_passing_run_completes_every_waiting_todo(engine, monkeypatch):
    from groundcontrol.ir.models import CheckStatus, Lockfile

    engine.repo.save_lockfile(Lockfile())
    first = _publish_tasks(engine, "First", "done")
    second = _publish_tasks(engine, "Second", "done", "cancelled")
    others = [
        _publish_tasks(engine, "Working", "done", "in_progress"),
        _publish_tasks(engine, "Not started", "pending"),
        _publish_tasks(engine, "Blocked", "done", "blocked"),
        _publish_tasks(engine, "Broken", "done", "failed"),
        _publish_tasks(engine, "Dropped", "cancelled"),
    ]
    before = {key: engine.todos.show(key) for key in others}

    brief = engine.bootstrap()
    assert brief["shared_run"]["ready"] == [second, first] or brief["shared_run"]["ready"] == [first, second]
    assert brief["shared_run"]["in_progress"] == [others[0]]
    assert brief["next_actions"].count("spec run") == 1

    failed = _finish_run(engine, monkeypatch, CheckStatus.failed)
    assert not failed.ok and failed.completed_todos == []
    assert engine.todos.show(first)["state"] == "planned"

    passed = _finish_run(engine, monkeypatch, CheckStatus.passed)
    assert passed.ok and passed.completed_todos == [first, second]
    assert engine.repo.get_run(passed.id).completed_todos == [first, second]
    for key in (first, second):
        shown = engine.todos.show(key)
        assert shown["state"] == "completed" and shown["completed_at"]
        assert (shown["activity"][-1]["actor"], shown["activity"][-1]["action"]) == (passed.id, "complete")
    assert {key: engine.todos.show(key) for key in others} == before
    assert "shared_run" not in engine.bootstrap()

    revision = engine.todos.show(first)["revision"]
    assert _finish_run(engine, monkeypatch, CheckStatus.passed).completed_todos == []
    assert engine.todos.show(first)["revision"] == revision


def test_waiting_todos_without_other_work_need_one_run(engine):
    from groundcontrol.ir.models import Lockfile

    engine.repo.save_lockfile(Lockfile())
    key = _publish_tasks(engine, "Alone", "done")
    shared = engine.bootstrap()["shared_run"]
    assert shared["ready"] == [key] and shared["in_progress"] == []
    assert "once" in shared["advice"]


def test_a_failed_completion_does_not_change_the_run(engine, monkeypatch):
    from groundcontrol.ir.models import CheckStatus

    def fail(_run_id):
        raise OSError("disk full")

    monkeypatch.setattr(engine.compiler, "_complete_todos", fail)
    run = _finish_run(engine, monkeypatch, CheckStatus.passed)
    assert run.ok and run.lock_updated and run.completed_todos == []
    (warning,) = [d for d in run.diagnostics if d.reason == "TODO_COMPLETION_FAILED"]
    assert warning.code == "W702" and "disk full" in warning.message
