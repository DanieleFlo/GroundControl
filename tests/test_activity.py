"""Live Activity: what is recorded, what the feed shows, and how the open pages learn about it (S084)."""

from __future__ import annotations

import asyncio
import json
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import click
import pytest
import typer
from nicegui.testing import user_simulation
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.config.activity import COMMAND_TYPES, EVENT_LOOKS, EventGroup, EventType
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.assets.loader import load_stylesheet
from groundcontrol.dashboard.components import live_activity
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import (
    ApprovalRequest,
    ApprovalStatus,
    CheckStatus,
    EdgeType,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
    RunRecord,
)
from groundcontrol.services import activity, activity_feed
from groundcontrol.services.activity import RunningCommand, applying
from groundcontrol.services.activity_events import Event, describe_change
from groundcontrol.services.activity_feed import ActivityFeed, read_page
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.shared_reads import LiveCheck
from groundcontrol.storage.git_log import GitLog
from tests.dashboard_tick import tick

runner = CliRunner()


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Activity")
    return engine


def _clear(engine) -> None:
    with closing(sqlite3.connect(engine.activity._store.path)) as db, db:
        db.execute("DELETE FROM events")


def _events(engine, **choice) -> list[dict]:
    """Return the recorded events, oldest first."""
    return ActivityFeed(engine.project_root).page(**choice)["events"][::-1]


def _told(engine) -> list[tuple[str, str, str]]:
    return [(event["type"], event["target"], event["result"]) for event in _events(engine)]


def _cli(engine, *args: str):
    return runner.invoke(app, ["-p", str(engine.project_root), *args])


# --- What is recorded ---


def test_every_command_has_a_type_and_every_type_a_look() -> None:
    def leaves(group: click.Group, prefix: str = "") -> set[str]:
        found = set()
        for name, command in group.commands.items():
            nested = isinstance(command, click.Group) or hasattr(command, "commands")
            found |= leaves(command, f"{prefix}{name}.") if nested else {f"{prefix}{name}"}
        return found

    assert leaves(typer.main.get_command(app)) == set(COMMAND_TYPES)
    assert set(EVENT_LOOKS) == set(EventType)
    assert {look.group for look in EVENT_LOOKS.values()} == set(EventGroup)
    styles = load_stylesheet("activity.css")
    assert all(look.tone == "plain" or f".gc-activity-{look.tone} {{" in styles for look in EVENT_LOOKS.values())


def test_direct_and_approved_changes_have_different_types(engine) -> None:
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Free")
    engine.create_node(
        node_id="S002", kind=NodeKind.spec, title="Protected", policy=PolicyConfig(mode=PolicyMode.approval_required)
    )
    _clear(engine)
    engine.update_node("S001", {"title": "Free again"})
    request = engine.update_node("S002", {"title": "Protected again"})["approval_id"]
    engine.approvals.approve(request)
    specs = _events(engine, group="Specifications")
    assert [(e["type"], e["target"], e["approval_id"]) for e in specs] == [
        ("spec_direct", "S001", None), ("spec_approved", "S002", request),
    ]
    assert specs[0]["result"] == "r1 to r2" and specs[0]["url"] == "/specs/S001"
    approvals = [(e["type"], e["target"], e["url"]) for e in _events(engine, group="Approvals")]
    assert approvals == [
        ("approval_requested", request, f"/approvals/{request}"), ("approval_given", request, f"/approvals/{request}"),
    ]
    # The approval counts only while it is applied.
    engine.update_node("S001", {"title": "Free"})
    assert _events(engine)[-1]["type"] == "spec_direct"


def test_changes_of_every_kind_of_record_are_told(engine) -> None:
    (engine.project_root / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="One")
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Two", status=NodeStatus.draft)
    _clear(engine)
    node = engine.repo.get_node("S002")
    engine.repo.save_node(node)  # The same revision and state: nothing to tell.
    engine.repo.save_node(node.model_copy(update={"status": NodeStatus.active}))
    edge = engine.add_edge(source="S001", target="S002", edge_type=EdgeType.depends_on)
    engine.repo.delete_edge(edge["id"])
    binding = engine.bindings.register_binding("S001", "app.py", "app.run")
    engine.repo.save_binding(binding)
    engine.repo.delete_binding(binding.id)
    engine.repo.delete_node("S002")
    engine.repo.delete_node("S404")
    engine.repo.save_config(engine.get_config())
    engine.todo_file.export()
    audit = engine.audits.create({"title": "Security", "prompt": "Look.", "workflow_ids": ["security_audit"], "every_days": 7})
    engine.audits.delete(audit["id"], audit["revision"])
    kinds = _told(engine)
    assert kinds[:7] == [
        ("spec_direct", "S002", "active"),
        ("link", "S001", "added"),
        ("link", "S001", "removed"),
        ("link", "S001", "linked"),
        ("link", "S001", "unlinked"),
        ("spec_direct", "S002", "deleted"),
        ("project", "", "changed"),
    ]
    assert kinds[7:] == [("docs", "", "generated"), ("project", audit["id"], "create"), ("project", audit["id"], "delete")]


