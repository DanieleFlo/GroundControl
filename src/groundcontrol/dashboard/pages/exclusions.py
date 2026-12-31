"""Exclusions & Ignore Rules page (`/exclusions`): files, symbols, line regions, and inline directives."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import run, ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import (
    app_shell,
    loaded_data,
    loading_page,
    preview_heading,
    reload_with,
    render_pagination_bar,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import ExclusionKind, ExclusionScope

_RULES_PAGE_SIZE = 10
_PREVIEW_PAGE_SIZE = 15

_KIND_OPTIONS = {
    ExclusionKind.path_glob.value: "File / Directory Glob (path_glob)",
    ExclusionKind.symbol_pattern.value: "Symbol, Value or Section Wildcard (symbol_pattern)",
    ExclusionKind.code_region.value: "Line Range (code_region)",
}

_SCOPE_OPTIONS = {
    ExclusionScope.coverage.value: "Coverage & Bindings",
    ExclusionScope.search.value: "Search & RAG",
    ExclusionScope.all.value: "All (Coverage + Search)",
}

_PATTERN_PLACEHOLDERS = {
    ExclusionKind.path_glob.value: "e.g. src/generated/** or **/migrations/*.py",
    ExclusionKind.symbol_pattern.value: "e.g. pkg.debug.* or *.legacy_helper",
    ExclusionKind.code_region.value: "e.g. src/app.py:45-80",
}


def _load_exclusions() -> dict[str, Any]:
    ctx = get_context()
    return {"rules": ctx.engine().list_exclusions(), "preview": ctx.reports.get("exclusions")}


def register_exclusions_page() -> None:
    @ui.page("/exclusions")
    @loading_page(load=_load_exclusions)
    def exclusions_page() -> None:
        ctx = get_context()
        data = loaded_data()
        state: dict[str, Any] = {
            "rule_search": "",
            "rule_kind": "all",
            "rule_status": "all",
            "rule_page": 1,
            "preview_search": "",
            "preview_page": 1,
        }

        with app_shell("/exclusions", "Exclusions & Ignore Rules") as live:
            with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("Exclusions & Ignore Rules").classes("text-2xl font-bold gc-heading")
                    ui.label(
                        "Manage ignored files, symbols, values, line regions, and inline `# groundcontrol: ignore` directives."
                    ).classes("text-xs gc-muted")
            preview_heading("Coverage overview", "/bindings", destination="Code Bindings & Coverage")
            kpi_box = ui.element("div").classes("gc-kpi-grid")

            # Add Exclusion Rule Form
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Add Exclusion Rule").classes("text-sm font-bold gc-heading mb-1")
                ui.label(
                    "Every exclusion requires an explicit rationale, participates in the authoritative workspace snapshot, "
                    "and stays transparently visible in coverage reports."
                ).classes("text-xs gc-muted mb-3")

                with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                    kind_sel = ui.select(
                        _KIND_OPTIONS,
                        value=ExclusionKind.path_glob.value,
                        label="Rule Kind",
                    ).props("dense outlined").classes("w-64 text-xs")
                    scope_sel = ui.select(
                        _SCOPE_OPTIONS,
                        value=ExclusionScope.coverage.value,
                        label="Applies To",
                    ).props("dense outlined").classes("w-48 text-xs")
                    pattern_in = ui.input(
                        label="Pattern / Target",
                        placeholder=_PATTERN_PLACEHOLDERS[ExclusionKind.path_glob.value],
                    ).props("dense outlined clearable").classes("flex-1 min-w-60 text-xs")
                    reason_in = ui.input(
                        label="Mandatory Reason",
                        placeholder="Why should this file, symbol, or code region be excluded?",
                    ).props("dense outlined clearable").classes("flex-1 min-w-60 text-xs")

                candidate_preview_box = ui.column().classes("w-full mt-2")

                def update_placeholder() -> None:
                    ph = _PATTERN_PLACEHOLDERS.get(
                        str(kind_sel.value), _PATTERN_PLACEHOLDERS[ExclusionKind.path_glob.value]
                    )
                    pattern_in.props(f'placeholder="{ph}"')

                kind_sel.on_value_change(lambda _: update_placeholder())

                async def do_preview_candidate() -> None:
                    candidate_preview_box.clear()
                    pat = (pattern_in.value or "").strip()
                    if not pat:
                        ui.notify("Enter a pattern to preview its impact.", type="warning")
                        return
                    try:
                        res = await run.io_bound(
                            ctx.engine().preview_exclusions,
                            kind=ExclusionKind(str(kind_sel.value)),
                            pattern=pat,
                            applies_to=ExclusionScope(str(scope_sel.value)),
                        )
                    except ValueError as exc:
                        ui.notify(str(exc), type="negative")
                        return
                    with candidate_preview_box:
                        with ui.card().classes("gc-card-subtle shadow-none p-3 w-full"):
                            ui.label(
                                f"Candidate Impact Preview: {len(res['excluded_files'])} file(s), "
                                f"{len(res['excluded_symbols'])} symbol(s) matched."
                            ).classes("text-xs font-bold gc-heading")
                            for f in res["excluded_files"][:6]:
                                ui.label(f"• File: {f['path']}").classes("text-xs font-mono gc-muted")
                            for s in res["excluded_symbols"][:6]:
                                ui.label(
                                    f"• Symbol: {s['qualified_name']} ({s['path']}:L{s['line_start']})"
                                ).classes("text-xs font-mono gc-muted")

                async def do_add_rule() -> None:
                    if ctx.read_only:
                        ui.notify("Disabled in --read-only mode.", type="warning")
                        return
                    try:
                        res = ctx.engine().add_exclusion(
                            kind=ExclusionKind(str(kind_sel.value)),
                            pattern=(pattern_in.value or "").strip(),
                            reason=(reason_in.value or "").strip(),
                            applies_to=ExclusionScope(str(scope_sel.value)),
                            created_by="human",
                            bypass_approval=True,
                        )
                    except ValueError as exc:
                        ui.notify(str(exc), type="negative")
                        return
                    rule = res["rule"]
                    ui.notify(f"Added exclusion rule {rule['id']} ({rule['pattern']}).", type="positive")
                    pattern_in.set_value("")
                    reason_in.set_value("")
                    candidate_preview_box.clear()
                    await refresh()

                with ui.row().classes("items-center justify-end gap-2 w-full mt-2"):
                    action_button(ActionKind.preview, do_preview_candidate, label="Preview Impact")
                    action_button(ActionKind.create, do_add_rule, label="Add Rule", read_only=ctx.read_only)

            # Tabs: Configured Rules | Live Excluded Preview | Inline Directives Guide
            with ui.tabs().classes("w-full") as tabs:
                t_rules = ui.tab("Configured Rules")
                t_preview = ui.tab("Live Excluded Preview")
                t_inline = ui.tab("Inline Directives Guide")

            with ui.tab_panels(tabs, value=t_rules).classes("w-full bg-transparent p-0"):
                with ui.tab_panel(t_rules).classes("p-0 pt-3 gap-3"):
                    with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                        rule_search_in = ui.input(
                            placeholder="Filter rules by ID, pattern, or reason..."
                        ).props("dense outlined clearable").classes("w-72 text-xs")
                        rule_kind_sel = ui.select(
                            {"all": "All kinds", **_KIND_OPTIONS}, value="all"
                        ).props("dense outlined").classes("w-56 text-xs")
                        rule_status_sel = ui.select(
                            {"all": "All statuses", "active": "Active only", "disabled": "Disabled only"},
                            value="all",
                        ).props("dense outlined").classes("w-40 text-xs")
                    rules_box = ui.column().classes("w-full gap-2 gc-scroll-pane")

                with ui.tab_panel(t_preview).classes("p-0 pt-3 gap-3"):
                    preview_search_in = ui.input(
                        placeholder="Filter excluded files or symbols..."
                    ).props("dense outlined clearable").classes("w-80 text-xs")
                    preview_box = ui.column().classes("w-full gap-2 gc-scroll-pane")

                with ui.tab_panel(t_inline).classes("p-0 pt-3 gap-3"):
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label("Supported Inline Code Directives").classes(
                            "text-sm font-bold gc-heading mb-1"
                        )
                        ui.label(
                            "Annotate specific Python functions, classes, blocks, or entire files directly in source code:"
                        ).classes("text-xs gc-muted mb-2")
                        ui.code(
                            "# 1. Ignore an entire file (place within the first 10 lines):\n"
                            "# groundcontrol: ignore-file\n\n"
                            "# 2. Ignore a single function or class definition:\n"
                            "def legacy_adapter():  # groundcontrol: ignore\n"
                            "    ...\n\n"
                            "# 3. Ignore a whole section / block of symbols:\n"
                            "# groundcontrol: ignore-start\n"
                            "def prototype_a(): ...\n"
                            "class PrototypeB: ...\n"
                            "# groundcontrol: ignore-end",
                            language="python",
                        ).classes("w-full text-xs")
                    inline_box = ui.column().classes("w-full gap-2 gc-scroll-pane")

            async def change_rule(change: Callable[[], object], done: str) -> None:
                try:
                    change()
                    ui.notify(done, type="info")
                except ValueError as exc:
                    ui.notify(str(exc), type="negative")
                await refresh()

            def redraw_all() -> None:
                rules, preview = data["rules"], data["preview"]
                summary = preview["summary"]
                counts = preview["rule_match_counts"]

                # 1. KPI Strip
                kpi_box.clear()
                with kpi_box:
                    with ui.card().classes("gc-card p-3"):
                        ui.label("Active Rules").classes("text-[11px] font-bold uppercase gc-muted")
                        ui.label(f"{summary['active_rules']} / {summary['total_rules']}").classes(
                            "text-2xl font-bold gc-text-primary gc-tabular"
                        )
                    with ui.card().classes("gc-card p-3"):
                        ui.label("Ignored Files").classes("text-[11px] font-bold uppercase gc-muted")
                        ui.label(str(summary["excluded_files_count"])).classes(
                            "text-2xl font-bold gc-heading gc-tabular"
                        )
                    with ui.card().classes("gc-card p-3"):
                        ui.label("Rule-Excluded Symbols").classes(
                            "text-[11px] font-bold uppercase gc-muted"
                        )
                        ui.label(str(summary["rule_excluded_symbols_count"])).classes(
                            "text-2xl font-bold gc-text-warning gc-tabular"
                        )
                    with ui.card().classes("gc-card p-3"):
                        ui.label("Inline Ignore Directives").classes(
                            "text-[11px] font-bold uppercase gc-muted"
                        )
                        ui.label(str(summary["inline_directives_count"])).classes(
                            "text-2xl font-bold gc-heading gc-tabular"
                        )

                # 2. Configured Rules Tab (filtered + paginated)
                rq = (state["rule_search"] or "").strip().lower()
                filtered_rules = [
                    r
                    for r in rules
                    if (state["rule_kind"] == "all" or r.kind.value == state["rule_kind"])
                    and (
                        state["rule_status"] == "all"
                        or (state["rule_status"] == "active" and r.enabled)
                        or (state["rule_status"] == "disabled" and not r.enabled)
                    )
                    and (
                        not rq
                        or rq in r.id.lower()
                        or rq in r.pattern.lower()
                        or rq in r.reason.lower()
                    )
                ]

                rules_box.clear()
                with rules_box:
                    if not rules:
                        ui.label(
                            "No exclusion rules configured yet. Use the form above or `spec ignore add`."
                        ).classes("text-xs gc-muted italic p-3")
                    elif not filtered_rules:
                        ui.label("No exclusion rules match the current filters.").classes(
                            "text-xs gc-muted italic p-3"
                        )
                    else:
                        page_rules, cur_p, _ = render_pagination_bar(
                            filtered_rules,
                            page=int(state["rule_page"]),
                            page_size=_RULES_PAGE_SIZE,
                            on_page_change=lambda p: (state.__setitem__("rule_page", p), redraw_all()),
                            item_label="rule(s)",
                        )
                        state["rule_page"] = cur_p
                        for rule in page_rules:
                            mc = counts.get(rule.id, {"files": 0, "symbols": 0})
                            with ui.card().classes("gc-card p-3 w-full shadow-none"):
                                with ui.row().classes(
                                    "items-center justify-between w-full gap-2 flex-wrap"
                                ):
                                    with ui.row().classes("items-center gap-2 flex-wrap"):
                                        ui.badge(rule.id).classes(
                                            "font-mono text-xs gc-badge-info"
                                        )
                                        status_badge("active" if rule.enabled else "disabled")
                                        ui.badge(rule.kind.value, color="purple").props(
                                            "outline"
                                        ).classes("text-[10px]")
                                        ui.badge(f"scope: {rule.applies_to.value}").props(
                                            "outline"
                                        ).classes("text-[10px] gc-badge-outline")
                                        ui.label(
                                            f"Matches: {mc['files']} file(s), {mc['symbols']} symbol(s)"
                                        ).classes("text-[11px] font-mono gc-muted")
                                    with ui.row().classes("items-center gap-1"):
                                        async def _toggle(rid: str = rule.id, nxt: bool = not rule.enabled) -> None:
                                            await change_rule(
                                                lambda: ctx.engine().toggle_exclusion(
                                                    rid, enabled=nxt, actor="human", bypass_approval=True
                                                ),
                                                f"{'Enabled' if nxt else 'Disabled'} {rid}.",
                                            )

                                        async def _delete(rid: str = rule.id) -> None:
                                            await change_rule(
                                                lambda: ctx.engine().remove_exclusion(
                                                    rid, actor="human", bypass_approval=True
                                                ),
                                                f"Removed {rid}.",
                                            )

                                        action_button(
                                            ActionKind.toggle,
                                            _toggle,
                                            label="Disable" if rule.enabled else "Enable",
                                            read_only=ctx.read_only,
                                        )
                                        action_button(ActionKind.delete, _delete, read_only=ctx.read_only)

                                ui.label(rule.pattern).classes(
                                    "text-sm font-mono font-bold gc-heading mt-1"
                                )
                                ui.label(
                                    f"Reason: {rule.reason} • Created by: {rule.created_by}"
                                ).classes("text-xs gc-muted mt-0.5")

                # 3. Live Excluded Preview Tab (Files + Symbols unified, filtered & paginated)
                pq = (state["preview_search"] or "").strip().lower()
                combined_entries: list[dict[str, Any]] = [
                    {
                        "entry_type": "FILE",
                        "label": f["path"],
                        "detail": f"Scope: {f['scope']} • {f['reason']}",
                        "source": f["source"],
                        "rule_id": f["rule_id"],
                    }
                    for f in preview["excluded_files"]
                ] + [
                    {
                        "entry_type": "SYMBOL",
                        "label": s["qualified_name"],
                        "detail": f"{s['path']}:L{s['line_start']} ({s['kind']}) • {s['reason']}",
                        "source": s["source"],
                        "rule_id": s["rule_id"],
                    }
                    for s in preview["excluded_symbols"]
                ]
                filtered_preview = [
                    item
                    for item in combined_entries
                    if not pq
                    or pq in item["label"].lower()
                    or pq in item["detail"].lower()
                    or pq in item["rule_id"].lower()
                ]

                preview_box.clear()
                with preview_box:
                    if not filtered_preview:
                        ui.label(
                            "No excluded files or symbols match this filter."
                            if combined_entries
                            else "No files or symbols are currently excluded."
                        ).classes(
                            "text-xs gc-muted italic p-3"
                        )
                    else:
                        page_prev, cur_pp, _ = render_pagination_bar(
                            filtered_preview,
                            page=int(state["preview_page"]),
                            page_size=_PREVIEW_PAGE_SIZE,
                            on_page_change=lambda p: (
                                state.__setitem__("preview_page", p),
                                redraw_all(),
                            ),
                            item_label="excluded item(s)",
                        )
                        state["preview_page"] = cur_pp
                        for item in page_prev:
                            with ui.row().classes(
                                "items-center justify-between w-full py-2 px-3 gc-card-subtle"
                            ):
                                with ui.column().classes("gap-0.5"):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.badge(item["entry_type"]).classes(
                                            "text-[10px] font-mono "
                                            + (
                                                "gc-badge-info"
                                                if item["entry_type"] == "FILE"
                                                else "gc-badge-warning"
                                            )
                                        )
                                        ui.label(item["label"]).classes(
                                            "text-xs font-mono font-bold gc-heading"
                                        )
                                    ui.label(item["detail"]).classes("text-[11px] gc-muted")
                                ui.badge(item["rule_id"]).classes(
                                    "text-[10px] font-mono "
                                    + (
                                        "gc-badge-protected"
                                        if item["source"] == "inline"
                                        else "gc-badge-neutral"
                                    )
                                )

                # 4. Inline Directives Scanner Tab
                inline_box.clear()
                with inline_box:
                    directives = preview["inline_directives"]
                    if not directives:
                        ui.label(
                            "No inline `# groundcontrol: ignore*` directives detected in required paths."
                        ).classes("text-xs gc-muted italic p-3")
                    else:
                        for d in directives:
                            with ui.row().classes(
                                "items-center justify-between w-full py-2 px-3 gc-card-subtle"
                            ):
                                with ui.column().classes("gap-0"):
                                    ui.label(f"{d['path']}:L{d['line']}").classes(
                                        "text-xs font-mono font-bold gc-text-primary"
                                    )
                                    ui.label(d["text"]).classes("text-xs font-mono gc-muted")
                                ui.badge(d["directive"]).classes("text-[10px] gc-badge-warning")

            rule_search_in.on_value_change(
                lambda e: (
                    state.__setitem__("rule_search", e.value or ""),
                    state.__setitem__("rule_page", 1),
                    redraw_all(),
                )
            )
            rule_kind_sel.on_value_change(
                lambda e: (
                    state.__setitem__("rule_kind", e.value),
                    state.__setitem__("rule_page", 1),
                    redraw_all(),
                )
            )
            rule_status_sel.on_value_change(
                lambda e: (
                    state.__setitem__("rule_status", e.value),
                    state.__setitem__("rule_page", 1),
                    redraw_all(),
                )
            )
            preview_search_in.on_value_change(
                lambda e: (
                    state.__setitem__("preview_search", e.value or ""),
                    state.__setitem__("preview_page", 1),
                    redraw_all(),
                )
            )

            def show(fresh: dict[str, Any]) -> None:
                nonlocal data
                data = fresh
                redraw_all()

            refresh = reload_with(_load_exclusions, show)
            redraw_all()
            live.on_change(refresh)
