"""Shared Typer CLI runtime context and JSON I/O helpers (no global mutable state)."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import typer

from groundcontrol.cli.output import emit_json, make_envelope
from groundcontrol.config.conventions import ERROR_OUTCOMES, EXIT_CODES
from groundcontrol.services.approvals import ApprovalError
from groundcontrol.services.engine import GroundControlEngine

# Options of every command that can queue an approval request (S006).
REVISES_OPTION = typer.Option(None, "--revises", help="Earlier APR-### that this proposal revises.")
TODO_OPTION = typer.Option(None, "--todo", help="TD-#### that this proposal serves.")


@dataclass(frozen=True)
class CliRuntime:
    project_root: Path
    pretty: bool = False
    fields: tuple[str, ...] = ()

    def engine(self) -> GroundControlEngine:
        return GroundControlEngine(self.project_root)


def get_runtime(ctx: typer.Context) -> CliRuntime:
    if isinstance(ctx.obj, CliRuntime):
        return ctx.obj
    return CliRuntime(project_root=Path.cwd().resolve(), pretty=False)


def _project_fields(data: Any, fields: tuple[str, ...]) -> Any:
    if not fields or not isinstance(data, dict):
        return data
    if "items" in data and isinstance(data["items"], list) and all(
        isinstance(item, dict) for item in data["items"]
    ):
        projected_items = [{k: item[k] for k in fields if k in item} for item in data["items"]]
        return {**data, "items": projected_items}
    return {k: data[k] for k in fields if k in data}


def _record_activity(ctx: typer.Context, rt: CliRuntime, command: str, data: Any, *, ok: bool) -> None:
    """Record the command that is ending, with its first argument and number of results."""
    if not rt.engine().repo.is_initialized:
        return
    names = [param.name for param in ctx.command.params if param.param_type_name == "argument"]
    target = ctx.params.get(names[0]) if names else None
    results = data.get("count") if isinstance(data, dict) else None
    rt.engine().activity.record(command, str(target or ""), ok=ok, results=results)


def emit_ok(
    ctx: typer.Context,
    command: str,
    data: Any,
    *,
    ok: bool = True,
    warnings: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
    pretty: bool | None = None,
) -> None:
    rt = get_runtime(ctx)
    _record_activity(ctx, rt, command, data, ok=ok)
    use_pretty = rt.pretty if pretty is None else pretty
    projected = _project_fields(data, rt.fields) if ok else data
    emit_json(
        make_envelope(command, projected, ok=ok, warnings=warnings, meta=meta),
        pretty=use_pretty,
    )


def fail_command(
    ctx: typer.Context,
    command: str,
    message: str,
    *,
    code: int = 2,
    error_code: str = "ERROR",
    suggestion: str = "",
) -> None:
    err_data: dict[str, Any] = {"error_code": error_code, "message": message}
    if suggestion:
        err_data["suggestion"] = suggestion
    emit_ok(ctx, command, err_data, ok=False)
    raise typer.Exit(code=code)


@contextmanager
def approval_links(
    ctx: typer.Context, command: str, revises: str | None, todo_id: str | None
) -> Iterator[None]:
    """Refer the request that this command may queue to an earlier request and to a Todo."""
    engine = get_runtime(ctx).engine()
    try:
        if todo_id:
            engine.todos.show(todo_id)
    except (KeyError, ValueError) as exc:
        fail_command(ctx, command, f"Todo '{todo_id}' cannot be read: {exc}", code=1, error_code="NOT_FOUND")
    try:
        with engine.approvals.linked(revises=revises, todo_id=todo_id):
            yield
    except ApprovalError as exc:
        fail_command(
            ctx, command, exc.message, code=EXIT_CODES[ERROR_OUTCOMES[exc.code]], error_code=exc.code
        )


def read_text_input(file_path: Path | None) -> str:
    """Read UTF-8 text from a file, or from stdin on every platform."""
    try:
        if file_path is not None:
            return file_path.read_text(encoding="utf-8")
        return "" if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"Failed to read text: {exc}") from exc


def read_json_input(file_path: Path | None, inline_json: str | None = None) -> Any:
    if inline_json is not None and inline_json.strip():
        try:
            return json.loads(inline_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid inline JSON: {exc.msg}") from exc
    if file_path is not None:
        try:
            return json.loads(file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Failed to read JSON file '{file_path}': {exc}") from exc
    if not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            try:
                return json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on stdin: {exc.msg}") from exc
    return {}
