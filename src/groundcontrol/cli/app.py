"""Primary Typer CLI entrypoint for GroundControl (`spec`)."""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from groundcontrol import __version__
from groundcontrol.cli.commands.approvals import approvals_app, index_app, runs_app
from groundcontrol.cli.commands.exclusions import ignore_app
from groundcontrol.cli.commands.flow import flow_app
from groundcontrol.cli.commands.native import native_app
from groundcontrol.cli.commands.reminder import reminder_app
from groundcontrol.cli.commands.skills import skills_app
from groundcontrol.cli.commands.specs import (
    bindings_app,
    edge_app,
    formal_app,
    node_app,
    node_update,
)
from groundcontrol.cli.commands.todo import todo_app
from groundcontrol.cli.commands.wiki import wiki_app
from groundcontrol.cli.commands.workflow import instructions_app, workflow_app
from groundcontrol.cli.runtime import (
    REVISES_OPTION,
    TODO_OPTION,
    CliRuntime,
    RecordedGroup,
    approval_links,
    emit_ok,
    fail_command,
    followed,
    get_runtime,
    read_json_input,
)
from groundcontrol.ir.models import PolicyMode

app = typer.Typer(
    name="spec",
    cls=RecordedGroup,
    help="GroundControl: machine-first CLI for specs, verification, workflows, and approvals.",
    no_args_is_help=True,
    add_completion=False,
)
app.add_typer(node_app, name="node")
app.add_typer(edge_app, name="edge")
app.add_typer(bindings_app, name="bindings")
app.add_typer(formal_app, name="formal")
app.add_typer(instructions_app, name="instructions")
app.add_typer(workflow_app, name="workflow")
app.add_typer(approvals_app, name="approvals")
app.add_typer(runs_app, name="runs")
app.add_typer(index_app, name="index")
app.add_typer(wiki_app, name="wiki")
app.add_typer(ignore_app, name="ignore")
app.add_typer(skills_app, name="skills")
app.add_typer(todo_app, name="todo")
app.add_typer(flow_app, name="flow")
app.add_typer(reminder_app, name="reminder")
app.add_typer(native_app, name="native")

__all__ = ["app", "main", "node_update"]


@app.callback()
def cli(
    ctx: typer.Context,
    project: Path = typer.Option(
        Path("."),
        "--project",
        "-p",
        help="Path to the GroundControl project root.",
    ),
    pretty: bool = typer.Option(
        False,
        "--pretty",
        help="Format JSON output with indentation.",
    ),
    fields: str | None = typer.Option(
        None,
        "--fields",
        "-f",
        help="Comma-separated field projection to reduce context token usage.",
    ),
) -> None:
    """GroundControl command group."""
    parsed_fields = tuple(part.strip() for part in (fields or "").split(",") if part.strip())
    ctx.obj = CliRuntime(project_root=project.resolve(), pretty=pretty, fields=parsed_fields)
    ctx.with_resource(followed(ctx, ctx.obj.project_root))


@app.command()
def version(
    ctx: typer.Context,
    pretty: bool = typer.Option(False, "--pretty", help="Format JSON output with indentation."),
) -> None:
    """Print package and protocol version information as JSON."""
    rt = get_runtime(ctx)
    emit_ok(
        ctx,
        "version",
        {"package": "groundcontrol", "version": __version__},
        pretty=pretty or rt.pretty,
    )


