"""CLI subcommands for HITL approvals, verification runs, and derived search/RAG indexes."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime
from groundcontrol.ir.models import ApprovalCategory, ApprovalStatus
from groundcontrol.services.approvals import ApprovalError

approvals_app = typer.Typer(help="Inspect and resolve human-in-the-loop approval requests.")
runs_app = typer.Typer(help="Inspect verification run history.")
index_app = typer.Typer(help="Manage the derived indexes for the search by words and by meaning.")


@approvals_app.command("list")
def approvals_list(
    ctx: typer.Context,
    status_filter: ApprovalStatus | None = typer.Option(None, "--status", help="Filter by status."),
    category: ApprovalCategory | None = typer.Option(None, "--category", help="Filter by category."),
) -> None:
    """List human-in-the-loop approval requests."""
    items = [
        a.model_dump(mode="json")
        for a in get_runtime(ctx).engine().approvals.list_requests(
            status=status_filter, category=category
        )
    ]
    emit_ok(ctx, "approvals.list", {"count": len(items), "items": items})


@approvals_app.command("get")
def approvals_get(ctx: typer.Context, approval_id: str) -> None:
    """Inspect a single approval request and its freshness status."""
    eng = get_runtime(ctx).engine()
    req = eng.approvals.get_request(approval_id)
    if req is None:
        fail_command(
            ctx, "approvals.get", f"Approval '{approval_id}' not found.", code=1, error_code="NOT_FOUND"
        )
    fresh = eng.approvals.check_freshness(approval_id)
    req = eng.approvals.get_request(approval_id)
    assert req is not None
    emit_ok(ctx, "approvals.get", {"approval": req.model_dump(mode="json"), "freshness": fresh})


@approvals_app.command("approve")
def approvals_approve(
    ctx: typer.Context,
    approval_id: str,
    note: str = typer.Option("", "--note", help="Approval note."),
    option: str | None = typer.Option(
        None, "--option", help="Choice offered by the request, such as implement, backlog or dismiss."
    ),
    selected: list[str] = typer.Option(
        [], "--select", help="Specification to change, for the choice change_existing. Repeatable."
    ),
) -> None:
    """Approve and execute a pending proposal."""
    try:
        req = get_runtime(ctx).engine().approvals.approve(
            approval_id, note=note, selected_option=option, selected_ids=selected
        )
    except ApprovalError as exc:
        fail_command(ctx, "approvals.approve", exc.message, code=1, error_code=exc.code)
    emit_ok(ctx, "approvals.approve", req.model_dump(mode="json"))


@approvals_app.command("reject")
def approvals_reject(
    ctx: typer.Context,
    approval_id: str,
    reason: str = typer.Option(..., "--reason", help="Rejection reason returned to the agent."),
) -> None:
    """Reject a pending proposal."""
    try:
        req = get_runtime(ctx).engine().approvals.reject(approval_id, reason=reason)
    except ApprovalError as exc:
        fail_command(ctx, "approvals.reject", exc.message, code=1, error_code=exc.code)
    emit_ok(ctx, "approvals.reject", req.model_dump(mode="json"))


@approvals_app.command("request-changes")
def approvals_request_changes(
    ctx: typer.Context,
    approval_id: str,
    feedback: str = typer.Option(..., "--feedback", help="Actionable feedback returned to the agent."),
) -> None:
    """Request revisions on a pending proposal without applying it."""
    try:
        req = get_runtime(ctx).engine().approvals.request_changes(approval_id, feedback=feedback)
    except ApprovalError as exc:
        fail_command(ctx, "approvals.request-changes", exc.message, code=1, error_code=exc.code)
    emit_ok(ctx, "approvals.request-changes", req.model_dump(mode="json"))


@approvals_app.command("wait")
def approvals_wait(
    ctx: typer.Context,
    approval_id: str,
    timeout: float = typer.Option(300.0, "--timeout", help="Maximum wait time in seconds."),
) -> None:
    """Wait until an approval request is resolved in the frontend."""
    try:
        req = get_runtime(ctx).engine().approvals.wait_for_resolution(
            approval_id, timeout_seconds=timeout
        )
    except ApprovalError as exc:
        fail_command(ctx, "approvals.wait", exc.message, code=1, error_code=exc.code)
    emit_ok(ctx, "approvals.wait", req.model_dump(mode="json"))


@runs_app.command("list")
def runs_list(
    ctx: typer.Context,
    limit: int = typer.Option(20, "--limit", help="Maximum runs to show."),
) -> None:
    """List verification run history."""
    runs = [r.model_dump(mode="json") for r in get_runtime(ctx).engine().list_runs()[:limit]]
    emit_ok(ctx, "runs.list", {"count": len(runs), "items": runs})


@runs_app.command("get")
def runs_get(ctx: typer.Context, run_id: str) -> None:
    """Inspect a single verification run record."""
    run = get_runtime(ctx).engine().get_run(run_id)
    if run is None:
        fail_command(ctx, "runs.get", f"Run '{run_id}' not found.", code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "runs.get", run.model_dump(mode="json"))


@index_app.command("status")
def index_status(ctx: typer.Context) -> None:
    """Show the status of the indexes and of the embedding provider."""
    emit_ok(ctx, "index.status", get_runtime(ctx).engine().index_status())


@index_app.command("rebuild")
def index_rebuild(
    ctx: typer.Context,
    semantic: bool = typer.Option(
        False,
        "--semantic",
        help="Also rebuild the vector index with the chosen embedding provider.",
    ),
    force: bool = typer.Option(
        False, "--force", help="Re-embed all chunks even when content hashes match."
    ),
) -> None:
    """Rebuild derived SQLite FTS5 index and optionally the vector store."""
    result = get_runtime(ctx).engine().rebuild_indexes(semantic=semantic, force=force)
    emit_ok(ctx, "index.rebuild", result, ok=result.get("semantic", {}).get("ok", True))
