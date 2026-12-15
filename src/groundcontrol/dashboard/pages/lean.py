"""Lean & Formal Explorer (`/lean`, `/lean/{id}`): module tree, live source, traceability, guarantees."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from nicegui import ui

from groundcontrol.dashboard.layout import app_shell, loading_page, status_badge
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import NodeKind, SpecNode


def _module_group_key(node: SpecNode) -> str:
    return (
        str(node.payload.get("module", "")).strip()
        or str(node.payload.get("path", "")).strip()
        or "Standalone Formal Artifacts"
    )


def _render_formal_item(
    node: SpecNode,
    *,
    is_selected: bool,
    grole: str,
    on_select: Any,
) -> None:
    cls = "w-full p-2.5 cursor-pointer " + ("gc-list-item-active" if is_selected else "gc-list-item")
    with ui.column().classes(cls).on("click", lambda _, nid=node.id: on_select(nid)):
        with ui.row().classes("items-center justify-between w-full gap-1"):
            ui.label(node.id).classes("text-xs font-mono font-bold gc-text-primary")
            with ui.row().classes("gap-1 items-center"):
                status_badge(grole)
                ui.badge(
                    "model" if node.kind == NodeKind.formal_model else "theorem",
                    color="purple",
                ).props("outline").classes("text-[10px]")
        ui.label(node.title).classes("text-xs font-semibold gc-heading mt-0.5 leading-snug")


def _render_formal_detail(detail: dict[str, Any], *, on_select: Any) -> None:
    node = detail["node"]
    payload = node.get("payload", {})
    gmeta = detail.get("grounding", {})
    line_start = detail.get("lean_source_line_start")
    line_end = detail.get("lean_source_line_end")
    line_label = f" • Lines L{line_start}–L{line_end}" if line_start and line_end else ""

    with ui.column().classes("w-full gap-4"):
        # 1. Header Card
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-start justify-between w-full gap-2 flex-wrap"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.badge(node["id"], color="purple").classes("font-mono text-xs")
                        ui.badge(node["kind"], color="grey").props("outline").classes("text-xs")
                        status_badge(gmeta.get("role", "ungrounded"))
                    ui.label(node["title"]).classes("text-xl font-bold gc-heading")
                    file_path = payload.get("path") or "-"
                    mod_name = payload.get("module") or "-"
                    ui.label(f"File: {file_path} • Module: {mod_name}{line_label}").classes(
                        "text-xs font-mono gc-muted"
                    )
                ui.link("Impact Graph ->", f"/graph?impact={node['id']}").classes(
                    "text-xs font-semibold gc-link"
                )

        # 2. Plain-English Explanation ("What This Proves")
        with ui.card().classes("gc-card p-4 w-full"):
            ui.label("What This Proves").classes("text-sm font-bold gc-heading mb-1")
            intent = str(payload.get("intent", "")).strip()
            docstring = str(detail.get("lean_docstring", "")).strip()
            if intent:
                ui.label(intent).classes("text-sm gc-heading")
            if docstring and docstring != intent:
                ui.markdown(docstring, extras=["tables", "fenced-code-blocks"], sanitize=True).classes(
                    "w-full text-xs mt-2"
                )
            if not intent and not docstring:
                ui.label("No formal summary docstring recorded for this artifact.").classes(
                    "text-xs gc-muted italic"
                )
            if payload.get("assumptions"):
                ui.label("Declared Assumptions").classes(
                    "text-[11px] font-bold uppercase gc-muted mt-3 mb-1"
                )
                for assumption in payload["assumptions"]:
                    ui.label(f"• {assumption}").classes("text-xs gc-heading pl-1")

        # 3. Traceability & Connections Card
        with ui.card().classes("gc-card p-4 w-full"):
            ui.label("Traceability & Connections").classes("text-sm font-bold gc-heading mb-2")
            with ui.grid(columns=3).classes("w-full gap-3"):
                # Column A: Imports / Upstream Dependencies
                with ui.column().classes("gc-card-subtle p-3 gap-1.5"):
                    ui.label(f"Imports / Depends On ({len(detail['depends_on'])})").classes(
                        "text-[11px] font-bold uppercase gc-muted"
                    )
                    if not detail["depends_on"]:
                        ui.label("Foundational root (no upstream formal dependencies).").classes(
                            "text-xs gc-muted italic"
                        )
                    for dep in detail["depends_on"]:
                        with ui.row().classes("items-center justify-between w-full gap-1"):
                            ui.button(
                                f"{dep['id']} — {dep['title']}",
                                on_click=lambda cid=dep["id"]: on_select(cid),
                            ).props("flat dense no-caps align=left size=xs").classes(
                                "gc-link font-semibold text-left"
                            )
                            status_badge(dep["role"])

                # Column B: Used By Downstream Lean Artifacts
                with ui.column().classes("gc-card-subtle p-3 gap-1.5"):
                    ui.label(
                        f"Used By Downstream Lean Artifacts ({len(detail['used_by'])})"
                    ).classes("text-[11px] font-bold uppercase gc-muted")
                    if not detail["used_by"]:
                        ui.label("Leaf theorem (not imported by downstream proofs).").classes(
                            "text-xs gc-muted italic"
                        )
                    else:
                        with ui.column().classes("w-full gap-1 gc-scroll-pane-sm"):
                            for user_art in detail["used_by"]:
                                with ui.row().classes("items-center justify-between w-full gap-1"):
                                    ui.button(
                                        f"{user_art['id']} — {user_art['title']}",
                                        on_click=lambda cid=user_art["id"]: on_select(cid),
                                    ).props("flat dense no-caps align=left size=xs").classes(
                                        "gc-link font-semibold text-left"
                                    )
                                    status_badge(user_art["role"])

                # Column C: Formalized Specifications & Conformance Tests
                with ui.column().classes("gc-card-subtle p-3 gap-1.5"):
                    ui.label(
                        f"Formalizes Specifications ({len(detail['formalizes_details'])})"
                    ).classes("text-[11px] font-bold uppercase gc-muted")
                    if not detail["formalizes_details"]:
                        ui.label("Supporting formal model (grounded via downstream theorems).").classes(
                            "text-xs gc-muted italic"
                        )
                    for spec in detail["formalizes_details"]:
                        with ui.column().classes("w-full gap-0.5 py-1 gc-row-divider"):
                            with ui.row().classes("items-center justify-between w-full gap-1"):
                                ui.link(
                                    f"{spec['id']} — {spec['title']}",
                                    f"/specs/{spec['id']}",
                                ).classes("text-xs font-semibold gc-link")
                                status_badge(spec["role"])
                            code_note = (
                                f"{spec['binding_count']} direct Python binding(s)"
                                if spec["binding_count"]
                                else f"Leaves: {', '.join(spec['nearest_code_leaves']) or 'none'}"
                            )
                            ui.label(code_note).classes("text-[11px] font-mono gc-muted")

                    if detail["conformance_tests"]:
                        ui.label("Conformance Tests").classes(
                            "text-[11px] font-bold uppercase gc-muted mt-2"
                        )
                        for tst in detail["conformance_tests"]:
                            ui.link(
                                f"{tst['id']} — {tst['title']}",
                                f"/specs/{tst['id']}",
                            ).classes("text-xs font-mono gc-link")

        # 4. Live Formatted Lean 4 Source Code
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-center justify-between w-full mb-2 flex-wrap gap-2"):
                ui.label("Live Lean 4 Source").classes("text-sm font-bold gc-heading")
                if detail.get("lean_imports"):
                    ui.label("Imports: " + ", ".join(detail["lean_imports"])).classes(
                        "text-[11px] font-mono gc-muted"
                    )
            source_code = str(detail.get("lean_source", "")).strip()
            if source_code:
                with ui.element("div").classes("gc-lean-code w-full"):
                    ui.code(source_code, language="lean").classes("w-full text-xs")
            else:
                ui.label("No Lean 4 source snippet available on disk for this node.").classes(
                    "text-xs gc-muted italic"
                )
            if payload.get("proof") and str(payload["proof"]).strip() not in source_code:
                with ui.expansion("Stored Proof Snippet", icon="code").classes(
                    "w-full gc-expansion mt-2"
                ):
                    ui.code(str(payload["proof"]), language="lean").classes("w-full text-xs")

            ui.label(
                "Guarantee boundary: Lean 4 proofs verify mathematical properties of the formal model "
                "under declared assumptions; Python runtime conformance is verified separately by `T001`."
            ).classes("text-[11px] gc-muted italic mt-3")


def _lean_view(selected_id: str | None = None) -> None:
    ctx = get_context()
    state: dict[str, Any] = {
        "selected": selected_id,
        "search": "",
        "kind": "all",
        "role": "all",
    }

    with app_shell("/lean", "Lean & Formal Explorer") as live:
        with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Lean & Formal Explorer").classes("text-2xl font-bold gc-heading")
                subtitle_lbl = ui.label("").classes("text-xs gc-muted font-mono")

        kpi_box = ui.element("div").classes("gc-kpi-grid")

        filter_row = ui.row().classes("w-full items-center gap-2 flex-wrap")
        with filter_row:
            search_in = ui.input(
                placeholder="Filter by ID, title, module, or theorem..."
            ).props("dense outlined clearable").classes("w-72 text-xs")
            kind_sel = ui.select(
                {"all": "All artifacts", "formal_model": "Models only", "theorem": "Theorems only"},
                value="all",
            ).props("dense outlined").classes("w-40 text-xs")
            role_sel = ui.select(
                {
                    "all": "All grounding",
                    "spec_grounded": "Spec-grounded",
                    "supporting": "Supporting",
                    "ungrounded": "Ungrounded",
                },
                value="all",
            ).props("dense outlined").classes("w-44 text-xs")

        empty_box = ui.column().classes("w-full")
        split_div = ui.element("div").classes("gc-split-view")
        with split_div:
            left = ui.column().classes("w-80 shrink-0 gap-2 gc-master-pane")
            right = ui.column().classes("flex-1 min-w-0")

        def redraw(sel: str | None = None) -> None:
            if sel:
                state["selected"] = sel

            eng = ctx.engine()
            cfg = eng.get_config()
            toolchain_ver = eng.lean_toolchain()
            runs = eng.list_runs()
            last_run = runs[0] if runs else None
            formal_nodes = [
                n for n in eng.list_nodes() if n.kind in (NodeKind.formal_model, NodeKind.theorem)
            ]
            grounding_report = eng.graph.compute_grounding_report()
            grounding_nodes = grounding_report["nodes"]
            formal_g = grounding_report["formal_grounding"]

            subtitle_lbl.set_text(
                f"Formal directory: {cfg.formal_dir} • Toolchain: {toolchain_ver} • "
                f"Dual-Tree Grounding: {formal_g['grounded_formal']}/{formal_g['total_active_formal']} "
                f"({formal_g['grounding_pct']:.0f}%)"
            )

            kpi_box.clear()
            with kpi_box:
                for label, key in (
                    ("Lean Build", "lean_build"),
                    ("Required Proofs", "required_proofs"),
                    ("Axiom Policy", "axiom_policy"),
                    ("Model-Code Conformance", "conformance"),
                ):
                    val = (
                        last_run.checks.get(key).value
                        if last_run and key in last_run.checks
                        else "not_configured"
                    )
                    with ui.card().classes("gc-card p-3"):
                        ui.label(label).classes("text-[11px] font-bold uppercase gc-muted")
                        with ui.row().classes("mt-2"):
                            status_badge(val)

            empty_box.clear()
            if not formal_nodes:
                filter_row.set_visibility(False)
                split_div.set_visibility(False)
                with empty_box:
                    with ui.card().classes("gc-card p-6 w-full"):
                        ui.label("No formal Lean models or theorems registered yet.").classes(
                            "text-sm font-semibold gc-heading"
                        )
                        ui.label(
                            "Register nodes with kind `formal_model` or `theorem` and configure a Lake project "
                            f"under `{cfg.formal_dir}/` to track proofs, axioms, and conformance checks."
                        ).classes("text-xs gc-muted mt-1")
                return

            filter_row.set_visibility(True)
            split_div.set_visibility(True)
            if not state["selected"]:
                state["selected"] = formal_nodes[0].id

            q = (state["search"] or "").strip().lower()
            filtered: list[SpecNode] = []
            for n in formal_nodes:
                grole = grounding_nodes.get(n.id, {}).get("role", "ungrounded")
                if state["kind"] != "all" and n.kind.value != state["kind"]:
                    continue
                if state["role"] != "all" and grole != state["role"]:
                    continue
                haystack = " ".join(
                    [
                        n.id,
                        n.title,
                        str(n.payload.get("module", "")),
                        str(n.payload.get("lean_theorem", "")),
                        str(n.payload.get("path", "")),
                    ]
                ).lower()
                if q and q not in haystack:
                    continue
                filtered.append(n)

            # Group by Lean module (`GroundControl.Core`, `GroundControl.Graph`, ...)
            groups: dict[str, list[SpecNode]] = defaultdict(list)
            for n in filtered:
                groups[_module_group_key(n)].append(n)

            left.clear()
            with left:
                if not filtered:
                    ui.label("No Lean artifacts match the current filters.").classes(
                        "text-xs gc-muted italic p-3"
                    )
                else:
                    ui.label(
                        f"Showing {len(filtered)} of {len(formal_nodes)} artifact(s) across "
                        f"{len(groups)} module(s)"
                    ).classes("text-[11px] font-mono gc-muted px-1")
                    for mod_name, items in groups.items():
                        models = [x for x in items if x.kind == NodeKind.formal_model]
                        theorems = [x for x in items if x.kind == NodeKind.theorem]
                        ordered = models + theorems
                        contains_selected = any(x.id == state["selected"] for x in ordered)
                        should_open = contains_selected or bool(q) or len(groups) <= 2
                        header = f"{mod_name} ({len(ordered)})"
                        with ui.expansion(header, value=should_open).classes(
                            "w-full gc-expansion"
                        ).props("dense"):
                            with ui.column().classes("w-full gap-1.5 pt-1"):
                                for item in ordered:
                                    _render_formal_item(
                                        item,
                                        is_selected=item.id == state["selected"],
                                        grole=grounding_nodes.get(item.id, {}).get("role", "ungrounded"),
                                        on_select=redraw,
                                    )

            right.clear()
            detail = eng.get_formal_artifact(str(state["selected"]))
            with right:
                if detail is None:
                    with ui.card().classes("gc-card p-6 w-full"):
                        ui.label(f"Formal artifact '{state['selected']}' not found.").classes(
                            "text-sm gc-text-danger font-semibold"
                        )
                    return
                _render_formal_detail(detail, on_select=redraw)

        search_in.on_value_change(lambda e: (state.__setitem__("search", e.value or ""), redraw()))
        kind_sel.on_value_change(lambda e: (state.__setitem__("kind", e.value), redraw()))
        role_sel.on_value_change(lambda e: (state.__setitem__("role", e.value), redraw()))
        redraw()
        live.on_change(redraw)


def register_lean_pages() -> None:
    @ui.page("/lean")
    @loading_page
    def lean_list_page() -> None:
        _lean_view(None)

    @ui.page("/lean/{model_id}")
    @loading_page
    def lean_detail_page(model_id: str) -> None:
        _lean_view(model_id)
