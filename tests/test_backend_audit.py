"""Regression tests for the defects found by the backend audit AUD-0001."""

import json
import os
import subprocess
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import (
    BindingStatus,
    EdgeType,
    ExclusionKind,
    NodeKind,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.services import processes, todo_preview
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.storage.index import SearchIndex

FOO = "def foo():\n    return 1\n"


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Audit")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_ok.py").write_text("def test_ok(): pass\n", encoding="utf-8")
    eng.create_node(node_id="S1", kind=NodeKind.spec, title="One")
    return eng


def bind(eng: GroundControlEngine, source: str | bytes, symbol: str = "foo", path: str = "pkg.py"):
    target = eng.repo.project_root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source.encode() if isinstance(source, str) else source)
    return eng.bindings.register_binding("S1", path, symbol)


def configure(eng: GroundControlEngine, *command: str, runner: str = "pytest", **testing) -> None:
    cfg = eng.get_config()
    cfg.testing = cfg.testing.model_copy(update={"runner": runner, "command": list(command), **testing})
    eng.repo.save_config(cfg)


def cli(eng: GroundControlEngine, *args: str) -> tuple[int, dict]:
    result = CliRunner().invoke(app, ["-p", str(eng.repo.project_root), *args])
    assert result.exception is None or isinstance(result.exception, SystemExit), result.exception
    return result.exit_code, json.loads(result.stdout)


# --- Bindings and verification ---


@pytest.mark.parametrize(
    ("source", "symbol"),
    [
        ('class A:\n    def foo(self):\n        return """x\ncolumn 0\n"""\n', "A.foo"),
        ('X = "a\x0cb\u2028c"\n' + FOO, "foo"),
        ("\ufeff" + FOO, "foo"),
        ("# coding: latin-1\ndef foo():\n    return 'é'\n".encode("latin-1"), "foo"),
    ],
)
def test_valid_python_source_is_resolved(engine, source, symbol) -> None:
    cfg = engine.get_config()
    cfg.required_coverage_paths = ["pkg.py"]
    engine.repo.save_config(cfg)
    binding = bind(engine, source, symbol)
    assert binding.status == BindingStatus.resolved
    assert binding.ast_hash and binding.line_start
    assert engine.bindings.coverage_summary()["total_required_symbols"] == 1


@pytest.mark.parametrize("path", ["pkg.py", "src/a.c"])
def test_unreadable_source_blocks_verification(engine, path) -> None:
    bind(engine, FOO if path == "pkg.py" else "int foo(int x) {\n  return x;\n}\n", path=path)
    assert engine.compiler.run().ok
    (engine.repo.project_root / path).write_bytes(b"int foo() { return '\xe9'; }\n")
    run = engine.compiler.run()
    assert not run.ok and not run.lock_updated
    assert "SOURCE_UNREADABLE" in {d.reason for d in run.diagnostics}
    assert run.invalidated == ["S1"]


def test_decorator_change_is_reported(engine) -> None:
    bind(engine, "import functools\n@functools.cache\n" + FOO)
    assert engine.compiler.run().ok
    (engine.repo.project_root / "pkg.py").write_text("import functools\n\n" + FOO, encoding="utf-8")
    assert engine.inspect()["invalidated"] == ["S1"]
    assert [b["reason"] for b in engine.diff_against_verified()["changed_bindings"]] == ["signature_changed"]


def test_diff_lists_each_changed_specification_once(engine) -> None:
    bind(engine, FOO + "def bar(): pass\n")
    engine.bindings.register_binding("S1", "pkg.py", "bar")
    engine.create_node(node_id="D1", kind=NodeKind.decision, title="Unbound")
    engine.add_edge(source="D1", target="S1", edge_type=EdgeType.applies_to)
    assert engine.compiler.run().ok
    for node_id in ("S1", "D1"):
        engine.update_node(node_id, {"title": "Changed"})
    assert [s["spec_id"] for s in engine.diff_against_verified()["changed_specs"]] == ["D1", "S1"]


