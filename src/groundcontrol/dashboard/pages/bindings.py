"""Code Bindings & Coverage page (`/bindings`, `/bindings/{id}`): paginated AST bindings & source preview."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from groundcontrol.dashboard.components.behavior_files import render_behavior_files
from groundcontrol.dashboard.layout import (
    app_shell,
    list_item,
    loaded_data,
    loading_page,
    reload_with,
    render_pagination_bar,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.symbol_resolvers import preview_language_for_path

_BINDINGS_PAGE_SIZE = 15
_KIND_GROUPS = {
    "code": ("Code", frozenset({"function", "method", "class", "struct", "enum"})),
    "values": ("Values", frozenset({"values", "value"})),
    "config": ("Configuration and data", frozenset({"config", "section", "file"})),
    "asset": ("Web assets", frozenset({"asset"})),
}


def _load_bindings() -> dict[str, Any]:
    ctx = get_context()
    eng = ctx.engine()
    return {**ctx.reports.get("links"), "bindings": eng.list_bindings(), "lock": eng.get_lockfile()}


def _bindings_view(selected_id: str | None = None) -> None:
    ctx = get_context()
    data = loaded_data()
    init_bindings = data["bindings"]
    init_selected = selected_id or (init_bindings[0].id if init_bindings else None)
    init_page = 1
    for idx, b in enumerate(init_bindings):
        if b.id == init_selected:
            init_page = (idx // _BINDINGS_PAGE_SIZE) + 1
            break

    state: dict[str, Any] = {
        "selected": init_selected,
        "search": "",
        "status": "all",
        "kind": "all",
        "behavior_open": False,
        "behavior_page": 1,
        "page": init_page,
    }

    with app_shell("/bindings", "Code Bindings & Coverage") as live:
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-0"):
                ui.label("Code Bindings & Coverage").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "What each specification is linked to: code, values, configuration and assets, and what still has no link."
                ).classes("text-xs gc-muted")

        kpi_box = ui.element("div").classes("gc-kpi-grid")
        behavior_box = ui.column().classes("w-full")

        filter_row = ui.row().classes("w-full items-center gap-2 flex-wrap")
        with filter_row:
            search_in = ui.input(
                placeholder="Filter by symbol, file path, spec ID, or binding ID..."
            ).props("dense outlined clearable").classes("w-80 text-xs")
            kind_sel = ui.select(
                {"all": "All kinds", **{key: label for key, (label, _) in _KIND_GROUPS.items()}}, value="all"
            ).props('dense outlined aria-label="Kind of link"').classes("w-48 text-xs")
            status_sel = ui.select(
                {
                    "all": "All statuses",
                    "resolved": "Resolved",
                    "missing": "Missing",
                    "ambiguous": "Ambiguous",
                    "error": "Error",
                },
                value="all",
            ).props("dense outlined").classes("w-40 text-xs")

        empty_box = ui.column().classes("w-full")
        split_div = ui.element("div").classes("gc-split-view")
        with split_div:
            left = ui.column().classes("w-96 shrink-0 gap-2 gc-master-pane")
            right = ui.column().classes("flex-1 min-w-0")

        def redraw(sel: str | None = None, *, reset_page: bool = False) -> None:
            if sel:
                state["selected"] = sel
            if reset_page:
                state["page"] = 1

            eng = ctx.engine()
            bindings, cov, lock = data["bindings"], data["code"], data["lock"]

            kpi_box.clear()
            with kpi_box:
                with ui.card().classes("gc-card p-3"):
                    ui.label("Total Bindings").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(str(cov["total_bindings"])).classes("text-2xl font-bold gc-heading gc-tabular")
                with ui.card().classes("gc-card p-3"):
                    ui.label("Resolved").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(str(cov["resolved_bindings"])).classes("text-2xl font-bold gc-text-success gc-tabular")
                with ui.card().classes("gc-card p-3"):
                    ui.label("Missing / Ambiguous").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(f"{cov['missing_bindings']} / {cov['ambiguous_bindings']}").classes(
                        "text-2xl font-bold gc-tabular "
                        + ("gc-text-danger" if cov["missing_bindings"] or cov["ambiguous_bindings"] else "gc-heading")
                    )
                with ui.card().classes("gc-card p-3"):
                    ui.label("Required Perimeter Coverage").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(
                        f"{cov['covered_required_symbols']}/{cov['total_required_symbols']} ({cov['coverage_pct']}%)"
                    ).classes("text-2xl font-bold gc-text-primary gc-tabular")
                    if cov.get("excluded_symbols_count", 0) > 0:
                        ui.link(
                            f"{cov['excluded_symbols_count']} excluded -> Manage",
                            "/exclusions",
                        ).classes("text-[11px] font-semibold gc-link")

            behavior_box.clear()
            with behavior_box:
                render_behavior_files(data["behavior"], state, redraw)

            empty_box.clear()
            if not bindings:
                filter_row.set_visibility(False)
                split_div.set_visibility(False)
                with empty_box:
                    with ui.card().classes("gc-card p-6 w-full"):
                        ui.label("Nothing is linked yet.").classes("text-sm font-semibold gc-heading")
                        ui.label(
                            "Link a specification to a symbol, a value, a section or a file with `spec bind <SPEC_ID> --path ... --symbol ...`."
                        ).classes("text-xs gc-muted mt-1")
                return

            filter_row.set_visibility(True)
            split_div.set_visibility(True)
            state["selected"] = state["selected"] or bindings[0].id

            q = (state["search"] or "").strip().lower()
            filtered = [
                b
                for b in bindings
                if (state["status"] == "all" or b.status.value == state["status"])
                and (state["kind"] == "all" or b.kind in _KIND_GROUPS[state["kind"]][1])
                and (
                    not q
                    or q in b.id.lower()
                    or q in b.spec_id.lower()
                    or q in b.qualified_name.lower()
                    or q in b.path.lower()
                )
            ]

            left.clear()
            with left:
                page_items, cur_page, _ = render_pagination_bar(
                    filtered,
                    page=int(state["page"]),
                    page_size=_BINDINGS_PAGE_SIZE,
                    on_page_change=lambda p: (state.__setitem__("page", p), redraw()),
                    item_label="binding(s)",
                    always_show=True,
                )
                state["page"] = cur_page

                if not page_items:
                    ui.label("No bindings match the current filters.").classes(
                        "text-xs gc-muted italic p-3"
                    )

                for b in page_items:
                    lock_entry = lock.entries.get(b.id)
                    verified_match = bool(lock_entry and lock_entry.ast_hash == b.ast_hash and b.ast_hash)
                    with list_item(b.id, redraw, selected=b.id == state["selected"]):
                        with ui.row().classes("items-center justify-between w-full"):
                            ui.label(f"{b.id} -> {b.spec_id}").classes(
                                "text-xs font-mono font-bold gc-text-primary"
                            )
                            status_badge(b.status.value)
                        ui.label(b.qualified_name).classes("text-xs font-mono gc-heading break-all mt-0.5")
                        with ui.row().classes("items-center justify-between w-full mt-1"):
                            ui.label(b.path).classes("text-[10px] gc-muted truncate")
                            ui.badge(
                                "CURRENT" if verified_match else "STALE/UNVERIFIED",
                            ).classes(
                                "text-[9px] font-semibold "
                                + ("gc-badge-positive" if verified_match else "gc-badge-warning")
                            )

            right.clear()
            b = eng.get_binding(str(state["selected"]))
            with right:
                if b is None:
                    with ui.card().classes("gc-card p-6 w-full"):
                        ui.label(f"Binding '{state['selected']}' not found.").classes(
                            "text-sm gc-text-danger font-semibold"
                        )
                    return
                lock_entry = lock.entries.get(b.id)
                with ui.card().classes("gc-card p-4 w-full"):
                    with ui.row().classes("items-center justify-between w-full"):
                        with ui.row().classes("items-center gap-2"):
                            ui.badge(b.id).classes("font-mono text-xs gc-badge-info")
                            status_badge(b.status.value)
                        ui.link(f"Open Spec {b.spec_id} ->", f"/specs/{b.spec_id}").classes(
                            "text-xs font-semibold gc-link"
                        )
                    ui.label(b.qualified_name).classes("text-lg font-mono font-bold gc-heading mt-1")
                    ui.label(
                        f"File: {b.path} • Kind: {b.kind} • Lines: {b.line_start or '-'}-{b.line_end or '-'} • "
                        f"Dependency mode: {b.dependency_mode}"
                    ).classes("text-xs gc-muted font-mono")

                    ui.separator().classes("my-3")
                    ui.label("Observed vs Last Verified Fingerprints").classes(
                        "text-xs font-bold uppercase gc-muted mb-2"
                    )
                    rows = [
                        (
                            "source_hash",
                            b.source_hash[:16] or "-",
                            lock_entry.symbol_hash[:16] if lock_entry else "-",
                        ),
                        (
                            "ast_hash",
                            b.ast_hash[:16] or "-",
                            lock_entry.ast_hash[:16] if lock_entry else "-",
                        ),
                        (
                            "signature_hash",
                            b.signature_hash[:16] or "-",
                            lock_entry.signature_hash[:16] if lock_entry else "-",
                        ),
                    ]
                    for label, obs, ver in rows:
                        match = obs == ver and obs != "-"
                        with ui.row().classes("items-center justify-between w-full py-1 gc-row-divider"):
                            ui.label(label).classes("text-xs font-mono gc-muted w-36")
                            ui.label(f"Observed: {obs}").classes("text-xs font-mono gc-heading")
                            ui.label(f"Verified: {ver}").classes(
                                "text-xs font-mono " + ("gc-text-success" if match else "gc-text-warning")
                            )

                    if b.candidates:
                        ui.label(f"Candidate symbols found in file: {', '.join(b.candidates)}").classes(
                            "text-xs gc-text-warning mt-2 font-mono"
                        )

                    ui.separator().classes("my-3")
                    ui.label("Read-Only Source Preview").classes("text-xs font-bold uppercase gc-muted mb-2")
                    preview = eng.bindings.read_binding_preview(b)
                    if preview["ok"]:
                        ui.code(
                            preview["content"], language=preview_language_for_path(b.path)
                        ).classes("w-full text-xs")
                    else:
                        ui.label(preview["error"]).classes("text-xs gc-text-danger")

        search_in.on_value_change(
            lambda e: (state.__setitem__("search", e.value or ""), redraw(reset_page=True))
        )
        kind_sel.on_value_change(
            lambda e: (state.__setitem__("kind", e.value), redraw(reset_page=True))
        )
        status_sel.on_value_change(
            lambda e: (state.__setitem__("status", e.value), redraw(reset_page=True))
        )
        def show(fresh: dict[str, Any]) -> None:
            nonlocal data
            data = fresh
            redraw()

        redraw()
        live.on_change(reload_with(_load_bindings, show))


def register_bindings_pages() -> None:
    @ui.page("/bindings")
    @loading_page(load=_load_bindings)
    def bindings_list_page() -> None:
        _bindings_view(None)

    @ui.page("/bindings/{binding_id}")
    @loading_page(load=lambda binding_id: _load_bindings())
    def binding_detail_page(binding_id: str) -> None:
        _bindings_view(binding_id)
