"""CLI subcommands for specification nodes, typed edges, and code bindings."""

from __future__ import annotations

from pathlib import Path

import typer
from pydantic import ValidationError

from groundcontrol.cli.runtime import (
    REVISES_OPTION,
    TODO_OPTION,
    approval_links,
    emit_ok,
    fail_command,
    get_runtime,
    read_json_input,
)
from groundcontrol.ir.models import (
    EdgeType,
    NeighborAnswer,
    NeighborVerdict,
    NodeKind,
    NodeStatus,
    PolicyConfig,
    PolicyMode,
)
from groundcontrol.ir.spec_schema import parse_cli_requirement, parse_cli_scenario
from groundcontrol.services.config_files import place_of
from groundcontrol.services.neighbors import Candidate

node_app = typer.Typer(help="Create, inspect, update, and delete specification nodes.")
edge_app = typer.Typer(help="Manage typed relationships between nodes.")
bindings_app = typer.Typer(help="Inspect code bindings and symbol coverage.")
formal_app = typer.Typer(help="Inspect Lean 4 formal models, theorems, and proof alignment.")
_LINK_FIELDS = ("refines", "constrains", "depends_on")


@node_app.command("create")
def node_create(
    ctx: typer.Context,
    kind: NodeKind = typer.Option(NodeKind.spec, "--kind", help="Node kind."),
    title: str = typer.Option("", "--title", help="Node title."),
    node_id: str | None = typer.Option(None, "--id", help="Optional explicit ID."),
    scope: str = typer.Option("", "--scope", help="Logical scope."),
    status: NodeStatus = typer.Option(NodeStatus.active, "--status", help="Lifecycle status: active|draft."),
    policy_mode: PolicyMode = typer.Option(
        PolicyMode.inherit,
        "--policy",
        help="Policy mode: inherit|mutable|approval_required|immutable.",
    ),
    policy_reason: str = typer.Option("", "--policy-reason", help="Reason for policy."),
    parent: str | None = typer.Option(None, "--parent", help="Parent node ID (`parent_of`)."),
    refines: list[str] = typer.Option([], "--refines", help="Higher-level spec ID refined by this node."),
    constrains: list[str] = typer.Option([], "--constrains", help="Lower-level spec/domain constrained by this node."),
    applies_to: list[str] = typer.Option([], "--applies-to", help="Target spec ID this decision applies to."),
    formalizes: list[str] = typer.Option([], "--formalizes", help="Spec ID formalized by this Lean artifact."),
    depends_on: list[str] = typer.Option([], "--depends-on", help="Node/model ID this node depends on."),
    used_by: list[str] = typer.Option([], "--used-by", help="Downstream Lean artifact ID that depends on this node."),
    bind_specs: list[str] = typer.Option([], "--bind", help="Atomic code binding in `path:qualified_name` format."),
    intent: str | None = typer.Option(None, "--intent", help="SDD v1 Purpose / intent statement."),
    reqs: list[str] = typer.Option(
        [], "--req", help="Repeatable EARS/RFC 2119 requirement: 'REQ-01|pattern|statement'."
    ),
    scenarios: list[str] = typer.Option(
        [], "--scenario", help="Repeatable Given/When/Then scenario: 'Name|Given ...|When ...|Then ...'."
    ),
    inputs: list[str] = typer.Option([], "--input", help="Contract input parameter specification."),
    outputs: list[str] = typer.Option([], "--output", help="Contract output specification."),
    preconditions: list[str] = typer.Option([], "--precondition", help="Contract precondition."),
    postconditions: list[str] = typer.Option([], "--postcondition", help="Contract postcondition."),
    errors: list[str] = typer.Option([], "--error", help="Contract error code/condition."),
    inv_property: str | None = typer.Option(None, "--property", help="Invariant property clause."),
    inv_domain: str | None = typer.Option(None, "--domain", help="Invariant domain scope."),
    constraint_rule: str | None = typer.Option(None, "--rule", help="Constraint mandatory rule."),
    constraint_rationale: str | None = typer.Option(None, "--rationale-text", help="Constraint rationale."),
    assumptions: list[str] = typer.Option([], "--assumption", help="Explicit assumption."),
    out_of_scope: list[str] = typer.Option([], "--out-of-scope", help="Explicit out-of-scope concern."),
    payload_json: str | None = typer.Option(None, "--payload", help="Inline JSON payload object."),
    file: Path | None = typer.Option(None, "--file", help="JSON file defining node fields."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview node creation and links without writing."),
) -> None:
    """Create a specification or formal node enforcing SDD v1 schema for active specifications."""
    try:
        body = read_json_input(file) if file else {}
        inline_payload = read_json_input(None, inline_json=payload_json) if payload_json else None
    except ValueError as exc:
        fail_command(ctx, "node.create", str(exc))
    if not isinstance(body, dict):
        fail_command(ctx, "node.create", "The JSON file must contain an object.")
    effective_title = title or body.get("title", "")
    if not effective_title:
        fail_command(ctx, "node.create", "A node title is required via --title or JSON file.")
    policy_raw = body.get("policy")
    try:
        effective_kind = NodeKind(body["kind"]) if "kind" in body else kind
        effective_status = NodeStatus(body["status"]) if "status" in body else status
        pol = (
            PolicyConfig.model_validate(policy_raw)
            if isinstance(policy_raw, dict)
            else PolicyConfig(mode=policy_mode, reason=policy_reason)
        )
        raw_payload = body.get("payload", {}) if inline_payload is None else inline_payload
        if not isinstance(raw_payload, dict):
            raise ValueError("The payload must be a JSON object.")
        effective_payload = dict(raw_payload)
        if intent is not None:
            effective_payload["intent"] = intent
        if reqs:
            effective_payload["requirements"] = [parse_cli_requirement(r) for r in reqs]
        if scenarios:
            effective_payload["scenarios"] = [parse_cli_scenario(s) for s in scenarios]
        for field_name, values in (
            ("inputs", inputs),
            ("outputs", outputs),
            ("preconditions", preconditions),
            ("postconditions", postconditions),
            ("errors", errors),
            ("assumptions", assumptions),
            ("out_of_scope", out_of_scope),
        ):
            if values:
                effective_payload[field_name] = list(values)
        if inv_property is not None:
            effective_payload["property"] = inv_property
        if inv_domain is not None:
            effective_payload["domain"] = inv_domain
        if constraint_rule is not None:
            effective_payload["rule"] = constraint_rule
        if constraint_rationale is not None:
            effective_payload["rationale"] = constraint_rationale
    except ValueError as exc:
        fail_command(ctx, "node.create", str(exc), code=2, error_code="INVALID_SCHEMA")
    if dry_run:
        emit_ok(
            ctx,
            "node.create",
            {
                "status": "dry_run",
                "preview": {
                    "id": node_id or body.get("id") or "<auto>",
                    "kind": effective_kind.value,
                    "title": effective_title,
                    "status": effective_status.value,
                    "parent": parent or body.get("parent"),
                    "links": {
                        "refines": refines,
                        "constrains": constrains,
                        "applies_to": applies_to,
                        "formalizes": formalizes,
                        "depends_on": depends_on,
                        "used_by": used_by,
                    },
                    "bindings": bind_specs,
                },
            },
        )
        return
    parsed_binds: list[tuple[str, str]] = []
    for spec_ref in bind_specs:
        if ":" not in spec_ref:
            fail_command(ctx, "node.create", f"Invalid --bind '{spec_ref}'. Expected 'path:qualified_name'.")
        rel_path, sym_name = spec_ref.split(":", 1)
        parsed_binds.append((rel_path.strip(), sym_name.strip()))
    eng = get_runtime(ctx).engine()
    try:
        result = eng.create_node(
            kind=effective_kind,
            title=effective_title,
            node_id=node_id or body.get("id"),
            scope=scope or body.get("scope", ""),
            status=effective_status,
            payload=effective_payload,
            policy=pol,
            parent_id=parent or body.get("parent"),
            strict_schema=True,
            linked_ids=[*refines, *constrains, *applies_to, *formalizes, *depends_on, *used_by],
            paths=[place_of(path, symbol) for path, symbol in parsed_binds],
        )
        new_id = result["node"]["id"]
        extra_edges: list[dict[str, object]] = []
        for target_id in refines:
            extra_edges.append(eng.add_edge(source=new_id, target=target_id, edge_type=EdgeType.refines))
        for target_id in constrains:
            extra_edges.append(eng.add_edge(source=new_id, target=target_id, edge_type=EdgeType.constrains))
        for target_id in applies_to:
            extra_edges.append(eng.add_edge(source=new_id, target=target_id, edge_type=EdgeType.applies_to))
        for target_id in formalizes:
            extra_edges.append(eng.add_edge(source=new_id, target=target_id, edge_type=EdgeType.formalizes))
        for target_id in depends_on:
            extra_edges.append(eng.add_edge(source=new_id, target=target_id, edge_type=EdgeType.depends_on))
        for consumer_id in used_by:
            extra_edges.append(eng.add_edge(source=consumer_id, target=new_id, edge_type=EdgeType.depends_on))
        created_bindings: list[dict[str, object]] = []
        waits = result["node"]["status"] == NodeStatus.draft and effective_status == NodeStatus.active
        for rel_path, sym_name in [] if waits else parsed_binds:
            rec = eng.bindings.register_binding(new_id, rel_path, sym_name)
            created_bindings.append(rec.model_dump(mode="json"))
    except ValueError as exc:
        err_code = "INVALID_SCHEMA" if "INVALID_SCHEMA" in str(exc) else "VALIDATION_ERROR"
        fail_command(ctx, "node.create", str(exc), code=2, error_code=err_code)
    if extra_edges:
        result["extra_edges"] = extra_edges
    if created_bindings:
        result["bindings"] = created_bindings
    if waits and parsed_binds:
        result["bind_after_review"] = bind_specs
    result["grounding"] = eng.graph.node_grounding(result["node"]["id"])
    emit_ok(ctx, "node.create", result, warnings=result.pop("warnings"))


def _candidate(body: object) -> Candidate:
    """Read a proposed specification from the same JSON that `spec node create --file` accepts."""
    if not isinstance(body, dict) or not isinstance(body.get("payload"), dict):
        raise ValueError("The JSON file must contain an object with a 'title' and a 'payload'.")
    linked = [body.get("parent"), *(target for name in _LINK_FIELDS for target in body.get(name) or [])]
    return Candidate(
        title=str(body.get("title") or ""),
        payload=body["payload"],
        linked_ids=frozenset(str(target) for target in linked if target),
        paths=frozenset(
            place_of(path, symbol or path)
            for path, _, symbol in (str(ref).partition(":") for ref in body.get("bind") or [])
        ),
    )


@node_app.command("neighbors")
def node_neighbors(
    ctx: typer.Context,
    node_id: str | None = typer.Argument(None, help="A saved specification."),
    file: Path | None = typer.Option(None, "--file", help="JSON file of a specification that is not saved."),
    limit: int | None = typer.Option(None, "--limit", min=1, help="Most matches by text to return."),
) -> None:
    """Return the full text of the specifications close to one, with the reason of each choice."""
    if (node_id is None) == (file is None):
        fail_command(ctx, "node.neighbors", "Give a specification ID or --file, not both.")
    try:
        target = node_id or _candidate(read_json_input(file))
        result = get_runtime(ctx).engine().find_neighbors(target, limit=limit)
    except ValueError as exc:
        fail_command(ctx, "node.neighbors", str(exc))
    emit_ok(ctx, "node.neighbors", result)


def _answers(inline: list[str], file: Path | None) -> list[NeighborAnswer]:
    """Read verdicts as 'S005|distinct|note', or as a JSON list with the same three fields."""
    rows = read_json_input(file) if file else []
    if not isinstance(rows, list):
        raise ValueError("The JSON file must contain a list of answers.")
    for text in inline:
        parts = [part.strip() for part in text.split("|", 2)]
        if len(parts) != 3:
            raise ValueError(f"Write '{text}' as 'ID|verdict|note'.")
        rows.append(dict(zip(("neighbor_id", "verdict", "note"), parts, strict=True)))
    try:
        return [NeighborAnswer.model_validate(row) for row in rows]
    except ValidationError as exc:
        verdicts = ", ".join(NeighborVerdict)
        raise ValueError(f"Each answer needs neighbor_id, verdict ({verdicts}) and note.") from exc


@node_app.command("review")
def node_review(
    ctx: typer.Context,
    node_id: str,
    answers: list[str] = typer.Option(
        [], "--answer", help="'ID|distinct, refines, depends, duplicate or conflict|your own words'. Repeatable."
    ),
    file: Path | None = typer.Option(None, "--file", help="JSON list of {neighbor_id, verdict, note}."),
    discard: bool = typer.Option(False, "--discard", help="Give up the new specification or the held text."),
    todo_id: str | None = TODO_OPTION,
) -> None:
    """Read the neighbors of a specification, or answer all of them to make its text active."""
    decisions = get_runtime(ctx).engine().review_decisions
    try:
        given = _answers(answers, file)
        with approval_links(ctx, "node.review", None, todo_id):
            if discard:
                result = decisions.discard(node_id)
            else:
                result = decisions.answer(node_id, given) if given else decisions.start(node_id)
    except ValueError as exc:
        fail_command(ctx, "node.review", str(exc))
    emit_ok(ctx, "node.review", result, warnings=result.pop("warnings", None))
    if result.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@node_app.command("update")
def node_update(
    ctx: typer.Context,
    node_id: str,
    file: Path | None = typer.Option(None, "--file", help="JSON patch file (or stdin)."),
    patch_json: str | None = typer.Option(None, "--patch", help="Inline JSON patch object."),
    title: str | None = typer.Option(None, "--title", help="New title."),
    scope: str | None = typer.Option(None, "--scope", help="New scope."),
    rationale: str = typer.Option("", "--rationale", help="Explanation shown in approval diff."),
    replace_payload: bool = typer.Option(
        False, "--replace-payload", help="Replace the entire payload instead of merging keys."
    ),
    expected_revision: int | None = typer.Option(
        None, "--expected-revision", help="Optimistic concurrency revision check."
    ),
    task_id: str | None = typer.Option(None, "--task", help="Associated workflow task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview diff, policy, and impact."),
    wait: bool = typer.Option(
        False, "--wait", help="Wait for frontend approval when the change is gated."
    ),
    timeout: float = typer.Option(300.0, "--timeout", help="Wait timeout in seconds."),
) -> None:
    """Update a specification node (gated through frontend approval if protected)."""
    try:
        patch = read_json_input(file, inline_json=patch_json)
    except ValueError as exc:
        fail_command(ctx, "node.update", str(exc))
    if not isinstance(patch, dict):
        fail_command(ctx, "node.update", "Patch input must be a JSON object.")
    if replace_payload:
        if "payload" not in patch:
            patch = {"payload": patch}
        patch["replace_payload"] = True
    if title is not None:
        patch["title"] = title
    if scope is not None:
        patch["scope"] = scope
    if not patch:
        fail_command(
            ctx, "node.update", "Provide a non-empty patch via --patch, --file, stdin, --title, or --scope."
        )
    eng = get_runtime(ctx).engine()
    try:
        with approval_links(ctx, "node.update", revises, todo_id):
            result = eng.update_node(
                node_id,
                patch,
                expected_revision=expected_revision,
                rationale=rationale,
                task_id=task_id,
                dry_run=dry_run,
                strict_schema=True,
            )
    except ValueError as exc:
        if "INVALID_SCHEMA" in str(exc):
            fail_command(ctx, "node.update", str(exc), code=2, error_code="INVALID_SCHEMA")
        fail_command(ctx, "node.update", str(exc), code=1, error_code="VALIDATION_ERROR")

    if wait and result.get("status") == "pending_approval":
        resolved = eng.approvals.wait_for_resolution(
            result["approval_id"], timeout_seconds=timeout
        )
        result["approval"] = resolved.model_dump(mode="json")
        result["status"] = resolved.status.value

    emit_ok(ctx, "node.update", result, warnings=result.get("warnings"))
    if result.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@node_app.command("delete")
def node_delete(
    ctx: typer.Context,
    node_id: str,
    rationale: str = typer.Option("", "--rationale", help="Explanation for deletion."),
    task_id: str | None = typer.Option(None, "--task", help="Associated task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
) -> None:
    """Delete a node (gated through frontend approval if protected or referenced)."""
    try:
        with approval_links(ctx, "node.delete", revises, todo_id):
            result = get_runtime(ctx).engine().delete_node(
                node_id, rationale=rationale, task_id=task_id
            )
    except ValueError as exc:
        fail_command(ctx, "node.delete", str(exc), code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "node.delete", result)
    if result.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@edge_app.command("add")
def edge_add(
    ctx: typer.Context,
    source: str = typer.Option(..., "--from", help="Source node ID."),
    target: str = typer.Option(..., "--to", help="Target node ID."),
    edge_type: EdgeType = typer.Option(..., "--type", help="Relationship type."),
    reason: str = typer.Option("", "--reason", help="Optional rationale."),
) -> None:
    """Add a typed edge between two nodes."""
    try:
        edge = get_runtime(ctx).engine().add_edge(
            source=source, target=target, edge_type=edge_type, reason=reason
        )
    except ValueError as exc:
        fail_command(ctx, "edge.add", str(exc), code=1, error_code="INVALID_EDGE")
    emit_ok(ctx, "edge.add", edge)


@edge_app.command("remove")
def edge_remove(
    ctx: typer.Context,
    edge_id: str,
    rationale: str = typer.Option("", "--rationale", help="Explanation for the removal."),
    task_id: str | None = typer.Option(None, "--task", help="Associated task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
) -> None:
    """Remove an edge (gated through frontend approval if a policy would be relaxed)."""
    try:
        with approval_links(ctx, "edge.remove", revises, todo_id):
            result = get_runtime(ctx).engine().remove_edge(edge_id, rationale=rationale, task_id=task_id)
    except KeyError as exc:
        fail_command(ctx, "edge.remove", str(exc.args[0]), code=1, error_code="NOT_FOUND")
    emit_ok(ctx, "edge.remove", result)
    if result["status"] == "pending_approval":
        raise typer.Exit(code=3)


@edge_app.command("list")
def edge_list(ctx: typer.Context) -> None:
    """List all typed edges."""
    edges = [e.model_dump(mode="json") for e in get_runtime(ctx).engine().list_edges()]
    emit_ok(ctx, "edge.list", {"count": len(edges), "items": edges})


@bindings_app.command("list")
def bindings_list(ctx: typer.Context) -> None:
    """List all registered code bindings and coverage summary."""
    eng = get_runtime(ctx).engine()
    items = [b.model_dump(mode="json") for b in eng.list_bindings()]
    emit_ok(
        ctx,
        "bindings.list",
        {"count": len(items), "items": items, "coverage": eng.bindings.coverage_summary()},
    )


@bindings_app.command("get")
def bindings_get(
    ctx: typer.Context,
    binding_id: str,
    preview: bool = typer.Option(False, "--preview", help="Include bounded read-only source snippet."),
) -> None:
    """Inspect a single code binding, its fingerprints, lock entry, and optional source preview."""
    eng = get_runtime(ctx).engine()
    binding = eng.get_binding(binding_id)
    if binding is None:
        fail_command(
            ctx, "bindings.get", f"Binding '{binding_id}' not found.", code=1, error_code="NOT_FOUND"
        )
    lock_entry = eng.get_lockfile().entries.get(binding.id)
    data: dict[str, object] = {
        "binding": binding.model_dump(mode="json"),
        "verified_lock": lock_entry.model_dump(mode="json") if lock_entry else None,
    }
    if preview:
        data["source_preview"] = eng.bindings.read_binding_preview(binding)
    emit_ok(ctx, "bindings.get", data)


@bindings_app.command("remove")
def bindings_remove(
    ctx: typer.Context,
    binding_id: str,
    reason: str = typer.Option("", "--reason", help="Rationale for removing this binding."),
    task_id: str | None = typer.Option(None, "--task", help="Optional active workflow task ID."),
    revises: str | None = REVISES_OPTION,
    todo_id: str | None = TODO_OPTION,
) -> None:
    """Remove a code binding while enforcing the bound specification's governance policy (S029)."""
    eng = get_runtime(ctx).engine()
    try:
        with approval_links(ctx, "bindings.remove", revises, todo_id):
            res = eng.remove_binding(binding_id, reason=reason, task_id=task_id)
    except KeyError as exc:
        fail_command(ctx, "bindings.remove", str(exc.args[0]), code=1, error_code="NOT_FOUND")
    except PermissionError as exc:
        fail_command(ctx, "bindings.remove", str(exc), code=2, error_code="IMMUTABLE_POLICY")
    emit_ok(ctx, "bindings.remove", res)
    if res.get("status") == "pending_approval":
        raise typer.Exit(code=3)


@formal_app.command("list")
def formal_list(
    ctx: typer.Context,
    kind: str | None = typer.Option(
        None, "--kind", help="Optional filter: formal_model|theorem."
    ),
) -> None:
    """List registered Lean 4 formal models and theorems."""
    try:
        data = get_runtime(ctx).engine().list_formal_artifacts(kind=kind)
    except ValueError as exc:
        fail_command(ctx, "formal.list", str(exc))
    emit_ok(ctx, "formal.list", data)


@formal_app.command("get")
def formal_get(ctx: typer.Context, artifact_id: str) -> None:
    """Inspect a single Lean 4 formal model or theorem artifact."""
    detail = get_runtime(ctx).engine().get_formal_artifact(artifact_id)
    if detail is None:
        fail_command(
            ctx,
            "formal.get",
            f"Formal artifact '{artifact_id}' not found.",
            code=1,
            error_code="NOT_FOUND",
        )
    emit_ok(ctx, "formal.get", detail)


@formal_app.command("neighbors")
def formal_neighbors(
    ctx: typer.Context,
    node_id: str | None = typer.Argument(None, help="A specification or a theorem."),
    file: Path | None = typer.Option(None, "--file", help="JSON file of a specification that is not saved."),
    limit: int | None = typer.Option(None, "--limit", min=1, help="Most declarations to return."),
) -> None:
    """Return the Lean code to read before writing a proof, with the reason of each choice."""
    if (node_id is None) == (file is None):
        fail_command(ctx, "formal.neighbors", "Give a node ID or --file, not both.")
    try:
        target = node_id or _candidate(read_json_input(file))
        result = get_runtime(ctx).engine().find_lean_neighbors(target, limit=limit)
    except ValueError as exc:
        fail_command(ctx, "formal.neighbors", str(exc))
    emit_ok(ctx, "formal.neighbors", result)


@formal_app.command("create")
def formal_create(
    ctx: typer.Context,
    title: str = typer.Option(..., "--title", help="Formal artifact title."),
    kind: str = typer.Option("theorem", "--kind", help="Artifact kind: formal_model|theorem."),
    node_id: str | None = typer.Option(None, "--id", help="Optional explicit ID."),
    path: str = typer.Option("", "--path", help="Relative path to `.lean` file."),
    module: str = typer.Option("", "--module", help="Lean 4 module name."),
    statement: str = typer.Option("", "--statement", help="Formal statement summary."),
    lean_theorem: str = typer.Option(
        "",
        "--lean-theorem",
        help="Full name of the Lean 4 theorem, such as `Shop.Cart.total_nonneg`.",
    ),
    parent: str | None = typer.Option(None, "--parent", help="Optional parent node ID."),
    formalizes: list[str] = typer.Option([], "--formalizes", help="Spec IDs formalized by this artifact."),
    depends_on: list[str] = typer.Option([], "--depends-on", help="Foundational Lean model IDs imported/used."),
    used_by: list[str] = typer.Option([], "--used-by", help="Downstream Lean artifacts that use this model."),
    status: NodeStatus = typer.Option(NodeStatus.active, "--status", help="Status: active|draft."),
) -> None:
    """Create a Lean 4 formal_model or theorem enforcing dual-tree grounding links unless `draft`."""
    if kind not in ("formal_model", "theorem"):
        fail_command(ctx, "formal.create", f"Invalid formal kind '{kind}'. Expected formal_model|theorem.")
    if status == NodeStatus.active and not formalizes and not used_by:
        fail_command(
            ctx,
            "formal.create",
            "Active Lean 4 artifacts require --formalizes <SPEC_ID> or --used-by <FORMAL_ID> (or use --status draft).",
            suggestion="Pass --formalizes S001 or --used-by THM001, or stage with --status draft.",
        )
    eng = get_runtime(ctx).engine()
    try:
        res = eng.create_formal_artifact(
            kind=kind,
            title=title,
            node_id=node_id,
            path=path,
            module=module,
            statement=statement,
            lean_theorem=lean_theorem,
            parent_id=parent,
            formalizes=formalizes,
            depends_on=depends_on,
            used_by=used_by,
            status=status,
        )
    except ValueError as exc:
        fail_command(ctx, "formal.create", str(exc))
    emit_ok(ctx, "formal.create", res)