def test_coverage_separates_equal_names_in_different_files(engine) -> None:
    cfg = engine.get_config()
    cfg.required_coverage_paths, cfg.required_coverage_extensions = ["src"], [".c"]
    engine.repo.save_config(cfg)
    source = "int foo(int x) {\n  return x;\n}\n"
    bind(engine, source, path="src/a.c")
    (engine.repo.project_root / "src/b.c").write_text(source, encoding="utf-8")
    assert [s["path"] for s in engine.bindings.coverage_summary()["uncovered_symbols"]] == ["src/b.c"]


def test_asset_in_a_dotted_folder_is_resolved(engine) -> None:
    assert bind(engine, "a{}", ".site/a.css", ".site/a.css").status == BindingStatus.resolved


def test_runner_output_is_utf8(engine) -> None:
    code = "import os; os.write(1, '3 passed \u211d \u010f'.encode())"
    configure(engine, "python", "-c", code, runner="custom")
    run = engine.compiler.run()
    assert run.test_output == "3 passed \u211d \u010f" and run.test_summary["passed"] == 3


def test_exit_code_5_of_another_runner_is_a_failure(engine) -> None:
    configure(engine, "python", "-c", "raise SystemExit(5)", runner="custom", require_nonempty_suite=False)
    assert not engine.compiler.run().ok


def test_timeout_stops_the_whole_process_tree(engine) -> None:
    root = engine.repo.project_root
    child = "import pathlib, time\nwhile True: pathlib.Path('alive').write_text(str(time.time())); time.sleep(0.1)"
    parent = f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {child!r}]); time.sleep(30)"
    configure(engine, "python", "-c", parent, runner="custom", timeout_seconds=3)
    started = time.monotonic()
    run = engine.compiler.run()
    assert [d.reason for d in run.diagnostics if d.severity == "error"] == ["RUNNER_ERROR_OR_TIMEOUT"]
    assert time.monotonic() - started < 25  # The command alone would take 30.
    last_sign = (root / "alive").read_text(encoding="utf-8")
    time.sleep(1)
    assert (root / "alive").read_text(encoding="utf-8") == last_sign


def test_timeout_keeps_the_output_printed_until_then(engine) -> None:
    code = "import sys, time; print('4 done', flush=True); print('late', file=sys.stderr, flush=True); time.sleep(30)"
    configure(engine, "python", "-c", code, runner="custom", timeout_seconds=3)
    run = engine.compiler.run()
    assert run.test_output == "4 done\n\nlate\n" and not run.lock_updated


def test_parallel_tests_give_the_same_evidence_and_report_a_dead_process(engine) -> None:
    configure(engine, "pytest", "-n", "2")
    tests = engine.repo.project_root / "tests"
    (tests / "test_diff.py").write_text("def test_same(): pass\n", encoding="utf-8")
    engine.create_node(
        node_id="T1", kind=NodeKind.test, title="Diff",
        payload={"method": "differential", "path": "tests/test_diff.py"},
    )
    run = engine.compiler.run()
    assert run.ok and run.checks["conformance"] == "passed" and run.test_summary["passed"] == 2
    (tests / "test_ok.py").write_text("import os\ndef test_dies(): os._exit(0)\n", encoding="utf-8")
    run = engine.compiler.run()
    assert run.checks["application_tests"] == "failed" and run.test_summary["failed"] == 1


@pytest.mark.parametrize("posix", [True, False])
def test_stop_tree_on_each_platform(monkeypatch, posix) -> None:
    group, run, proc = MagicMock(), MagicMock(), MagicMock(pid=7)
    monkeypatch.setattr(os, "killpg", group, raising=False)
    if not posix:
        monkeypatch.delattr(os, "killpg")
    monkeypatch.setattr(subprocess, "run", run)
    processes.stop_tree(proc)
    assert (group.called, run.called) == (posix, not posix)
    proc.kill.assert_called_once()


