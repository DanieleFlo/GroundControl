"""Shared reads of the dashboard: one computation for many tabs, and never old data (S033)."""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
import tokenize
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from nicegui import background_tasks, ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.layout import loading_page, reload_with
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import LockEntry, NodeKind
from groundcontrol.services import shared_reads
from groundcontrol.services.audits import AuditReminderService
from groundcontrol.services.binding import _PythonAstResolver, _source_text
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.shared_reads import LiveCheck, SharedReports
from groundcontrol.storage.file_state import RecordTexts
from groundcontrol.storage.repository import SpecRepository


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Shared")
    for folder in ("src", "tests", "formal/.lake", "docs", ".agents/skills/one"):
        (tmp_path / folder).mkdir(parents=True, exist_ok=True)
    (tmp_path / "src" / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    config = engine.get_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="First")
    return engine


@pytest.fixture
def computed(monkeypatch):
    """Count the computations of a report that answers with the names of the specifications."""
    calls = []

    def report(engine):
        calls.append(engine)
        return {"nodes": [node.id for node in engine.list_nodes()]}

    monkeypatch.setitem(shared_reads.REPORTS, "nodes", report)
    return calls


def _count(monkeypatch, name):
    calls, original = [], getattr(SpecRepository, name)
    monkeypatch.setattr(SpecRepository, name, lambda self: (calls.append(1), original(self))[1])
    return calls


def test_one_status_and_overview_compute_the_snapshot_once(engine, monkeypatch):
    calls = _count(monkeypatch, "compute_snapshot")
    engine.status()
    assert len(calls) == 1
    engine.generate_docs()  # A compiled wiki is compared with the snapshot too.
    calls.clear()
    engine.overview(include_grounding=True)
    assert len(calls) == 1


def test_a_report_is_kept_until_the_project_changes(engine, computed):
    reports = SharedReports(lambda: GroundControlEngine(engine.repo.project_root))
    first = reports.get("nodes")
    first["nodes"].append("added by a caller")
    assert reports.get("nodes") == {"nodes": ["S001"]} and len(computed) == 1
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second")
    assert reports.get("nodes") == {"nodes": ["S001", "S002"]} and len(computed) == 2


@pytest.mark.parametrize(
    "path",
    [
        "src/app.py", "src/new.py", "src/deep/er/page.js", "tests/test_app.py", "formal/Main.lean", "docs/guide.md",
        "README.md", ".agents/skills/one/SKILL.md", "pyproject.toml", ".spec/flows/F1.json", ".spec/reviews/S001.json",
    ],
)
def test_the_state_token_sees_new_changed_and_deleted_files(engine, path):
    file = engine.repo.project_root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    tokens = [engine.state_token()]
    for text in ("{}", "{   }"):
        file.write_text(text, encoding="utf-8")
        tokens.append(engine.state_token())
    file.unlink()
    tokens.append(engine.state_token())
    assert all(before != after for before, after in zip(tokens, tokens[1:], strict=False))


def test_generated_files_do_not_change_the_state_token(engine):
    root, before = engine.repo.project_root, engine.state_token()
    for path in ("src/__pycache__/app.pyc", "formal/.lake/Package.lean"):
        (root / path).parent.mkdir(exist_ok=True)
        (root / path).write_text("generated", encoding="utf-8")
    assert engine.state_token() == before


@pytest.mark.parametrize("path", ["settings.unknown", ".spec/wiki/G001.json", ".spec/cache/lean.json"])
def test_reports_also_depend_on_files_that_the_token_leaves_out(engine, path):
    before = engine.reports_state()
    (engine.repo.project_root / path).parent.mkdir(exist_ok=True)
    (engine.repo.project_root / path).write_text("{}", encoding="utf-8")
    assert engine.reports_state() != before


def test_concurrent_requests_share_one_computation(engine, monkeypatch):
    calls, release = [], threading.Event()

    def slow(_):
        calls.append(1)
        assert release.wait(10)
        if len(calls) == 1:
            raise OSError("Unavailable")
        return "ready"

    monkeypatch.setitem(shared_reads.REPORTS, "slow", slow)
    waiting = _count(monkeypatch, "compute_reports_state")
    reports = SharedReports(lambda: engine)
    with ThreadPoolExecutor(10) as pool:
        requests = [pool.submit(reports.get, "slow") for _ in range(10)]
        while len(waiting) < 10 or not calls:
            time.sleep(0.01)
        time.sleep(0.3)  # Every request has read the state and now waits for the same report.
        release.set()
        errors = [request.exception() for request in requests]
    assert [str(error) for error in errors] == ["Unavailable"] * 10 and len(calls) == 1
    # An error is not kept.
    assert reports.get("slow") == "ready" and len(calls) == 2