@app.command()
def init(
    ctx: typer.Context,
    name: str | None = typer.Option(None, "--name", help="Project display name."),
    description: str = typer.Option("", "--description", help="Short project description."),
    default_policy: PolicyMode = typer.Option(
        PolicyMode.mutable, "--default-policy", help="Default governance policy."
    ),
    docs_dir: str = typer.Option(
        "docs", "--docs-dir", help="Relative directory for GroundControl LLM Wiki documentation."
    ),
    formal_dir: str = typer.Option(
        "formal", "--formal-dir", help="Relative directory for Lean 4 formal models and proofs."
    ),
    no_agents_md: bool = typer.Option(
        False, "--no-agents-md", help="Do not create or update AGENTS.md."
    ),
    agents_mode: str = typer.Option(
        "warn",
        "--agents-mode",
        help="Conflict policy when AGENTS.md exists: warn|append|replace|skip.",
    ),
    no_docs: bool = typer.Option(
        False, "--no-docs", help="Do not initialize base LLM Wiki docs/."
    ),
    docs_mode: str = typer.Option(
        "warn",
        "--docs-mode",
        help="Conflict policy when base docs/ files exist: warn|replace|skip.",
    ),
    no_skills: bool = typer.Option(
        False, "--no-skills", help="Do not materialize bundled GroundControl agent skills."
    ),
    skills_target: str = typer.Option(
        "agents",
        "--skills-target",
        help="Skill target directory: agents (.agents/skills), claude (.claude/skills), or all.",
    ),
    skills_mode: str = typer.Option(
        "warn",
        "--skills-mode",
        help="Conflict policy when skill files already exist: warn|replace|skip.",
    ),
    config_mode: str = typer.Option(
        "warn",
        "--config-mode",
        help="Conflict policy when .spec/config.json already exists: warn|replace|skip.",
    ),
) -> None:
    """Single-command non-destructive GroundControl bootstrap (storage, docs, skills, AGENTS.md)."""
    try:
        data = get_runtime(ctx).engine().init_project(
            project_name=name,
            description=description,
            default_policy=default_policy,
            docs_dir=docs_dir,
            formal_dir=formal_dir,
            write_agents_md=not no_agents_md,
            agents_mode=agents_mode,
            write_docs=not no_docs,
            docs_mode=docs_mode,
            write_skills=not no_skills,
            skills_target=skills_target,
            skills_mode=skills_mode,
            config_mode=config_mode,
        )
    except ValueError as exc:
        fail_command(ctx, "init", str(exc), error_code="INVALID_CONFLICT_MODE")
    emit_ok(ctx, "init", data, warnings=data["warnings"] or None)


@app.command()
def guide(ctx: typer.Context) -> None:
    """Return compact agent bootstrap protocol, required rules, and next commands."""
    emit_ok(ctx, "guide", get_runtime(ctx).engine().guide())


@app.command()
def bootstrap(ctx: typer.Context) -> None:
    """Single-call agent startup brief combining guide, status, 3-dimension coverage, and next actions."""
    engine = get_runtime(ctx).engine()
    engine.rag.start()
    emit_ok(ctx, "bootstrap", engine.bootstrap())


@app.command()
def tree(
    ctx: typer.Context,
    root: str | None = typer.Option(None, "--root", help="Optional root node ID."),
    kind: str = typer.Option("all", "--kind", help="Tree filter: all|spec|formal."),
    ungrounded_only: bool = typer.Option(
        False, "--ungrounded-only", help="Show only branches leading to ungrounded nodes."
    ),
) -> None:
    """Inspect the tree of specifications: roles, levels (as many as needed) and grounding."""
    try:
        data = get_runtime(ctx).engine().tree(root_id=root, kind=kind, ungrounded_only=ungrounded_only)
    except ValueError as exc:
        fail_command(ctx, "tree", str(exc))
    emit_ok(ctx, "tree", data)


@app.command()
def status(ctx: typer.Context) -> None:
    """Return current snapshot, last run, last verified state, and pending approvals."""
    emit_ok(ctx, "status", get_runtime(ctx).engine().status())


@app.command()
def overview(ctx: typer.Context) -> None:
    """Return structured project metrics and symbol coverage overview."""
    emit_ok(ctx, "overview", get_runtime(ctx).engine().overview())


@app.command()
def schema(
    ctx: typer.Context,
    kind: str = typer.Option(
        "sdd",
        "--kind",
        help="Schema target: sdd|spec|contract|invariant|constraint|requirement|decision|node|approval|config|todo|todo-plan|audit-reminder|enums|commands.",
    ),
) -> None:
    """Return JSON schema, canonical enum values, or machine-readable CLI command catalog."""
    if kind == "commands":
        click_group = typer.main.get_command(app)
        catalog: list[dict[str, object]] = []
        for cmd_name, cmd_obj in sorted(getattr(click_group, "commands", {}).items()):
            subcmds = getattr(cmd_obj, "commands", None)
            if isinstance(subcmds, dict):
                for sub_name, sub_obj in sorted(subcmds.items()):
                    for verb, nested in sorted(getattr(sub_obj, "commands", {}).items()):
                        catalog.append(
                            {
                                "command": f"spec {cmd_name} {sub_name} {verb}",
                                "help": (nested.help or "").strip(),
                                "options": [p.opts for p in nested.params if getattr(p, "opts", None)],
                            }
                        )
                    catalog.append(
                        {
                            "command": f"spec {cmd_name} {sub_name}",
                            "help": (sub_obj.help or "").strip(),
                            "options": [p.opts for p in sub_obj.params if getattr(p, "opts", None)],
                        }
                    )
            else:
                catalog.append(
                    {
                        "command": f"spec {cmd_name}",
                        "help": (cmd_obj.help or "").strip(),
                        "options": [p.opts for p in cmd_obj.params if getattr(p, "opts", None)],
                    }
                )
        emit_ok(ctx, "schema", {"kind": "commands", "count": len(catalog), "items": catalog})
        return
    try:
        data = get_runtime(ctx).engine().schema_for(kind)
    except ValueError as exc:
        fail_command(
            ctx,
            "schema",
            str(exc),
            suggestion="Use --kind sdd|spec|contract|invariant|constraint|requirement|decision|node|approval|config|"
            "todo|todo-plan|audit-reminder|enums|commands.",
        )
    emit_ok(ctx, "schema", data)


