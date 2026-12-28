"""S035 proposal lifecycle across service and dashboard."""

import asyncio
from pathlib import Path

import pytest
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.services.engine import GroundControlEngine


def test_task_proposals(tmp_path: Path):
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Proposals")
    service = engine.workflows

    task = service.start_task("feature", "Explore a proposal", proposed=True)
    assert task.state == "proposed"
    assert not service.get_current(task.id)["possible_transitions"]
    with pytest.raises(ValueError, match="Activate"):
        service.transition(task.id)
    with pytest.raises(ValueError, match="Activate"):
        service.go_back(task.id, to_stage="implementation")
    service.set_proposed(task.id, proposed=False)
    with pytest.raises(ValueError):
        service.set_proposed(task.id, proposed=False)
    service.set_proposed(task.id, proposed=True)
    with pytest.raises(ValueError):
        service.set_proposed(task.id, proposed=True)
    assert [e.outcome for e in service.get_task(task.id).history] == ["activated", "deferred"]

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/workflows")
            await user.should_see("Agent Workflows", retries=50)
            await user.should_not_see("Proposed tasks")
            service.set_proposed(task.id, proposed=False)
            assert service.get_task(task.id).state == "active"
            service.set_proposed(task.id, proposed=True)
            assert service.get_task(task.id).state == "proposed"

    asyncio.run(scenario())
    service.set_proposed(task.id, proposed=False)
    assert (
        service.transition(task.id, to_stage="specification", require_human_gate=True)["status"]
        == "pending_approval"
    )
    with pytest.raises(ValueError):
        service.set_proposed(task.id, proposed=True)
    started = service.start_task("bugfix", "Already started")
    service.transition(started.id, to_stage="implementation")
    with pytest.raises(ValueError):
        service.set_proposed(started.id, proposed=True)
    with pytest.raises(ValueError, match="not found"):
        service.set_proposed("missing", proposed=False)
