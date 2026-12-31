"""Unified Search & RAG page (`/search`): exact, by words, and by meaning."""

from __future__ import annotations

from urllib.parse import quote

from nicegui import run as ng_run
from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales.preferences import SEARCH_MODES
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import ShownParts, app_shell, loading_page, status_badge
from groundcontrol.dashboard.state import get_context
from groundcontrol.retrieval.local.process import STARTING
from groundcontrol.retrieval.text_vectors import IN_BACKGROUND


def _route_for_result(item: dict, *, docs_dir: str = "docs") -> str:
    et = item.get("entity_type")
    eid = item.get("id", "")
    if et == "node":
        if item.get("kind") in ("formal_model", "theorem"):
            return f"/lean/{eid}"
        return f"/specs/{eid}"
    if et == "instruction":
        return "/instructions"
    if et == "workflow":
        return f"/workflows/{eid}"
    if et == "task":
        return f"/tasks/{eid}"
    if et == "todo":
        return f"/todos/{eid}#{item.get('anchor', '')}"
    if et == "document":
        src = str(item.get("source_path") or "").replace("\\", "/").lstrip("/")
        prefix = docs_dir.replace("\\", "/").strip("/") + "/"
        if src.startswith(prefix):
            rel = src[len(prefix) :]
            return f"/docs?page={quote(rel, safe='/')}"
        return "/docs"
    return "/"


