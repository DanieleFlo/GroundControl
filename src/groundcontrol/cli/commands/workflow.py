"""CLI subcommands for workflows, persistent task checkpoints, and agent instructions."""

from __future__ import annotations

from pathlib import Path

import typer

from groundcontrol.cli.runtime import emit_ok, fail_command, get_runtime, read_json_input
from groundcontrol.ir.models import InstructionPriority, PolicyMode

instructions_app = typer.Typer(help="Manage and query persistent agent instructions.")
workflow_app = typer.Typer(help="Manage workflows and persistent task checkpoints.")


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


@workflow_app.command("list")
def workflow_list(ctx: typer.Context) -> None:
    """List available workflow definitions."""
    items = [w.model_dump(mode="json") for w in get_runtime(ctx).engine().list_workflows()]
    emit_ok(ctx, "workflow.list", {"count": len(items), "items": items})


@workflow_app.command("tasks")
def workflow_tasks(
    ctx: typer.Context,
    state: str | None = typer.Option(
        None, "--state", help="Optional filter: proposed|active|blocked_on_approval|completed|cancelled."
    ),
) -> None:
    """List persistent workflow tasks with their current stage, state, and checkpoint (S025)."""
    tasks = get_runtime(ctx).engine().list_tasks()
    if state:
        tasks = [t for t in tasks if t.state == state]
    items = [
        {
            "id": t.id,
            "workflow_id": t.workflow_id,
            "stage": t.stage,
            "state": t.state,
            "checkpoint": t.checkpoint,
            "goal": t.goal,
            "affected_specs": t.affected_specs,
        }
        for t in tasks
    ]
    emit_ok(ctx, "workflow.tasks", {"count": len(items), "items": items})


@workflow_app.command("start")
def workflow_start(
    ctx: typer.Context,
    workflow_id: str,
    proposed: bool = typer.Option(False, "--proposed", help="Save for discussion without starting work."),
    task: str = typer.Option(..., "--task", help="Task goal description."),
    spec: list[str] = typer.Option([], "--spec", help="Affected spec IDs."),
) -> None:
    """Start a new persistent workflow task."""
    try:
        record = get_runtime(ctx).engine().workflows.start_task(
            workflow_id, task, affected_specs=spec, proposed=proposed
        )
    except ValueError as exc:
        fail_command(ctx, "workflow.start", str(exc), code=1)
    emit_ok(ctx, "workflow.start", record.model_dump(mode="json"))


@workflow_app.command("current")
def workflow_current(
    ctx: typer.Context, task_id: str = typer.Option(..., "--task", help="Task ID.")
) -> None:
    """Idempotently retrieve instructions and valid transitions for the current stage."""
    try:
        data = get_runtime(ctx).engine().workflows.get_current(task_id)
    except ValueError as exc:
        fail_command(ctx, "workflow.current", str(exc), code=1)
    emit_ok(ctx, "workflow.current", data)


@workflow_app.command("next")
def workflow_next(
    ctx: typer.Context,
    task_id: str = typer.Option(..., "--task", help="Task ID."),
    to: str | None = typer.Option(None, "--to", help="Target stage ID."),
    outcome: str = typer.Option("done", "--outcome", help="Stage outcome."),
    reason: str = typer.Option("", "--reason", help="Transition rationale."),
    browser_red_evidence: Path | None = typer.Option(None, "--browser-red-evidence", help="JSON report of a failing frontend-only browser scenario."),
    human_gate: bool = typer.Option(
        False, "--human-gate", help="Require explicit human approval in the frontend."
    ),
) -> None:
    """Transition a task to the next stage."""
    try:
        evidence = None
        if browser_red_evidence is not None:
            evidence = read_json_input(browser_red_evidence)
            if not isinstance(evidence, dict):
                raise ValueError("Browser red evidence must be a JSON object.")
        result = get_runtime(ctx).engine().workflows.transition(
            task_id,
            to_stage=to,
            outcome=outcome,
            reason=reason,
            require_human_gate=human_gate,
            browser_red_evidence=evidence,
        )
    except ValueError as exc:
        fail_command(ctx, "workflow.next", str(exc), code=1)
    emit_ok(ctx, "workflow.next", result)


