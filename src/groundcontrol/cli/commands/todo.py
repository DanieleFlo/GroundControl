"""Agent operations for ordered notes and structured plans."""

from pathlib import Path
from uuid import uuid4

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime, read_json_input

todo_app = typer.Typer(help="Manage multimedia Todos by stable ID.")
plan_app = typer.Typer(help="Read, draft, publish, withdraw or update a structured plan.")
todo_app.add_typer(plan_app, name="plan")


def _run(ctx, fn):
    command = "todo." + ("plan." if ctx.parent.info_name == "plan" else "") + ctx.info_name
    try:
        service = get_runtime(ctx).engine().todos
        data = service.agent_view(fn(service))
    except (ValueError, OSError) as exc:
        fail_command(ctx, command, str(exc), error_code="TODO_ERROR")
    emit_ok(ctx, command, data)


@todo_app.command("create")
def create(ctx: typer.Context, title: str = typer.Option(..., "--title")):
    """Create a Todo in the new state."""
    _run(ctx, lambda service: service.create(title))


@todo_app.command("list")
def list_todos(
    ctx: typer.Context,
    state: list[str] = typer.Option([], "--state"),
    limit: int = 50,
    offset: int = 0,
):
    """List compact summaries. Repeat --state to include multiple states."""
    _run(ctx, lambda s: s.search(states=state, limit=limit, offset=offset))


@todo_app.command("export")
def export(
    ctx: typer.Context,
    force: bool = typer.Option(False, "--force", help="Replace a TODO.md that was written by hand."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Return the text without writing the file."),
):
    """Write the Todos to TODO.md in the project root. Notes and media are left out."""
    try:
        data = get_runtime(ctx).engine().todo_file.export(force=force, dry_run=dry_run)
    except (ValueError, OSError) as exc:
        fail_command(ctx, "todo.export", str(exc), error_code="TODO_ERROR")
    emit_ok(ctx, "todo.export", data)


@todo_app.command("search")
def search(
    ctx: typer.Context,
    query: str,
    state: list[str] = typer.Option([], "--state"),
    mode: str = "hybrid",
    limit: int = 20,
    offset: int = 0,
):
    """Rank matches after state filtering."""
    _run(ctx, lambda s: s.search(query, state, mode, limit, offset))


@todo_app.command("show")
@plan_app.command("show")
def show(ctx: typer.Context, todo_id: str):
    """Read rendered evidence and pins, or just the publication under plan show."""
    _run(ctx, lambda s: s.show(todo_id, plan_only=ctx.parent.info_name == "plan"))


@plan_app.command("tasks")
def plan_tasks(
    ctx: typer.Context,
    todo_id: str,
    status: str | None = typer.Option(None, "--status"),
    task_id: str | None = typer.Option(None, "--task"),
    full: bool = typer.Option(False, "--full"),
):
    """List tasks, subtasks, and computed completion progress for a planned Todo."""
    _run(ctx, lambda s: s.plan_tasks(todo_id, status=status, task_id=task_id, full=full))


@plan_app.command("next")
def plan_next(ctx: typer.Context, todo_id: str):
    """Return the active in_progress task (or first pending task) with full details."""
    _run(ctx, lambda s: s.next_plan_task(todo_id))


@plan_app.command("task-status")
def set_task_status(
    ctx: typer.Context,
    todo_id: str,
    task_ids: list[str] = typer.Argument(..., help="One or more plan task IDs."),
    status: str = typer.Option(..., "--status"),
    if_revision: int = typer.Option(..., "--if-revision"),
    notes: str | None = typer.Option(None, "--notes"),
    append_note: str | None = typer.Option(None, "--append-note"),
    approval: str | None = typer.Option(
        None, "--approval", help="Optional approval ID (e.g. APR-054) when marking a task blocked."
    ),
    check_subtasks: bool = typer.Option(False, "--check-subtasks/--no-check-subtasks"),
    dry_run: bool = False,
):
    """Update one or more plan task statuses atomically and return a compact summary."""
    _run(
        ctx,
        lambda s: s.compact_plan_update(
            s.change(
                todo_id,
                "task_status",
                if_revision,
                task_ids=task_ids,
                status=status,
                notes=notes,
                append_note=append_note,
                approval_id=approval,
                check_subtasks=check_subtasks,
                dry_run=dry_run,
            ),
            task_ids=task_ids,
        ),
    )


@plan_app.command("subtask")
def set_subtask_done(
    ctx: typer.Context,
    todo_id: str,
    subtask_ids: list[str] = typer.Argument(
        ..., help="One or more composite <task-id>-<subtask-id> IDs."
    ),
    done: bool = typer.Option(True, "--done/--undone"),
    if_revision: int = typer.Option(..., "--if-revision"),
    dry_run: bool = False,
):
    """Toggle one or more plan subtask checkmarks atomically and return a compact summary."""
    _run(
        ctx,
        lambda s: s.compact_plan_update(
            s.change(
                todo_id,
                "subtask_toggle",
                if_revision,
                subtask_ids=subtask_ids,
                done=done,
                dry_run=dry_run,
            ),
            subtask_ids=subtask_ids,
        ),
    )


@todo_app.command("edit")
@plan_app.command("save")
@plan_app.command("publish")
def write(
    ctx: typer.Context,
    todo_id: str,
    if_revision: int = typer.Option(..., "--if-revision"),
    file: Path | None = None,
    payload: str | None = None,
    dry_run: bool = False,
):
    """Edit title/blocks or save a draft or publish a complete plan using JSON."""

    def apply(s):
        data = read_json_input(file, payload)
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object")
        action = ctx.info_name
        if action == "edit":
            if not data or data.keys() - {"title", "blocks"}:
                raise ValueError("Use title and/or blocks")
            if "blocks" in data and not isinstance(data["blocks"], list):
                raise ValueError("Expected an array of blocks")
            return s.change(todo_id, "edit", if_revision, dry_run=dry_run, **data)
        return s.change(
            todo_id,
            "draft" if action == "save" else "publish",
            if_revision,
            plan=data,
            dry_run=dry_run,
        )

    _run(ctx, apply)


@todo_app.command("attach")
def attach(
    ctx: typer.Context,
    todo_id: str,
    file: Path = typer.Option(..., "--file"),
    if_revision: int = typer.Option(..., "--if-revision"),
):
    """Copy a local media file into the Todo and append it."""

    def upload(s):
        with file.open("rb") as stream:
            return s.upload(todo_id, if_revision, uuid4().hex, file.name, stream, actor="cli")

    _run(ctx, upload)


@todo_app.command("complete")
@todo_app.command("reopen")
@todo_app.command("link")
@todo_app.command("unlink")
@plan_app.command("withdraw")
def transition(
    ctx: typer.Context,
    todo_id: str,
    if_revision: int = typer.Option(..., "--if-revision"),
    task: list[str] = typer.Option([], "--task"),
    spec: list[str] = typer.Option([], "--spec"),
    dry_run: bool = False,
):
    """Change publication state or manage optional linked task and specification IDs."""
    _run(
        ctx,
        lambda s: s.change(
            todo_id, ctx.info_name, if_revision, tasks=task, specs=spec, dry_run=dry_run
        ),
    )
