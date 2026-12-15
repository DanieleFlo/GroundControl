"""CLI subcommands for managing file, symbol, and line-region exclusion rules (`spec ignore`)."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime
from groundcontrol.ir.models import ExclusionKind, ExclusionScope

ignore_app = typer.Typer(
    help="Manage file, symbol, and code-region exclusion rules with HITL governance (`S026`)."
)


@ignore_app.command("list")
def ignore_list(ctx: typer.Context) -> None:
    """List configured exclusion rules alongside live match counts."""
    eng = get_runtime(ctx).engine()
    rules = eng.list_exclusions()
    preview = eng.preview_exclusions()
    emit_ok(
        ctx,
        "ignore.list",
        {
            "count": len(rules),
            "summary": preview["summary"],
            "items": [
                {
                    **r.model_dump(mode="json"),
                    "matches": preview["rule_match_counts"].get(r.id, {"files": 0, "symbols": 0}),
                }
                for r in rules
            ],
        },
    )


@ignore_app.command("preview")
def ignore_preview(ctx: typer.Context) -> None:
    """Show exact files, Python symbols, and inline directives currently excluded."""
    emit_ok(ctx, "ignore.preview", get_runtime(ctx).engine().preview_exclusions())


@ignore_app.command("add")
def ignore_add(
    ctx: typer.Context,
    kind: ExclusionKind = typer.Option(..., "--kind", help="Rule kind: path_glob|symbol_pattern|code_region."),
    pattern: str = typer.Option(..., "--pattern", help="Relative glob, symbol wildcard, or path:start-end."),
    reason: str = typer.Option(..., "--reason", help="Mandatory rationale explaining why this code is excluded."),
    scope: ExclusionScope = typer.Option(
        ExclusionScope.coverage, "--scope", help="Applies to: coverage|search|all."
    ),
    task_id: str | None = typer.Option(None, "--task", help="Optional active workflow task ID."),
) -> None:
    """Add a new exclusion rule (routed through HITL approval gate when `process_modification` is gated)."""
    try:
        res = get_runtime(ctx).engine().add_exclusion(
            kind=kind,
            pattern=pattern,
            reason=reason,
            applies_to=scope,
            created_by="agent",
            task_id=task_id,
        )
    except ValueError as exc:
        fail_command(ctx, "ignore.add", str(exc))
    emit_ok(ctx, "ignore.add", res)
    if res.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@ignore_app.command("toggle")
def ignore_toggle(
    ctx: typer.Context,
    rule_id: str = typer.Argument(..., help="Exclusion rule ID (e.g. EXC-001)."),
    enable: bool = typer.Option(False, "--enable", help="Enable the exclusion rule."),
    disable: bool = typer.Option(False, "--disable", help="Disable the exclusion rule."),
    reason: str = typer.Option("", "--reason", help="Optional rationale for toggling the rule."),
) -> None:
    """Enable or disable an existing exclusion rule."""
    if enable == disable:
        fail_command(ctx, "ignore.toggle", "Specify exactly one of --enable or --disable.")
    try:
        res = get_runtime(ctx).engine().toggle_exclusion(
            rule_id, enabled=enable, reason=reason, actor="agent"
        )
    except ValueError as exc:
        fail_command(ctx, "ignore.toggle", str(exc))
    emit_ok(ctx, "ignore.toggle", res)
    if res.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@ignore_app.command("remove")
def ignore_remove(
    ctx: typer.Context,
    rule_id: str = typer.Argument(..., help="Exclusion rule ID (e.g. EXC-001)."),
    reason: str = typer.Option("", "--reason", help="Optional rationale for removing the rule."),
) -> None:
    """Remove an existing exclusion rule."""
    try:
        res = get_runtime(ctx).engine().remove_exclusion(rule_id, reason=reason, actor="agent")
    except ValueError as exc:
        fail_command(ctx, "ignore.remove", str(exc))
    emit_ok(ctx, "ignore.remove", res)
    if res.get("status") == "pending_approval":
        raise typer.Exit(code=3)
