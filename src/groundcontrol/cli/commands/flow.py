"""Project Flow CLI commands (`spec flow ...`) implementing S054."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import typer

from groundcontrol.cli.runtime import (
    REVISES_OPTION,
    TODO_OPTION,
    approval_links,
    emit_ok,
    fail_command,
    get_runtime,
    read_json_input,
)

flow_app = typer.Typer(
    name="flow",
    help="Manage versioned Project Flow diagrams, sync checks, benchmarks, and proposals.",
    no_args_is_help=True,
)


def _load_flow_payload(file: Path) -> dict[str, Any]:
    raw = read_json_input(file)
    if not isinstance(raw, dict):
        raise ValueError("Flow JSON payload must be an object.")
    return raw


@flow_app.command("list")
def flow_list(
    ctx: typer.Context,
    sort_mode: str = typer.Option(
        "overview",
        "--sort",
        help="Sort order: overview (out-of-sync -> favorites -> others) or strip (favorites first).",
    ),
) -> None:
    """List Project Flows with live sync health and favorite status."""
    rt = get_runtime(ctx)
    items = rt.engine().list_flows(sort_mode=sort_mode)
    emit_ok(ctx, "flow.list", {"count": len(items), "items": items})


@flow_app.command("show")
def flow_show(
    ctx: typer.Context,
    flow_id: str = typer.Argument(..., help="Project Flow ID (e.g. FLW-0001)."),
    version: int | None = typer.Option(None, "--version", help="Specific version number to view."),
    compare_to: int | None = typer.Option(
        None, "--compare-to", help="Include a before/now comparison with this other version."
    ),
) -> None:
    """Inspect a Project Flow including cluster hierarchy, live sync report, and spec cards."""
    rt = get_runtime(ctx)
    try:
        detail = rt.engine().get_flow(flow_id, version=version, compare_to=compare_to)
    except ValueError as exc:
        fail_command(ctx, "flow.show", str(exc), code=2, error_code="NOT_FOUND")
    emit_ok(ctx, "flow.show", detail)


@flow_app.command("create")
def flow_create(
    ctx: typer.Context,
    file: Path = typer.Option(..., "--file", help="JSON file defining title, nodes, edges, tracked_roots."),
    flow_id: str | None = typer.Option(None, "--id", help="Optional explicit FLW-#### ID."),
    title: str | None = typer.Option(None, "--title", help="Override flow title."),
    summary: str = typer.Option("Initial version", "--summary", help="Version summary."),
) -> None:
    """Create a new Project Flow from a base-level JSON graph definition."""
    rt = get_runtime(ctx)
    try:
        payload = _load_flow_payload(file)
        flow_title = title or str(payload.get("title", "")).strip()
        record = rt.engine().create_flow(
            flow_title,
            list(payload.get("nodes", [])),
            list(payload.get("edges", [])),
            description=str(payload.get("description", "")),
            tracked_roots=payload.get("tracked_roots"),
            flow_id=flow_id or payload.get("id"),
            actor="agent",
            summary=summary,
        )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        fail_command(ctx, "flow.create", str(exc), code=2, error_code="INVALID_FLOW")
    emit_ok(ctx, "flow.create", record.model_dump(mode="json"))


@flow_app.command("sync")
def flow_sync(
    ctx: typer.Context,
    flow_id: str = typer.Argument(..., help="Project Flow ID to synchronize."),
    file: Path = typer.Option(..., "--file", help="JSON file with updated base-level nodes and edges."),
    title: str | None = typer.Option(None, "--title", help="Optional updated title."),
    summary: str = typer.Option(
        "Synchronized with specifications", "--summary", help="Summary for the new synced version."
    ),
) -> None:
    """Append a new immutable synced version to an existing Project Flow."""
    rt = get_runtime(ctx)
    try:
        payload = _load_flow_payload(file)
        record = rt.engine().sync_flow(
            flow_id,
            list(payload.get("nodes", [])),
            list(payload.get("edges", [])),
            title=title or payload.get("title"),
            description=payload.get("description"),
            tracked_roots=payload.get("tracked_roots"),
            actor="agent",
            summary=summary,
        )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        fail_command(ctx, "flow.sync", str(exc), code=2, error_code="INVALID_FLOW")
    emit_ok(ctx, "flow.sync", record.model_dump(mode="json"))


@flow_app.command("propose")
def flow_propose(
    ctx: typer.Context,
    file: Path = typer.Option(..., "--file", help="JSON file defining the proposed Project Flow."),
    rationale: str = typer.Option(..., "--rationale", help="Reason for proposing this flow."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
    flow_id: str | None = typer.Option(None, "--id", help="Existing FLW-#### ID if proposing an update."),
    title: str | None = typer.Option(None, "--title", help="Override proposed flow title."),
) -> None:
    """Propose a new or updated Project Flow via HITL approval (exits with code 3)."""
    rt = get_runtime(ctx)
    try:
        payload = _load_flow_payload(file)
        flow_title = title or str(payload.get("title", "")).strip()
        with approval_links(ctx, "flow.propose", revises, todo_id):
            req = rt.engine().propose_flow(
                flow_title,
                list(payload.get("nodes", [])),
                list(payload.get("edges", [])),
                flow_id=flow_id or payload.get("id"),
                description=str(payload.get("description", "")),
                tracked_roots=payload.get("tracked_roots"),
                rationale=rationale,
                actor="agent",
            )
    except (ValueError, KeyError, TypeError, OSError) as exc:
        fail_command(ctx, "flow.propose", str(exc), code=2, error_code="INVALID_FLOW")
    emit_ok(
        ctx,
        "flow.propose",
        {"approval_required": True, "approval": req.model_dump(mode="json")},
    )
    raise typer.Exit(code=3)


@flow_app.command("delete")
def flow_delete(
    ctx: typer.Context,
    flow_id: str = typer.Argument(..., help="Project Flow ID requested for deletion."),
    rationale: str = typer.Option(..., "--rationale", help="Reason for requesting deletion."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
) -> None:
    """Request deletion of a Project Flow (agent deletions ALWAYS require HITL approval, exit code 3)."""
    rt = get_runtime(ctx)
    try:
        with approval_links(ctx, "flow.delete", revises, todo_id):
            result = rt.engine().delete_flow(flow_id, actor="agent", rationale=rationale)
    except ValueError as exc:
        fail_command(ctx, "flow.delete", str(exc), code=2, error_code="NOT_FOUND")
    emit_ok(ctx, "flow.delete", result)
    raise typer.Exit(code=3)


@flow_app.command("benchmark")
def flow_benchmark(
    ctx: typer.Context,
    flow_id: str = typer.Argument(..., help="Project Flow ID to benchmark."),
) -> None:
    """Compare literature-motivated clustering weight profiles on a stored Project Flow."""
    rt = get_runtime(ctx)
    try:
        report = rt.engine().benchmark_flow(flow_id)
    except ValueError as exc:
        fail_command(ctx, "flow.benchmark", str(exc), code=2, error_code="NOT_FOUND")
    emit_ok(ctx, "flow.benchmark", report)