@app.command("get")
def get_entity(ctx: typer.Context, entity_id: str) -> None:
    """Retrieve a single node with its resolved effective policy and relationships."""
    detail = get_runtime(ctx).engine().get_node_detail(entity_id)
    if detail is None:
        fail_command(ctx, "get", f"Entity '{entity_id}' not found.", code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "get", detail)


@app.command()
def query(
    ctx: typer.Context,
    kind: str | None = typer.Option(None, "--kind", help="Filter by node kind."),
    scope: str | None = typer.Option(None, "--scope", help="Filter by scope substring."),
    status_filter: str | None = typer.Option(None, "--status", help="Filter by lifecycle status."),
    policy: str | None = typer.Option(None, "--policy", help="Filter by declared policy."),
    limit: int = typer.Option(50, "--limit", help="Maximum records to return."),
) -> None:
    """Query indexed entities using structured filters."""
    results = get_runtime(ctx).engine().search(
        "",
        kind=kind,
        scope=scope,
        status=status_filter,
        policy=policy,
        limit=limit,
    )
    emit_ok(ctx, "query", {"count": len(results), "items": results})


@app.command()
def doctor(ctx: typer.Context) -> None:
    """Check Python environment, storage health, NiceGUI, Lean, and Google Embedding RAG readiness."""
    emit_ok(ctx, "doctor", get_runtime(ctx).engine().doctor())


@app.command()
def diff(ctx: typer.Context) -> None:
    """Compare current specifications and bindings against the last verified lockfile."""
    emit_ok(ctx, "diff", get_runtime(ctx).engine().diff_against_verified())


@app.command()
def audit(ctx: typer.Context) -> None:
    """Audit repository for orphans, broken edges, missing bindings, and stale approvals."""
    report = get_runtime(ctx).engine().audit()
    emit_ok(ctx, "audit", report, ok=report["ok"])
    if not report["ok"]:
        raise typer.Exit(code=1)


@app.command("apply")
def apply_batch_cmd(
    ctx: typer.Context,
    file: Path | None = typer.Option(None, "--file", help="JSON file containing batch operations list."),
    ops_json: str | None = typer.Option(None, "--ops", help="Inline JSON list of batch operations."),
    rationale: str = typer.Option("", "--rationale", help="Explanation shown if approval is required."),
    task_id: str | None = typer.Option(None, "--task", help="Associated workflow task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview batch diff and approval requirements."),
    wait: bool = typer.Option(False, "--wait", help="Wait for frontend approval if gated."),
    timeout: float = typer.Option(300.0, "--timeout", help="Wait timeout in seconds."),
) -> None:
    """Apply an atomic batch of structured operations (approval-gated if any target is protected)."""
    try:
        raw = read_json_input(file, inline_json=ops_json)
    except ValueError as exc:
        fail_command(ctx, "apply", str(exc), suggestion="Provide valid JSON via --file, --ops, or stdin.")
    ops = raw["operations"] if isinstance(raw, dict) and "operations" in raw else raw
    if not isinstance(ops, list):
        fail_command(ctx, "apply", "Batch input must be a JSON list of operations or {'operations': [...]}.")
    eng = get_runtime(ctx).engine()
    try:
        with approval_links(ctx, "apply", revises, todo_id):
            result = eng.apply_batch(ops, rationale=rationale, task_id=task_id, dry_run=dry_run)
    except ValueError as exc:
        fail_command(ctx, "apply", str(exc), code=1, error_code="BATCH_ERROR")
    if wait and result.get("status") == "pending_approval":
        resolved = eng.approvals.wait_for_resolution(
            result["approval_id"], timeout_seconds=timeout
        )
        result["approval"] = resolved.model_dump(mode="json")
        result["status"] = resolved.status.value
    emit_ok(ctx, "apply", result, warnings=result.get("warnings"))
    if result.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@app.command()