def test_runs_and_approvals_are_described_by_their_result() -> None:
    passed = RunRecord(id="R001", ok=True, snapshot="a", test_summary={"passed": 3})
    failed = RunRecord(id="R002", ok=False, snapshot="a", checks={
        "lean_build": CheckStatus.failed, "bindings": CheckStatus.passed,
    })
    assert describe_change(None, passed) == Event(EventType.check_passed, "R001", "spec run", "3 tests passed")
    assert describe_change(None, failed) == Event(EventType.check_failed, "R002", "spec run", "lean build", False)
    with pytest.raises(TypeError, match="PolicyConfig"):
        describe_change(None, PolicyConfig())


def test_an_earlier_record_that_cannot_be_read_counts_as_new(engine) -> None:
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="One")
    node = engine.repo.get_node("S001")
    (engine.project_root / ".spec/nodes/S001.json").write_text("damaged", encoding="utf-8")
    engine.repo.save_node(node)
    assert _told(engine)[-1] == ("spec_direct", "S001", "created")


# --- Commands ---


def test_a_command_has_one_event_unless_it_caused_another(engine) -> None:
    _clear(engine)
    assert _cli(engine, "status").exit_code == 0
    assert _cli(engine, "wiki", "read", "missing").exit_code != 0
    assert _cli(engine, "wiki", "query", "nothing here").exit_code == 0
    assert _cli(engine, "node", "create", "--id", "D001", "--kind", "domain", "--title", "One").exit_code == 0
    assert _cli(engine, "status", "--help").exit_code == 0
    assert _cli(engine, "edge", "add", "--unknown").exit_code == 2
    rows = [(e["type"], e["title"], e["target"], e["state"], e["source"]) for e in _events(engine)]
    assert rows == [
        ("read", "spec status", "", "ok", "cli"),
        ("read", "spec wiki read", "missing", "failed", "cli"),
        ("read", "spec wiki query", "nothing here", "ok", "cli"),
        ("spec_direct", "One", "D001", "ok", "cli"),
        ("command", "spec edge add", "", "failed", "cli"),
    ]
    engine.update_node("D001", {"title": "Two"})
    assert _events(engine)[-1]["source"] == "dashboard"


def test_a_server_is_told_once_and_never_shown_as_running(engine) -> None:
    _clear(engine)
    engine.activity.begin("dashboard", "")
    engine.activity.close(ok=True)
    assert [e["title"] for e in _events(engine)] == ["spec dashboard"]
    assert activity._COMMAND.get() is None


def _wait(condition) -> None:
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_a_long_command_is_shown_while_it_runs(engine, monkeypatch) -> None:
    monkeypatch.setattr(activity, "_SHOWN_AFTER_SECONDS", 0)
    monkeypatch.setattr(activity, "SIGN_OF_LIFE_SECONDS", 0.01)
    _clear(engine)
    engine.activity.begin("run", "")
    _wait(lambda: _events(engine))
    row = _events(engine)[0]
    assert (row["state"], row["title"]) == ("running", "spec run")
    alive = _seen(engine)
    _wait(lambda: _seen(engine) > alive)
    engine.activity.close(ok=False, result="stopped")
    assert [(e["state"], e["result"]) for e in _events(engine)] == [("failed", "stopped")]

    # Its own row makes room for the events that it caused.
    engine.activity.begin("run", "")
    _wait(lambda: len(_events(engine)) == 2)
    engine.activity.add(Event(EventType.check_passed, "R001", "spec run"))
    engine.activity.close(ok=True)
    assert [e["type"] for e in _events(engine)] == ["command", "check_passed"]

    command = RunningCommand(engine.activity, Event(EventType.command, "", "spec run"))
    assert command.end() and not command.end()