def test_run_keeps_the_record_of_a_run_that_finished_meanwhile(engine, monkeypatch) -> None:
    inner = GroundControlEngine(engine.repo.project_root)
    real = engine.compiler._run_application_tests

    def with_other_run(*args):
        inner.compiler.run()
        return real(*args)

    monkeypatch.setattr(engine.compiler, "_run_application_tests", with_other_run)
    engine.compiler.run()
    assert len(engine.list_runs()) == 2


# --- Governance ---


def test_every_parent_protects_a_specification(engine) -> None:
    for node_id, mode in (("A1", PolicyMode.mutable), ("B1", PolicyMode.immutable)):
        engine.create_node(node_id=node_id, kind=NodeKind.domain, title=node_id, policy=PolicyConfig(mode=mode))
        engine.add_edge(source=node_id, target="S1", edge_type=EdgeType.parent_of)
    policy = engine.graph.resolve_effective_policy("S1")
    assert (policy.effective, policy.source) == (PolicyMode.immutable, "B1")
    assert engine.update_node("S1", {"title": "New"})["status"] == "pending_approval"


def test_batch_keeps_every_change_to_one_node(engine) -> None:
    payload = {
        "spec_schema": "sdd-v1",
        "intent": "Before",
        "requirements": [{"id": "R1", "pattern": "ubiquitous", "statement": "The system SHALL work."}],
        "scenarios": [{"name": "n", "given": "g", "when": "w", "then": "t"}],
    }
    engine.create_node(node_id="S2", kind=NodeKind.spec, title="Two", payload=payload)
    changes = [{"intent": "After"}, {"notes": {"key": "value"}}]
    ops = [{"op": "node.update", "id": "S2", "expected_revision": 1, "patch": {"payload": p}} for p in changes]
    assert engine.apply_batch(ops)["status"] == "applied"
    node = engine.get_node("S2")
    assert (node.payload["intent"], node.payload["notes"], node.revision) == ("After", {"key": "value"}, 3)


def test_batch_saves_nothing_when_a_node_has_disappeared(engine) -> None:
    ops = [{"op": "node.update", "id": key, "patch": {"title": "New"}} for key in ("S1", "GONE")]
    with pytest.raises(KeyError):
        engine.specs.execute_batch_apply(ops)
    assert engine.get_node("S1").title == "One"


def test_pending_exclusions_get_different_ids(engine) -> None:
    requests = [
        engine.exclusions.add_rule(kind=ExclusionKind.path_glob, pattern=pattern, reason="r")
        for pattern in ("a/**", "b/**")
    ]
    assert [r["rule_id"] for r in requests] == ["EXC-001", "EXC-002"]
    engine.exclusions.add_rule(kind=ExclusionKind.path_glob, pattern="c/**", reason="r", bypass_approval=True)
    engine.exclusions.execute_add_rule({"id": "EXC-003", "kind": "path_glob", "pattern": "d/**", "reason": "r"})
    for request in requests:
        engine.approvals.approve(request["approval_id"])
    assert sorted(rule.id for rule in engine.list_exclusions()) == ["EXC-001", "EXC-002", "EXC-003", "EXC-004"]


def test_approval_that_cannot_be_applied_is_an_approval_error(engine) -> None:
    engine.exclusions.add_rule(kind=ExclusionKind.path_glob, pattern="a/**", reason="r", bypass_approval=True)
    request = engine.exclusions.remove_rule("EXC-001")
    engine.exclusions.remove_rule("EXC-001", bypass_approval=True)
    with pytest.raises(ApprovalError, match="cannot be applied") as error:
        engine.approvals.approve(request["approval_id"])
    assert error.value.code == "INVALID_STATE"


def test_go_back_never_moves_forward(engine) -> None:
    task = engine.workflows.start_task("refactor", "Change")
    last = list(engine.get_workflow("refactor").stages)[-1]
    with pytest.raises(ValueError, match="does not come before"):
        engine.workflows.go_back(task.id, to_stage=last)
    engine.workflows.go_back(task.id, to_stage=task.stage)


def test_new_instruction_does_not_replace_another(engine) -> None:
    engine.create_instruction(instruction="Protected", inst_id="I900", policy=PolicyMode.immutable)
    with pytest.raises(ValueError, match="already exists"):
        engine.create_instruction(instruction="Other", inst_id="I900")