def search(
    ctx: typer.Context,
    text: str,
    mode: str = typer.Option(
        "hybrid",
        "--mode",
        help="Search mode: hybrid (words and meaning) | semantic | lexical.",
    ),
    kind: str | None = typer.Option(None, "--kind", help="Filter by kind."),
    scope: str | None = typer.Option(None, "--scope", help="Filter by scope."),
    entity_type: str | None = typer.Option(
        None, "--type", help="Filter by entity type (node|document|instruction|workflow|task)."
    ),
    limit: int = typer.Option(20, "--limit", "-k", help="Maximum results."),
) -> None:
    """Run hybrid (words and meaning), semantic, or lexical search."""
    try:
        data = get_runtime(ctx).engine().search_advanced(
            text, mode=mode, kind=kind, scope=scope, entity_type=entity_type, limit=limit
        )
    except ValueError as exc:
        fail_command(ctx, "search", str(exc))
    emit_ok(ctx, "search", data)


@app.command()
def impact(
    ctx: typer.Context,
    entity_id: str,
    depth: int = typer.Option(3, "--depth", help="Maximum traversal depth."),
) -> None:
    """Compute direct and transitive impact, protected nodes, and invalidated evidence."""
    emit_ok(ctx, "impact", get_runtime(ctx).engine().impact(entity_id, depth=depth))


@app.command()
def context(
    ctx: typer.Context,
    spec_id: str | None = typer.Option(None, "--spec", help="Target specification ID."),
    symbol: str | None = typer.Option(None, "--symbol", help="Target code symbol."),
    stage: str | None = typer.Option(None, "--stage", help="Current workflow stage."),
    max_tokens: int = typer.Option(4000, "--max-tokens", help="Estimated token budget."),
) -> None:
    """Assemble deterministic task context with mandatory constraints."""
    emit_ok(
        ctx,
        "context",
        get_runtime(ctx).engine().build_context(
            spec_id=spec_id, symbol=symbol, stage=stage, max_tokens=max_tokens
        ),
    )


@app.command()
def bind(
    ctx: typer.Context,
    spec_id: str,
    path: str | None = typer.Option(None, "--path", help="Relative path to a source, TOML, JSON or other text file."),
    symbol: str | None = typer.Option(None, "--symbol", help="Qualified symbol name, <module>:values, a section such as project.scripts, or the path for the whole file."),
    module: str | None = typer.Option(
        None, "--module", help="Bulk-bind the values and all uncovered public symbols in this Python file."
    ),
    kind: str = typer.Option("function", "--kind", help="Symbol kind. It is detected when the symbol is found."),
) -> None:
    """Link code, values, a configuration section or a file to a specification, or bulk-bind a module."""
    eng = get_runtime(ctx).engine()
    if module is not None:
        try:
            records = eng.bind_module(spec_id, module)
        except ValueError as exc:
            fail_command(ctx, "bind", str(exc), code=1, error_code="BIND_ERROR")
        emit_ok(
            ctx,
            "bind",
            {
                "spec_id": spec_id,
                "module": module,
                "count": len(records),
                "items": [r.model_dump(mode="json") for r in records],
                "grounding": eng.graph.node_grounding(spec_id),
            },
        )
        return
    if not path or not symbol:
        fail_command(
            ctx,
            "bind",
            "Provide --path and --symbol, or use --module <file> for bulk binding.",
            suggestion=f"spec bind {spec_id} --path <file> --symbol <qualified_name>",
        )
    if eng.get_node(spec_id) is None:
        fail_command(ctx, "bind", f"Specification '{spec_id}' not found.", code=1, error_code="NOT_FOUND")
    try:
        record = eng.bindings.register_binding(spec_id, path, symbol, kind=kind)
    except ValueError as exc:
        fail_command(ctx, "bind", str(exc), code=1, error_code="BIND_ERROR")
    data = record.model_dump(mode="json")
    data["grounding"] = eng.graph.node_grounding(spec_id)
    emit_ok(ctx, "bind", data)


