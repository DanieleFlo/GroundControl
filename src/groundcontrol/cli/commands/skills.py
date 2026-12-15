"""CLI subcommands for listing and synchronizing GroundControl agent skills (`spec skills`)."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime

skills_app = typer.Typer(
    help="List and synchronize bundled GroundControl agent skills (`S028`)."
)


@skills_app.command("list")
def skills_list(
    ctx: typer.Context,
    target: str = typer.Option(
        "agents",
        "--target",
        help="Skill workspace destination to inspect: agents|claude|all.",
    ),
) -> None:
    """List bundled GroundControl core skills and workspace-installed skills."""
    try:
        data = get_runtime(ctx).engine().list_skills(target=target)
    except ValueError as exc:
        fail_command(ctx, "skills.list", str(exc), error_code="INVALID_CONFLICT_MODE")
    emit_ok(ctx, "skills.list", data)


@skills_app.command("sync")
def skills_sync(
    ctx: typer.Context,
    target: str = typer.Option(
        "agents",
        "--target",
        help="Skill workspace destination: agents|claude|all.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Replace pre-existing GroundControl-managed skills with bundled versions.",
    ),
    skip_existing: bool = typer.Option(
        False,
        "--skip-existing",
        help="Silently skip pre-existing skill files without emitting warnings.",
    ),
) -> None:
    """Materialize bundled core skills safely without overwriting existing files by default."""
    conflict_mode = "replace" if force else ("skip" if skip_existing else "warn")
    try:
        data = (
            get_runtime(ctx)
            .engine()
            .sync_skills(target=target, conflict_mode=conflict_mode)
        )
    except ValueError as exc:
        fail_command(ctx, "skills.sync", str(exc), error_code="INVALID_CONFLICT_MODE")
    emit_ok(ctx, "skills.sync", data, warnings=data["warnings"] or None)