def _seen(engine) -> str:
    with closing(sqlite3.connect(engine.activity._store.path)) as db:
        return db.execute("SELECT max(seen) FROM events").fetchone()[0]


def test_a_killed_command_is_shown_as_interrupted(engine) -> None:
    code = (
        "import sys,time,pathlib\n"
        "from groundcontrol.services import activity\n"
        "activity._SHOWN_AFTER_SECONDS = 0\n"
        "activity.ActivityService(pathlib.Path(sys.argv[1])).begin('run', '')\n"
        "time.sleep(60)\n"
    )
    _clear(engine)
    process = subprocess.Popen([sys.executable, "-c", code, str(engine.project_root)])
    try:
        _wait(lambda: _events(engine))
        assert _events(engine)[0]["state"] == "running"
    finally:
        process.kill()
        process.wait()
    with closing(sqlite3.connect(engine.activity._store.path)) as db, db:
        db.execute("UPDATE events SET seen = '2020-01-01T00:00:00.000+00:00'")
    assert _events(engine)[0]["state"] == "interrupted"


# --- Failures and limits ---


def test_a_failure_to_record_never_reaches_the_operation(engine, monkeypatch) -> None:
    def fail(*_, **__):
        raise sqlite3.OperationalError("disk full")

    number = engine.activity.save_event(Event(EventType.command, "", "spec run"), source="cli")
    monkeypatch.setattr(type(engine.activity._store), "session", fail)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="One")
    engine.activity.sign_of_life(number)
    engine.activity._finish(number, None)
    assert engine.repo.get_node("S001")
    assert read_page(ActivityFeed(engine.project_root)) is None


def test_old_events_make_room_and_long_texts_are_cut(engine, monkeypatch) -> None:
    _clear(engine)
    monkeypatch.setattr(activity, "KEPT_EVENTS", 3)
    for number in range(5):
        engine.activity.add(Event(EventType.project, "", f"{number}" + "x" * 500))
    assert [e["title"][0] for e in _events(engine)] == ["2", "3", "4"]
    assert len(_events(engine)[0]["title"]) == 200
    with closing(sqlite3.connect(engine.activity._store.path)) as db, db:
        db.execute("UPDATE events SET at = '2020-01-01T00:00:00.000+00:00'")
    engine.activity.add(Event(EventType.project, "", "new"))
    assert [e["title"] for e in _events(engine)] == ["new"]


def test_nothing_is_recorded_before_a_project_exists(tmp_path) -> None:
    service = activity.ActivityService(tmp_path)
    assert service.save_event(Event(EventType.command, "", "spec run"), source="cli") is None
    service.record("status", "", ok=True)
    assert not (tmp_path / ".spec").exists()
    feed = ActivityFeed(tmp_path)
    assert feed.marker() == "|" and feed.page() == {"events": [], "more": False}


def test_an_approval_marks_only_the_changes_inside_it(engine) -> None:
    _clear(engine)
    with pytest.raises(ValueError), applying("APR-001"):
        engine.activity.add(Event(EventType.link, "S001", "app.run"))
        raise ValueError
    engine.activity.add(Event(EventType.link, "S001", "app.run"))
    assert [e["approval_id"] for e in _events(engine)] == ["APR-001", None]


# --- Pages of the feed ---


def test_older_pages_follow_without_gaps_or_repetitions(engine, monkeypatch) -> None:
    monkeypatch.setattr(activity_feed, "PAGE_EVENTS", 4)
    _clear(engine)
    for number in range(10):
        engine.activity.add(Event(EventType.project, "AUD-0001", str(number)))
    with closing(sqlite3.connect(engine.activity._store.path)) as db, db:
        # Several events of the same moment must not be lost between two pages.
        moment = activity.now()
        db.execute("UPDATE events SET at = ?", (moment,))
    feed, before, titles = ActivityFeed(engine.project_root), None, []
    while True:
        page = feed.page(before=before)
        titles += [event["title"] for event in page["events"]]
        if not page["more"]:
            break
        before = (page["events"][-1]["at"], page["events"][-1]["id"])
    assert titles == [str(number) for number in range(9, -1, -1)]
    assert page["events"][0]["url"] == "/audits/AUD-0001"


# --- Git ---

_ZERO = "0" * 40


def _line(second: int, message: str) -> str:
    return f"{_ZERO} {second:040x} Some One <someone@example.com> {1_800_000_000 + second} +0100\t{message}\n"


