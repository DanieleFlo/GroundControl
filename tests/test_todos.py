"""S044 / THM044 conformance and integration checks."""

import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.dashboard.pages import todos as api
from groundcontrol.services.engine import GroundControlEngine

PLAN = dict(
    problem="Keyboard overlaps Save",
    outcome="Reachable",
    steps=["Adjust footer"],
    acceptance=["Save visible"],
    verification=["Check phone"],
)


@pytest.fixture
def engine(tmp_path):
    e = GroundControlEngine(tmp_path)
    e.init_project(project_name="Todo", write_docs=False, write_skills=False)
    return e


def test_transitions(engine):
    todos = engine.todos
    first = todos.create("Mobile")
    key = first["id"]

    def change(action, **data):
        return todos.change(key, action, todos.show(key)["revision"], **data)

    assert first["state"] == "new" and not todos.show(key, plan_only=True)["plan"]
    for field in PLAN:
        with pytest.raises(ValueError):
            change("publish", plan={**PLAN, field: " "})
    assert change("draft", plan={"problem": "Working"})["state"] == "new"
    for state, actions in {
        "new": {"publish"},
        "planned": {"publish", "complete", "withdraw"},
        "completed": {"reopen"},
    }.items():
        for action in {"publish", "withdraw", "complete", "reopen"} - actions:
            with pytest.raises(ValueError):
                change(action, plan=PLAN)
        assert todos.show(key)["state"] == state
        assert bool(todos.show(key)["plan"]) == (state != "new")
        change(dict(new="publish", planned="complete", completed="reopen")[state], plan=PLAN)
    assert change("publish", plan=PLAN)["version"] == 2
    assert change("withdraw")["state"] == "new"
    assert not todos.show(key)["plan"]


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
    call("complete", key, "--if-revision", "2")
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
    assert view["blocks"][0]["pins"] == [{"number": 3, "text": "Here"}, {"number": 4, "text": ""}]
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
    for data in [
        view,
        edited,
        call("plan", "publish", key, "--if-revision", "5", "--payload", json.dumps(PLAN)),
    ]:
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
    original = engine.repo.compute_snapshot()
    record = t.create("Evidence")
    key = record["id"]
    with pytest.raises(ValueError):
        TodoRecord.model_validate({**record, "state": "planned"})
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
    for ref in (dict(path="../arbitrary"), dict(path=path, step=5)):
        with pytest.raises(ValueError):
            t.change(key, "publish", 4, plan={**PLAN, "evidence": [ref]})
    plan = {**PLAN, "evidence": [dict(path=path, caption="Save")]}
    t.change(key, "publish", 4, plan=plan, dry_run=True)
    t.change(key, "publish", 4, plan=plan)
    assert t.show(key, plan_only=True)["assets"] == {path: "image/jpeg"}
    assert t.change(key, "edit", 5, blocks=[])["review_changes"]
    with pytest.raises(ValueError):
        t.change(key, "complete", 6, tasks=[task.id], specs=["S999"])
    assert t.show(key)["tasks"] == []
    t.change(key, "complete", 6, tasks=[task.id, task.id], specs=["S001"])
    assert t.backlinks(task.id) == t.backlinks("S001") == [key]
    assert not t.change(key, "unlink", 7, tasks=[task.id])["tasks"]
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
    class Fake:
        dimensions = 2
        model_name = "fake"
        calls = []

        def is_available(self):
            return True, ""

        def embed_texts(self, texts):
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
    t.change(key, "complete", 2)
    assert not t.search("keyboard", states=["planned"])["items"]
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


@pytest.mark.parametrize("state", ["new", "planned", "completed"])
def test_deletion_guard(engine, state):
    """THM045. Only current revisions of editable records can be removed."""
    from groundcontrol.ir.models import NodeKind

    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Linked spec")
    todos = engine.todos
    key = todos.create("UniqueNeedle")["id"]
    record = todos.change(key, "link", 1, specs=["S001"])
    if state != "new":
        record = todos.change(key, "publish", record["revision"], plan=PLAN)
    if state == "completed":
        record = todos.change(key, "complete", record["revision"])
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
