"""Documentation & LLM Wiki page (`/docs`): Karpathy 3-layer Wiki Explorer + Report Exporter."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from nicegui import run as ng_run
from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales.preferences import REPORT_FORMATS, REPORT_VIEWS
from groundcontrol.dashboard.actions import action_button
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
from groundcontrol.services.todo_export import TODO_FILE, UnmanagedTodoFile

WIKI_GROUP_LABELS: dict[str, str] = {
    "navigation": "Navigation (Index & Log)",
    "guides": "Guides",
    "overviews": "Overviews",
    "entities": "Entities (Domains, Specs, Contracts)",
    "concepts": "Concepts (Invariants, Constraints)",
    "comparisons": "Comparisons & Decisions",
    "summaries": "Raw Source Summaries",
    "raw": "Raw Sources (Immutable)",
}


def _render_report(view: str, fmt: str, scope: str | None = None) -> tuple[str, str]:
    return fmt, get_context().engine().renderer.render(view=view, fmt=fmt, scope=(scope or "").strip() or None)


def _report_view(saved: str) -> str:
    return saved if saved in REPORT_VIEWS else "overview"


def _load_docs() -> dict[str, Any]:
    eng = get_context().engine()
    prefs = eng.get_ui_preferences()
    report = _render_report(_report_view(prefs.report_view), prefs.report_format)
    return {"groups": eng.wiki.list_pages(), "report": report}


def register_docs_page() -> None:
    @ui.page("/docs")
    @loading_page(load=lambda page: _load_docs())
    def docs_page(page: str = "index.md") -> None:
        ctx = get_context()
        data = loaded_data()
        wiki_state = {
            "selected": page.replace("\\", "/").lstrip("/") or "index.md",
            "search": "",
        }

        with app_shell("/docs", "LLM Wiki & Reports") as live:
            with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("LLM Wiki & Documentation").classes("text-2xl font-bold gc-heading")
                    ui.label(
                        "Karpathy-style three-layer documentation (`raw/` immutable, `wiki/` compiled, `index.md` & `log.md`)."
                    ).classes("text-xs gc-muted")

                with ui.row().classes("items-center gap-2"):
                    cfg = ctx.engine().get_config()

                    async def do_compile() -> None:
                        if ctx.read_only:
                            ui.notify("Documentation generation is disabled in --read-only mode.", type="warning")
                            return
                        current_cfg = ctx.engine().get_config()
                        compile_btn.disable()
                        try:
                            res = await ng_run.io_bound(
                                lambda: ctx.engine().generate_docs(include_agents_md=None)
                            )
                        except Exception as exc:
                            ui.notify(f"Documentation could not be generated: {exc}", type="negative")
                            return
                        finally:
                            compile_btn.enable()
                        total_pages = sum(v for k, v in res["counts"].items() if k != "raw")
                        docs_label = current_cfg.docs_dir.rstrip("/") or "docs"
                        if res.get("agents_md"):
                            msg = (
                                f"Generated {docs_label}/ ({total_pages} wiki pages) "
                                f"and AGENTS.md for snapshot {res['snapshot']}."
                            )
                        else:
                            msg = (
                                f"Generated {docs_label}/ ({total_pages} wiki pages) for snapshot "
                                f"{res['snapshot']} (AGENTS.md preserved because manage_agents_md is disabled)."
                            )
                        ui.notify(msg, type="positive")
                        await refresh()

                    async def do_lint() -> None:
                        if ctx.read_only:
                            ui.notify("Wiki lint logging is disabled in --read-only mode.", type="warning")
                            return
                        lint_btn.disable()
                        try:
                            rep = await ng_run.io_bound(ctx.engine().wiki.lint_wiki)
                        except Exception as exc:
                            ui.notify(f"The wiki could not be checked: {exc}", type="negative")
                            return
                        finally:
                            lint_btn.enable()
                        ui.notify(
                            "Wiki lint PASSED (0 issues)."
                            if rep["ok"]
                            else f"Wiki lint found {rep['issues_count']} issue(s).",
                            type="positive" if rep["ok"] else "warning",
                        )
                        render_lint_summary(rep)
                        await refresh()

                    async def do_export(*, force: bool = False) -> None:
                        export_btn.disable()
                        try:
                            result = await ng_run.io_bound(lambda: ctx.engine().todo_file.export(force=force))
                        except UnmanagedTodoFile:
                            confirm_replacement()
                            return
                        except (OSError, ValueError) as exc:
                            ui.notify(f"{TODO_FILE} could not be generated: {exc}", type="negative")
                            return
                        finally:
                            export_btn.enable()
                        action = "Generated" if result["changed"] else "Nothing changed in"
                        ui.notify(f"{action} {result['path']} ({result['count']} Todos).", type="positive")
                        await refresh()

                    def confirm_replacement() -> None:
                        async def replace() -> None:
                            dialog.close()
                            with dialogs:  # The dialog that holds the button is gone when the file is ready.
                                await do_export(force=True)

                        with dialogs, ui.dialog(value=True) as dialog, ui.card().classes("gc-card p-4"):
                            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
                            ui.label(f"Replace {TODO_FILE}?").classes("text-base font-bold gc-heading")
                            ui.label(
                                "This file was not generated by GroundControl. Its content will be lost."
                            ).classes("text-sm gc-muted")
                            with ui.row().classes("w-full justify-end gap-2"):
                                action_button(ActionKind.cancel, dialog.close).props("autofocus")
                                action_button(ActionKind.delete, replace, label="Replace file")

                    compile_label = "Generate Docs & AGENTS.md" if cfg.manage_agents_md else "Generate Docs"
                    compile_btn = action_button(
                        ActionKind.run,
                        do_compile,
                        label=compile_label,
                        read_only=ctx.read_only,
                    )
                    export_btn = action_button(
                        ActionKind.run, do_export, label=f"Generate {TODO_FILE}", read_only=ctx.read_only
                    )
                    lint_btn = action_button(
                        ActionKind.check, do_lint, label="Lint Wiki", read_only=ctx.read_only
                    )

            dialogs = ui.element("div")
            lint_banner = ui.column().classes("w-full")

            def render_lint_summary(rep: dict) -> None:
                lint_banner.clear()
                with lint_banner:
                    cls = "gc-alert-info p-3 w-full" if rep["ok"] else "gc-alert-warning p-3 w-full"
                    with ui.row().classes(f"items-center justify-between {cls}"):
                        with ui.row().classes("items-center gap-2"):
                            status_badge("passed" if rep["ok"] else "failed")
                            ui.label(
                                f"Checked {rep['total_wiki_pages']} wiki page(s) • "
                                f"Broken links: {len(rep['broken_links'])} • "
                                f"Stale: {len(rep['stale_pages'])} • "
                                f"Wrong ranges: {len(rep['wrong_ranges'])} • "
                                f"Unindexed: {len(rep['unindexed_pages'])} • "
                                f"Orphans: {len(rep['orphan_pages'])}"
                            ).classes("text-xs font-mono")

            with ui.tabs().classes("w-full") as tabs:
                t_wiki = ui.tab("LLM Wiki Explorer")
                t_reports = ui.tab("On-Demand Report Generator")

            with ui.tab_panels(tabs, value=t_wiki).classes("w-full bg-transparent p-0"):
                # Tab 1: Karpathy LLM Wiki Explorer (bounded collapsible sidebar)
                with ui.tab_panel(t_wiki).classes("p-0 pt-3"):
                    with ui.element("div").classes("gc-split-view"):
                        with ui.column().classes("w-80 shrink-0 gap-2"):
                            wiki_filter = ui.input(
                                placeholder="Filter wiki pages..."
                            ).props("dense outlined clearable").classes("w-full text-xs")
                            wiki_nav = ui.column().classes("w-full gap-2 gc-master-pane")
                        wiki_content = ui.card().classes("gc-card p-5 flex-1 min-w-0")

                # Tab 2: On-Demand Report Generator
                prefs = ctx.engine().get_ui_preferences()
                with ui.tab_panel(t_reports).classes("p-0 pt-3 gap-4"):
                    with ui.card().classes("gc-card p-4 w-full"):
                        with ui.row().classes("items-center gap-3 w-full flex-wrap"):
                            view_sel = ui.select(
                                REPORT_VIEWS, value=_report_view(prefs.report_view), label="Report View"
                            ).props("dense outlined").classes("w-56 text-xs")
                            fmt_sel = ui.select(
                                REPORT_FORMATS,
                                value=prefs.report_format,
                                label="Format",
                            ).props("dense outlined").classes("w-44 text-xs")
                            scope_in = ui.input(
                                label="Scope filter (optional)", placeholder="e.g. governance"
                            ).props("dense outlined clearable").classes("w-52 text-xs")

                            async def download_report() -> None:
                                view = view_sel.value
                                try:
                                    fmt, content = await ng_run.io_bound(
                                        _render_report, view, fmt_sel.value, scope_in.value
                                    )
                                except Exception as exc:
                                    ui.notify(f"The report could not be created: {exc}", type="negative")
                                    return
                                ext_map = {
                                    "markdown": "md",
                                    "html": "html",
                                    "mermaid": "mmd",
                                    "dot": "dot",
                                }
                                filename = (
                                    f"groundcontrol-{view}.{ext_map.get(fmt, 'txt')}"
                                )
                                ui.download(content.encode("utf-8"), filename)

                            action_button(ActionKind.download, download_report, label="Download Export")

                    preview_card = ui.card().classes("gc-card p-5 w-full")

            shown = ShownParts()

            def redraw_wiki(sel_path: str | None = None) -> None:
                if sel_path is not None:
                    wiki_state["selected"] = sel_path
                groups = data["groups"]
                q = (wiki_state["search"] or "").strip().lower()
                if shown.changed("nav", (groups, wiki_state["selected"], q)):
                    render_nav(groups, q)
                doc = ctx.engine().wiki.read_page(wiki_state["selected"])
                if shown.changed("page", doc):
                    render_page(doc)

            def render_nav(groups: dict[str, list[dict]], q: str) -> None:
                wiki_nav.clear()
                with wiki_nav:
                    total = sum(len(items) for items in groups.values())
                    if total == 0:
                        with ui.card().classes("gc-card p-4 w-full"):
                            ui.label("LLM Wiki not compiled yet.").classes("text-xs font-semibold")
                            ui.label(f"Click '{compile_label}' or run `spec wiki compile`.").classes(
                                "text-xs gc-muted mt-1"
                            )
                    else:
                        matched_groups = 0
                        for group_key, items in groups.items():
                            filtered_items = [
                                item
                                for item in items
                                if not q
                                or q in item["title"].lower()
                                or q in item["rel_path"].lower()
                            ]
                            if not filtered_items:
                                continue
                            matched_groups += 1
                            has_selected = any(
                                it["rel_path"] == wiki_state["selected"] for it in filtered_items
                            )
                            should_open = group_key == "navigation" or has_selected or bool(q)
                            with ui.expansion(
                                f"{WIKI_GROUP_LABELS[group_key]} ({len(filtered_items)})",
                                value=should_open,
                            ).classes("w-full gc-expansion").props("dense"):
                                for item in filtered_items:
                                    rel = item["rel_path"]
                                    is_sel = rel == wiki_state["selected"]
                                    with list_item(
                                        rel,
                                        redraw_wiki,
                                        selected=is_sel,
                                        classes="gc-nav-link items-start",
                                        tones=("", "gc-nav-active"),
                                    ):
                                        ui.label(item["title"]).classes("text-xs truncate")
                        if matched_groups == 0:
                            ui.label("No wiki pages match this filter.").classes(
                                "text-xs gc-muted italic p-2"
                            )

            def render_page(doc: dict) -> None:
                eng = ctx.engine()
                wiki_content.clear()
                with wiki_content:
                    if not doc["ok"]:
                        ui.label(doc["error"]).classes("text-sm gc-muted italic")
                    else:
                        ui.label(doc["rel_path"]).classes("text-xs font-mono gc-muted mb-2")
                        safe_md = eng.wiki.rewrite_links_for_ui(doc["rel_path"], doc["content"])
                        ui.markdown(
                            safe_md, extras=["tables", "fenced-code-blocks"], sanitize=True
                        ).classes("w-full")

            def redraw_report() -> None:
                eng = ctx.engine()
                fmt, rendered = data["report"]
                if not shown.changed("report", data["report"]):
                    return
                preview_card.clear()
                with preview_card:
                    if fmt == "markdown":
                        safe_report = eng.wiki.rewrite_links_for_ui("index.md", rendered)
                        ui.markdown(
                            safe_report, extras=["tables", "fenced-code-blocks"], sanitize=True
                        ).classes("w-full")
                    elif fmt == "mermaid":
                        ui.mermaid(rendered).classes("w-full mb-3")
                        ui.code(rendered, language="text").classes("w-full text-xs")
                    elif fmt == "dot":
                        ui.code(rendered, language="text").classes("w-full text-xs")
                    else:
                        ui.code(rendered, language="html").classes("w-full text-xs")

            wiki_filter.on_value_change(
                lambda e: (wiki_state.__setitem__("search", e.value or ""), redraw_wiki())
            )

            def read() -> dict[str, Any]:
                return {
                    "groups": ctx.engine().wiki.list_pages(),
                    "report": _render_report(view_sel.value, fmt_sel.value, scope_in.value),
                }

            def show(fresh: dict[str, Any]) -> None:
                nonlocal data
                data = fresh
                redraw_wiki()
                redraw_report()

            refresh = reload_with(read, show)

            def choose(**preference: str) -> Awaitable[None]:
                # Saved at once, in the order of the clicks. Only the report takes time.
                ctx.engine().update_ui_preferences(**preference)
                return refresh()

            view_sel.on_value_change(lambda e: choose(report_view=e.value))
            fmt_sel.on_value_change(lambda e: choose(report_format=e.value))
            scope_in.on_value_change(refresh)
            redraw_wiki()
            redraw_report()
            live.on_change(refresh)