def _write(path: Path, *messages: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(_line(n, m) for n, m in enumerate(messages, 1)), encoding="utf-8")


def test_git_operations_are_read_without_names(tmp_path) -> None:
    git = tmp_path / ".git"
    log = GitLog(tmp_path / "project")
    assert log.events() == [] and log.marker() == ""
    _write(
        git / "logs/HEAD", "commit: One", "commit (amend): One again", "checkout: moving from dev to work",
        "merge work: Fast-forward", "pull origin dev: Fast-forward", "reset: moving to HEAD~1", "rebase (start): x",
    )
    _write(git / "logs/refs/remotes/origin/dev", "fetch origin: fast-forward", "update by push")
    found = [(event.title, event.action) for event in log.events()]
    assert found == [
        ("One", "commit"), ("One again", "commit changed"), ("from dev to work", "switch"), ("work", "merge"),
        ("Fast-forward", "pull"), ("moving to HEAD~1", "reset"), ("origin/dev", "push"),
    ]
    assert "example" not in str(log.events()) and "Some One" not in str(log.events())
    before = log.marker()
    _write(git / "logs/HEAD", "commit: Another one")
    assert log.marker() != before and log.events()[0].title == "Another one"


def test_a_worktree_has_its_own_log_and_the_shared_pushes(tmp_path) -> None:
    shared, work = tmp_path / "main/.git", tmp_path / "work"
    _write(shared / "logs/HEAD", "commit: Of the main folder")
    _write(shared / "logs/refs/remotes/origin/dev", "update by push")
    own = shared / "worktrees/work"
    _write(own / "logs/HEAD", "commit: Of the worktree")
    work.mkdir()
    (work / ".git").write_text(f"gitdir: {own}\n", encoding="utf-8")
    assert [event.title for event in GitLog(work).events()] == ["Of the worktree"]  # No shared folder is named yet.
    (own / "commondir").write_text("../..\n", encoding="utf-8")
    assert [event.title for event in GitLog(work).events()] == ["Of the worktree", "origin/dev"]


def test_unreadable_git_logs_are_left_out(tmp_path, monkeypatch) -> None:
    _write(tmp_path / ".git/logs/HEAD", "commit: One")
    log = GitLog(tmp_path)
    monkeypatch.setattr(Path, "stat", lambda *_, **__: (_ for _ in ()).throw(OSError("locked")))
    monkeypatch.setattr(GitLog, "_logs", lambda _: [(tmp_path / ".git/logs/HEAD", "")])
    assert log.events() == [] and log.marker() == ""


def test_git_events_are_part_of_the_feed(engine) -> None:
    _clear(engine)
    path = engine.project_root / ".git/logs/HEAD"
    path.parent.mkdir(parents=True)
    path.write_text(_line(1, "commit: Now").replace("1800000001", str(int(time.time()))), encoding="utf-8")
    event = _events(engine, group="Git")[0]
    assert (event["title"], event["result"], event["url"]) == ("Now", "commit", "")
    assert _events(engine, group="Todos") == []


# --- Open pages ---


def test_activity_changes_nothing_that_a_report_depends_on(engine) -> None:
    feed = ActivityFeed(engine.project_root)
    live = LiveCheck(lambda: engine, read_only=False, activity=feed.marker)
    first = live.now()
    assert _cli(engine, "status").exit_code == 0
    second = live.now()
    assert second.token == first.token and second.activity != first.activity


class _Browser:
    """Stand in for the list in the browser: send its events and keep what it receives."""

    def __init__(self, user, sent: list) -> None:
        self.user, self.sent = user, sent
        self.box = next(iter(user.find(live_activity._LiveActivity).elements))

    async def emit(self, name: str, **args) -> None:
        [listener] = [item for item in self.box._event_listeners.values() if item.type == name]
        self.sent.clear()
        with self.user.client:
            answer = listener.handler(SimpleNamespace(args=args))
            if answer is not None:
                await answer