def test_an_old_computation_that_fails_does_not_remove_a_newer_report(engine, monkeypatch):
    started, release = threading.Event(), threading.Event()
    calls = []

    def report(_):
        calls.append(1)
        if len(calls) > 1:
            return "new"
        started.set()
        assert release.wait(10)
        raise OSError("Old")

    monkeypatch.setitem(shared_reads.REPORTS, "race", report)
    reports = SharedReports(lambda: engine)
    with ThreadPoolExecutor(1) as pool:
        old = pool.submit(reports.get, "race")
        assert started.wait(10)
        engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second")
        assert reports.get("race") == "new"
        release.set()
        assert str(old.exception()) == "Old"
    assert reports.get("race") == "new" and len(calls) == 2


def test_tabs_share_one_check_for_each_interval(engine, monkeypatch):
    checks = _count(monkeypatch, "compute_state_token")
    live = LiveCheck(lambda: engine, read_only=False)
    with ThreadPoolExecutor(5) as pool:
        states = list(pool.map(lambda _: live.periodic(), range(5)))
    assert len(checks) == 1 and len({state.token for state in states}) == 1
    # A page that opens never receives a state from before its request.
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second")
    assert live.now().token != states[0].token and len(checks) == 2
    monkeypatch.setattr(shared_reads, "CHECK_SECONDS", 0)
    live.periodic()
    assert len(checks) == 3


def test_a_page_that_opens_has_its_due_audits_announced_at_the_first_tick(engine, monkeypatch):
    announced = []
    monkeypatch.setattr(AuditReminderService, "notify_due", lambda self: announced.append(1) or [])
    live = LiveCheck(lambda: engine, read_only=False)
    live.periodic()
    live.periodic()
    assert len(announced) == 1  # Tabs that stay open ask once a minute.
    live.now()
    live.periodic()
    assert len(announced) == 2


def test_a_failed_check_is_made_again(engine, monkeypatch):
    live = LiveCheck(lambda: engine, read_only=True)
    with monkeypatch.context() as patch:
        patch.setattr(SpecRepository, "compute_state_token", lambda self: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            live.periodic()
    assert live.periodic().token == engine.state_token()


def test_a_page_reads_in_a_thread_and_ignores_answers_that_arrive_late(tmp_path, engine):
    threads, shown = [], []
    slow = threading.Event()

    def load():
        threads.append(threading.current_thread() is threading.main_thread())
        if len(threads) == 2:
            assert slow.wait(10)
        return len(threads)

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)

            @ui.page("/slow")
            @loading_page(load=load)
            def page():
                ui.label("Built")

            client = await user.open("/slow")
            await user.should_see("Built")
            with client:
                refresh = reload_with(load, shown.append)
            first = background_tasks.create(refresh())
            while len(threads) < 2:
                await asyncio.sleep(0.01)
            # Another page answers while the slow read is still running.
            assert (await asyncio.wait_for(user.http_client.get("/workflows"), 5)).status_code == 200
            await refresh()
            slow.set()
            await first

    asyncio.run(scenario())
    assert threads == [False] * 3 and shown == [3]


def test_a_tab_that_connects_again_keeps_its_page(tmp_path, engine):
    built = []

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            ui.page("/again")(loading_page(lambda: built.append(1)))
            client = await user.open("/again")
            for connected in client.connect_handlers:
                client.safe_invoke(connected)
            await asyncio.sleep(0.3)

    asyncio.run(scenario())
    assert built == [1]


@pytest.mark.parametrize("fails", [False, True])
def test_a_tab_closed_while_its_page_loads_causes_no_error(tmp_path, engine, caplog, fails):
    started, release, built = threading.Event(), threading.Event(), []

    def load():
        started.set()
        assert release.wait(10)
        if fails:
            raise OSError("Unavailable")

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            ui.page("/closed")(loading_page(lambda: built.append(1), load=load))
            client = await user.open("/closed", built=False)
            await asyncio.to_thread(started.wait, 10)
            running = set(background_tasks.running_tasks)
            client.delete()
            release.set()
            await asyncio.wait(running, timeout=5)

    asyncio.run(scenario())
    assert not built
    assert ["Dashboard page failed to load" in caplog.text] == [fails]


