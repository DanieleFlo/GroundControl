"""Audit reminder CLI commands (`spec reminder ...`) implementing S061."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime, read_json_input
from groundcontrol.services.audits import AuditReminderService

reminder_app = typer.Typer(
    name="reminder",
    help="Manage audit reminders by elapsed time and change points. They suggest an audit and never start it.",
    no_args_is_help=True,
)

_KEY = typer.Argument(..., help="Audit reminder ID (e.g. AUD-0001).")
_REVISION = typer.Option(..., "--if-revision", help="Current revision of the reminder.")
_FILE = typer.Option(None, "--file", help="JSON file with the settings; options given here win.")
_TITLE = typer.Option(None, "--title")
_PROMPT = typer.Option(None, "--prompt", help="What the audit should do.")
_WORKFLOW = typer.Option([], "--workflow", help="Agent Workflow ID; repeat for more than one.")
_DAYS = typer.Option(None, "--every-days", help="Limit in days since the last reset; 0 removes it.")
_POINTS = typer.Option(
    None, "--every-points", help="Limit in change points since the last reset; 0 removes it."
)


def _run(ctx: typer.Context, operation: Callable[[AuditReminderService], Any]) -> None:
    command = f"reminder.{ctx.info_name}"
    try:
        data = operation(get_runtime(ctx).engine().audits)
    except (ValueError, OSError) as exc:
        fail_command(ctx, command, str(exc), error_code="REMINDER_ERROR")
    emit_ok(ctx, command, data)


def _settings(
    file: Path | None,
    title: str | None,
    prompt: str | None,
    workflow: list[str],
    every_days: int | None,
    every_points: int | None,
) -> dict[str, Any]:
    """Merge the options given on the command line over the optional JSON file."""
    data = read_json_input(file) if file else {}
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    given = {"title": title, "prompt": prompt, "workflow_ids": workflow or None}
    limits = {"every_days": every_days, "every_points": every_points}
    return {
        **data,
        **{key: value for key, value in given.items() if value is not None},
        **{key: value or None for key, value in limits.items() if value is not None},
    }


@reminder_app.command("list")
def list_reminders(
    ctx: typer.Context, due: bool = typer.Option(False, "--due", help="Only reminders due now.")
) -> None:
    """List reminders with their progress: due first, then the closest to a limit."""

    def read(audits: AuditReminderService) -> dict[str, Any]:
        items = audits.list_reminders(due_only=due)
        return {"count": len(items), "items": items}

    _run(ctx, read)


@reminder_app.command("show")
def show(ctx: typer.Context, reminder_id: str = _KEY) -> None:
    """Return the prompt, workflows, progress, history and the changes counted."""
    _run(ctx, lambda audits: audits.show(reminder_id))


@reminder_app.command("create")
def create(
    ctx: typer.Context,
    file: Path | None = _FILE,
    title: str | None = _TITLE,
    prompt: str | None = _PROMPT,
    workflow: list[str] = _WORKFLOW,
    every_days: int | None = _DAYS,
    every_points: int | None = _POINTS,
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Create a reminder with a prompt, at least one workflow and at least one limit."""
    _run(
        ctx,
        lambda audits: audits.create(
            _settings(file, title, prompt, workflow, every_days, every_points), dry_run=dry_run
        ),
    )


@reminder_app.command("edit")
def edit(
    ctx: typer.Context,
    reminder_id: str = _KEY,
    if_revision: int = _REVISION,
    file: Path | None = _FILE,
    title: str | None = _TITLE,
    prompt: str | None = _PROMPT,
    workflow: list[str] = _WORKFLOW,
    every_days: int | None = _DAYS,
    every_points: int | None = _POINTS,
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Change only the given settings; time and points already counted are kept."""
    _run(
        ctx,
        lambda audits: audits.edit(
            reminder_id,
            if_revision,
            _settings(file, title, prompt, workflow, every_days, every_points),
            dry_run=dry_run,
        ),
    )


@reminder_app.command("postpone")
def postpone(
    ctx: typer.Context,
    reminder_id: str = _KEY,
    if_revision: int = _REVISION,
    days: int | None = typer.Option(None, "--days", min=1, max=3650, help="Days from now."),
    until: str | None = typer.Option(None, "--until", help="ISO date or time; local without a zone."),
) -> None:
    """Keep a reminder quiet until a future time."""

    def apply(audits: AuditReminderService) -> dict[str, Any]:
        if (days is None) == (until is None):
            raise ValueError("Use either --days or --until")
        moment = until if days is None else datetime.now(UTC) + timedelta(days=days)
        return audits.postpone(reminder_id, if_revision, moment)

    _run(ctx, apply)


@reminder_app.command("reset")
def reset(
    ctx: typer.Context,
    reminder_id: str = _KEY,
    if_revision: int = _REVISION,
    note: str = typer.Option("", "--note", help="Outcome of the audit, kept in the history."),
) -> None:
    """Restart time and points from zero, after the final `spec run` of the audit."""
    _run(ctx, lambda audits: audits.reset(reminder_id, if_revision, note=note))


@reminder_app.command("delete")
def delete(ctx: typer.Context, reminder_id: str = _KEY, if_revision: int = _REVISION) -> None:
    """Delete a reminder; its ID is not used again."""
    _run(ctx, lambda audits: audits.delete(reminder_id, if_revision))