def register_search_page() -> None:
    @ui.page("/search")
    @loading_page
    def search_page(q: str = "") -> None:
        ctx = get_context()

        with app_shell("/search", "Unified Search & RAG") as live:
            with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("Unified Search & Documentation RAG").classes(
                        "text-2xl font-bold gc-heading"
                    )
                    ui.label(
                        "Combine deterministic exact/FTS5 lookup with search by meaning."
                    ).classes("text-xs gc-muted")

                rag_status_box = ui.row().classes("items-center gap-2")

                async def rebuild_rag() -> None:
                    if ctx.read_only:
                        ui.notify("Index rebuild is disabled in --read-only mode.", type="warning")
                        return
                    rebuild_btn.disable()
                    try:
                        eng = ctx.engine()
                        res = await ng_run.io_bound(
                            lambda: eng.rebuild_indexes(semantic=True)
                        )
                        sem_res = res.get("semantic", {})
                        if sem_res.get("ok"):
                            ui.notify(
                                f"RAG index updated: {sem_res['indexed']} embedded, "
                                f"{sem_res['skipped_unchanged']} cached ({sem_res['model']}).",
                                type="positive",
                            )
                        else:
                            ui.notify(
                                f"FTS5 rebuilt; semantic skipped: {sem_res.get('reason')}",
                                type="warning",
                            )
                        refresh_rag_banner()
                        run_search()
                    except Exception as exc:
                        ui.notify(f"The index could not be rebuilt: {exc}", type="negative")
                    finally:
                        rebuild_btn.enable()

                rebuild_btn = action_button(
                    ActionKind.run, rebuild_rag, label="Rebuild RAG Index", read_only=ctx.read_only
                )

            def refresh_rag_banner() -> None:
                rag_status_box.clear()
                rag_st = ctx.engine().rag.status()
                with rag_status_box:
                    ui.badge(
                        f"{rag_st['model']} ({rag_st['dimensions']}d)",
                        color="indigo" if rag_st["available"] else "blue-grey",
                    ).classes("text-[11px] font-mono")
                    ui.badge(
                        f"{rag_st['indexed_chunks']} chunks indexed",
                        color="positive" if rag_st["indexed_chunks"] > 0 else "grey",
                    ).props("outline").classes("text-[11px] font-mono gc-tabular")
                    if not rag_st["available"]:
                        ui.label(rag_st["availability_reason"]).classes("text-[11px] gc-muted")

            refresh_rag_banner()

            prefs = ctx.engine().get_ui_preferences()
            with ui.card().classes("gc-card p-4 w-full"):
                with ui.row().classes("items-center gap-2 w-full flex-wrap"):
                    q_in = ui.input(
                        placeholder="Ask a conceptual question or search by ID, symbol, or documentation...",
                        value=q,
                    ).props("dense outlined clearable").classes("flex-1 min-w-64 text-sm gc-search-input")
                    mode_sel = ui.select(
                        SEARCH_MODES,
                        value=prefs.search_mode,
                    ).props("dense outlined").classes("w-64 text-xs")
                    et_sel = ui.select(
                        {
                            "all": "All entities & docs",
                            "node": "Specifications / Nodes",
                            "document": "Markdown Documentation",
                            "instruction": "Instructions",
                            "workflow": "Workflows",
                            "task": "Tasks",
                            "todo": "Todos",
                        },
                        value="all",
                    ).props("dense outlined").classes("w-48 text-xs")
                    state_sel = ui.select(["any", "new", "planned", "failed", "completed"], value="any", label="Todo state")
                    state_sel.bind_visibility_from(et_sel, "value", backward=lambda v: v == "todo")
                    pol_sel = ui.select(
                        {
                            "all": "All policies",
                            "approval_required": "approval_required",
                            "mutable": "mutable",
                            "inherit": "inherit",
                        },
                        value="all",
                    ).props("dense outlined").classes("w-40 text-xs")

            results_box = ui.column().classes("w-full gap-2")

            shown = ShownParts()
            waiting = False

            def run_search() -> None:
                nonlocal waiting
                eng = ctx.engine()
                resp = eng.todos.search(
                    (q_in.value or "").strip(),
                    states=[] if state_sel.value == "any" else [state_sel.value],
                    mode=mode_sel.value,
                ) if et_sel.value == "todo" else eng.search_advanced(
                    (q_in.value or "").strip(),
                    mode=mode_sel.value,
                    entity_type=None if et_sel.value == "all" else et_sel.value,
                    policy=None if pol_sel.value == "all" else pol_sel.value,
                    limit=50,
                )
                hits = resp["items"]
                waiting = resp.get("fallback_reason") in (STARTING, IN_BACKGROUND)
                if not shown.changed("results", resp):
                    return  # The place in the list and the focus stay.
                results_box.clear()
                with results_box:
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(
                            f"{resp['count']} result(s) • Mode: {resp['mode']}"
                        ).classes("text-xs gc-muted font-mono gc-tabular")
                        if resp.get("fallback_reason"):
                            ui.label(f"Fallback note: {resp['fallback_reason']}").classes(
                                "text-xs gc-text-warning"
                            )
                    if not hits:
                        ui.label("No matching records found.").classes(
                            "text-sm gc-muted italic py-4"
                        )
                    docs_dir = eng.get_config().docs_dir
                    for item in hits:
                        target_url = _route_for_result(item, docs_dir=docs_dir)
                        with ui.card().classes("gc-card gc-search-result p-3 w-full"):
                            with ui.row().classes("items-center justify-between w-full gap-2"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.badge(item["id"], color="indigo").classes("font-mono text-[10px]")
                                    ui.badge(item["kind"], color="slate").props("outline").classes(
                                        "text-[10px]"
                                    )
                                    status_badge(item["policy"])
                                    ui.badge(
                                        str(item.get("match_engine", "fts5")), color="teal"
                                    ).props("outline").classes("text-[10px] font-mono")
                                    if "score" in item:
                                        ui.label(f"score {item['score']}").classes(
                                            "text-[10px] font-mono gc-muted gc-tabular"
                                        )
                                ui.link("Open ->", target_url).classes(
                                    "text-xs font-semibold gc-link"
                                )
                            ui.label(item["title"]).classes("text-sm font-semibold mt-1")
                            if item.get("snippet"):
                                ui.label(item["snippet"]).classes(
                                    "text-xs gc-muted mt-1 whitespace-pre-wrap line-clamp-3"
                                )
                            if item.get("source_path") or item.get("scope"):
                                ui.label(
                                    f"Source: {item.get('source_path') or item.get('scope')}"
                                ).classes("text-[11px] font-mono gc-muted mt-1")

            q_in.on_value_change(lambda _: run_search())
            mode_sel.on_value_change(
                lambda e: (ctx.engine().update_ui_preferences(search_mode=e.value), run_search())
            )
            et_sel.on_value_change(lambda _: run_search())
            state_sel.on_value_change(lambda _: run_search())
            pol_sel.on_value_change(lambda _: run_search())
            run_search()

            def follow_model() -> None:
                """Show the progress of the local model, and search again once it can answer."""
                if shown.changed("model", ctx.engine().rag.status()):
                    refresh_rag_banner()
                if waiting:
                    run_search()

            ui.timer(3.0, follow_model, immediate=False)
            live.on_change(lambda: (refresh_rag_banner(), run_search()))
