"""Specifications Explorer (`/specs`, `/specs/{id}`): SDD v1 structured viewer, hierarchy tree, and traceability."""

from __future__ import annotations

import json
import re
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.components.neighbor_texts import render_neighbor_review
from groundcontrol.dashboard.layout import (
    ShownParts,
    app_shell,
    list_item,
    loaded_data,
    loading_page,
    reload_with,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import NodeKind, NodeStatus
from groundcontrol.ir.spec_schema import SPEC_SCHEMA_VERSION, SPEC_STRICT_KINDS

_RFC2119_HIGHLIGHT_RE = re.compile(
    r"\b(SHALL NOT|MUST NOT|SHOULD NOT|SHALL|MUST|SHOULD|MAY)\b"
)

_EARS_BADGE_CLASSES: dict[str, str] = {
    "ubiquitous": "gc-badge-info",
    "event_driven": "gc-badge-mutable",
    "state_driven": "gc-badge-warning",
    "optional": "gc-badge-neutral",
    "unwanted": "gc-badge-negative",
}

_DBC_LIST_PANELS: tuple[tuple[str, str, str], ...] = (
    ("inputs", "Inputs", "gc-dbc-panel-info"),
    ("outputs", "Outputs", "gc-dbc-panel-success"),
    ("preconditions", "Preconditions", "gc-dbc-panel-info"),
    ("postconditions", "Postconditions", "gc-dbc-panel-success"),
    ("errors", "Error Modes", "gc-dbc-panel-danger"),
    ("alternatives", "Alternatives Considered", "gc-dbc-panel-warning"),
    ("consequences", "Consequences", "gc-dbc-panel-info"),
)

_SCOPE_LIST_PANELS: tuple[tuple[str, str], ...] = (
    ("constraints", "Constraints"),
    ("acceptance_criteria", "Acceptance Criteria"),
    ("assumptions", "Assumptions"),
    ("out_of_scope", "Out of Scope"),
)

_SCALAR_PANELS: tuple[tuple[str, str, str], ...] = (
    ("context", "Context", "gc-dbc-panel-info"),
    ("decision", "Decision", "gc-dbc-panel-success"),
    ("property", "Invariant Property", "gc-dbc-panel-info"),
    ("domain", "Domain", "gc-dbc-panel-info"),
    ("rule", "Constraint Rule", "gc-dbc-panel-warning"),
    ("rationale", "Rationale", "gc-dbc-panel-info"),
)


def _highlight_rfc2119(statement: str) -> str:
    """Bold uppercase RFC 2119 normative keywords for safe sanitized Markdown rendering."""
    return _RFC2119_HIGHLIGHT_RE.sub(r"**\1**", statement)


def _render_sdd_content(payload: dict[str, Any]) -> None:
    """Render structured SDD v1 payload (OpenSpec + EARS + BDD + Design-by-Contract)."""
    intent = str(payload.get("intent", "")).strip()
    if intent:
        with ui.column().classes("gc-sdd-intent-box w-full gap-1"):
            ui.label("Purpose / Intent").classes(
                "text-[11px] font-bold uppercase tracking-wide gc-text-primary"
            )
            ui.label(intent).classes("text-sm font-medium gc-heading")

    # Kind-specific scalar highlights (ADR / Invariant / Constraint)
    present_scalars = [
        (key, label, accent) for key, label, accent in _SCALAR_PANELS if payload.get(key)
    ]
    if present_scalars:
        with ui.element("div").classes("gc-dbc-grid mt-2"):
            for key, label, accent in present_scalars:
                with ui.column().classes(f"gc-dbc-panel {accent} gap-1"):
                    ui.label(label).classes(
                        "text-[11px] font-bold uppercase tracking-wide gc-muted"
                    )
                    ui.label(str(payload[key])).classes("text-xs gc-heading")

    # Design-by-Contract & ADR structured list grid
    present_dbc = [
        (key, label, accent, payload[key])
        for key, label, accent in _DBC_LIST_PANELS
        if payload.get(key)
    ]
    if present_dbc:
        ui.label("Contract & Design Clauses").classes(
            "text-xs font-bold uppercase tracking-wide gc-muted mt-3"
        )
        with ui.element("div").classes("gc-dbc-grid"):
            for _key, label, accent, items in present_dbc:
                with ui.column().classes(f"gc-dbc-panel {accent} gap-1"):
                    ui.label(f"{label} ({len(items)})").classes(
                        "text-[11px] font-bold uppercase tracking-wide gc-muted"
                    )
                    for item in items:
                        ui.label(f"• {item}").classes("text-xs gc-heading")

    # EARS / RFC 2119 Requirements
    reqs = payload.get("requirements") or []
    if reqs:
        ui.label(f"Requirements — EARS & RFC 2119 ({len(reqs)})").classes(
            "text-xs font-bold uppercase tracking-wide gc-muted mt-3"
        )
        with ui.column().classes("w-full gap-2"):
            for req in reqs:
                pattern = str(req.get("pattern", "ubiquitous"))
                badge_cls = _EARS_BADGE_CLASSES.get(pattern, "gc-badge-neutral")
                with ui.column().classes("gc-sdd-req-card w-full gap-1"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.badge(str(req["id"])).classes("text-[10px] font-mono gc-badge-info")
                        ui.badge(pattern.replace("_", " ")).classes(
                            f"text-[10px] font-mono {badge_cls}"
                        )
                    ui.markdown(
                        _highlight_rfc2119(str(req["statement"])),
                        sanitize=True,
                    ).classes("text-xs gc-heading")

    # BDD Given / When / Then Scenarios
    scens = payload.get("scenarios") or []
    if scens:
        ui.label(f"Scenarios — Given / When / Then ({len(scens)})").classes(
            "text-xs font-bold uppercase tracking-wide gc-muted mt-3"
        )
        with ui.column().classes("w-full gap-2"):
            for idx, sc in enumerate(scens, start=1):
                with ui.column().classes("gc-sdd-scenario-card w-full gap-1.5"):
                    ui.label(f"Scenario {idx}: {sc['name']}").classes(
                        "text-xs font-bold gc-heading"
                    )
                    for kw, val, val_cls in (
                        ("GIVEN", sc["given"], "text-xs gc-muted"),
                        ("WHEN", sc["when"], "text-xs gc-heading font-medium"),
                        ("THEN", sc["then"], "text-xs gc-text-success font-medium"),
                    ):
                        with ui.element("div").classes("gc-bdd-row w-full"):
                            ui.badge(kw).props("outline").classes(
                                "text-[10px] font-mono gc-badge-outline justify-center"
                            )
                            ui.label(str(val)).classes(val_cls)
                    for extra in sc.get("and_also") or []:
                        with ui.element("div").classes("gc-bdd-row w-full"):
                            ui.badge("AND").props("outline").classes(
                                "text-[10px] font-mono gc-badge-outline justify-center"
                            )
                            ui.label(str(extra)).classes("text-xs gc-muted")

    # Scope boundaries & notes
    present_scope = [
        (label, payload[key]) for key, label in _SCOPE_LIST_PANELS if payload.get(key)
    ]
    notes = payload.get("notes") if isinstance(payload.get("notes"), dict) else {}
    if present_scope or notes:
        ui.label("Scope Boundaries & Metadata").classes(
            "text-xs font-bold uppercase tracking-wide gc-muted mt-3"
        )
        with ui.element("div").classes("gc-dbc-grid"):
            for label, items in present_scope:
                with ui.column().classes("gc-dbc-panel gap-1"):
                    ui.label(label).classes(
                        "text-[11px] font-bold uppercase tracking-wide gc-muted"
                    )
                    for item in items:
                        ui.label(f"• {item}").classes("text-xs gc-heading")
            if notes:
                with ui.column().classes("gc-dbc-panel gap-1"):
                    ui.label("Notes").classes(
                        "text-[11px] font-bold uppercase tracking-wide gc-muted"
                    )
                    for nkey, nval in notes.items():
                        ui.label(f"{nkey}: {nval}").classes("text-xs font-mono gc-heading")


def _render_spec_detail(
    spec_id: str,
    schema_by_id: dict[str, dict[str, Any]],
    grounding: dict[str, Any],
) -> None:
    eng = get_context().engine()
    detail = eng.get_node_detail(spec_id)
    if detail is None:
        ui.label(f"Specification '{spec_id}' not found.").classes(
            "text-sm gc-text-danger font-semibold"
        )
        return

    node = detail["node"]
    pol = detail["effective_policy"]
    pending = detail["pending_approvals"]
    ginfo = grounding[spec_id]
    schema_info = schema_by_id.get(spec_id)
    payload = node.get("payload", {})
    formal_theorems = [
        e["source"] for e in detail["incoming_edges"] if e["type"] == "formalizes"
    ]

    with ui.column().classes("w-full gap-4"):
        # Pending approval alert banner
        for apr in pending:
            with ui.row().classes("w-full items-center justify-between p-3 gc-alert-warning"):
                ui.label(f"Pending modification proposal: {apr['id']} — {apr['title']}").classes(
                    "text-xs font-semibold gc-heading"
                )
                ui.link("Review diff ->", f"/approvals/{apr['id']}").classes(
                    "text-xs font-bold gc-link"
                )

        # SDD v1 schema violation banner when applicable
        if schema_info is not None and not schema_info["compliant"]:
            with ui.column().classes("w-full p-3 gc-alert-warning gap-1"):
                ui.label(
                    f"SDD v1 Schema Issues ({len(schema_info['issues'])})"
                ).classes("text-xs font-bold gc-heading")
                for issue in schema_info["issues"]:
                    ui.label(f"• {issue}").classes("text-xs font-mono gc-heading")
                ui.label(
                    f"Remediation: run `spec schema --kind {node['kind']}` and update "
                    f"`{node['id']}` with `--replace-payload`."
                ).classes("text-[11px] font-mono gc-muted")

        # Header
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-start justify-between w-full gap-2 flex-wrap"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.badge(node["id"], color="indigo").classes("font-mono text-xs")
                        ui.badge(node["kind"], color="grey").props("outline").classes("text-xs")
                        status_badge(node["status"])
                        status_badge(pol["effective"])
                        status_badge(ginfo["role"])
                        if schema_info is not None:
                            if schema_info["compliant"]:
                                ui.badge("SDD v1 Valid").classes(
                                    "text-[10px] font-mono gc-badge-positive"
                                )
                            else:
                                ui.badge(
                                    f"SDD Issues ({len(schema_info['issues'])})"
                                ).classes("text-[10px] font-mono gc-badge-warning")
                    ui.label(node["title"]).classes("text-xl font-bold gc-heading")
                    for todo_id in get_context().engine().todos.backlinks(node["id"]):
                        ui.link(todo_id, f"/todos/{todo_id}").classes("gc-link")
                    ui.label(
                        f"Scope: {node['scope'] or '-'} • Revision {node['revision']} • "
                        f"Policy declared: {pol['declared']} (source: {pol['source']})"
                    ).classes("text-xs gc-muted font-mono")
                    if "level" in ginfo:
                        count = ginfo["binding_count"]
                        code = f"{count} code {'binding' if count == 1 else 'bindings'} of its own"
                        ui.label(f"Level {ginfo['level']} • {code}").classes("text-xs font-mono")
                        if ginfo["names_code"]:
                            ui.label(
                                f"Advice: it has others below it and names code ({', '.join(ginfo['names_code'])}). "
                                "A higher specification says what must happen."
                            ).classes("text-xs gc-muted")
                    if ginfo["nearest_code_leaves"]:
                        ui.label(
                            f"Grounded via code leaves: {', '.join(ginfo['nearest_code_leaves'])}"
                            + (
                                f" (depth {ginfo['depth_to_leaf']})"
                                if ginfo["depth_to_leaf"]
                                else ""
                            )
                        ).classes("text-xs font-mono gc-text-success")
                    elif not ginfo["grounded"]:
                        ui.label(
                            "Ungrounded active node: bind code symbols or link to a grounded leaf specification (E502/E503)."
                        ).classes("text-xs font-semibold gc-text-danger")
                if formal_theorems:
                    with ui.row().classes("items-center gap-3"):
                        ui.link(
                            f"Lean Proofs ({', '.join(formal_theorems)}) ->", "/lean"
                        ).classes("text-xs font-semibold gc-link")

        # Structured SDD v1 Specification Body (or legacy fallback)
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-center justify-between w-full mb-2 flex-wrap gap-2"):
                ui.label("Specification Content").classes("text-sm font-bold gc-heading")
                if payload.get("spec_schema") == SPEC_SCHEMA_VERSION:
                    reqs_n = len(payload.get("requirements") or [])
                    scens_n = len(payload.get("scenarios") or [])
                    with ui.row().classes("items-center gap-1.5"):
                        ui.badge(f"{reqs_n} EARS reqs").props("outline").classes(
                            "text-[10px] font-mono gc-badge-outline"
                        )
                        ui.badge(f"{scens_n} BDD scenarios").props("outline").classes(
                            "text-[10px] font-mono gc-badge-outline"
                        )
                        ui.badge("SDD v1 (OpenSpec + EARS)").classes(
                            "text-[10px] font-mono gc-badge-info"
                        )
            if not payload:
                ui.label("No structured payload fields recorded.").classes(
                    "text-xs gc-muted italic"
                )
            elif payload.get("spec_schema") == SPEC_SCHEMA_VERSION:
                _render_sdd_content(payload)
            else:
                for key, value in payload.items():
                    ui.label(key.replace("_", " ").title()).classes(
                        "text-xs font-bold uppercase tracking-wide gc-muted mt-2"
                    )
                    if isinstance(value, list):
                        for item in value:
                            ui.label(f"• {item}").classes("text-sm gc-heading pl-2")
                    elif isinstance(value, dict):
                        ui.code(
                            json.dumps(value, indent=2, ensure_ascii=False), language="json"
                        ).classes("w-full text-xs")
                    else:
                        ui.label(str(value)).classes("text-sm gc-heading")

        if detail["neighbor_review"]:
            render_neighbor_review(detail["neighbor_review"])

        # Traceability Tabs
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.tabs().classes("w-full") as tabs:
                t_rel = ui.tab("Relationships")
                t_bind = ui.tab(f"Code Bindings ({len(detail['bindings'])})")
                t_hist = ui.tab(f"Revision History ({len(node.get('history', []))})")
                t_raw = ui.tab("Raw Payload JSON")

            with ui.tab_panels(tabs, value=t_rel).classes("w-full bg-transparent"):
                with ui.tab_panel(t_rel):
                    outgoing = detail["outgoing_edges"]
                    incoming = detail["incoming_edges"]
                    if not outgoing and not incoming:
                        ui.label("No relationships recorded.").classes("text-xs gc-muted italic")
                    else:
                        if outgoing:
                            ui.label("Outgoing").classes(
                                "text-xs font-bold gc-muted uppercase mb-1"
                            )
                            for e in outgoing:
                                with ui.row().classes("items-center gap-2 py-1"):
                                    ui.badge(e["type"], color="indigo").props("outline").classes(
                                        "text-[10px]"
                                    )
                                    ui.link(e["target"], f"/specs/{e['target']}").classes(
                                        "text-xs font-mono font-semibold gc-link"
                                    )
                        if incoming:
                            ui.label("Incoming").classes(
                                "text-xs font-bold gc-muted uppercase mt-2 mb-1"
                            )
                            for e in incoming:
                                with ui.row().classes("items-center gap-2 py-1"):
                                    dest = "/lean" if e["type"] == "formalizes" else f"/specs/{e['source']}"
                                    ui.link(e["source"], dest).classes(
                                        "text-xs font-mono font-semibold gc-link"
                                    )
                                    ui.badge(e["type"], color="teal").props("outline").classes(
                                        "text-[10px]"
                                    )

                with ui.tab_panel(t_bind):
                    if not detail["bindings"]:
                        ui.label("No code bindings attached to this specification.").classes(
                            "text-xs gc-muted italic"
                        )
                    for b in detail["bindings"]:
                        with ui.row().classes(
                            "items-center justify-between w-full py-1.5 gc-row-divider"
                        ):
                            with ui.column().classes("gap-0"):
                                ui.link(b["qualified_name"], f"/bindings/{b['id']}").classes(
                                    "text-xs font-mono font-semibold gc-link"
                                )
                                ui.label(f"{b['path']} ({b['kind']})").classes(
                                    "text-[11px] gc-muted"
                                )
                            status_badge(b["status"])

                with ui.tab_panel(t_hist):
                    history = node.get("history", [])
                    if not history:
                        ui.label("Initial revision (no prior history).").classes(
                            "text-xs gc-muted italic"
                        )
                    for h in reversed(history):
                        with ui.expansion(
                            f"Revision {h['revision']} — {h['timestamp'][:19].replace('T', ' ')} UTC"
                            + (f" (Approval {h['approval_id']})" if h.get("approval_id") else "")
                        ).classes("w-full gc-expansion mb-1"):
                            ui.code(
                                json.dumps(h, indent=2, ensure_ascii=False), language="json"
                            ).classes("w-full text-xs")

                with ui.tab_panel(t_raw):
                    ui.code(
                        json.dumps(payload, indent=2, ensure_ascii=False), language="json"
                    ).classes("w-full text-xs")


def _load_specs() -> dict[str, Any]:
    ctx = get_context()
    eng = ctx.engine()
    policies = eng.graph.effective_policies()
    grounding = ctx.reports.get("grounding")["nodes"]
    return {
        # A node may be created between the two reads.
        "nodes": [node for node in eng.list_nodes() if node.id in policies],
        "policies": policies,
        "grounding": grounding,
        "tree": eng.graph.build_hierarchy_tree(policies=policies, grounding=grounding),
        "schema": eng.sdd_schema_report(),
    }


def _specs_view(selected_id: str | None = None) -> None:
    ctx = get_context()
    state = {
        "kind": "all",
        "status": "all",
        "policy": "all",
        "grounding": "all",
        "schema": "all",
        "search": "",
        "selected": selected_id,
    }

    with app_shell("/specs", "Specifications Explorer") as live:
        with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Specifications Explorer").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "Browse SDD v1 specifications (OpenSpec + EARS + BDD + Design-by-Contract), "
                    "effective policies, code bindings, Lean proofs, and revision history."
                ).classes("text-xs gc-muted")
            sdd_summary_row = ui.row().classes("items-center gap-2")

        with ui.row().classes("w-full items-center gap-2 flex-wrap"):
            search_in = ui.input(placeholder="Filter by ID, title, or scope...").props(
                "dense outlined clearable"
            ).classes("w-60 text-xs")
            kind_sel = ui.select(
                {"all": "All kinds"} | {k.value: k.value for k in NodeKind}, value="all"
            ).props("dense outlined").classes("w-36 text-xs")
            status_sel = ui.select(
                {"all": "All statuses"} | {s.value: s.value for s in NodeStatus}, value="all"
            ).props("dense outlined").classes("w-36 text-xs")
            pol_sel = ui.select(
                {
                    "all": "All policies",
                    "approval_required": "approval_required",
                    "immutable": "immutable",
                    "mutable": "mutable",
                },
                value="all",
            ).props("dense outlined").classes("w-40 text-xs")
            ground_sel = ui.select(
                {
                    "all": "All grounding",
                    "trunk": "trunk",
                    "branch": "branch",
                    "leaf": "leaf",
                    "spec_grounded": "spec_grounded",
                    "supporting": "supporting",
                    "ungrounded": "ungrounded",
                },
                value="all",
            ).props("dense outlined").classes("w-40 text-xs")
            schema_sel = ui.select(
                {
                    "all": "All schemas",
                    "compliant": "SDD v1 Valid",
                    "non_compliant": "Needs SDD Fix",
                },
                value="all",
            ).props("dense outlined").classes("w-40 text-xs")

        with ui.element("div").classes("gc-split-view"):
            left_col = ui.column().classes("w-80 shrink-0 gap-2 gc-master-pane")
            right_col = ui.column().classes("flex-1 min-w-0")

        nodes = []
        policies = {}
        grounding_map = {}
        schema_by_id = {}
        tree_nodes = []
        expanded = None
        tree_el = None

        shown = ShownParts()

        def show_detail(target_id):
            eng = ctx.engine()
            data = target_id and (
                eng.get_node_detail(target_id),
                schema_by_id.get(target_id),
                grounding_map.get(target_id),
                eng.todos.backlinks(target_id),
            )
            if not shown.changed("detail", (target_id, data)):
                return
            right_col.clear()
            with right_col:
                if target_id:
                    _render_spec_detail(target_id, schema_by_id, grounding_map)
                else:
                    with ui.card().classes("gc-card p-8 w-full text-center"):
                        ui.label("Select a specification node to inspect details.").classes(
                            "text-sm gc-muted"
                        )

        def select_node(event):
            # Leave the tree mounted so both scroll position and unrelated branches survive.
            if event.value:
                state["selected"] = event.value
                show_detail(event.value)
            else:
                event.sender.select(state["selected"])

        def show(data: dict[str, Any]) -> None:
            nonlocal nodes, policies, grounding_map, schema_by_id, tree_nodes
            nodes, policies, tree_nodes = data["nodes"], data["policies"], data["tree"]
            grounding_map, schema_report = data["grounding"], data["schema"]
            schema_by_id = schema_report["by_id"]

            sdd_summary_row.clear()
            with sdd_summary_row:
                ok_cls = (
                    "gc-badge-positive"
                    if not schema_report["non_compliant"]
                    else "gc-badge-warning"
                )
                ui.badge(
                    f"SDD v1: {schema_report['compliant_specs']}/{schema_report['total_specs']} "
                    f"({schema_report['compliance_pct']}%)"
                ).classes(f"text-xs font-mono {ok_cls}")

            redraw()

        def redraw(sel_id: str | None = None) -> None:
            nonlocal expanded, tree_el
            if sel_id is not None:
                state["selected"] = sel_id
            filtered = []
            q = (state["search"] or "").lower().strip()
            for n in nodes:
                pol = policies[n.id]
                grole = grounding_map.get(n.id, {}).get("role", "unknown")
                sinfo = schema_by_id.get(n.id)
                if state["kind"] != "all" and n.kind.value != state["kind"]:
                    continue
                if state["status"] != "all" and n.status.value != state["status"]:
                    continue
                if state["policy"] != "all" and pol.effective.value != state["policy"]:
                    continue
                if state["grounding"] != "all" and grole != state["grounding"]:
                    continue
                if state["schema"] == "compliant" and (sinfo is None or not sinfo["compliant"]):
                    continue
                if state["schema"] == "non_compliant" and (sinfo is None or sinfo["compliant"]):
                    continue
                if (
                    q
                    and q not in n.id.lower()
                    and q not in n.title.lower()
                    and q not in n.scope.lower()
                ):
                    continue
                filtered.append((n, pol, grole, sinfo))

            has_filters = not (
                state["kind"] == "all"
                and state["status"] == "all"
                and state["policy"] == "all"
                and state["grounding"] == "all"
                and state["schema"] == "all"
                and not q
            )
            filtered_ids = {n.id for n, _, _, _ in filtered}
            if has_filters and filtered and state["selected"] not in filtered_ids:
                state["selected"] = filtered[0][0].id

            target = state["selected"] or (filtered[0][0].id if filtered else None)
            show_detail(None if has_filters and not filtered else target)
            rows = (filtered, state["selected"]) if has_filters else tree_nodes
            if not shown.changed("list", (has_filters, rows)):
                return
            if tree_el is not None:
                expanded = set(tree_el.props["expanded"])
                tree_el = None
            left_col.clear()
            with left_col:
                if not has_filters:
                    if tree_nodes:
                        with ui.card().classes("gc-card p-2 w-full"):
                            if expanded is None:
                                expanded = {r["id"] for r in tree_nodes}
                            selected = state["selected"]
                            if selected:
                                expanded.update(ctx.engine().graph.ancestors(selected))
                            header_row = ui.row().classes(
                                "items-center justify-between w-full px-2 pt-1"
                            )
                            tree_el = ui.tree(
                                tree_nodes,
                                node_key="id",
                                label_key="label",
                                on_select=select_node,
                            ).props("dense no-transition").expand(list(expanded)).select(selected).classes("text-xs w-full gc-spec-tree")
                            with header_row:
                                ui.label("Hierarchy Tree").classes(
                                    "text-[11px] font-bold uppercase gc-muted"
                                )
                                with ui.row().classes("items-center gap-1"):
                                    action_button(ActionKind.expand, tree_el.expand)
                                    action_button(ActionKind.collapse, tree_el.collapse)
                    else:
                        ui.label("No specifications created yet.").classes(
                            "text-xs gc-muted italic p-3"
                        )
                else:
                    if not filtered:
                        ui.label("No matching specifications.").classes(
                            "text-xs gc-muted italic p-3"
                        )
                    for n, pol, grole, sinfo in filtered:
                        with list_item(n.id, redraw, selected=n.id == state["selected"]):
                            with ui.row().classes("items-center justify-between w-full gap-1"):
                                ui.label(n.id).classes("text-xs font-mono font-bold gc-text-primary")
                                with ui.row().classes("gap-1 flex-wrap"):
                                    if (
                                        n.kind in SPEC_STRICT_KINDS or n.kind == NodeKind.decision
                                    ) and sinfo is not None:
                                        ui.badge(
                                            "SDD" if sinfo["compliant"] else "SDD!"
                                        ).classes(
                                            "text-[10px] font-mono "
                                            + (
                                                "gc-badge-positive"
                                                if sinfo["compliant"]
                                                else "gc-badge-warning"
                                            )
                                        )
                                    status_badge(grole)
                                    status_badge(pol.effective.value)
                            ui.label(n.title).classes("text-xs font-medium gc-heading")
                            if n.payload.get("spec_schema") == SPEC_SCHEMA_VERSION:
                                req_c = len(n.payload.get("requirements") or [])
                                sc_c = len(n.payload.get("scenarios") or [])
                                ui.label(f"{req_c} reqs • {sc_c} scenarios").classes(
                                    "text-[10px] font-mono gc-muted"
                                )

        search_in.on_value_change(
            lambda e: (state.__setitem__("search", e.value or ""), redraw())
        )
        kind_sel.on_value_change(lambda e: (state.__setitem__("kind", e.value), redraw()))
        status_sel.on_value_change(lambda e: (state.__setitem__("status", e.value), redraw()))
        pol_sel.on_value_change(lambda e: (state.__setitem__("policy", e.value), redraw()))
        ground_sel.on_value_change(lambda e: (state.__setitem__("grounding", e.value), redraw()))
        schema_sel.on_value_change(lambda e: (state.__setitem__("schema", e.value), redraw()))
        show(loaded_data())
        live.on_change(reload_with(_load_specs, show))


def register_specifications_pages() -> None:
    @ui.page("/specs")
    @loading_page(load=_load_specs)
    def specs_list_page() -> None:
        _specs_view(None)

    @ui.page("/specs/{spec_id}")
    @loading_page(load=lambda spec_id: _load_specs())
    def spec_detail_page(spec_id: str) -> None:
        _specs_view(spec_id)
