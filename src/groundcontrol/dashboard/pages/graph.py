"""Knowledge Graph Explorer (`/graph`): interactive ECharts graph + Impact Analysis mode."""

from __future__ import annotations

import html
import json
from collections.abc import Callable
from typing import Any

from nicegui import ui
from nicegui.events import EChartPointClickEventArguments

from groundcontrol.dashboard.layout import app_shell, loading_page, status_badge
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import EdgeType, NodeKind, PolicyMode

KIND_COLORS: dict[str, str] = {
    "project": "#1e293b",
    "domain": "#4f46e5",
    "module": "#0284c7",
    "component": "#0891b2",
    "contract": "#7c3aed",
    "invariant": "#dc2626",
    "requirement": "#ea580c",
    "spec": "#2563eb",
    "decision": "#0d9488",
    "formal_model": "#9333ea",
    "theorem": "#c026d3",
    "test": "#16a34a",
}


def _format_graph_node_label(node_id: str, title: str, *, max_len: int = 28) -> str:
    """Build a concise, human-readable two-line node label (`Title\\n(ID)`) for the graph canvas."""
    cleaned = " ".join(title.split())
    if len(cleaned) <= max_len:
        short = cleaned
    else:
        cut = cleaned[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-")
        short = f"{cut or cleaned[:max_len]}…"
    return f"{short}\n({node_id})"


def _format_node_ref(node_id: str, node_titles: dict[str, str]) -> str:
    """Format a descriptive node reference (`Title (ID)`) for inspector relationship buttons."""
    title = node_titles.get(node_id, "").strip()
    return f"{title} ({node_id})" if title else node_id


def _render_payload_knowledge(payload: dict[str, Any]) -> None:
    """Render structured specification payload fields inside the node inspector."""
    if not payload:
        ui.label("No structured knowledge payload recorded.").classes("text-xs gc-muted italic")
        return

    for key, value in payload.items():
        ui.label(key.replace("_", " ").title()).classes(
            "text-[11px] font-bold uppercase tracking-wide gc-muted mt-2"
        )
        if isinstance(value, list):
            for item in value:
                text = (
                    json.dumps(item, ensure_ascii=False)
                    if isinstance(item, (dict, list))
                    else str(item)
                )
                ui.label(f"• {text}").classes("text-xs gc-heading pl-2 whitespace-pre-wrap")
        elif isinstance(value, dict):
            ui.code(json.dumps(value, indent=2, ensure_ascii=False), language="json").classes(
                "w-full text-xs"
            )
        else:
            ui.label(str(value)).classes("text-xs gc-heading whitespace-pre-wrap")


def _render_node_inspector_content(
    detail: dict[str, Any],
    node_titles: dict[str, str],
    grounding_info: dict[str, Any],
    on_select_node: Callable[[str], None],
    on_run_impact: Callable[[str], None],
) -> None:
    """Render full node knowledge: metadata, payload, relationships, bindings, and actions."""
    node = detail["node"]
    pol = detail["effective_policy"]
    pending = detail["pending_approvals"]
    outgoing = detail["outgoing_edges"]
    incoming = detail["incoming_edges"]
    bindings = detail["bindings"]

    for apr in pending:
        with ui.row().classes("w-full items-center justify-between p-2 mb-2 gc-alert-warning"):
            ui.label(f"Pending proposal: {apr['id']} — {apr['title']}").classes(
                "text-xs font-semibold gc-heading"
            )
            ui.link("Review ->", f"/approvals/{apr['id']}").classes("text-xs font-bold gc-link")

    with ui.row().classes("items-center gap-1.5 flex-wrap mb-1"):
        ui.badge(node["id"], color="indigo").classes("font-mono text-xs")
        ui.badge(node["kind"], color="grey").props("outline").classes("text-xs")
        status_badge(node["status"])
        status_badge(pol["effective"])
        status_badge(grounding_info.get("role", "unknown"))

    ui.label(node["title"]).classes("text-base font-bold gc-heading")
    ui.label(
        f"Scope: {node['scope'] or '-'} • Rev: {node['revision']} • "
        f"Policy: {pol['declared']} ({pol['source']})"
    ).classes("text-[11px] gc-muted font-mono mb-1")
    if grounding_info.get("nearest_code_leaves"):
        ui.label(f"Code leaves: {', '.join(grounding_info['nearest_code_leaves'])}").classes(
            "text-[11px] font-mono gc-text-success mb-1"
        )
    elif grounding_info.get("used_by"):
        ui.label(f"Used by Lean: {', '.join(grounding_info['used_by'])}").classes(
            "text-[11px] font-mono gc-text-primary mb-1"
        )
    elif not grounding_info.get("grounded", True):
        ui.label("Ungrounded node: missing link to code leaves or grounded spec.").classes(
            "text-[11px] font-semibold gc-text-danger mb-1"
        )

    with ui.row().classes("gap-2 mt-1"):
        ui.button(
            "Open Spec",
            on_click=lambda nid=node["id"]: ui.navigate.to(f"/specs/{nid}"),
        ).props("dense outline no-caps size=sm color=indigo")
        ui.button(
            "Run Impact",
            on_click=lambda nid=node["id"]: on_run_impact(nid),
        ).props("dense unelevated no-caps size=sm color=amber")

    ui.separator().classes("my-3")
    ui.label("Node Knowledge").classes("text-xs font-bold uppercase tracking-wide gc-heading")
    _render_payload_knowledge(node.get("payload", {}))

    if outgoing or incoming:
        ui.separator().classes("my-3")
        ui.label(f"Relationships ({len(outgoing) + len(incoming)})").classes(
            "text-xs font-bold uppercase tracking-wide gc-heading mb-1"
        )
        if outgoing:
            ui.label("Outgoing").classes("text-[11px] font-bold uppercase gc-muted")
            for edge in outgoing:
                with ui.row().classes("items-center gap-1.5 py-0.5 flex-wrap"):
                    ui.badge(edge["type"], color="indigo").props("outline").classes("text-[10px]")
                    ui.button(
                        _format_node_ref(edge["target"], node_titles),
                        on_click=lambda tid=edge["target"]: on_select_node(tid),
                    ).props("flat dense no-caps size=xs").classes(
                        "font-semibold gc-link px-1 text-left"
                    )
                    if edge.get("reason"):
                        ui.label(f"— {edge['reason']}").classes("text-[11px] gc-muted")
        if incoming:
            ui.label("Incoming").classes("text-[11px] font-bold uppercase gc-muted mt-1")
            for edge in incoming:
                with ui.row().classes("items-center gap-1.5 py-0.5 flex-wrap"):
                    ui.button(
                        _format_node_ref(edge["source"], node_titles),
                        on_click=lambda sid=edge["source"]: on_select_node(sid),
                    ).props("flat dense no-caps size=xs").classes(
                        "font-semibold gc-link px-1 text-left"
                    )
                    ui.badge(edge["type"], color="teal").props("outline").classes("text-[10px]")
                    if edge.get("reason"):
                        ui.label(f"— {edge['reason']}").classes("text-[11px] gc-muted")

    if bindings:
        ui.separator().classes("my-3")
        ui.label(f"Code Bindings ({len(bindings)})").classes(
            "text-xs font-bold uppercase tracking-wide gc-heading mb-1"
        )
        for binding in bindings:
            with ui.row().classes("items-center justify-between w-full py-1 gc-row-divider gap-2"):
                ui.link(binding["qualified_name"], f"/bindings/{binding['id']}").classes(
                    "text-xs font-mono font-semibold gc-link break-all"
                )
                status_badge(binding["status"])


def register_graph_page() -> None:
    @ui.page("/graph")
    @loading_page
    def graph_page(impact: str | None = None) -> None:
        ctx = get_context()
        prefs = ctx.engine().get_ui_preferences()
        state: dict[str, object] = {
            "kind_filter": "all",
            "edge_filter": "all",
            "impact_root": impact or "",
            "depth": prefs.graph_depth,
            "layout": prefs.graph_layout,
            "show_formal": True,
            "highlight_ungrounded": False,
            "selected": impact or "",
            "impact_data": None,
        }

        with app_shell("/graph", "Knowledge Graph Explorer") as live:
            with ui.row().classes("items-center justify-between w-full"):
                with ui.column().classes("gap-0"):
                    ui.label("Knowledge Graph Explorer").classes("text-2xl font-bold gc-heading")
                    ui.label(
                        "Focus shows direct neighbors. Click a node to inspect it, drag to pan and scroll to zoom."
                    ).classes("text-xs gc-muted")
                ui.link("Export diagrams ->", "/docs").classes("text-xs font-semibold gc-link")

            with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                search = (
                    ui.input(placeholder="Find by ID or title", value=impact or "")
                    .props("dense outlined clearable")
                    .classes("w-64")
                )
                ui.button("Focus", icon="center_focus_strong", on_click=lambda: find_node()).props(
                    "no-caps"
                )
                ui.button("Full graph", on_click=lambda: change_scope(full=True)).props(
                    "outline no-caps"
                )
                ui.button("Reset view", on_click=lambda: change_scope()).props("flat no-caps")
                feedback = ui.label().classes("text-xs gc-text-warning").props("role=status")

            with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                kind_sel = (
                    ui.select(
                        {"all": "All node kinds"} | {k.value: k.value for k in NodeKind},
                        value="all",
                    )
                    .props("dense outlined")
                    .classes("w-44 text-xs")
                )
                edge_sel = (
                    ui.select(
                        {"all": "All edge types"} | {e.value: e.value for e in EdgeType},
                        value="all",
                    )
                    .props("dense outlined")
                    .classes("w-44 text-xs")
                )
                layout_sel = (
                    ui.select(
                        {"force": "Force Network", "tree": "Group by role"},
                        value=prefs.graph_layout,
                    )
                    .props("dense outlined")
                    .classes("w-44 text-xs")
                )
                formal_sw = (
                    ui.switch("Dual Lean Layer", value=True).props("dense").classes("text-xs")
                )
                formal_sw.tooltip("Include Lean models and theorems in the current view.")
                ungrounded_sw = (
                    ui.switch("Highlight Ungrounded", value=False).props("dense").classes("text-xs")
                )

                ungrounded_sw.tooltip(
                    "Mark nodes without a path to code in red with a yellow outline."
                )

            with ui.element("div").classes("gc-split-view"):
                chart_card = ui.card().classes("gc-card p-3 flex-1 min-w-0")
                inspector_card = ui.card().classes(
                    "gc-card p-4 w-[26rem] max-w-full shrink-0 max-h-[620px] overflow-y-auto"
                )

            eng = ctx.engine()
            all_nodes, all_edges = [], []
            policies, grounding_map, node_titles = {}, {}, {}
            focus = ""
            full_graph = False
            resetting = False

            def refresh():
                nonlocal all_nodes, all_edges, policies, grounding_map, node_titles
                all_nodes = eng.list_nodes()
                all_edges = eng.list_edges()
                policies = eng.graph.effective_policies()
                grounding_map = eng.graph.compute_grounding_report()["nodes"]
                node_titles = {n.id: n.title for n in all_nodes}
                state["impact_data"] = None
                redraw()

            def change_scope(nid="", *, full=False, analyze=False):
                nonlocal focus, full_graph, resetting
                focus, full_graph = nid, full
                state.update(selected=nid, impact_root=nid if analyze else "", impact_data=None)
                feedback.set_text("")
                search.set_value(nid)
                resetting = True
                kind_sel.set_value("all")
                edge_sel.set_value("all")
                formal_sw.set_value(True)
                ungrounded_sw.set_value(False)
                resetting = False
                redraw()

            def find_node():
                query = (search.value or "").strip().casefold()
                matches = [key for key in node_titles if key.casefold() == query]
                if not matches and query:
                    matches = [
                        key for key, title in node_titles.items() if query in title.casefold()
                    ]
                if len(matches) == 1:
                    change_scope(matches[0])
                else:
                    feedback.set_text(
                        "Several matches. Use an ID." if matches else "No matching node."
                    )

            def redraw() -> None:
                if resetting:
                    return
                impact_root = str(state["impact_root"])
                if impact_root in node_titles and state["impact_data"] is None:
                    state["impact_data"] = eng.graph.impact_analysis(
                        impact_root, depth=int(state["depth"])
                    )
                impact_data = state["impact_data"]
                impact_set = (
                    {impact_root, *impact_data["direct"], *impact_data["transitive"]}
                    if impact_data
                    else set()
                )
                formal_kinds = {NodeKind.formal_model, NodeKind.theorem}
                nodes = [
                    n
                    for n in all_nodes
                    if (state["kind_filter"] == "all" or n.kind.value == state["kind_filter"])
                    and (bool(state["show_formal"]) or n.kind not in formal_kinds)
                ]
                node_ids = {n.id for n in nodes}
                edges = [
                    e
                    for e in all_edges
                    if e.source in node_ids
                    and e.target in node_ids
                    and (state["edge_filter"] == "all" or e.type.value == state["edge_filter"])
                ]

                scope = "Full graph" if full_graph else "Overview"
                if impact_set:
                    scope = f"Impact from {impact_root}"
                    node_ids &= impact_set
                elif focus:
                    scope = f"{focus} and direct neighbors"
                    node_ids &= {focus} | {
                        v
                        for e in edges
                        if focus in (e.source, e.target)
                        for v in (e.source, e.target)
                    }
                elif state["edge_filter"] != "all" or state["kind_filter"] != "all":
                    scope = "Filtered graph"
                elif not full_graph and len(nodes) > 16:
                    root = next((n.id for n in nodes if n.kind == NodeKind.project), nodes[0].id)
                    children = [
                        e.target for e in edges if e.source == root and e.type == EdgeType.parent_of
                    ]
                    node_ids = {root, *(children or [n.id for n in nodes[1:]])[:15]}
                edges = [e for e in edges if e.source in node_ids and e.target in node_ids]
                if state["edge_filter"] != "all":
                    node_ids = {v for e in edges for v in (e.source, e.target)}
                nodes = [n for n in nodes if n.id in node_ids]
                tier_buckets: dict[int, list[str]] = {}
                for n in nodes:
                    grole = grounding_map.get(n.id, {}).get("role", "branch")
                    tier = (
                        0
                        if grole == "trunk"
                        else 1
                        if grole == "branch"
                        else 2
                        if grole == "leaf"
                        else 3
                        if grole in ("spec_grounded", "supporting")
                        else 4
                    )
                    tier_buckets.setdefault(tier, []).append(n.id)
                tree_coords: dict[str, tuple[float, float]] = {}
                for tier, ids_in_tier in tier_buckets.items():
                    for idx_in_tier, nid in enumerate(ids_in_tier):
                        tree_coords[nid] = (float(idx_in_tier * 170), float(tier * 150))

                chart_nodes = []
                is_dark = eng.get_ui_preferences().dark_mode
                is_tree_layout = state["layout"] == "tree"
                highlight_ungrounded = bool(state["highlight_ungrounded"])
                label_color = "#f1f5f9" if is_dark else "#0f172a"
                for n in nodes:
                    pol = policies[n.id]
                    gmeta = grounding_map.get(n.id, {})
                    color = KIND_COLORS.get(n.kind.value, "#475569")
                    size = 30 if n.kind in (NodeKind.project, NodeKind.domain) else 22
                    border_w = (
                        3
                        if pol.effective in (PolicyMode.approval_required, PolicyMode.immutable)
                        else 1
                    )
                    border_c = "#f97316" if border_w == 3 else "#ffffff"
                    if highlight_ungrounded and not gmeta.get("grounded", True):
                        color, border_c, border_w, size = "#dc2626", "#facc15", 4, 34
                    elif impact_set:
                        if n.id == state["impact_root"]:
                            color, size = "#dc2626", 36
                        else:
                            color = "#f59e0b"
                    node_entry: dict[str, Any] = {
                        "id": n.id,
                        "name": n.id,
                        "value": n.title,
                        "symbolSize": size,
                        "itemStyle": {
                            "color": color,
                            "borderColor": border_c,
                            "borderWidth": border_w,
                        },
                        "label": {
                            "show": True,
                            "position": "bottom",
                            "distance": 6,
                            "formatter": n.id
                            if len(nodes) > 16
                            else _format_graph_node_label(n.id, n.title),
                            "color": label_color,
                            "fontSize": 11,
                            "lineHeight": 14,
                        },
                        "tooltip": {
                            "formatter": (
                                f"<b>{html.escape(n.title)}</b><br/>"
                                f"{html.escape(n.id)} • {html.escape(n.kind.value)} • "
                                f"{html.escape(str(gmeta.get('role', 'unknown')))}"
                            )
                        },
                    }
                    if is_tree_layout:
                        cx, cy = tree_coords[n.id]
                        node_entry["x"] = cx
                        node_entry["y"] = cy
                    chart_nodes.append(node_entry)

                chart_links = [
                    {
                        "source": e.source,
                        "target": e.target,
                        "value": e.type.value,
                        "lineStyle": {"curveness": 0.12},
                        "tooltip": {
                            "formatter": (
                                f"{html.escape(_format_node_ref(e.source, node_titles))} → "
                                f"{html.escape(_format_node_ref(e.target, node_titles))}<br/>"
                                f"<b>{html.escape(e.type.value)}</b>"
                            )
                        },
                    }
                    for e in edges
                ]

                chart_card.clear()
                with chart_card:
                    if not chart_nodes:
                        ui.label(
                            "No nodes available to display. Try Reset view or Full graph."
                        ).classes("text-sm gc-muted p-8")
                    else:
                        ui.label(
                            f"Showing {len(chart_nodes)} nodes and {len(chart_links)} edges | {scope}"
                        ).classes("text-xs gc-muted mb-2")

                        def handle_point_click(e: EChartPointClickEventArguments) -> None:
                            if e.data_type == "node" and e.name:
                                state["selected"] = str(e.name)
                                redraw_inspector()

                        ui.echart(
                            {
                                "tooltip": {
                                    "trigger": "item",
                                },
                                "series": [
                                    {
                                        "name": "Knowledge Graph",
                                        "type": "graph",
                                        "layout": "none" if is_tree_layout else "force",
                                        "roam": True,
                                        "labelLayout": {"hideOverlap": True},
                                        "emphasis": {"focus": "adjacency"},
                                        "draggable": not is_tree_layout,
                                        "edgeSymbol": ["circle", "arrow"],
                                        "edgeSymbolSize": [3, 8],
                                        "force": {
                                            "layoutAnimation": False,
                                            "repulsion": 420,
                                            "edgeLength": [110, 180],
                                        },
                                        "data": chart_nodes,
                                        "links": chart_links,
                                    }
                                ],
                            },
                            on_point_click=handle_point_click,
                        ).classes("w-full h-[540px]")

                redraw_inspector()

            def redraw_inspector() -> None:
                eng = ctx.engine()
                impact_data = state["impact_data"]
                inspector_card.clear()
                with inspector_card:
                    ui.label("Node Inspector").classes("text-sm font-bold gc-heading mb-2")
                    depth_num = ui.number("Impact depth", value=state["depth"], min=1, max=8).props(
                        "dense outlined"
                    )
                    depth_num.on_value_change(on_depth_change)
                    ui.label("Impact analysis follows links up to this many steps.").classes(
                        "text-xs gc-muted"
                    )
                    sel = str(state["selected"] or "")
                    detail = eng.get_node_detail(sel) if sel else None
                    if detail is None:
                        ui.label(
                            "Select a node or focus by ID or title to inspect its connections."
                        ).classes("text-xs gc-muted italic")
                    else:
                        ginfo = grounding_map.get(sel, {})
                        ui.button("Focus here", on_click=lambda: change_scope(sel)).props(
                            "outline no-caps"
                        )
                        _render_node_inspector_content(
                            detail,
                            node_titles,
                            ginfo,
                            on_select_node=lambda nid: (
                                state.__setitem__("selected", nid),
                                redraw_inspector(),
                            ),
                            on_run_impact=lambda nid: change_scope(nid, analyze=True),
                        )

                    if isinstance(impact_data, dict):
                        ui.separator().classes("my-3")
                        ui.label(f"Impact Summary ({impact_data['root']})").classes(
                            "text-xs font-bold uppercase gc-text-warning"
                        )
                        ui.label(
                            f"Direct ({len(impact_data['direct'])}): {', '.join(impact_data['direct']) or 'None'}"
                        ).classes("text-xs font-mono gc-heading mt-1")
                        ui.label(
                            f"Transitive ({len(impact_data['transitive'])}): {', '.join(impact_data['transitive']) or 'None'}"
                        ).classes("text-xs font-mono gc-muted mt-1")
                        ui.label(
                            f"Protected: {', '.join(impact_data['protected']) or 'None'}"
                        ).classes("text-xs font-mono gc-text-danger mt-1")

            def on_depth_change(e: object) -> None:
                val = max(1, min(8, int(getattr(e, "value", None) or 3)))
                state["depth"] = val
                state["impact_data"] = None
                ctx.engine().update_ui_preferences(graph_depth=val)
                redraw()

            def on_layout_change(e: object) -> None:
                val = "tree" if getattr(e, "value", "force") == "tree" else "force"
                state["layout"] = val
                ctx.engine().update_ui_preferences(graph_layout=val)
                redraw()

            kind_sel.on_value_change(
                lambda e: (state.__setitem__("kind_filter", e.value), redraw())
            )
            edge_sel.on_value_change(
                lambda e: (state.__setitem__("edge_filter", e.value), redraw())
            )
            search.on("keydown.enter", find_node)
            layout_sel.on_value_change(on_layout_change)
            formal_sw.on_value_change(
                lambda e: (state.__setitem__("show_formal", bool(e.value)), redraw())
            )
            ungrounded_sw.on_value_change(
                lambda e: (state.__setitem__("highlight_ungrounded", bool(e.value)), redraw())
            )
            refresh()
            live.on_change(refresh)
