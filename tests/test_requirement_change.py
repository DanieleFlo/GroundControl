"""Persist requirement checkpoints without changing stage or relaxing existing gates."""

import json

import pytest
from typer.testing import CliRunner

from groundcontrol.cli.app import app
from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine


def test_checkpoint(tmp_path):
    e = GroundControlEngine(tmp_path)
    e.init_project(project_name="Changes")
    e.create_node(
        node_id="S1",
        kind=NodeKind.spec,
        title="Example",
        payload={
            "intent": "Example",
            "spec_schema": "sdd-v1",
            "requirements": [
                {"id": "R1", "pattern": "ubiquitous", "statement": "The app SHALL load."}
            ],
            "scenarios": [
                {"name": "Load", "given": "a request", "when": "loading", "then": "render"}
            ],
        },
    )
    w = e.workflows
    task = w.start_task("bugfix", "Change")

    def command(*args):
        return CliRunner().invoke(
            app, ["--project", str(tmp_path), "workflow", "change", "--task", task.id, *args]
        )

    assert command("--reason", "Too early").exit_code == 2
    w.transition(task.id)
    change = w.requirement_change
    with pytest.raises(ValueError, match="Open"):
        change(task.id)
    paused = json.loads(command("--reason", "Add loading").stdout)["data"]
    assert paused["pending_requirement"] and not paused["possible_transitions"]
    with pytest.raises(ValueError, match="Finish"):
        change(task.id, reason="Second")
    with pytest.raises(ValueError, match="pending"):
        w.transition(task.id)
    with pytest.raises(ValueError, match="pending"):
        w.go_back(task.id, to_stage="guidance")
    with pytest.raises(ValueError, match="active specification"):
        change(task.id, spec="unknown")
    with pytest.raises(ValueError, match="Match"):
        change(task.id, spec="S1")
    evidence = dict(spec="S1", requirement="R1", scenario="Load", test="test_load.py::test_render")
    with pytest.raises(ValueError, match="Use"):
        change(task.id, **evidence)
    file = tmp_path / "test_load.py"
    file.write_text("invalid !")
    with pytest.raises(ValueError, match="parse"):
        change(task.id, **evidence)
    file.write_text("def test_other(): pass")
    with pytest.raises(ValueError, match="not found"):
        change(task.id, **evidence)
    file.write_text("def test_render(): pass")
    assert change(task.id, **evidence)["stage"] == "implementation"
    event = w.get_task(task.id).history[-1]
    assert event.requirement_change["revision"] == 1
    assert event.requirement_change["scenario"]["name"] == "Load"
    w.transition(task.id)
    change(task.id, reason="From verification")
    assert change(task.id, **evidence)["affected_specs"] == ["S1"]
    with pytest.raises(ValueError, match="Verified gate"):
        w.transition(task.id)
