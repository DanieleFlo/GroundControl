"""Agent Workflows blueprint explorer (`/workflows`) and legacy task detail (`/tasks/{id}`)."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import (
    ShownParts,
    app_shell,
    loading_page,
    status_badge,
    workflow_state_badge,
)
from groundcontrol.dashboard.state import get_context


def register_workflows_pages() -> None:
    @ui.page("/workflows")
    @ui.page("/workflows/{workflow_id}")
    @loading_page
    def workflows_page(workflow_id: str = "", workflow: str = "") -> None:
        ctx = get_context()
        init_workflows = ctx.engine().list_workflows()
        wf_options = {w.id: f"{w.title or w.id} ({w.id})" for w in init_workflows}
        requested = workflow_id or workflow
        default_wf_id = (
            requested
            if requested in wf_options
            else ("feature" if "feature" in wf_options else next(iter(wf_options), "feature"))
        )

        with app_shell("/workflows", "Agent Workflows") as live:
            with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("Agent Workflows").classes("text-2xl font-bold gc-heading")
                    ui.label(
                        "Inspect reusable agent workflow state machines, stage instructions, and transition gates. Execution work is tracked in Todos."
                    ).classes("text-xs gc-muted")
                action_button(ActionKind.view, lambda: ui.navigate.to("/todos"), label="Open Todos")

            selected_bp = {"wf_id": default_wf_id}
            blueprint_body: ui.column | None = None
            shown = ShownParts()
            if init_workflows:
                with ui.card().classes("gc-card p-4 w-full"):
                    with ui.row().classes("items-center justify-between w-full flex-wrap gap-2 mb-3"):
                        with ui.column().classes("gap-0"):
                            ui.label("Agent Workflow Blueprint Explorer").classes(
                                "text-sm font-bold gc-heading"
                            )
                            ui.label(
                                f"Select one of {len(init_workflows)} reusable workflow blueprints to inspect its diagram and gates."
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
                        if not shown.changed("blueprint", wf):
                            return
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
            shown = ShownParts()

            def redraw_task() -> None:
                eng = ctx.engine()
                task = eng.get_task(task_id)
                wf = eng.workflows.get_workflow(task.workflow_id) if task else None
                task_approvals = eng.approvals.list_requests(task_id=task_id) if task else []
                todo_ids = eng.todos.backlinks(task_id)
                if not shown.changed("task", (task, wf, task_approvals, todo_ids)):
                    return
                task_body.clear()
                with task_body:
                    if task is None:
                        ui.label(f"Task '{task_id}' not found.").classes(
                            "text-sm gc-text-danger font-semibold"
                        )
                        return

                    with ui.row().classes("items-center justify-between w-full"):
                        with ui.column().classes("gap-1"):
                            with ui.row().classes("items-center gap-2"):
                                ui.badge(task.id, color="indigo").classes("font-mono text-xs")
                                workflow_state_badge(task.state)
                            ui.label(task.goal).classes("text-2xl font-bold gc-heading")
                            for todo_id in todo_ids:
                                ui.link(todo_id, f"/todos/{todo_id}").classes("gc-link")
                            ui.label(
                                f"Workflow: {task.workflow_id} (rev {task.workflow_revision}) • "
                                f"Current stage: {task.stage} • Checkpoint #{task.checkpoint} • "
                                f"Visited stages: {len(task.visited_stages)}"
                            ).classes("text-xs gc-muted font-mono")
                        ui.link("<- Agent Workflows", "/workflows").classes(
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
                                                ui.label(
                                                    f"Browser red: {browser_red.scenario} (exit {browser_red.exit_code})"
                                                ).classes("text-xs gc-text-danger")
                                                ui.label(browser_red.command).classes(
                                                    "text-xs gc-muted font-mono break-all"
                                                )
                                                ui.label(browser_red.failure).classes(
                                                    "text-xs gc-muted break-all"
                                                )
                                        with ui.row().classes("items-center gap-2"):
                                            ui.badge(ev.gate_type.upper(), color="indigo").props(
                                                "outline"
                                            ).classes("text-[10px]")
                                            ui.label(f"{ev.timestamp[:19].replace('T', ' ')} UTC").classes(
                                                "text-[10px] font-mono gc-muted"
                                            )

            redraw_task()
            live.on_change(redraw_task)