# --- Persistence ---


def test_concurrent_writers_get_different_ids(engine) -> None:
    ids, start = [], threading.Barrier(6)

    def write() -> None:
        other = GroundControlEngine(engine.repo.project_root)
        start.wait()
        ids.extend(other.approvals.emit_notification(kind="k", severity="info", title="t").id for _ in range(5))

    threads = [threading.Thread(target=write) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(set(ids)) == 30 and set(ids) <= {n.id for n in engine.approvals.list_notifications()}


def test_id_cannot_name_a_file_outside_its_folder(engine) -> None:
    for key in ("../../evil", "..\\evil", "C:evil", ".hidden", ""):
        with pytest.raises(ValueError, match="cannot be used as a file name"):
            engine.repo.save_node(engine.get_node("S1").model_copy(update={"id": key}))
    assert engine.get_node("../config") is None
    assert engine.repo.delete_node("../config") is False
    code, output = cli(engine, "node", "create", "--id", "../../evil", "--title", "T", "--status", "draft")
    assert (code, output["data"]["error_code"]) == (2, "VALIDATION_ERROR")
    assert not (engine.repo.project_root / "evil.json").exists()


def test_reading_waits_while_a_file_is_replaced(engine, monkeypatch) -> None:
    real, failures = Path.read_text, [PermissionError()] * 2
    monkeypatch.setattr("time.sleep", lambda _: None)

    def read(path, *args, **kwargs):
        if path.name == "S1.json" and failures:
            raise failures.pop()
        return real(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert engine.get_node("S1").title == "One"
    failures.extend([PermissionError()] * 4)
    with pytest.raises(PermissionError):
        engine.get_node("S1")


def test_damaged_search_index_is_rebuilt(engine) -> None:
    (engine.repo.cache_dir / "index.db").write_bytes(b"damaged" * 500)
    assert [hit["id"] for hit in GroundControlEngine(engine.repo.project_root).search("One", entity_type="node")] == ["S1"]


@pytest.mark.parametrize("damaged", ["index", "rebuild"])
def test_only_damage_replaces_the_search_index(engine, monkeypatch, damaged) -> None:
    import sqlite3

    repo = GroundControlEngine(engine.repo.project_root).repo
    target = "__init__" if damaged == "index" else "rebuild"
    real = getattr(SearchIndex, target)
    errors = [sqlite3.OperationalError("database is locked")]

    def fail_once(*args, **kwargs):
        if errors:
            raise errors.pop()
        return real(*args, **kwargs)

    monkeypatch.setattr(SearchIndex, target, fail_once)
    with pytest.raises(sqlite3.OperationalError):
        repo.rebuild_index()
    errors.append(sqlite3.DatabaseError("malformed"))
    count = repo.rebuild_index()
    assert count and [hit["id"] for hit in repo.index.search("One", entity_type="node")] == ["S1"]


def test_search_finds_words_outside_ascii(engine) -> None:
    engine.create_node(node_id="S2", kind=NodeKind.spec, title="Perché перевод")
    engine.generate_docs()
    for query in ("перевод", "другой перевод", "così perché"):
        assert [hit["id"] for hit in engine.search(query)] == ["S2"]
    assert "S2" in engine.wiki.index.rank("перевод")[0]


# --- Wiki, flows, reminders and previews ---


def test_ingest_never_replaces_a_summary(engine) -> None:
    root = engine.repo.project_root
    for suffix in ("md", "txt"):
        (root / f"note.{suffix}").write_text(f"content {suffix}", encoding="utf-8")
    first = engine.wiki.ingest_raw(root / "note.md")
    with pytest.raises(ValueError, match="choose another title"):
        engine.wiki.ingest_raw(root / "note.txt")
    assert "content md" in (root / first["summary_path"]).read_text(encoding="utf-8")
    assert not list((root / "docs/raw").glob("*.txt"))


def test_flow_and_its_nodes_agree_on_drift(engine) -> None:
    flow = engine.flows.create_flow("Flow", [{"id": "n", "label": "n", "spec_ids": ["S2"]}], [])
    engine.create_node(node_id="S2", kind=NodeKind.spec, title="Created later")
    report = engine.flows.compute_sync_report(flow)
    assert report["node_sync"] == {"n": "out_of_sync"}
    assert (report["status"], report["added_specs"], report["drift_count"]) == ("out_of_sync", ["S2"], 1)


@pytest.mark.parametrize("change", ["reset", "delete"])
def test_short_reminder_id_clears_its_alert(engine, change) -> None:
    workflow = engine.list_workflows()[0].id
    engine.audits.create({"title": "T", "prompt": "p", "workflow_ids": [workflow], "every_days": 1})
    later = datetime.now(UTC) + timedelta(days=3)
    engine.audits.clock = lambda: later
    assert engine.audits.notify_due() == ["AUD-0001"]
    getattr(engine.audits, change)("AUD-1", 1)
    assert engine.approvals.list_notifications(unread_only=True) == []
    with pytest.raises(ValueError, match="Unknown audit reminder"):
        engine.audits.show("AUD-" + "9" * 30)


def test_preview_that_ignores_terminate_is_killed(monkeypatch) -> None:
    proc = MagicMock()
    proc.poll.return_value = None
    proc.wait.side_effect = [subprocess.TimeoutExpired("app", 5), 0]
    monkeypatch.setitem(todo_preview._owned, "key", proc)
    todo_preview._stop("key")
    proc.kill.assert_called_once()


# --- CLI ---


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"title": "T", "kind": "unknown"},
        {"title": "T", "status": "unknown"},
        {"title": "T", "policy": {"mode": "unknown"}},
        {"title": "T", "payload": [1]},
    ],
)
def test_node_create_reports_malformed_input(engine, tmp_path, body) -> None:
    (tmp_path / "body.json").write_text(json.dumps(body), encoding="utf-8")
    code, output = cli(engine, "node", "create", "--file", str(tmp_path / "body.json"))
    assert (code, output["ok"]) == (2, False)