def _browse(engine, monkeypatch, path: str, scenario) -> None:
    sent: list[tuple] = []
    monkeypatch.setattr(
        live_activity._LiveActivity, "run_method", lambda self, *args: sent.append(args), raising=False
    )

    async def run() -> None:
        async with user_simulation() as user:
            configure_context(engine.project_root, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open(path)
            await scenario(user, _Browser(user, sent), sent)

    asyncio.run(run())


def test_the_box_gets_new_events_from_the_shared_check(engine, monkeypatch) -> None:
    async def scenario(user, browser, sent) -> None:
        await browser.emit("load", filter="")
        assert sent[0][:2] == ("replace", "") and sent[0][2]["events"]
        last = sent[0][2]["events"][0]
        await browser.emit("load", filter="", before=[last["at"], last["id"]])
        assert sent[0][0] == "append" and last not in sent[0][2]["events"]

        await asyncio.to_thread(_cli, engine, "status")
        sent.clear()
        await tick(user)
        assert sent[0][0] == "arrived" and sent[0][2]["events"][0]["title"] == "spec status"

        # A running command is looked at again, because a killed one never says that it is over.
        sent.clear()
        await tick(user, only="look_for_interrupted")
        assert not sent
        await asyncio.to_thread(
            engine.activity.save_event, Event(EventType.command, "", "spec run"), source="cli", state="running"
        )
        await tick(user)
        sent.clear()
        await tick(user, only="look_for_interrupted")
        assert sent[0][0] == "arrived"

        await browser.emit("load", filter="Unknown")
        assert not sent
        await browser.emit("load", filter="Git")
        assert sent[0][:2] == ("replace", "Git")

    _browse(engine, monkeypatch, "/", scenario)


def test_the_log_page_stores_the_choice_and_finds_it_again(engine, monkeypatch) -> None:
    assert _cli(engine, "status").exit_code == 0

    async def choose(user, browser, sent) -> None:
        assert browser.box.props["stored"] == []
        assert set(browser.box.props["looks"]) == set(EventType)
        await browser.emit("choose", hidden=["read", "docs", "unknown"])
        assert engine.get_ui_preferences().activity_hidden_types == ["docs", "read"]
        await browser.emit("load", filter="docs,read")
        assert sent[0][:2] == ("replace", "docs,read") and sent[0][2]["events"]
        assert not {event["type"] for event in sent[0][2]["events"]} & {"docs", "read"}
        await asyncio.to_thread(_cli, engine, "status")
        sent.clear()
        await tick(user)
        assert sent[0][:2] == ("arrived", "docs,read")
        assert "read" not in {event["type"] for event in sent[0][2]["events"]}

    async def find_again(_user, browser, _sent) -> None:
        assert browser.box.props["stored"] == ["docs", "read"]

    async def fail_to_store(user, browser, sent) -> None:
        monkeypatch.setattr(
            GroundControlEngine, "update_ui_preferences", lambda *_, **__: (_ for _ in ()).throw(OSError("disk full"))
        )
        await browser.emit("choose", hidden=[])
        assert sent == [("restore", ["docs", "read"])]
        assert user.notify.messages[-1] == "Not saved: disk full"

    async def overview_is_unchanged(_user, browser, sent) -> None:
        assert "stored" not in browser.box.props
        await browser.emit("load", filter="")
        assert "read" in {event["type"] for event in sent[0][2]["events"]}

    # Each visit starts the dashboard again, as a restart does.
    _browse(engine, monkeypatch, "/activity", choose)
    _browse(engine, monkeypatch, "/activity", find_again)
    _browse(engine, monkeypatch, "/", overview_is_unchanged)
    _browse(engine, monkeypatch, "/activity", fail_to_store)


def test_the_feed_leaves_out_the_hidden_types(engine) -> None:
    _clear(engine)
    engine.activity.add(Event(EventType.project, "", "One"))
    engine.activity.add(Event(EventType.docs, "", "Two"))
    assert [event["title"] for event in _events(engine, hidden=["project", "gone"])] == ["Two"]
    assert _events(engine, hidden=list(EventType)) == []


def test_the_wiki_log_and_the_feed_tell_the_same_operation(engine) -> None:
    _clear(engine)
    assert json.loads(_cli(engine, "wiki", "compile").stdout)["ok"]
    assert [e["type"] for e in _events(engine)][-1] == "docs"


def test_a_pending_request_that_stays_pending_is_told_once(engine) -> None:
    request = ApprovalRequest.model_construct(id="APR-001", status=ApprovalStatus.pending, title="Change")
    assert describe_change(None, request).type == EventType.approval_requested
    assert describe_change(request, request) is None
    refused = request.model_copy(update={"status": ApprovalStatus.rejected})
    assert describe_change(request, refused).type == EventType.approval_refused
