"""S061: audit reminders, change points and due notifications."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from groundcontrol.ir.models import ExclusionKind, NodeKind, PolicyConfig, PolicyMode
from groundcontrol.services.audits import AuditReminderService, parse_moment
from groundcontrol.services.change_points import file_points, spec_points
from groundcontrol.services.engine import GroundControlEngine

START = datetime(2027, 1, 1, 12, tzinfo=UTC)
SETTINGS = {
    "title": "Security review",
    "prompt": "Look for security flaws.",
    "workflow_ids": ["security_audit"],
    "every_days": 30,
}


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def engine(tmp_path, clock):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Audits", write_docs=False, write_skills=False)
    eng.audits.clock = clock
    return eng


def _add_points(engine, points):
    """Record changed files without a complexity score, worth one point each."""
    from groundcontrol.ir.audits import ChangeEntry, ChangeItem

    items = [ChangeItem(kind="file", id=f"f{n}.js", points=100) for n in range(points)]
    with engine.audits.store.session(write=True) as db:
        engine.audits.store.add_change(db, ChangeEntry(run_id="R1", at=START, items=items))


def _alerts(engine, **filters):
    return [n for n in engine.approvals.list_notifications(**filters) if n.kind == "audit_due"]


# --- Reminders ---


def test_create_starts_from_zero_and_lists_settings(engine):
    _add_points(engine, 3)
    row = engine.audits.create({**SETTINGS, "every_points": 60}, actor="dashboard")
    assert row["id"] == "AUD-0001" and row["revision"] == 1 and row["state"] == "waiting"
    assert row["elapsed_days"] == 0 and row["points"] == 0 and row["progress"] == 0
    shown = engine.audits.show("AUD-0001")
    assert shown["prompt"] == SETTINGS["prompt"] and shown["changes"] == []
    assert [a["actor"] for a in shown["activity"]] == ["dashboard"]


@pytest.mark.parametrize(
    "change, message",
    [
        ({"title": "  "}, "title"),
        ({"prompt": ""}, "prompt"),
        ({"workflow_ids": []}, "workflow_ids"),
        ({"workflow_ids": ["missing"]}, "Unknown workflow: missing"),
        ({"every_days": None}, "Set a limit"),
        ({"every_days": 0}, "every_days"),
        ({"every_points": -1}, "every_points"),
        ({"extra": 1}, "extra"),
    ],
)
def test_invalid_settings_save_nothing(engine, change, message):
    with pytest.raises(ValueError, match=message):
        engine.audits.create({**SETTINGS, **change})
    assert engine.audits.list_reminders() == []


def test_dry_run_saves_nothing_and_reserves_no_id(engine):
    assert engine.audits.create(SETTINGS, dry_run=True)["id"] == "AUD-0001"
    assert not engine.audits.store.path.exists()
    engine.audits.create(SETTINGS)
    assert engine.audits.edit("AUD-0001", 1, {"title": "New"}, dry_run=True)["title"] == "New"
    assert engine.audits.show("AUD-0001")["title"] == SETTINGS["title"]


def test_repeated_workflows_are_stored_once(engine):
    row = engine.audits.create({**SETTINGS, "workflow_ids": ["bugfix", "bugfix", "feature"]})
    assert row["workflow_ids"] == ["bugfix", "feature"]


def test_edit_keeps_time_and_points(engine, clock):
    engine.audits.create({**SETTINGS, "every_points": 60})
    _add_points(engine, 40)
    clock.advance(days=3)
    assert engine.audits.show("AUD-0001")["state"] == "waiting"
    row = engine.audits.edit("AUD-0001", 1, {"every_points": 30})
    assert row["state"] == "due" and row["points"] == 40 and row["elapsed_days"] == 3
    assert engine.audits.edit("AUD-0001", 2, {"every_points": None})["every_points"] is None
    for data in ({}, {"id": "AUD-0009"}):
        with pytest.raises(ValueError, match="Use one or more"):
            engine.audits.edit("AUD-0001", 3, data)
    with pytest.raises(ValueError, match="Set a limit"):
        engine.audits.edit("AUD-0001", 3, {"every_days": None})


def test_postpone_only_delays_and_reset_clears_everything(engine, clock):
    engine.audits.create({**SETTINGS, "every_points": 5})
    engine.audits.create({**SETTINGS, "title": "Other", "every_points": 50})
    _add_points(engine, 6)
    clock.advance(days=31)
    row = engine.audits.postpone("AUD-0001", 1, clock.now + timedelta(days=7))
    assert row["state"] == "postponed" and row["limits_reached"] == ["days", "points"]
    clock.advance(days=7, seconds=-1)
    assert engine.audits.show("AUD-0001")["state"] == "postponed"
    clock.advance(seconds=1)
    row = engine.audits.show("AUD-0001")
    assert row["state"] == "due" and row["elapsed_days"] == 38
    row = engine.audits.reset("AUD-0001", 2, note="No findings")
    assert (row["state"], row["points"], row["elapsed_days"]) == ("waiting", 0, 0)
    assert row["postponed_until"] is None
    assert engine.audits.show("AUD-0001")["activity"][0]["note"] == "No findings"
    assert engine.audits.show("AUD-0002")["points"] == 6


def test_postpone_needs_a_future_time(engine, clock):
    engine.audits.create(SETTINGS)
    for moment in (clock.now, "2020-01-01"):
        with pytest.raises(ValueError, match="future"):
            engine.audits.postpone("AUD-0001", 1, moment)
    with pytest.raises(ValueError):
        engine.audits.postpone("AUD-0001", 1, "soon")
    assert parse_moment("2027-02-01T10:00:00+02:00").hour == 8


def test_stale_revisions_and_unknown_ids_change_nothing(engine):
    engine.audits.create(SETTINGS)
    engine.audits.edit("AUD-0001", 1, {"title": "Current"})
    audits = engine.audits
    for call in (
        lambda: audits.edit("AUD-0001", 1, {"title": "Old"}),
        lambda: audits.postpone("AUD-0001", 1, START + timedelta(days=1)),
        lambda: audits.reset("AUD-0001", 1),
        lambda: audits.delete("AUD-0001", 1),
    ):
        with pytest.raises(ValueError, match="Stale revision 1"):
            call()
    row = audits.show("AUD-0001")
    assert row["title"] == "Current" and row["revision"] == 2
    for key in ("AUD-0009", "TD-0001", "AUD-x"):
        with pytest.raises(ValueError, match="Unknown audit reminder"):
            audits.show(key)


def test_deleted_ids_are_not_reused(engine):
    engine.audits.create(SETTINGS)
    assert engine.audits.delete("AUD-0001", 1) == {"id": "AUD-0001", "deleted": True}
    assert engine.audits.list_reminders() == []
    assert engine.audits.create(SETTINGS)["id"] == "AUD-0002"


def test_due_rows_come_first_then_the_closest(engine, clock):
    for title, days in (("Far", 100), ("Near", 20), ("Due", 10), ("Quiet", 1)):
        engine.audits.create({**SETTINGS, "title": title, "every_days": days})
    clock.advance(days=12)
    engine.audits.postpone("AUD-0004", 1, clock.now + timedelta(days=1))
    assert [r["title"] for r in engine.audits.list_reminders()] == ["Due", "Near", "Far", "Quiet"]
    assert [r["title"] for r in engine.audits.list_reminders(due_only=True)] == ["Due"]


def test_every_operation_preserves_the_snapshot_and_refreshes_pages(engine, clock):
    snapshot, token = engine.repo.compute_snapshot(), engine.state_token()
    audits = engine.audits
    for operation in (
        lambda: audits.create(SETTINGS),
        lambda: audits.edit("AUD-0001", 1, {"title": "Longer title than before"}),
        lambda: audits.postpone("AUD-0001", 2, clock.now + timedelta(days=1)),
        lambda: audits.reset("AUD-0001", 3),
        lambda: audits.delete("AUD-0001", 4),
    ):
        operation()
        assert engine.repo.compute_snapshot() == snapshot
        assert engine.state_token() != token
        token = engine.state_token()
    assert (engine.project_root / ".spec" / "audits" / ".gitignore").read_text() == "*\n"


# --- Notifications ---


def test_one_notification_per_due_period(engine, clock):
    engine.audits.create(SETTINGS)
    clock.advance(days=30, seconds=-1)
    assert engine.audits.notify_due() == []
    clock.advance(seconds=1)
    revision = engine.audits.show("AUD-0001")["revision"]
    assert engine.audits.notify_due() == ["AUD-0001"]
    assert engine.audits.notify_due() == []
    assert engine.audits.show("AUD-0001")["revision"] == revision
    (alert,) = _alerts(engine)
    assert alert.entity_id == "AUD-0001" and "Security review" in alert.title
    assert "30 of 30 days" in alert.message and alert.approval_id is None
    assert engine.approvals.list_requests() == []

    engine.audits.postpone("AUD-0001", 1, clock.now + timedelta(days=1))
    assert _alerts(engine, unread_only=True) == []
    clock.advance(days=1)
    assert engine.audits.notify_due() == ["AUD-0001"]
    engine.audits.reset("AUD-0001", 2)
    assert _alerts(engine, unread_only=True) == [] and engine.audits.notify_due() == []
    clock.advance(days=30)
    assert engine.audits.notify_due() == ["AUD-0001"]
    engine.audits.delete("AUD-0001", 3)
    assert _alerts(engine, unread_only=True) == [] and len(_alerts(engine)) == 3


def test_editing_a_due_reminder_announces_again_only_after_it_was_not_due(engine, clock):
    engine.audits.create({**SETTINGS, "every_points": 4})
    _add_points(engine, 5)
    clock.advance(days=30)
    engine.audits.notify_due()
    assert "30 of 30 days and 5 of 4 change points" in _alerts(engine)[0].message
    engine.audits.edit("AUD-0001", 1, {"title": "Renamed"})
    assert engine.audits.notify_due() == [] and len(_alerts(engine, unread_only=True)) == 1
    engine.audits.edit("AUD-0001", 2, {"every_days": 90, "every_points": 90})
    assert _alerts(engine, unread_only=True) == []
    engine.audits.edit("AUD-0001", 3, {"every_days": 30})
    assert engine.audits.notify_due() == ["AUD-0001"]


def test_concurrent_callers_notify_once(engine, clock):
    engine.audits.create(SETTINGS)
    clock.advance(days=30)
    services = [
        AuditReminderService(engine.repo, engine.graph, engine.approvals, clock=clock) for _ in range(8)
    ]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda service: service.notify_due(), services))
    assert sorted(results, key=len)[-1] == ["AUD-0001"] and sum(map(len, results)) == 1
    assert len(_alerts(engine)) == 1


def test_a_caller_that_lost_the_race_announces_nothing(engine, clock, monkeypatch):
    engine.audits.create(SETTINGS)
    clock.advance(days=30)
    real, calls = engine.audits._unannounced, []

    def lose_race(*args):
        calls.append(1)
        return real(*args) if len(calls) == 1 else []

    monkeypatch.setattr(engine.audits, "_unannounced", lose_race)
    assert engine.audits.notify_due() == [] and _alerts(engine) == []


# --- Change points ---


def test_points_grow_with_complexity_and_protection():
    assert file_points(None) == 100
    assert file_points({"score": 0.5, "limit": 85}) == 101
    assert file_points({"score": 79.77, "limit": 85}) == 194
    assert spec_points(None) == spec_points(PolicyMode.mutable) == 100
    assert spec_points(PolicyMode.approval_required) == spec_points(PolicyMode.immutable) == 200


@pytest.fixture
def project(engine):
    """A verified project with two bound modules, a style sheet and excluded files."""
    src = engine.project_root / "src"
    (src / "gen").mkdir(parents=True)
    (src / "simple.py").write_text("def simple():\n    return 1\n", encoding="utf-8")
    branches = "".join(f"    if x == {n}:\n        return {n}\n" for n in range(40))
    (src / "complex.py").write_text(f"def dense(x):\n{branches}", encoding="utf-8")
    (src / "style.css").write_text("a { color: red }\n", encoding="utf-8")
    (src / "gen" / "made.py").write_text("made = 1\n", encoding="utf-8")
    (src / "_skipped.py").write_text("# groundcontrol: ignore-file\n", encoding="utf-8")
    tests = engine.project_root / "tests"
    tests.mkdir(exist_ok=True)
    (tests / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    config = engine.get_config()
    config.require_lean = False
    config.required_coverage_extensions = [".py", ".css"]
    engine.repo.save_config(config)
    engine.create_node(node_id="DOM1", kind=NodeKind.domain, title="Domain", scope="d")
    for key, mode in (("S1", PolicyMode.mutable), ("S2", PolicyMode.approval_required)):
        engine.create_node(
            node_id=key,
            kind=NodeKind.spec,
            title=key,
            scope=key,
            policy=PolicyConfig(mode=mode),
            parent_id="DOM1",
        )
    engine.bindings.register_binding("S1", "src/simple.py", "simple")
    engine.bindings.register_binding("S2", "src/complex.py", "dense")
    config.required_coverage_paths = ["src/style.css", "src/gen", "src/_skipped.py", "missing"]
    engine.repo.save_config(config)
    engine.bindings.register_binding("S1", "src/style.css", "src/style.css")
    engine.add_exclusion(
        kind=ExclusionKind.path_glob, pattern="src/gen/**", reason="Generated", bypass_approval=True
    )
    engine.audits.create({**SETTINGS, "every_days": None, "every_points": 2})
    return engine


def _run(engine, *, ok=True):
    run = engine.compiler.run()
    assert run.ok is ok, [d.message for d in run.diagnostics]
    return run


def _changes(engine):
    return engine.audits.show("AUD-0001")["changes"]


def test_only_verified_changes_add_points(project):
    root = project.project_root
    _run(project)
    assert _changes(project) == []
    _run(project)
    assert _changes(project) == []

    # Tests, generated and ignored files are not counted.
    (root / "tests" / "test_ok.py").write_text("def test_ok():\n    assert 1\n", encoding="utf-8")
    (root / "src" / "gen" / "made.py").write_text("made = 2\n", encoding="utf-8")
    (root / "src" / "_skipped.py").write_text("# groundcontrol: ignore-file\nx = 1\n", encoding="utf-8")
    _run(project)
    assert _changes(project) == []

    simple = root / "src" / "simple.py"
    simple.write_text("def simple():\n    return 2\n", encoding="utf-8")
    run = _run(project)
    (entry,) = _changes(project)
    assert entry["run_id"] == run.id
    assert [(i["kind"], i["id"]) for i in entry["items"]] == [("file", "src/simple.py"), ("spec", "S1")]
    simple_file = entry["items"][0]["points"]
    assert 1 < simple_file < 1.1 and entry["points"] == round(simple_file + 1, 2)
    # The limit of two points is reached by the change itself.
    assert [n.entity_id for n in _alerts(project)] == ["AUD-0001"]

    dense = root / "src" / "complex.py"
    dense.write_text(dense.read_text(encoding="utf-8") + "    return x\n", encoding="utf-8")
    _run(project)
    file_item, spec_item = _changes(project)[0]["items"]
    assert file_item["points"] > simple_file and spec_item == {"kind": "spec", "id": "S2", "points": 2}


def test_failed_runs_delay_the_count_and_undone_changes_are_free(project):
    root = project.project_root
    _run(project)
    test_file, simple = root / "tests" / "test_ok.py", root / "src" / "simple.py"
    original = simple.read_text(encoding="utf-8")
    test_file.write_text("def test_ok():\n    assert False\n", encoding="utf-8")
    for value in (5, 6):
        simple.write_text(f"def simple():\n    return {value}\n", encoding="utf-8")
        _run(project, ok=False)
    assert _changes(project) == []
    test_file.write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _run(project)
    assert len(_changes(project)) == 1

    counted = simple.read_text(encoding="utf-8")
    simple.write_text(original, encoding="utf-8")
    simple.write_text(counted, encoding="utf-8")
    _run(project)
    assert len(_changes(project)) == 1
    simple.write_text(original, encoding="utf-8")
    _run(project)
    assert len(_changes(project)) == 2


def test_new_and_removed_files_and_specs_count(project):
    _run(project)
    project.create_node(
        node_id="S3", kind=NodeKind.spec, title="S3", scope="S3", parent_id="DOM1",
        policy=PolicyConfig(mode=PolicyMode.mutable),
    )
    (project.project_root / "src" / "extra.py").write_text("def extra():\n    pass\n", encoding="utf-8")
    binding = project.bindings.register_binding("S3", "src/extra.py", "extra")
    _run(project)
    assert {i["id"] for i in _changes(project)[0]["items"]} == {"src/extra.py", "S3"}
    project.execute_binding_remove(binding.id)
    project.delete_node("S3", bypass_approval=True)
    (project.project_root / "src" / "extra.py").unlink()
    _run(project)
    assert {i["id"]: i["points"] for i in _changes(project)[0]["items"]} == {"src/extra.py": 1, "S3": 1}


def test_a_ledger_failure_is_only_a_warning(project, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("disk full")

    project.compiler._run_listener = fail
    run = _run(project)
    assert run.lock_updated and project.status()["is_verified"]
    (warning,) = [d for d in run.diagnostics if d.reason == "RUN_LISTENER_FAILED"]
    assert warning.severity == "warning" and "disk full" in warning.message
    project.compiler._run_listener = None
    assert not [d for d in _run(project).diagnostics if d.reason == "RUN_LISTENER_FAILED"]


def test_line_endings_do_not_count_as_a_change(project):
    _run(project)
    simple = project.project_root / "src" / "simple.py"
    simple.write_bytes(simple.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    _run(project)
    assert _changes(project) == []
