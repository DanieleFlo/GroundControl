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
        "Project Flows": "/flows",
        "Todos": "/todos",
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
            await user.should_see("Show New", retries=50)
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

            await user.open("/workflows")
            await user.should_see("Agent Workflows", retries=50)
            await user.should_see("Agent Workflow Blueprint Explorer")
            await user.should_not_see("Start Workflow Task")
            await user.open("/workflows/bugfix")
            await user.should_see("Agent Workflow Blueprint Explorer", retries=50)
            sel = next(s for s in user.find(ui.select).elements if s.props.get("label") == "Inspect Workflow")
            assert sel.value == "bugfix"
            await user.open("/workflows?workflow=refactor")
            await user.should_see("Agent Workflow Blueprint Explorer", retries=50)
            sel_q = next(s for s in user.find(ui.select).elements if s.props.get("label") == "Inspect Workflow")
            assert sel_q.value == "refactor"
            for index, state in enumerate(tones):
                await user.open(f"/tasks/TSK-{index:03}")
                await user.should_see(f"Example {state}", retries=50)
                await user.should_see("<- Agent Workflows")
                assert_tones([state])
            for route, label, href in (("/exclusions", "Open Code Bindings & Coverage", "/bindings"),
                                       ("/settings/governance", "Open Exclusions & Ignores", "/exclusions")):
                await user.open(route)
                await user.should_see("Related pages" if route != "/exclusions" else "Exclusions & Ignore Rules", retries=50)
                assert any(link.props.get("aria-label") == label and link.props["href"] == href
                           for link in user.find(ui.link).elements)

    asyncio.run(scenario())


def _mark_verified(engine: GroundControlEngine) -> None:
    from groundcontrol.ir.models import Lockfile

    engine.repo.save_lockfile(
        Lockfile(
            verified_run="R001",
            verified_snapshot=engine.repo.compute_snapshot(),
            verification_digest=engine.repo.verification_digest(),
        )
    )


def _seed_plan(
    key: str,
    *,
    task_status: str = "pending",
    sub_done: bool = False,
    approval_id: str | None = None,
) -> dict:
    return {
        "problem": f"Problem for {key}",
        "outcome": f"Outcome for {key}",
        "tasks": [
            {
                "id": f"{key}-T1",
                "title": f"Work item {key}",
                "description": "Concise task",
                "workflow_id": "feature",
                "status": task_status,
                "approval_id": approval_id,
                "acceptance": ["Verified"],
                "verification": ["Run tests"],
                "notes": "",
                "subtasks": [
                    {"id": f"{key}-T1-S1", "title": "Step 1", "done": sub_done},
                ],
            }
        ],
    }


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
    _mark_verified(engine)
    for i in range(12):
        t = engine.todos.create(f"Todo example {i}")
        key = t["id"]
        if i == 0:
            # Make updated_at differ from created_at (minute precision) for state-based date coverage
            with engine.todos.store.session(write=True) as db:
                rec = engine.todos.store.read(db, key)
                rec.created_at = "2026-01-01T10:00:00+00:00"
                rec.updated_at = "2026-01-02T12:30:00+00:00"
                engine.todos.store.save(db, rec)
        if i % 3 == 1:
            engine.todos.change(key, "publish", 1, plan=_seed_plan(key, task_status="in_progress"))
        elif i % 3 == 2:
            engine.todos.change(key, "publish", 1, plan=_seed_plan(key, task_status="done", sub_done=True))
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
            await user.should_see("Show New", retries=50)
            await user.should_see("Code Complexity")
            await user.should_see("Approvals & Notifications")
            await user.should_see("Verification History")
            await user.should_see("Todo example 1")
            await user.should_see("Todo example 2")
            await user.should_not_see("Todo example 0")
            await user.should_not_see("Load more")
            await user.should_not_see("Previous tasks")
            with user.client:
                cb = next(c for c in user.find(ui.checkbox).elements if c.text == "Show New")
                assert cb.value is False
                cb.set_value(True)
            await user.should_see("Todo example 0", retries=50)
            await user.should_see("Updated ")
            await user.should_see("Completed ")
            await user.should_see("Created ")
            engine.update_ui_preferences(dark_mode=True)
            await user.open("/complexity")
            await user.should_see("Code Complexity", retries=50)
            await user.should_see("demo.py")
            assert next(iter(user.find(ui.dark_mode).elements)).value

    asyncio.run(scenario())
    assert engine.status()["current_snapshot"] == snapshot


