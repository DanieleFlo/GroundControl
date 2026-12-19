"""Agent operations for ordered notes and structured plans."""

from pathlib import Path
from uuid import uuid4

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime, read_json_input

todo_app = typer.Typer(help="Manage multimedia Todos by stable ID.")
plan_app = typer.Typer(help="Read, draft, publish or withdraw a structured plan.")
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