@pytest.mark.parametrize(
    "operation", ["x", {"op": "node.update"}, {"op": "node.update", "id": "S1", "patch": [1]}]
)
def test_apply_reports_malformed_operations(engine, operation) -> None:
    code, output = cli(engine, "apply", "--ops", json.dumps([operation]))
    assert (code, output["data"]["error_code"]) == (1, "BATCH_ERROR")


@pytest.mark.parametrize("patch", [{"title": None}, {"scope": 1}, {"payload": 3}])
def test_node_update_rejects_values_of_the_wrong_type(engine, patch) -> None:
    code, output = cli(engine, "node", "update", "S1", "--patch", json.dumps(patch))
    assert (code, output["data"]["error_code"]) == (2, "INVALID_SCHEMA")
    assert engine.get_node("S1").revision == 1


@pytest.mark.parametrize("command", [("create",), ("sync", "FLW-0001"), ("propose", "--rationale", "r")])
def test_flow_commands_report_malformed_nodes(engine, tmp_path, command) -> None:
    (tmp_path / "flow.json").write_text('{"title": "T", "nodes": null}', encoding="utf-8")
    code, output = cli(engine, "flow", *command, "--file", str(tmp_path / "flow.json"))
    assert (code, output["data"]["error_code"]) == (2, "INVALID_FLOW")


def test_every_queued_change_exits_with_code_3(engine) -> None:
    engine.update_node("S1", {"policy": {"mode": "immutable"}})
    engine.create_instruction(instruction="Protected", inst_id="I900", policy=PolicyMode.immutable)
    ops = json.dumps([{"op": "node.update", "id": "S1", "patch": {"title": "New"}}])
    for command in (
        ("apply", "--ops", ops),
        ("node", "delete", "S1"),
        ("instructions", "update", "I900", "--text", "New"),
    ):
        code, output = cli(engine, *command)
        assert (code, output["data"]["status"]) == (3, "pending_approval"), command
