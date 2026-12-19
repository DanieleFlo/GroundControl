"""Workflows & Tasks pages (`/workflows`, `/tasks/{id}`): single-workflow explorer, live checkpoints, human gates."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.dashboard.layout import (
    app_shell,
    loading_page,
    status_badge,
    workflow_state_badge,
)
from groundcontrol.dashboard.state import get_context


def register_workflows_pages() -> None:
    @ui.page("/workflows")
    @loading_page
    def workflows_page() -> None:
        ctx = get_context()
        init_workflows = ctx.engine().list_workflows()
        wf_options = {w.id: f"{w.title or w.id} ({w.id})" for w in init_workflows}
        default_wf_id = "feature" if "feature" in wf_options else next(iter(wf_options), "feature")

        with app_shell("/workflows", "Workflows & Tasks") as live:
            with ui.column().classes("gap-0"):
                ui.label("Workflows & Tasks").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "Inspect configurable workflow state machines, active tasks, checkpoints, and human gates."
                ).classes("text-xs gc-muted")

            # Inline Start Workflow Task form (preserved intact across live sync refreshes)
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Start Workflow Task").classes("text-sm font-bold gc-heading mb-1")
                ui.label(
                    "All non-trivial changes should run through a tracked task so stages, checkpoints, and gates remain visible."
                ).classes("text-xs gc-muted mb-2")
                with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                    wf_sel = ui.select(
                        wf_options or {"feature": "feature"},
                        value=default_wf_id,
                    ).props("dense outlined").classes("w-60 text-xs")
                    goal_in = ui.input(
                        placeholder="Task goal description..."
                    ).props("dense outlined clearable").classes("flex-1 min-w-60 text-xs")

                    proposal = ui.checkbox("Save as proposal")

                    def on_start_task() -> None:
                        if ctx.read_only:
                            ui.notify("Disabled in --read-only mode.", type="warning")
                            return
                        goal_text = (goal_in.value or "").strip()
                        if not goal_text:
                            ui.notify("Enter a task goal first.", type="warning")
                            return
                        created = ctx.engine().workflows.start_task(str(wf_sel.value), goal_text, proposed=proposal.value)
                        ui.notify(f"Saved task {created.id} ({created.workflow_id}).", type="positive")
                        ui.navigate.to(f"/tasks/{created.id}")

                    start_btn = ui.button(
                        "Start Task",
                        icon="play_arrow",
                        on_click=on_start_task,
                    ).props("unelevated no-caps size=sm color=indigo")
                    if ctx.read_only:
                        start_btn.disable()

            # Active & Historical Tasks (live-refreshed container)
            tasks_card = ui.card().classes("gc-card p-4 w-full")

            def schedule(task_id, proposed):
                try:
                    ctx.engine().workflows.set_proposed(task_id, proposed=proposed)
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                redraw_tasks()

            def redraw_tasks() -> None:
                tasks = ctx.engine().list_tasks()
                tasks_card.clear()
                with tasks_card:
                    ui.label(f"Tasks ({len(tasks)})").classes("text-sm font-bold gc-heading mb-2")
                    if not tasks:
                        ui.label(
                            "No tasks created yet. Start one with `spec workflow start <workflow> --task ...`."
                        ).classes("text-xs gc-muted italic")
                    else:
                        with ui.column().classes("w-full gc-scroll-pane-sm"):
                            groups = {
                                "Current work": {"active", "blocked_on_approval"},
                                "Proposed tasks": {"proposed"},
                                "History": {"completed", "cancelled"},
                            }
                            for title, states in groups.items():
                                group = [t for t in tasks if t.state in states]
                                if group:
                                    ui.label(f"{title} ({len(group)})").classes("text-sm font-bold gc-heading")
                                for t in group:
                                    with ui.row().classes(
                                        "items-center justify-between w-full py-2 gc-row-divider"
                                    ):
                                        with ui.column().classes("gap-0.5"):
                                            ui.link(f"{t.id} — {t.goal}", f"/tasks/{t.id}").classes(
                                                "text-sm font-semibold gc-link"
                                            )
                                            ui.label(
                                                f"Workflow: {t.workflow_id} (rev {t.workflow_revision}) • "
                                                f"Stage: {t.stage} • Checkpoint #{t.checkpoint}"
                                            ).classes("text-xs gc-muted font-mono")
                                        workflow_state_badge(t.state)
                                        if not ctx.read_only:
                                            if t.state == "proposed":
                                                ui.button("Activate task", on_click=lambda tid=t.id: schedule(tid, False)).props("flat dense no-caps")
                                            elif ctx.engine().workflows.can_defer(t):
                                                ui.button("Defer task", on_click=lambda tid=t.id: schedule(tid, True)).props("flat dense no-caps")

            redraw_tasks()
            live.on_change(redraw_tasks)

            # Single-Workflow Blueprint Explorer (replaces stacked vertical Mermaid walls)
            selected_bp = {"wf_id": default_wf_id}
            blueprint_body: ui.column | None = None
            if init_workflows:
                with ui.card().classes("gc-card p-4 w-full"):
                    with ui.row().classes("items-center justify-between w-full flex-wrap gap-2 mb-3"):
                        with ui.column().classes("gap-0"):
                            ui.label("Workflow Blueprint Explorer").classes(
                                "text-sm font-bold gc-heading"
                            )
                            ui.label(
                                f"Select one of {len(init_workflows)} workflow blueprints to inspect its diagram and gates."
                            ).classes("text-xs gc-muted")
                        blueprint_sel = ui.select(
                            wf_options,
                            value=default_wf_id,
                            label="Inspect Workflow",
                        ).props("dense outlined").classes("w-72 text-xs")

                    blueprint_body = ui.column().classes("w-full gap-2")

                    def render_blueprint(wf_id: str | None = None) -> None:
                        if wf_id is not None:
                            selected_bp["wf_id"] = wf_id
                        eng = ctx.engine()
                        workflows = eng.list_workflows()
                        wf_by_id = {w.id: w for w in workflows}
                        wf = wf_by_id.get(selected_bp["wf_id"]) or workflows[0]
                        assert blueprint_body is not None
                        blueprint_body.clear()
                        with blueprint_body:
                            with ui.row().classes("items-center justify-between w-full"):
                                with ui.column().classes("gap-0"):
                                    ui.label(f"{wf.title or wf.id} ({wf.id})").classes(
                                        "text-base font-bold gc-heading"
                                    )
                                    ui.label(wf.description or "No description.").classes(
                                        "text-xs gc-muted"
                                    )
                                ui.badge(f"rev {wf.revision}", color="indigo").props("outline").classes(
                                    "text-xs font-mono"
                                )

                            ui.mermaid(eng.workflows.render_mermaid(wf)).classes("w-full my-2")

                            with ui.expansion(
                                f"Stage Instructions & Transition Gates ({len(wf.stages)} stages)",
                                icon="list",
                            ).classes("w-full gc-expansion mt-1"):
                                with ui.column().classes("w-full gc-scroll-pane"):
                                    for sid, stg in wf.stages.items():
                                        with ui.column().classes("w-full py-2 gc-row-divider"):
                                            ui.label(f"{sid} — {stg.title or sid}").classes(
                                                "text-xs font-bold gc-heading"
                                            )
                                            for inst in stg.instructions:
                                                ui.label(f"• {inst}").classes("text-xs gc-muted pl-2")
                                            if stg.transitions:
                                                trans_str = ", ".join(
                                                    f"-> {tr.to} ({tr.when} [{tr.gate}])"
                                                    for tr in stg.transitions
                                                )
                                                ui.label(f"Transitions: {trans_str}").classes(
                                                    "text-[11px] font-mono gc-text-primary pl-2 mt-1"
                                                )

                    blueprint_sel.on_value_change(lambda e: render_blueprint(str(e.value)))
                    render_blueprint(default_wf_id)
                    live.on_change(render_blueprint)

    @ui.page("/tasks/{task_id}")
    @loading_page
    def task_detail_page(task_id: str) -> None:
        ctx = get_context()

        with app_shell("/workflows", f"Task {task_id}") as live:
            task_body = ui.column().classes("w-full gap-4")

            def redraw_task() -> None:
                eng = ctx.engine()
                task = eng.get_task(task_id)
                task_body.clear()
                with task_body:
                    if task is None:
                        ui.label(f"Task '{task_id}' not found.").classes(
                            "text-sm gc-text-danger font-semibold"
                        )
                        return
                    wf = eng.workflows.get_workflow(task.workflow_id)
                    task_approvals = eng.approvals.list_requests(task_id=task.id)

                    with ui.row().classes("items-center justify-between w-full"):
                        with ui.column().classes("gap-1"):
                            with ui.row().classes("items-center gap-2"):
                                ui.badge(task.id, color="indigo").classes("font-mono text-xs")
                                workflow_state_badge(task.state)
                            ui.label(task.goal).classes("text-2xl font-bold gc-heading")
                            for todo_id in eng.todos.backlinks(task.id):
                                ui.link(todo_id, f"/todos/{todo_id}")
                            ui.label(
                                f"Workflow: {task.workflow_id} (rev {task.workflow_revision}) • "
                                f"Current stage: {task.stage} • Checkpoint #{task.checkpoint} • "
                                f"Visited stages: {len(task.visited_stages)}"
                            ).classes("text-xs gc-muted font-mono")
                        ui.link("<- All workflows", "/workflows").classes(
                            "text-xs font-semibold gc-link"
                        )

                    if wf:
                        with ui.card().classes("gc-card p-4 w-full"):
                            ui.label("Workflow State (Active Stage Highlighted)").classes(
                                "text-sm font-bold gc-heading mb-2"
                            )
                            ui.mermaid(
                                eng.workflows.render_mermaid(wf, active_stage=task.stage)
                            ).classes("w-full")

                    # Linked Human Approvals / Gates
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label(
                            f"Linked Approval Requests & Human Gates ({len(task_approvals)})"
                        ).classes("text-sm font-bold gc-heading mb-2")
                        if not task_approvals:
                            ui.label("No approval requests linked to this task.").classes(
                                "text-xs gc-muted italic"
                            )
                        for a in task_approvals:
                            with ui.row().classes(
                                "items-center justify-between w-full py-1.5 gc-row-divider"
                            ):
                                with ui.row().classes("items-center gap-2"):
                                    ui.badge(a.id, color="deep-orange").classes(
                                        "text-[10px] font-mono"
                                    )
                                    ui.label(a.title).classes("text-xs font-medium gc-heading")
                                with ui.row().classes("items-center gap-2"):
                                    status_badge(a.status.value)
                                    ui.link("Inspect ->", f"/approvals/{a.id}").classes(
                                        "text-xs font-semibold gc-link"
                                    )

                    # Transition Timeline (bounded scroll container)
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label("Transition Timeline").classes("text-sm font-bold gc-heading mb-2")
                        if not task.history:
                            ui.label("No transitions recorded yet.").classes("text-xs gc-muted italic")
                        else:
                            with ui.column().classes("w-full gc-scroll-pane-sm"):
                                for ev in reversed(task.history):
                                    with ui.row().classes(
                                        "items-center justify-between w-full py-2 gc-row-divider"
                                    ):
                                        with ui.column().classes("gap-0.5"):
                                            ui.label(f"{ev.from_stage} -> {ev.to_stage}").classes(
                                                "text-xs font-mono font-bold gc-heading"
                                            )
                                            if ev.reason:
                                                ui.label(ev.reason).classes("text-xs gc-muted")
                                            if ev.browser_red_evidence:
                                                browser_red = ev.browser_red_evidence
                                                ui.label(f"Browser red: {browser_red.scenario} (exit {browser_red.exit_code})").classes("text-xs gc-text-danger")
                                                ui.label(browser_red.command).classes("text-xs gc-muted font-mono break-all")
                                                ui.label(browser_red.failure).classes("text-xs gc-muted break-all")
                                        with ui.row().classes("items-center gap-2"):
                                            ui.badge(ev.gate_type.upper(), color="indigo").props(
                                                "outline"
                                            ).classes("text-[10px]")
                                            ui.label(ev.timestamp[:19].replace("T", " ")).classes(
                                                "text-[10px] font-mono gc-muted"
                                            )

            redraw_task()
            live.on_change(redraw_task)