def test_unchanged_records_are_not_opened_again(engine, monkeypatch):
    folder = engine.repo.spec_dir / "nodes"
    old = 1_700_000_000_000_000_000
    for file in folder.glob("*.json"):
        os.utime(file, ns=(old, old))
    engine.list_nodes()
    opened, read = [], SpecRepository._read_record
    monkeypatch.setattr(SpecRepository, "_read_record", staticmethod(lambda path: (opened.append(path.name), read(path))[1]))
    first = engine.list_nodes()
    first[0].payload["added"] = "by a caller"
    assert "added" not in GroundControlEngine(engine.repo.project_root).list_nodes()[0].payload and not opened
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Second")
    opened.clear()
    assert [node.id for node in engine.list_nodes()] == ["S001", "S002"] and opened == ["S002.json"]
    (folder / "S001.json").unlink()
    assert [node.id for node in engine.list_nodes()] == ["S002"]


def test_a_record_written_twice_with_the_same_date_and_size_is_read_again(engine):
    """The clock of a file system can give two close writes the same date."""
    file = engine.repo.spec_dir / "nodes" / "S001.json"
    text = file.read_text(encoding="utf-8")
    now = time.time_ns()
    for title in ("First", "Third"):
        file.write_text(text.replace("First", title), encoding="utf-8")
        os.utime(file, ns=(now, now))
        assert engine.list_nodes()[0].title == title


def test_todos_check_the_snapshot_only_when_one_waits_for_a_run(engine, monkeypatch):
    calls = _count(monkeypatch, "compute_snapshot")
    todo = engine.todos.create("Work")
    task = {
        "id": "T1", "title": "Do it", "workflow_id": "feature", "status": "in_progress", "spec_ids": ["S001"],
        "acceptance": ["Done"], "verification": ["Inspect"],
    }
    plan = {"problem": "Work", "outcome": "Done", "tasks": [task]}
    revision = engine.todos.change(todo["id"], "publish", todo["revision"], plan=plan)["revision"]
    calls.clear()
    assert engine.todo_feed()["items"][0]["completion_blocked"] is None
    assert engine.todos.show(todo["id"])["completion_blocked"] is None and not calls
    engine.todos.change(todo["id"], "task_status", revision, task_id="T1", status="done")
    engine.repo.save_lockfile(engine.repo.load_lockfile().model_copy(update={"verified_run": "R001"}))
    calls.clear()
    assert "spec run" in engine.todo_feed()["items"][0]["completion_blocked"] and len(calls) == 1