@workflow_app.command("status")
def workflow_status(
    ctx: typer.Context, task_id: str = typer.Option(..., "--task", help="Task ID.")
) -> None:
    """Return full persisted state and history of a task."""
    task = get_runtime(ctx).engine().get_task(task_id)
    if task is None:
        fail_command(ctx, "workflow.status", f"Task '{task_id}' not found.", code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "workflow.status", task.model_dump(mode="json"))


@workflow_app.command("back")
def workflow_back(
    ctx: typer.Context,
    task_id: str = typer.Option(..., "--task", help="Task ID."),
    to: str = typer.Option(..., "--to", help="Prior target stage ID."),
    reason: str = typer.Option("", "--reason", help="Rollback rationale."),
) -> None:
    """Move a task back to an earlier stage while preserving full audit history."""
    try:
        result = get_runtime(ctx).engine().workflows.go_back(
            task_id, to_stage=to, reason=reason
        )
    except ValueError as exc:
        fail_command(ctx, "workflow.back", str(exc), code=1)
    emit_ok(ctx, "workflow.back", result)


@workflow_app.command("change")
def workflow_change(
    ctx: typer.Context,
    task: str = typer.Option(..., "--task"),
    reason: str = typer.Option("", help="Pause for a new requirement."),
    spec: str = typer.Option("", help="Applied specification ID."),
    requirement: str = typer.Option("", help="Requirement ID in the applied specification."),
    scenario: str = typer.Option("", help="Exact acceptance scenario name."),
    test: str = typer.Option("", help="Regression case as path.py::test_function."),
) -> None:
    """Open a change with --reason, then record its applied SDD and test evidence."""
    try:
        result = get_runtime(ctx).engine().workflows.requirement_change(
            task, reason=reason, spec=spec, requirement=requirement, scenario=scenario, test=test
        )
    except ValueError as exc:
        fail_command(ctx, "workflow.change", str(exc), code=2)
    emit_ok(ctx, "workflow.change", result)


@workflow_app.command("cancel")
def workflow_cancel(
    ctx: typer.Context,
    task_id: str = typer.Option(..., "--task", help="Task ID."),
    reason: str = typer.Option("", "--reason", help="Cancellation rationale."),
) -> None:
    """Cancel a workflow task while keeping its history intact."""
    try:
        result = get_runtime(ctx).engine().workflows.cancel_task(task_id, reason=reason)
    except ValueError as exc:
        fail_command(ctx, "workflow.cancel", str(exc), code=1)
    emit_ok(ctx, "workflow.cancel", result)


@workflow_app.command("resume")
def workflow_resume(ctx: typer.Context, task_id: str) -> None:
    """Resume a task in a new agent session by returning state and current stage guide."""
    eng = get_runtime(ctx).engine()
    task = eng.get_task(task_id)
    if task is None:
        fail_command(ctx, "workflow.resume", f"Task '{task_id}' not found.", code=1, error_code="NOT_FOUND")
    emit_ok(
        ctx,
        "workflow.resume",
        {"task": task.model_dump(mode="json"), "current": eng.workflows.get_current(task_id)},
    )


@workflow_app.command("activate")
@workflow_app.command("defer")
def workflow_schedule(ctx: typer.Context, task_id: str = typer.Option(..., "--task")) -> None:
    """Activate a proposal or defer untouched work without advancing its stage."""
    command = f"workflow.{ctx.info_name}"
    try:
        record = get_runtime(ctx).engine().workflows.set_proposed(
            task_id, proposed=ctx.info_name == "defer"
        )
    except ValueError as exc:
        fail_command(ctx, command, str(exc), code=1)
    emit_ok(ctx, command, record.model_dump(mode="json"))
