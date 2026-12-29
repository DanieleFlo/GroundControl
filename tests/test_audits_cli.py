"""S061: the agent has every audit reminder operation in the CLI."""

import json

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.services.engine import GroundControlEngine

CREATE = ["create", "--title", "Bug hunt", "--prompt", "Look for bugs.", "--workflow", "bugfix"]


@pytest.fixture
def cli(tmp_path):
    GroundControlEngine(tmp_path).init_project(project_name="Reminders", write_docs=False, write_skills=False)

    def call(*args, code=0, group="reminder"):
        prefix = [group] if group else []
        result = CliRunner().invoke(app, ["--project", str(tmp_path), *prefix, *args])
        assert result.exit_code == code, result.output
        return json.loads(result.output)["data"]

    call.root = tmp_path
    return call


def test_full_cycle(cli):
    row = cli(*CREATE, "--every-days", "30", "--every-points", "60")
    assert row["id"] == "AUD-0001" and row["workflow_ids"] == ["bugfix"]
    row = cli("edit", "AUD-0001", "--if-revision", "1", "--every-points", "0", "--title", "Bugs")
    assert row["every_points"] is None and row["every_days"] == 30 and row["title"] == "Bugs"
    assert cli("postpone", "AUD-0001", "--if-revision", "2", "--days", "7")["state"] == "postponed"
    assert cli("postpone", "AUD-0001", "--if-revision", "3", "--until", "2999-01-01")["revision"] == 4
    assert cli("reset", "AUD-0001", "--if-revision", "4", "--note", "Clean")["state"] == "waiting"
    shown = cli("show", "AUD-0001")
    assert shown["prompt"] == "Look for bugs." and shown["activity"][0]["note"] == "Clean"
    assert {a["actor"] for a in shown["activity"]} == {"cli"}
    assert cli("list")["count"] == 1 and cli("list", "--due")["count"] == 0
    assert cli("delete", "AUD-0001", "--if-revision", "5")["deleted"]
    assert cli("list")["items"] == []


def test_options_win_over_the_file_and_dry_run_saves_nothing(cli):
    file = cli.root / "reminder.json"
    file.write_text(
        json.dumps({"title": "File", "prompt": "P", "workflow_ids": ["feature"], "every_days": 5}),
        encoding="utf-8",
    )
    assert cli("create", "--file", str(file), "--title", "Option", "--dry-run")["title"] == "Option"
    assert cli("list")["count"] == 0
    cli("create", "--file", str(file))
    row = cli("edit", "AUD-0001", "--if-revision", "1", "--prompt", "New", "--dry-run")
    assert row["prompt"] == "New" and cli("show", "AUD-0001")["prompt"] == "P"


@pytest.mark.parametrize(
    "args, message",
    [
        (["show", "AUD-0009"], "Unknown audit reminder"),
        (["edit", "AUD-0001", "--if-revision", "7", "--title", "x"], "Stale revision"),
        (["edit", "AUD-0001", "--if-revision", "1"], "Use one or more"),
        (["postpone", "AUD-0001", "--if-revision", "1"], "either --days or --until"),
        (["postpone", "AUD-0001", "--if-revision", "1", "--days", "1", "--until", "2999-01-01"], "either"),
        (["postpone", "AUD-0001", "--if-revision", "1", "--until", "2001-01-01"], "future"),
        (CREATE, "Set a limit"),
        ([*CREATE[:-1], "nothing", "--every-days", "1"], "Unknown workflow"),
        (["create", "--file", "missing.json"], "missing.json"),
    ],
)
def test_errors(cli, args, message):
    cli(*CREATE, "--every-days", "30")
    error = cli(*args, code=2)
    assert error["error_code"] == "REMINDER_ERROR" and message in error["message"]
    assert cli("list")["items"][0]["revision"] == 1


def test_a_file_must_hold_an_object(cli):
    file = cli.root / "list.json"
    file.write_text("[]", encoding="utf-8")
    assert "JSON object" in cli("create", "--file", str(file), code=2)["message"]


def test_bootstrap_names_due_audits_without_writing(cli):
    assert cli("bootstrap", group=None)["due_audits"] == []
    cli(*CREATE, "--every-days", "30")
    engine = GroundControlEngine(cli.root)
    with engine.audits.store.session(write=True) as db:
        reminder = engine.audits.store.read(db, "AUD-0001")
        reminder.reset_at = reminder.reset_at.replace(year=2020)
        engine.audits.store.save(db, reminder)
    token = engine.state_token()
    brief = cli("bootstrap", group=None)
    (due,) = brief["due_audits"]
    assert due["id"] == "AUD-0001" and due["title"] == "Bug hunt" and "of 30 days" in due["reason"]
    assert "spec reminder list --due" in brief["next_actions"]
    assert engine.state_token() == token and engine.approvals.list_notifications() == []


def test_schema_and_guidance(cli):
    schema = cli("schema", "--kind", "audit-reminder", group=None)["json_schema"]
    assert {"prompt", "workflow_ids", "every_days", "every_points"} <= schema["properties"].keys()
    engine = GroundControlEngine(cli.root)
    engine.sync_skills()
    skill = cli.root / ".agents" / "skills" / "groundcontrol-workflow-hitl" / "SKILL.md"
    assert "spec reminder reset AUD-0001" in skill.read_text(encoding="utf-8")
    engine.generate_docs(include_agents_md=True)
    assert "spec reminder show" in (cli.root / "AGENTS.md").read_text(encoding="utf-8")