def test_records_read_from_the_same_text_are_independent(tmp_path):
    """The fingerprint remembers what a text says, and a changed record never reaches another reader (S018)."""
    engine = GroundControlEngine(tmp_path)
    engine.init_project()
    repo = engine.repo
    node_id = "S001"
    engine.create_node(node_id=node_id, kind=NodeKind.spec, title="First")
    before = repo.compute_snapshot()
    changed = next(n for n in repo.list_nodes() if n.id == node_id)
    changed.title = "Changed by a reader"
    changed.payload["extra"] = True
    assert repo.get_node(node_id).title == "First"
    assert "extra" not in next(n for n in repo.list_nodes() if n.id == node_id).payload
    assert repo.compute_snapshot() == before

    path = repo.spec_dir / "nodes" / f"{node_id}.json"
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(r'("updated_at": )"[^"]+"', r'\1"2030-01-01T00:00:00Z"', text), encoding="utf-8")
    assert repo.compute_snapshot() == before
    path.write_text(text.replace('"First"', '"Second"'), encoding="utf-8")
    assert repo.compute_snapshot() != before
    path.write_text("{ damaged", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        repo.get_node(node_id)


@pytest.mark.parametrize("name", [name for name in shared_reads.REPORTS if name != "complexity"])
def test_a_report_reads_each_record_once_and_changes_none(engine, monkeypatch, name):
    folders = []
    read = RecordTexts.read
    monkeypatch.setattr(RecordTexts, "read", lambda texts, folder, how: folders.append(folder) or read(texts, folder, how))
    make = shared_reads.REPORTS[name]
    alone = make(engine)
    folders.clear()
    with engine.repo.one_reading():
        lists = [engine.list_nodes(), engine.list_edges(), engine.list_bindings()]
        before = [record.model_dump() for records in lists for record in records]
        assert make(engine) == alone
        assert [record.model_dump() for records in lists for record in records] == before
        assert len(folders) == len(set(folders))


@pytest.mark.parametrize(
    "answer",
    [GroundControlEngine.bootstrap, GroundControlEngine.flow_feed, lambda engine: engine.get_node_detail("S001")],
    ids=["brief of an agent", "flow table", "one specification"],
)
def test_an_answer_reads_each_record_once(engine, monkeypatch, answer):
    engine.create_flow("Main", [{"id": "a", "label": "A", "kind": "process", "spec_ids": ["S001"]}], [], tracked_roots=["S001"])
    folders = []
    read = RecordTexts.read
    monkeypatch.setattr(RecordTexts, "read", lambda texts, folder, how: folders.append(folder) or read(texts, folder, how))
    assert answer(engine)
    assert folders and len(folders) == len(set(folders))


@pytest.mark.parametrize("report", ["audit", "diff_against_verified", "inspect"])
def test_a_report_parses_each_source_file_once(engine, monkeypatch, report):
    """The bindings alternate between two files, and the coverage needs the same symbols again."""
    names = ("a", "b", "c")
    for file in ("one", "two"):
        source = "\n".join(f"def {name}():\n    return 1\n" for name in names)
        (engine.project_root / "src" / f"{file}.py").write_text(source, encoding="utf-8")
    for name in names:
        for file in ("one", "two"):
            engine.bindings.register_binding("S001", f"src/{file}.py", f"{file}.{name}")
    lock = engine.get_lockfile()
    lock.entries = {b.id: LockEntry(spec_id="S001", spec_hash="old", ast_hash="old") for b in engine.list_bindings()}
    engine.repo.save_lockfile(lock)
    parsed = []
    discover = _PythonAstResolver.discover
    monkeypatch.setattr(
        _PythonAstResolver, "discover", lambda self, text, path: parsed.append(path) or discover(self, text, path)
    )
    result = getattr(GroundControlEngine(engine.project_root), report)()
    assert {"src/one.py", "src/two.py"} <= set(parsed) and len(parsed) == len(set(parsed))
    if report == "diff_against_verified":
        assert [change["binding_id"] for change in result["changed_bindings"]] == sorted(lock.entries)


def test_one_reading_ends_with_its_block_and_sees_its_own_writes(engine):
    repo = engine.repo
    with ThreadPoolExecutor(1) as other, repo.one_reading():
        first = repo.list_nodes()
        first.clear()
        assert [node.id for node in repo.list_nodes()] == ["S001"]
        with repo.one_reading():
            node = repo.get_node("S001")
            repo.save_node(node.model_copy(update={"id": "S002"}))
        assert [node.id for node in repo.list_nodes()] == ["S001", "S002"]
        # Another thread that uses the same repository has its own reading.
        other.submit(repo.delete_node, "S002").result()
        assert len(repo.list_nodes()) == 2
        assert len(other.submit(repo.list_nodes).result()) == 1
        repo.save_node(node)
        repo.delete_node("S001")
        assert repo.list_nodes() == []
    repo.save_node(node)
    with pytest.raises(RuntimeError), repo.one_reading():
        repo.list_nodes()
        raise RuntimeError
    (repo.spec_dir / "nodes" / "S001.json").unlink()
    assert repo.list_nodes() == []


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("plain.py", b"a = 1\r\nb = 2\rc = 3\n"),
        ("mark.py", b"\xef\xbb\xbfa = 'x'\r\n"),
        ("latin.py", b"# -*- coding: latin-1 -*-\na = '\xe8'\n"),
        ("utf8.js", "let a = 'è';\r\n".encode()),
        ("empty.py", b""),
    ],
)
def test_text_from_kept_bytes_is_what_python_reads(tmp_path, name, data):
    path = tmp_path / name
    path.write_bytes(data)
    if name.endswith(".py"):
        with tokenize.open(path) as file:
            expected = file.read()
    else:
        expected = path.read_text(encoding="utf-8")
    assert _source_text(path, data) == expected
    assert SpecRepository(tmp_path).lenient_text(name) == path.read_text(encoding="utf-8-sig", errors="replace")


def test_a_report_opens_each_source_once(engine, monkeypatch):
    opened = []
    read = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda path: opened.append(path) or read(path))
    engine.overview(include_grounding=True)
    assert opened
    assert len(opened) == len(set(opened))
