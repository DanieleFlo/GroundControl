"""Comprehensive CLI tests covering all commands, flags, stdin/file input, and error paths."""

from __future__ import annotations

import builtins
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from groundcontrol.cli import app as cli_app_mod
from groundcontrol.cli.app import app
from groundcontrol.cli.output import make_envelope
from groundcontrol.cli.runtime import get_runtime, read_json_input
from groundcontrol.services.engine import GroundControlEngine

runner = CliRunner()


def test_cli_output_and_runtime_helpers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_envelope("cmd", {"a": 1}, warnings=[{"code": "W1"}], meta={"m": True})
    assert env["warnings"] and env["meta"]
    rt = get_runtime(SimpleNamespace(obj=None))  # type: ignore[arg-type]
    assert rt.project_root.is_dir()

    # read_json_input from non-tty stdin (non-empty and empty)
    class FakeStdin:
        def __init__(self, text: str) -> None:
            self._text = text

        def isatty(self) -> bool:
            return False

        def read(self) -> str:
            return self._text

    monkeypatch.setattr("sys.stdin", FakeStdin('{"title": "FromStdin"}'))
    assert read_json_input(None) == {"title": "FromStdin"}
    monkeypatch.setattr("sys.stdin", FakeStdin("   "))
    assert read_json_input(None) == {}