@app.command()
def coverage(
    ctx: typer.Context,
    suggest: bool = typer.Option(
        False, "--suggest", help="Include ready-to-run `spec bind` commands for uncovered symbols."
    ),
) -> None:
    """Report Code->Spec symbol coverage, behavior files, Spec->Code tree grounding, and Lean 4 formal coverage."""
    eng = get_runtime(ctx).engine()
    rep = eng.coverage_report()
    if suggest:
        rep["suggested_commands"] = eng.suggest_bindings()
    emit_ok(ctx, "coverage", rep)


@app.command()
def inspect(ctx: typer.Context) -> None:
    """Run fast static diagnostics (structure, bindings, coverage, Lean scan) without replacing `spec run`."""
    rep = get_runtime(ctx).engine().inspect()
    emit_ok(ctx, "inspect", rep, ok=rep["ok"])
    if not rep["ok"]:
        raise typer.Exit(code=1)


@app.command()
def suggest(
    ctx: typer.Context,
    title: str = typer.Option(..., "--title", help="Concise improvement title."),
    problem: str = typer.Option(..., "--problem", help="Friction or defect observed while using the repo."),
    proposal: str = typer.Option(..., "--proposal", help="Concrete suggested improvement."),
    category: str = typer.Option("dx", "--category", help="Category: dx|cli|ui|workflow|docs|testing."),
    entity_id: str | None = typer.Option(None, "--entity", help="Optional related spec or entity ID."),
    task_id: str | None = typer.Option(None, "--task", help="Optional workflow task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
    request_approval: bool = typer.Option(
        False,
        "--request-approval",
        help="Also queue an interactive decision request in `/approvals`.",
    ),
) -> None:
    """Record an agent friction note / improvement proposal and notify the frontend dashboard."""
    with approval_links(ctx, "suggest", revises, todo_id):
        res = get_runtime(ctx).engine().submit_suggestion(
            title=title,
            problem=problem,
            proposal=proposal,
            category=category,
            entity_id=entity_id,
            task_id=task_id,
            request_approval=request_approval,
        )
    emit_ok(ctx, "suggest", res)


@app.command()
def run(
    ctx: typer.Context,
    check_locked: bool = typer.Option(
        False, "--check-locked", help="Treat stale specs/bindings as errors."
    ),
) -> None:
    """Execute the full verification pipeline (application tests are always included)."""
    record = get_runtime(ctx).engine().compiler.run(check_locked=check_locked)
    emit_ok(ctx, "run", record.model_dump(mode="json"), ok=record.ok)
    if not record.ok:
        raise typer.Exit(code=4)


@app.command()
def render(
    ctx: typer.Context,
    view: str = typer.Option("overview", "--view", help="Report view name."),
    fmt: str = typer.Option("markdown", "--format", help="Output format: markdown|html|mermaid|dot."),
    scope: str | None = typer.Option(None, "--scope", help="Optional scope filter."),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write rendered output to file."),
) -> None:
    """Render deterministic human-readable documentation or diagrams from the IR."""
    rendered = get_runtime(ctx).engine().renderer.render(view=view, fmt=fmt, scope=scope)
    if output is not None:
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered, encoding="utf-8")
        except OSError as exc:
            fail_command(ctx, "render", f"Cannot write {output}: {exc.strerror}")
        emit_ok(
            ctx,
            "render",
            {"view": view, "format": fmt, "output": str(output), "bytes": output.stat().st_size},
        )
        return
    sys.stdout.write(rendered)
    sys.stdout.flush()


@app.command()
def dashboard(
    ctx: typer.Context,
    host: str = typer.Option("127.0.0.1", "--host", help="Local bind host."),
    port: int = typer.Option(8080, "--port", help="HTTP port."),
    read_only: bool = typer.Option(
        False, "--read-only", help="Disable mutating actions (approvals, manual runs)."
    ),
    no_open: bool = typer.Option(
        False, "--no-open", help="Do not open a browser window automatically."
    ),
) -> None:
    """Launch the optional NiceGUI dashboard for human supervision and approvals."""
    try:
        from groundcontrol.dashboard.app import run_dashboard
    except ImportError as exc:
        fail_command(
            ctx,
            "dashboard",
            f"NiceGUI is not installed ({exc}). Install with `uv sync --extra ui` or `pip install groundcontrol[ui]`.",
            code=3,
            error_code="MISSING_OPTIONAL_DEPENDENCY",
        )
    run_dashboard(
        project_root=get_runtime(ctx).project_root,
        host=host,
        port=port,
        read_only=read_only,
        show=not no_open,
    )


def main() -> None:
    """Console script entrypoint."""
    app(windows_expand_args=False)


if __name__ == "__main__":  # pragma: no cover
    main()
