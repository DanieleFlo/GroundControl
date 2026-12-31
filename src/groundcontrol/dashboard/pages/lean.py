"""Lean & Formal Explorer (`/lean`, `/lean/{id}`): module tree, live source, traceability, guarantees."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from nicegui import ui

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
    with list_item(node.id, on_select, selected=is_selected):
        with ui.row().classes("items-center justify-between w-full gap-1"):
            ui.label(node.id).classes("text-xs font-mono font-bold gc-text-primary")
            with ui.row().classes("gap-1 items-center"):
                status_badge(grole)
                ui.badge(
                    "model" if node.kind == NodeKind.formal_model else "theorem",
                    color="purple",
                ).props("outline").classes("text-[10px]")
        ui.label(node.title).classes("text-xs font-semibold gc-heading mt-0.5 leading-snug")


def _artifact_link(artifact: dict[str, Any], on_select: Any) -> None:
    """Link to another artifact; a plain click shows it in place and keeps the current filters."""
    key = artifact["id"]
    ui.link(f"{key} — {artifact['title']}", f"/lean/{key}").classes(
        "gc-link text-xs font-semibold"
    ).on("click.prevent", lambda: on_select(key))


def _section_title(text: str) -> None:
    ui.label(text).classes("text-[11px] font-bold uppercase gc-muted")


def _render_declarations(title: str, declarations: list[dict[str, Any]], empty: str, on_select: Any) -> None:
    with ui.column().classes("gc-card-subtle p-3 gap-1.5 min-w-0"):
        _section_title(f"{title} ({len(declarations)})")
        if not declarations:
            ui.label(empty).classes("text-xs gc-muted italic")
            return
        with ui.column().classes("w-full gap-1 gc-scroll-pane-sm").props(
            f'tabindex=0 role=region aria-label="{title}"'
        ):
            for declaration in declarations:
                name = declaration["name"].rsplit(".", 1)[-1]
                with ui.row().classes("items-center justify-between w-full gap-1"):
                    if declaration["artifacts"]:
                        _artifact_link({"id": declaration["artifacts"][0], "title": name}, on_select)
                    else:
                        ui.label(name).classes("text-xs font-mono gc-heading break-all")
                    ui.label(declaration["kind"]).classes("text-[11px] gc-muted")
                ui.label(declaration["location"]).classes("text-[11px] font-mono gc-muted break-all")


def _render_quotations(lean: dict[str, Any]) -> None:
    with ui.column().classes("gc-card-subtle p-3 gap-1.5 min-w-0"):
        _section_title(f"Quoted Requirements ({len(lean['quotations'])})")
        if not lean["quotations"]:
            ui.label("No requirement is quoted in this code.").classes("text-xs gc-muted italic")
        for quotation in lean["quotations"]:
            target = f"{quotation['spec_id']} {quotation['requirement']}".strip()
            ui.link(target, f"/specs/{quotation['spec_id']}").classes("text-xs font-semibold gc-link")
            ui.label(f"«{quotation['words']}»").classes("text-xs gc-heading")
        for note in lean["notes"]:
            _section_title(note["kind"])
            ui.label(note["text"]).classes("text-xs gc-heading")


def _render_connections(lean: dict[str, Any], *, is_model: bool, on_select: Any) -> None:
    """Show what the code uses, what uses it and the words it quotes, as Lean sees them."""
    with ui.card().classes("gc-card p-4 w-full"):
        ui.label("Lean Code Connections").classes("text-sm font-bold gc-heading mb-2")
        if lean["problem"]:
            ui.label(lean["problem"]).classes("text-xs gc-text-warning mb-2")
        for advice in lean["advice"]:
            ui.label(advice).classes("text-xs gc-heading mb-2")
        with ui.element("div").classes("gc-panel-grid"):
            if is_model:
                _render_declarations("Declares", lean["declares"], "No declaration found.", on_select)
            else:
                _render_declarations("Uses", lean["uses"], "Uses no other code of the project.", on_select)
                _render_declarations("Used by", lean["used_by"], "No other code uses it.", on_select)
            _render_quotations(lean)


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
            with ui.element("div").classes("gc-panel-grid"):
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
                            _artifact_link(dep, on_select)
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
                                    _artifact_link(user_art, on_select)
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
                                f"{spec['binding_count']} direct binding(s)"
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

        _render_connections(
            detail["lean"], is_model=node["kind"] == NodeKind.formal_model, on_select=on_select
        )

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


def _load_detail(selected: str | None) -> tuple[str | None, dict[str, Any] | None]:
    return selected, get_context().engine().get_formal_artifact(selected) if selected else None


def _load_lean(selected: str | None = None) -> dict[str, Any]:
    ctx = get_context()
    eng = ctx.engine()
    nodes = [n for n in eng.list_nodes() if n.kind in (NodeKind.formal_model, NodeKind.theorem)]
    return {
        "formal_dir": eng.get_config().formal_dir,
        "toolchain": eng.lean_toolchain(),
        "runs": eng.list_runs(),
        "nodes": nodes,
        "detail": _load_detail(selected or (nodes[0].id if nodes else None)),
        "grounding": ctx.reports.get("grounding"),
    }


def _lean_view() -> None:
    data = loaded_data()
    state: dict[str, Any] = {
        "selected": data["detail"][0],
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

        shown = ShownParts()

        def redraw() -> None:
            last_run = data["runs"][0] if data["runs"] else None
            formal_nodes = data["nodes"]
            grounding_report = data["grounding"]
            grounding_nodes = grounding_report["nodes"]
            formal_g = grounding_report["formal_grounding"]

            subtitle_lbl.set_text(
                f"Formal directory: {data['formal_dir']} • Toolchain: {data['toolchain']} • "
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
                            f"under `{data['formal_dir']}/` to track proofs, axioms, and conformance checks."
                        ).classes("text-xs gc-muted mt-1")
                return

            filter_row.set_visibility(True)
            split_div.set_visibility(True)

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

            roles = {n.id: grounding_nodes.get(n.id, {}).get("role", "ungrounded") for n in filtered}
            if shown.changed("list", (filtered, roles, len(formal_nodes), state["selected"], q)):
                redraw_list(filtered, roles, len(formal_nodes))
            show_detail(data["detail"])

        def show_detail(loaded: tuple[str | None, dict[str, Any] | None]) -> None:
            selected, detail = loaded
            # The reader may have chosen another artifact while this one was read.
            if selected == state["selected"] and shown.changed("detail", loaded):
                redraw_detail(detail)

        load_detail = reload_with(lambda: _load_detail(state["selected"]), show_detail)

        async def select(artifact_id: str) -> None:
            state["selected"] = artifact_id
            redraw()
            await load_detail()

        def redraw_list(filtered: list[SpecNode], roles: dict[str, str], total: int) -> None:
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
                        f"Showing {len(filtered)} of {total} artifact(s) across "
                        f"{len(groups)} module(s)"
                    ).classes("text-[11px] font-mono gc-muted px-1")
                    for mod_name, items in groups.items():
                        models = [x for x in items if x.kind == NodeKind.formal_model]
                        theorems = [x for x in items if x.kind == NodeKind.theorem]
                        ordered = models + theorems
                        contains_selected = any(x.id == state["selected"] for x in ordered)
                        should_open = contains_selected or bool(state["search"]) or len(groups) <= 2
                        header = f"{mod_name} ({len(ordered)})"
                        with ui.expansion(header, value=should_open).classes(
                            "w-full gc-expansion"
                        ).props("dense"):
                            with ui.column().classes("w-full gap-1.5 pt-1"):
                                for item in ordered:
                                    _render_formal_item(
                                        item,
                                        is_selected=item.id == state["selected"],
                                        grole=roles[item.id],
                                        on_select=select,
                                    )

        def redraw_detail(detail: dict[str, Any] | None) -> None:
            right.clear()
            with right:
                if detail is None:
                    with ui.card().classes("gc-card p-6 w-full"):
                        ui.label(f"Formal artifact '{state['selected']}' not found.").classes(
                            "text-sm gc-text-danger font-semibold"
                        )
                    return
                _render_formal_detail(detail, on_select=select)

        search_in.on_value_change(lambda e: (state.__setitem__("search", e.value or ""), redraw()))
        kind_sel.on_value_change(lambda e: (state.__setitem__("kind", e.value), redraw()))
        role_sel.on_value_change(lambda e: (state.__setitem__("role", e.value), redraw()))
        def show(fresh: dict[str, Any]) -> None:
            nonlocal data
            data = fresh
            redraw()

        redraw()
        live.on_change(reload_with(lambda: _load_lean(state["selected"]), show))


def register_lean_pages() -> None:
    @ui.page("/lean")
    @loading_page(load=_load_lean)
    def lean_list_page() -> None:
        _lean_view()

    @ui.page("/lean/{model_id}")
    @loading_page(load=lambda model_id: _load_lean(model_id))
    def lean_detail_page(model_id: str) -> None:
        _lean_view()