def test_cli_all_top_level_and_subcommands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = str(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "src_mod.py").write_text("def fn():\n    return 1\n", encoding="utf-8")

    assert runner.invoke(app, ["--pretty", "version"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "init", "--name", "CLIDemo"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "status"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "overview"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "schema", "--kind", "node"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "schema", "--kind", "bad"]).exit_code == 2

    # Node create from file, missing title error, duplicate error
    node_file = tmp_path / "node.json"
    node_file.write_text(
        json.dumps(
            {
                "id": "S001",
                "kind": "contract",
                "title": "Core Spec",
                "status": "active",
                "policy": {"mode": "approval_required", "reason": "Protected"},
                "payload": {
                    "spec_schema": "sdd-v1",
                    "intent": "Core contract specification.",
                    "requirements": [
                        {
                            "id": "REQ-01",
                            "pattern": "ubiquitous",
                            "statement": "The system SHALL enforce core invariants.",
                        }
                    ],
                    "scenarios": [
                        {
                            "name": "Default check",
                            "given": "A valid input",
                            "when": "Core operation executes",
                            "then": "Invariants remain satisfied",
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    assert runner.invoke(app, ["-p", p, "node", "create", "--file", str(node_file)]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "node", "create"]).exit_code == 2
    assert runner.invoke(app, ["-p", p, "node", "create", "--id", "S001", "--title", "Dup"]).exit_code == 2
    assert (
        runner.invoke(
            app,
            [
                "-p",
                p,
                "node",
                "create",
                "--id",
                "S002",
                "--title",
                "Second",
                "--intent",
                "Second spec.",
                "--req",
                "REQ-01|The system SHALL handle second operation.",
                "--scenario",
                "Basic|Given active state|When second runs|Then succeeds",
            ],
        ).exit_code
        == 0
    )

    # Get, query, impact, context, bind
    assert runner.invoke(app, ["-p", p, "get", "S001"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "get", "MISSING"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "query", "--kind", "contract"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "impact", "S001"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "context", "--spec", "S001"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "bind", "S001", "--path", "src_mod.py", "--symbol", "src_mod.fn"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "bind", "MISSING", "--path", "src_mod.py", "--symbol", "src_mod.fn"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "bindings", "list"]).exit_code == 0

    # Node update errors, scope, --wait timeout, delete
    assert runner.invoke(app, ["-p", p, "node", "update", "S001"]).exit_code == 2
    assert runner.invoke(app, ["-p", p, "node", "update", "MISSING", "--title", "X"]).exit_code == 1
    res_upd = runner.invoke(
        app,
        [
            "-p",
            p,
            "node",
            "update",
            "S001",
            "--scope",
            "core.v2",
            "--wait",
            "--timeout",
            "0.01",
        ],
    )
    assert res_upd.exit_code == 0
    apr_id = json.loads(res_upd.stdout)["data"]["approval_id"]
    assert runner.invoke(app, ["-p", p, "node", "delete", "S002"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "node", "delete", "MISSING"]).exit_code == 1

    # Edge add/list/remove & errors
    assert (
        runner.invoke(
            app,
            [
                "-p",
                p,
                "node",
                "create",
                "--id",
                "S003",
                "--title",
                "Child",
                "--intent",
                "Child specification.",
                "--req",
                "REQ-01|The child SHALL refine parent behavior.",
                "--scenario",
                "Basic|Given parent|When child runs|Then passes",
            ],
        ).exit_code
        == 0
    )
    res_edge = runner.invoke(app, ["-p", p, "edge", "add", "--from", "S001", "--to", "S003", "--type", "parent_of"])
    assert res_edge.exit_code == 0
    edge_id = json.loads(res_edge.stdout)["data"]["id"]
    assert runner.invoke(app, ["-p", p, "edge", "add", "--from", "NOPE", "--to", "S003", "--type", "depends_on"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "edge", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "edge", "remove", edge_id]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "edge", "remove", "NOPE"]).exit_code == 1

    # Instructions
    assert runner.invoke(
        app,
        ["-p", p, "instructions", "create", "--text", "Keep English", "--language", "python", "--stage", "implementation"],
    ).exit_code == 0
    assert runner.invoke(app, ["-p", p, "instructions", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "instructions", "query", "--language", "python"]).exit_code == 0

    # Workflow commands & error paths
    assert runner.invoke(app, ["-p", p, "workflow", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "start", "missing", "--task", "x"]).exit_code == 1
    res_wf = runner.invoke(app, ["-p", p, "workflow", "start", "feature", "--task", "Build feature"])
    assert res_wf.exit_code == 0
    tid = json.loads(res_wf.stdout)["data"]["id"]
    assert runner.invoke(app, ["-p", p, "workflow", "current", "--task", tid]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "current", "--task", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "workflow", "next", "--task", tid, "--to", "specification"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "next", "--task", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "workflow", "status", "--task", tid]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "status", "--task", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "workflow", "back", "--task", tid, "--to", "guidance"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "back", "--task", "NOPE", "--to", "guidance"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "workflow", "resume", tid]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "resume", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "workflow", "cancel", "--task", tid]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "workflow", "cancel", "--task", "NOPE"]).exit_code == 1

    # Approvals list, get, wait, reject, approve errors
    assert runner.invoke(app, ["-p", p, "approvals", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "approvals", "get", apr_id]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "approvals", "get", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "approvals", "wait", apr_id, "--timeout", "0.01"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "approvals", "wait", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "approvals", "reject", apr_id, "--reason", "Nope"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "approvals", "reject", apr_id, "--reason", "Again"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "approvals", "approve", apr_id]).exit_code == 1

    # Apply batch errors & wait branch
    bad_batch = tmp_path / "bad_batch.json"
    bad_batch.write_text('{"not_ops": 1}', encoding="utf-8")
    assert runner.invoke(app, ["-p", p, "apply", "--file", str(bad_batch)]).exit_code == 2
    bad_op = tmp_path / "bad_op.json"
    bad_op.write_text('[{"op": "unknown"}]', encoding="utf-8")
    assert runner.invoke(app, ["-p", p, "apply", "--file", str(bad_op)]).exit_code == 1
    gated_batch = tmp_path / "gated_batch.json"
    gated_batch.write_text(
        json.dumps([{"op": "node.update", "id": "S001", "patch": {"title": "Batch Wait"}}]),
        encoding="utf-8",
    )
    assert runner.invoke(
        app, ["-p", p, "apply", "--file", str(gated_batch), "--wait", "--timeout", "0.01"]
    ).exit_code == 0

    # Run (pass & fail), runs list/get, render stdout & file, index rebuild, audit fail
    res_run = runner.invoke(app, ["-p", p, "run"])
    assert res_run.exit_code == 0
    run_id = json.loads(res_run.stdout)["data"]["id"]
    assert runner.invoke(app, ["-p", p, "runs", "list"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "runs", "get", run_id]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "runs", "get", "NOPE"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "render", "--view", "overview"]).exit_code == 0
    out_md = tmp_path / "out" / "report.md"
    assert runner.invoke(app, ["-p", p, "render", "--view", "overview", "--output", str(out_md)]).exit_code == 0
    assert out_md.is_file()
    assert runner.invoke(app, ["-p", p, "index", "rebuild"]).exit_code == 0
    assert runner.invoke(app, ["-p", p, "index", "rebuild", "--semantic"]).exit_code == 0

    # Broken edge causes `audit` and `run` to exit 1
    eng = GroundControlEngine(tmp_path)
    (eng.repo.spec_dir / "edges" / "E999.json").write_text(
        '{"id":"E999","source":"S001","target":"GONE","type":"depends_on","origin":"declared","reason":"","revision":1,"created_at":"2026-12-14T00:00:00Z"}',
        encoding="utf-8",
    )
    assert runner.invoke(app, ["-p", p, "audit"]).exit_code == 1
    assert runner.invoke(app, ["-p", p, "run"]).exit_code == 1

    # Dashboard command: mocked run_dashboard AND missing NiceGUI ImportError branch
    called: list[dict] = []
    import importlib

    dash_app_mod = importlib.import_module("groundcontrol.dashboard.app")

    monkeypatch.setattr(dash_app_mod, "run_dashboard", lambda **kw: called.append(kw))
    assert runner.invoke(app, ["-p", p, "dashboard", "--no-open", "--port", "8999"]).exit_code == 0
    assert called and called[0]["port"] == 8999

    real_import = builtins.__import__

    def block_dash(name, *args, **kwargs):
        if name == "groundcontrol.dashboard.app":
            raise ImportError("No module named 'nicegui'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", block_dash)
    assert runner.invoke(app, ["-p", p, "dashboard"]).exit_code == 3
    monkeypatch.setattr(builtins, "__import__", real_import)

    # Direct main() call with mocked app
    invoked: list[bool] = []
    monkeypatch.setattr(cli_app_mod, "app", lambda: invoked.append(True))
    cli_app_mod.main()
    assert invoked == [True]
