"""CLI subcommands for Agent Workflow blueprints and persistent agent instructions."""

from __future__ import annotations

import typer

from groundcontrol.cli.runtime import (
    REVISES_OPTION,
    TODO_OPTION,
    approval_links,
    emit_ok,
    fail_command,
    get_runtime,
)
from groundcontrol.ir.models import InstructionPriority, PolicyMode

instructions_app = typer.Typer(help="Manage and query persistent agent instructions.")
workflow_app = typer.Typer(help="Inspect reusable Agent Workflow blueprints.")


@instructions_app.command("list")
def instructions_list(ctx: typer.Context) -> None:
    """List all persistent agent instructions."""
    items = [i.model_dump(mode="json") for i in get_runtime(ctx).engine().list_instructions()]
    emit_ok(ctx, "instructions.list", {"count": len(items), "items": items})


@instructions_app.command("create")
def instructions_create(
    ctx: typer.Context,
    text: str = typer.Option(..., "--text", help="Instruction text."),
    category: str = typer.Option("best_practice", "--category", help="Instruction category."),
    priority: InstructionPriority = typer.Option(
        InstructionPriority.required, "--priority", help="Priority level."
    ),
    language: str | None = typer.Option(None, "--language", help="Target language scope."),
    stage: list[str] = typer.Option([], "--stage", help="Applicable workflow stages."),
    reason: str = typer.Option("", "--reason", help="Instruction rationale."),
    policy: PolicyMode = typer.Option(PolicyMode.mutable, "--policy", help="Governance policy."),
) -> None:
    """Create a persistent project instruction."""
    scope = {"language": language} if language else {}
    record = get_runtime(ctx).engine().create_instruction(
        instruction=text,
        category=category,
        scope=scope,
        stages=stage,
        priority=priority,
        reason=reason,
        policy=policy,
    )
    emit_ok(ctx, "instructions.create", record.model_dump(mode="json"))


@instructions_app.command("query")
def instructions_query(
    ctx: typer.Context,
    language: str | None = typer.Option(None, "--language", help="Language filter."),
    stage: str | None = typer.Option(None, "--stage", help="Workflow stage filter."),
    component: str | None = typer.Option(None, "--component", help="Component filter."),
    category: str | None = typer.Option(None, "--category", help="Category filter."),
) -> None:
    """Query applicable instructions for a given language, component, and stage."""
    items = [
        i.model_dump(mode="json")
        for i in get_runtime(ctx).engine().query_instructions(
            language=language, stage=stage, component=component, category=category
        )
    ]
    emit_ok(ctx, "instructions.query", {"count": len(items), "items": items})


@instructions_app.command("update")
def instructions_update(
    ctx: typer.Context,
    inst_id: str,
    text: str | None = typer.Option(None, "--text", help="Updated instruction text."),
    category: str | None = typer.Option(None, "--category", help="Updated category."),
    reason: str | None = typer.Option(None, "--reason", help="Updated rationale/reason."),
    rationale: str = typer.Option("", "--rationale", help="Explanation shown in approval diff."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
    wait: bool = typer.Option(
        False, "--wait", help="Wait for frontend approval if the instruction is protected."
    ),
    timeout: float = typer.Option(300.0, "--timeout", help="Wait timeout in seconds."),
) -> None:
    """Update a persistent instruction (gated through frontend approval if protected)."""
    patch: dict[str, object] = {}
    if text is not None:
        patch["instruction"] = text
    if category is not None:
        patch["category"] = category
    if reason is not None:
        patch["reason"] = reason
    if not patch:
        fail_command(
            ctx, "instructions.update", "Provide at least one field via --text, --category, or --reason."
        )
    eng = get_runtime(ctx).engine()
    try:
        with approval_links(ctx, "instructions.update", revises, todo_id):
            result = eng.instructions.update_instruction(inst_id, patch, rationale=rationale)
    except ValueError as exc:
        fail_command(ctx, "instructions.update", str(exc), code=1, error_code="NOT_FOUND")
    if wait and result.get("status") == "pending_approval":
        resolved = eng.approvals.wait_for_resolution(
            result["approval_id"], timeout_seconds=timeout
        )
        result["approval"] = resolved.model_dump(mode="json")
        result["status"] = resolved.status.value
    emit_ok(ctx, "instructions.update", result)
    if result.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@workflow_app.command("list")
def workflow_list(ctx: typer.Context) -> None:
    """List available Agent Workflow blueprints."""
    items = [w.model_dump(mode="json") for w in get_runtime(ctx).engine().list_workflows()]
    emit_ok(ctx, "workflow.list", {"count": len(items), "items": items})


@workflow_app.command("show")
def workflow_show(ctx: typer.Context, workflow_id: str) -> None:
    """Inspect a single Agent Workflow blueprint (stages, instructions, and gates)."""
    wf = get_runtime(ctx).engine().get_workflow(workflow_id)
    if wf is None:
        fail_command(
            ctx,
            "workflow.show",
            f"Workflow '{workflow_id}' not found.",
            code=1,
            error_code="NOT_FOUND",
        )
    emit_ok(ctx, "workflow.show", wf.model_dump(mode="json"))