def test_task_feed_continuous_scroll_retry_and_return_to_start(tmp_path: Path, monkeypatch) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Long Todo history", write_agents_md=False)
    _mark_verified(engine)
    for i in range(137):
        t = engine.todos.create(f"History {i}")
        engine.todos.change(t["id"], "publish", 1, plan=_seed_plan(t["id"], task_status="done", sub_done=True))
    original = GroundControlEngine.todo_feed
    attempts = 0

    def flaky(self, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts in (1, 3):
            raise OSError("Temporary read error")
        return original(self, **kwargs)

    monkeypatch.setattr(GroundControlEngine, "todo_feed", flaky)

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("Could not load Todos. Try again.", retries=50)
            user.find("Retry").click()
            await user.should_see("History 136")

            def loaded_ids():
                return [
                    link.props["href"].split("/")[-1].split("#")[0]
                    for link in sorted(user.find(ui.link).elements, key=lambda link: link.id)
                    if link.props.get("href", "").startswith("/todos/TD-")
                ]

            def scroll(size, *, at_end=True):
                user.find(ui.scroll_area).trigger("scroll", {
                    "verticalPosition": size - 280 if at_end else 0,
                    "verticalPercentage": 1 if at_end else 0,
                    "verticalSize": size, "verticalContainerSize": 280,
                    "horizontalPosition": 0, "horizontalPercentage": 0,
                    "horizontalSize": 600, "horizontalContainerSize": 600,
                })

            expected = [f"TD-{i:04}" for i in range(137, 0, -1)]
            assert loaded_ids() == expected[:45]
            await user.should_not_see("Load more")
            await user.should_not_see("Previous tasks")
            scroll(3000)
            await user.should_see("Could not load Todos. Try again.")
            assert loaded_ids() == expected[:45]
            user.find("Retry").click()
            assert loaded_ids() == expected[:90]
            scroll(3000)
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


def test_a_new_todo_appears_to_who_is_at_the_end_of_the_feed(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Todo feed", write_agents_md=False)
    _mark_verified(engine)

    def add(title: str) -> None:
        key = engine.todos.create(title)["id"]
        engine.todos.change(key, "publish", 1, plan=_seed_plan(key, task_status="done", sub_done=True))

    add("First")

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=False)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("First", retries=50)

            def scroll(position: int) -> None:
                user.find(ui.scroll_area).trigger("scroll", {
                    "verticalPosition": position, "verticalPercentage": position / 720,
                    "verticalSize": 1000, "verticalContainerSize": 280,
                    "horizontalPosition": 0, "horizontalPercentage": 0,
                    "horizontalSize": 600, "horizontalContainerSize": 600,
                })

            def refresh() -> None:
                with user.client:
                    for timer in user.find(ui.timer).elements:
                        timer.callback()

            scroll(720)
            for title, total in (("Second", 2), ("Third", 3)):  # Nobody scrolls in between.
                add(title)
                refresh()
                await user.should_see(f"{total} of {total} todos · End of list", retries=50)
                await user.should_see(title)
            scroll(100)
            add("Fourth")
            refresh()
            await user.should_see("3 of 4 todos", retries=50)
            scroll(720)
            await user.should_see("Fourth", retries=50)

    asyncio.run(scenario())


def test_complexity_empty_and_live_refresh(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Complexity", write_agents_md=False)
    config = engine.get_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)
    _mark_verified(engine)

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
            routes = (("/", "Show New"), ("/complexity", "No source files to measure."))
            for index, (path, heading) in enumerate(routes):
                await exercise_disconnect(user, index, path, heading)

    asyncio.run(scenario())


def test_overview_todos_feed_sections_toggle_and_progress_rings(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Overview Todos Demo", write_agents_md=False)

    # New Todo with 1 note + 1 media cue (hidden until Show New is checked)
    from io import BytesIO

    new_todo = engine.todos.create("Unplanned capture")
    edited_new = engine.todos.change(
        new_todo["id"],
        "edit",
        1,
        blocks=[{"id": "b1", "text": "Need to review layout", "path": ""}],
    )
    engine.todos.upload(
        new_todo["id"],
        edited_new["revision"],
        "m1",
        "shot.png",
        BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16),
    )

    # Planned Todo with no in_progress task (PLANNED badge)
    idle_todo = engine.todos.create("Planned backlog item")
    engine.todos.change(
        idle_todo["id"], "publish", 1, plan=_seed_plan(idle_todo["id"], task_status="pending")
    )

    # Blocked Todo waiting on approval (BLOCKED badge + approval cue)
    blocked_todo = engine.todos.create("Awaiting HITL sign-off")
    engine.todos.change(
        blocked_todo["id"],
        "publish",
        1,
        plan=_seed_plan(blocked_todo["id"], task_status="blocked", approval_id="APR-054"),
    )

    # Active Todo with in_progress + failed task (FAILED badge & danger ring)
    todo = engine.todos.create("Todo UX Overhaul")
    key = todo["id"]
    plan = {
        "problem": "Improve plan visibility",
        "outcome": "Clean grouped Overview feed",
        "tasks": [
            {
                "id": f"{key}-T1",
                "title": "Build Todo feed widget",
                "description": "Shared ring",
                "workflow_id": "feature",
                "status": "pending",
                "acceptance": ["Shown on /"],
                "verification": ["Check DOM"],
                "notes": "",
                "subtasks": [
                    {"id": f"{key}-T1-S1", "title": "Step 1", "done": True},
                    {"id": f"{key}-T1-S2", "title": "Step 2", "done": False},
                    {"id": f"{key}-T1-S3", "title": "Step 3", "done": False},
                    {"id": f"{key}-T1-S4", "title": "Step 4", "done": False},
                ],
            },
            {
                "id": f"{key}-T2",
                "title": "Verify failed accent",
                "description": "Check failure style",
                "workflow_id": "bugfix",
                "status": "failed",
                "acceptance": ["Danger border"],
                "verification": ["Inspect classes"],
                "notes": "",
                "subtasks": [],
            },
        ],
    }
    pub = engine.todos.change(key, "publish", 1, plan=plan)
    in_prog = engine.todos.change(
        key, "task_status", pub["revision"], task_id=f"{key}-T1", status="in_progress"
    )
    assert in_prog["state"] == "failed"

    # Completed Todo (below horizontal divider, WITHOUT circular progress ring)
    _mark_verified(engine)
    done_todo = engine.todos.create("Shipped cleanup")
    engine.todos.change(
        done_todo["id"],
        "publish",
        1,
        plan=_seed_plan(done_todo["id"], task_status="done", sub_done=True),
    )

    # Unverified done Todo shows completion_blocked subtitle hint
    engine.repo.save_lockfile(type(engine.repo.load_lockfile())())
    gated_todo = engine.todos.create("Needs spec run")
    engine.todos.change(
        gated_todo["id"],
        "publish",
        1,
        plan=_seed_plan(gated_todo["id"], task_status="done", sub_done=True),
    )

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)

            def progress_rings():
                return [
                    el
                    for el in user.client.elements.values()
                    if "gc-progress-ring" in getattr(el, "_classes", [])
                ]

            def separators():
                return [
                    el.props.get("aria-label")
                    for el in user.client.elements.values()
                    if el.props.get("role") == "separator"
                ]

            await user.open("/")
            await user.should_see("Show New", retries=50)
            await user.should_not_see("Unplanned capture")
            await user.should_see("Todo UX Overhaul")
            await user.should_see("Planned backlog item")
            await user.should_see("Awaiting HITL sign-off")
            await user.should_see("BLOCKED")
            await user.should_see("Waiting: APR-054")
            await user.should_see("Run spec run to complete")
            await user.should_see("Shipped cleanup")
            await user.should_see("12%")
            assert separators() == ["Completed"]
            rings = progress_rings()
            assert any(r.props.get("aria-valuenow") == "12" for r in rings)
            # TD-0020-T11: completed Todo rows omit circular progress ring
            assert all(r.props.get("aria-label") != f"Progress for {done_todo['id']}" for r in rings)

            # Toggle Show New -> New Todo appears above In Progress divider
            with user.client:
                cb = next(c for c in user.find(ui.checkbox).elements if c.text == "Show New")
                cb.set_value(True)
            await user.should_see("Unplanned capture", retries=50)
            assert separators() == ["In Progress", "Completed"]

            # Live refresh when T2 flips to done (12% -> 62%) and T1 subtask toggles (62% -> 75%)
            rev_next = engine.todos.change(
                key, "task_status", in_prog["revision"], task_id=f"{key}-T2", status="done"
            )["revision"]
            engine.todos.change(
                key, "subtask_toggle", rev_next, subtask_id=f"{key}-T1-S2", done=True
            )
            with user.client:
                for timer in list(user.find(ui.timer).elements):
                    timer.callback()
            await user.should_see("75%", retries=50)
            assert any(r.props.get("aria-valuenow") == "75" for r in progress_rings())

            # /workflows is Agent Workflows blueprint-only
            await user.open("/workflows")
            await user.should_see("Agent Workflows", retries=50)
            await user.should_see("Open Todos")
            await user.should_not_see("Start Workflow Task")

    asyncio.run(scenario())


def test_overview_todos_empty_with_hidden_new_prompt(tmp_path: Path) -> None:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Only New Demo", write_agents_md=False)
    engine.todos.create("Just an idea")

    async def scenario() -> None:
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            dash_app.register_all_pages(force=True)
            await user.open("/")
            await user.should_see("Check Show New to view 1 unplanned Todo(s).", retries=50)

    asyncio.run(scenario())

