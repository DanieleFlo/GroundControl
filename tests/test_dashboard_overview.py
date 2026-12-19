"""Overview redesign, dedicated settings, and verification complexity reporting."""

import asyncio
from pathlib import Path

from nicegui import ui
from nicegui.testing import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import TaskRecord
from groundcontrol.services.engine import GroundControlEngine


def test_consistent_preview_navigation_and_workflow_tones(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Consistent dashboard", write_agents_md=False)
    # THM054: the mapping is injective over the five persisted workflow states.
    tones = {
        "proposed": "gc-badge-mutable",
        "active": "gc-badge-info",
        "blocked_on_approval": "gc-badge-warning",
        "completed": "gc-badge-positive",
        "cancelled": "gc-badge-neutral",
    }
    destinations = {
        "Spec Tree Grounding": "/specs",
        "Code Bindings": "/bindings",
        "Lean & Formal": "/lean",
        "Application Tests": "/verification",
        "Approvals & Notifications": "/approvals",
        "Code Complexity": "/complexity",
        "Workflow Tasks": "/workflows",
        "Verification History": "/verification",
    }
    for index, state in enumerate(tones):
        engine.repo.save_task(TaskRecord(
            id=f"TSK-{index:03}", goal=f"Example {state}", workflow_id="feature",
            stage="guidance", state=state,
        ))

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("Workflow Tasks", retries=50)
            complexity_nav = next(
                link for link in user.find(ui.link).elements
                if link.props.get("href") == "/complexity" and "gc-nav-link" in link.classes
            )
            nav_row = complexity_nav.default_slot.children[0]
            assert any(isinstance(child, ui.icon) and child.props["name"] == "assessment"
                       for child in nav_row.default_slot.children)
            links = [link for link in user.find(ui.link).elements if "gc-preview-link" in link.classes]
            assert {link.props["aria-label"]: link.props["href"] for link in links} == {
                f"Open {title}": route for title, route in destinations.items()
            }
            assert len(links) == len(destinations)
            for link in links:
                assert not link.text and link.props["target"] == "_self"
                assert any(isinstance(child, ui.icon) and child.props["name"] == "arrow_forward"
                           for child in link.default_slot.children)
            for title in destinations:
                assert any(label.text == title for label in user.find(ui.label).elements)

            def assert_tones(states):
                badges = user.find(ui.badge).elements
                for state in states:
                    text = state.upper().replace("_", " ")
                    assert any(badge.text == text and tones[state] in badge.classes
                               and "gc-workflow-state" in badge.classes for badge in badges)

            assert_tones(tones)
            await user.open("/workflows")
            await user.should_see("Current work (2)", retries=50)
            assert_tones(tones)
            for index, state in enumerate(tones):
                await user.open(f"/tasks/TSK-{index:03}")
                await user.should_see(f"Example {state}", retries=50)
                assert_tones([state])
            for route, label, href in (("/exclusions", "Open Code Bindings & Coverage", "/bindings"),
                                       ("/settings", "Open Exclusions", "/exclusions")):
                await user.open(route)
                await user.should_see(label.replace("Open ", "") if route == "/settings" else "Exclusions & Ignore Rules", retries=50)
                assert any(link.props.get("aria-label") == label and link.props["href"] == href
                           for link in user.find(ui.link).elements)

    asyncio.run(scenario())


def test_dashboard_settings_complexity_and_task_feed(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Dashboard Demo", write_agents_md=False)
    source = tmp_path / "src"
    source.mkdir()
    (source / "demo.py").write_text("def demo():\n    return 1\n", encoding="utf-8")
    (source / "demo.c").write_text("int demo(void) { return 1; }", encoding="utf-8")
    (source / "broken.py").write_text("def broken(", encoding="utf-8")
    config = engine.get_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)
    states = ["active", "proposed", "blocked_on_approval", "completed", "cancelled"]
    for i in range(25):
        engine.repo.save_task(
            TaskRecord(
                id=f"TSK-{i:03}",
                goal=f"Task example {i}",
                workflow_id="feature",
                stage="guidance",
                state=states[i % 5],
            )
        )
    report = engine.complexity_report()
    assert report["limit"] == config.complexity_limit
    assert report["maximum"] == 0.27
    assert {row["path"] for row in report["files"]} == {
        "src/demo.py",
        "src/demo.c",
        "src/broken.py",
    }
    snapshot = engine.status()["current_snapshot"]

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("Workflow Tasks", retries=50)
            await user.should_see("Code Complexity")
            await user.should_see("Approvals & Notifications")
            await user.should_see("Verification History")
            await user.should_see("Task example 24")
            await user.should_see("Task example 8")
            await user.should_not_see("Load more")
            await user.should_not_see("Previous tasks")
            await user.open("/settings")
            await user.should_see("Settings", retries=50)
            await user.should_see("English")
            with user.client:
                theme = next(s for s in user.find(ui.switch).elements if s.text == "Dark theme")
                theme.set_value(True)
            assert engine.get_ui_preferences().dark_mode
            await user.open("/complexity")
            await user.should_see("Code Complexity", retries=50)
            await user.should_see("demo.py")
            assert next(iter(user.find(ui.dark_mode).elements)).value

    asyncio.run(scenario())
    assert engine.status()["current_snapshot"] == snapshot


def test_task_feed_continuous_scroll_retry_and_return_to_start(tmp_path: Path, monkeypatch) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Long workflow history", write_agents_md=False)
    for i in range(137):
        engine.repo.save_task(
            TaskRecord(
                id=f"TSK-{i:03}", goal=f"History {i}", workflow_id="feature", stage="guidance"
            )
        )
    original = GroundControlEngine.task_feed
    attempts = 0

    def flaky(self, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts in (1, 3):
            raise OSError("Temporary read error")
        return original(self, **kwargs)

    monkeypatch.setattr(GroundControlEngine, "task_feed", flaky)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("Could not load workflow tasks. Try again.", retries=50)
            user.find("Retry").click()
            await user.should_see("History 136")

            def loaded_ids():
                return [link.props["href"].split("/")[-1]
                        for link in sorted(user.find(ui.link).elements, key=lambda link: link.id)
                        if link.props.get("href", "").startswith("/tasks/")]

            def scroll(size, *, at_end=True):
                user.find(ui.scroll_area).trigger("scroll", {
                    "verticalPosition": size - 280 if at_end else 0,
                    "verticalPercentage": 1 if at_end else 0,
                    "verticalSize": size, "verticalContainerSize": 280,
                    "horizontalPosition": 0, "horizontalPercentage": 0,
                    "horizontalSize": 600, "horizontalContainerSize": 600,
                })

            expected = [f"TSK-{i:03}" for i in range(136, -1, -1)]
            assert loaded_ids() == expected[:45]
            await user.should_not_see("Load more")
            await user.should_not_see("Previous tasks")
            scroll(3000)
            await user.should_see("Could not load workflow tasks. Try again.")
            assert loaded_ids() == expected[:45]
            user.find("Retry").click()
            assert loaded_ids() == expected[:90]
            scroll(3000)  # A queued scroll notification for the old height.
            assert loaded_ids() == expected[:90]
            scroll(6000)
            assert loaded_ids() == expected[:135]
            scroll(9000)
            assert loaded_ids() == expected
            await user.should_see("End of list")
            scroll(9200)
            scroll(9200, at_end=False)
            assert loaded_ids() == expected
            await user.should_see("History 136")
            await user.should_see("History 0")
            await user.should_not_see("Load more")
            await user.should_not_see("Previous tasks")

    asyncio.run(scenario())


def test_complexity_empty_and_live_refresh(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Complexity", write_agents_md=False)
    config = engine.get_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open("/complexity")
            await user.should_see("No source files to measure.", retries=50)
            folder = tmp_path / "src"
            folder.mkdir()
            (folder / "live.py").write_text("def live():\n    return True\n", encoding="utf-8")
            with user.client:
                for timer in user.find(ui.timer).elements:
                    timer.callback()
            await user.should_see("live.py", retries=50)

    asyncio.run(scenario())


def test_dashboard_live_refresh_survives_client_disconnect(tmp_path: Path, monkeypatch) -> None:
    from nicegui import background_tasks, run

    from groundcontrol.ir.models import NodeKind

    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Disconnected dashboard", write_agents_md=False)

    async def exercise_disconnect(user, index, path, heading):
        client = await user.open(path)
        await user.should_see(heading, retries=50)
        started = asyncio.Event()
        release = asyncio.Event()
        tasks = []
        original_create = background_tasks.create

        async def delayed_read(function, *args, **kwargs):
            started.set()
            await release.wait()
            return function(*args, **kwargs)

        def capture(awaitable, *args, **kwargs):
            task = original_create(awaitable, *args, **kwargs)
            if getattr(getattr(awaitable, "cr_code", None), "co_name", None) == "refresh":
                tasks.append(task)
            return task

        with monkeypatch.context() as patch:
            patch.setattr(run, "io_bound", delayed_read)
            patch.setattr(background_tasks, "create", capture)
            engine.create_node(node_id=f"S0{index + 1}", kind=NodeKind.spec, title="Live change")
            with user.client:
                for timer in user.find(ui.timer).elements:
                    timer.callback()
            await asyncio.wait_for(started.wait(), timeout=5)
            assert tasks
            client.delete()
            release.set()
            await asyncio.wait_for(tasks[-1], timeout=5)
            assert not client.elements, "A disconnected page was redrawn"

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            routes = (("/", "Workflow Tasks"), ("/complexity", "No source files to measure."))
            for index, (path, heading) in enumerate(routes):
                await exercise_disconnect(user, index, path, heading)

    asyncio.run(scenario())
