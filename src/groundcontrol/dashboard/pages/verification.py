"""Verification & Runs pages (`/verification`, `/runs/{id}`): 7-check status, diagnostics, live runner."""

from __future__ import annotations

from nicegui import run as ng_run
from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import (
    ShownParts,
    app_shell,
    list_item,
    loading_page,
    render_pagination_bar,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import RunRecord

_RUNS_PAGE_SIZE = 12


def _render_run_detail(run_id: str) -> None:
    eng = get_context().engine()
    rec = eng.get_run(run_id)
    if rec is None:
        ui.label(f"Run '{run_id}' not found.").classes("text-sm gc-text-danger font-semibold")
        return

    with ui.column().classes("w-full gap-4"):
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-center justify-between w-full"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.badge(rec.id, color="indigo").classes("font-mono text-xs")
                        status_badge("passed" if rec.ok else "failed")
                        if rec.lock_updated:
                            ui.badge("LOCK UPDATED", color="positive").props("outline").classes("text-[10px]")
                    ui.label(
                        f"Snapshot: {rec.snapshot} • Duration: {rec.duration_seconds}s • "
                        f"Timestamp: {rec.timestamp[:19].replace('T', ' ')} UTC"
                    ).classes("text-xs font-mono gc-muted")
                ui.label(
                    f"Tests: {rec.test_summary.get('passed', 0)} passed, "
                    f"{rec.test_summary.get('failed', 0)} failed, "
                    f"{rec.test_summary.get('skipped', 0)} skipped"
                ).classes("text-xs font-mono font-semibold gc-heading")

        # Independent Check Grid
        with ui.card().classes("gc-card p-4 w-full"):
            ui.label("Independent Verification Dimensions").classes("text-sm font-bold gc-heading mb-2")
            with ui.element("div").classes("gc-kpi-grid"):
                for check_name, check_val in rec.checks.items():
                    with ui.column().classes("p-2.5 gc-card-subtle"):
                        ui.label(check_name.replace("_", " ").title()).classes(
                            "text-[11px] font-semibold gc-muted mb-1"
                        )
                        status_badge(check_val.value)

        # Diagnostics & Counterexamples
        with ui.card().classes("gc-card p-4 w-full"):
            ui.label(f"Diagnostics ({len(rec.diagnostics)})").classes("text-sm font-bold gc-heading mb-2")
            if not rec.diagnostics:
                ui.label("No errors or warnings reported.").classes("text-xs gc-text-success font-medium")
            for d in rec.diagnostics:
                with ui.column().classes(
                    "w-full p-3 mb-2 "
                    + (
                        "gc-alert-danger"
                        if d.severity == "error"
                        else "gc-alert-warning"
                    )
                ):
                    with ui.row().classes("items-center justify-between w-full"):
                        with ui.row().classes("items-center gap-2"):
                            ui.badge(
                                d.code,
                                color="negative" if d.severity == "error" else "warning",
                            ).classes("text-[10px] font-mono")
                            ui.label(d.reason).classes("text-xs font-bold gc-heading")
                        if d.location:
                            ui.label(d.location).classes("text-[11px] font-mono gc-muted")
                    ui.label(d.message).classes("text-xs gc-heading mt-1")
                    if d.suggested_action:
                        ui.label(f"Suggested action: {d.suggested_action}").classes(
                            "text-[11px] gc-muted italic mt-0.5"
                        )
                    if d.input_data is not None or d.expected is not None or d.actual is not None:
                        ui.label(
                            f"Counterexample -> input={d.input_data} | expected={d.expected} | actual={d.actual}"
                        ).classes("text-[11px] font-mono gc-text-danger mt-1")

        # Raw Test Runner Output
        if rec.test_output:
            with ui.expansion("Application Test Runner Output", icon="terminal").classes(
                "w-full gc-expansion"
            ):
                ui.code(rec.test_output, language="text").classes("w-full text-xs")


def _verification_view(selected_run_id: str | None = None) -> None:
    ctx = get_context()
    state: dict[str, str | int | None] = {"selected": selected_run_id, "page": 1}

    with app_shell("/verification", "Verification & Runs") as live:
        with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Verification & Runs").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "Full `spec run` history, independent check states, diagnostics, and application test evidence."
                ).classes("text-xs gc-muted")

            run_status_label = ui.label("").classes("text-xs gc-text-primary font-mono")

            async def trigger_run() -> None:
                if ctx.read_only:
                    ui.notify("Manual verification is disabled in --read-only mode.", type="warning")
                    return
                run_btn.disable()
                run_status_label.set_text("Running full `spec run` in background...")
                try:
                    rec = await ng_run.io_bound(lambda: ctx.engine().compiler.run())
                    ui.notify(
                        f"Run {rec.id} finished: {'PASSED' if rec.ok else 'FAILED'}",
                        type="positive" if rec.ok else "negative",
                    )
                    state["selected"] = rec.id
                    redraw()
                except Exception as exc:
                    ui.notify(f"Verification could not finish: {exc}", type="negative")
                finally:
                    run_status_label.set_text("")
                    run_btn.enable()

            with ui.row().classes("items-center gap-3"):
                run_btn = action_button(
                    ActionKind.run,
                    trigger_run,
                    label="Run Verification (`spec run`)",
                    read_only=ctx.read_only,
                )

        chart_box = ui.column().classes("w-full")
        with ui.element("div").classes("gc-split-view"):
            left = ui.column().classes("w-80 shrink-0 gap-2 gc-master-pane")
            right = ui.column().classes("flex-1 min-w-0")

        shown = ShownParts()

        def redraw(sel: str | None = None) -> None:
            if sel:
                state["selected"] = sel
            runs = ctx.engine().list_runs()
            target = state["selected"] or (runs[0].id if runs else None)
            if shown.changed("chart", runs[:20]):
                redraw_chart(runs)
            if shown.changed("list", (runs, state["page"], target)):
                redraw_list(runs, target)
            if shown.changed("detail", (target, next((r for r in runs if r.id == target), None))):
                redraw_detail(target)

        def redraw_chart(runs: list[RunRecord]) -> None:
            chart_box.clear()
            with chart_box:
                if runs:
                    ordered = list(reversed(runs[:20]))
                    # The chart is a canvas, which cannot read the CSS tokens of the theme.
                    dark = ui.context.client.storage["gc_theme"].value
                    ink, line = ("#c3c8d2", "#3a4150") if dark else ("#4b5563", "#d5d9e0")
                    with ui.card().classes("gc-card p-3 w-full"):
                        ui.echart(
                            {
                                "tooltip": {"trigger": "axis"},
                                "textStyle": {"color": ink},
                                "grid": {"top": 36, "bottom": 28, "left": 44, "right": 12},
                                "xAxis": {
                                    "type": "category",
                                    "data": [r.id for r in ordered],
                                    "axisLabel": {"color": ink},
                                },
                                "yAxis": {
                                    "type": "value",
                                    "name": "Duration (s)",
                                    "nameTextStyle": {"color": ink},
                                    "axisLabel": {"color": ink},
                                    "splitLine": {"lineStyle": {"color": line}},
                                },
                                "series": [
                                    {
                                        "type": "bar",
                                        "data": [
                                            {
                                                "value": r.duration_seconds,
                                                "itemStyle": {"color": "#10b981" if r.ok else "#ef4444"},
                                            }
                                            for r in ordered
                                        ],
                                    }
                                ],
                            }
                        ).classes("w-full h-44")

        def redraw_list(runs: list[RunRecord], target: str | None) -> None:
            left.clear()
            with left:
                if not runs:
                    ui.label("No verification runs recorded yet.").classes("text-xs gc-muted italic p-3")
                else:
                    page_runs, cur_page, _ = render_pagination_bar(
                        runs,
                        page=int(state["page"] or 1),
                        page_size=_RUNS_PAGE_SIZE,
                        on_page_change=lambda p: (state.__setitem__("page", p), redraw()),
                        item_label="run(s)",
                    )
                    state["page"] = cur_page
                    for r in page_runs:
                        with list_item(r.id, redraw, selected=r.id == target, classes="p-3"):
                            with ui.row().classes("items-center justify-between w-full"):
                                ui.label(r.id).classes("text-xs font-mono font-bold gc-text-primary")
                                status_badge("passed" if r.ok else "failed")
                            ui.label(f"Snap {r.snapshot} • {r.duration_seconds}s").classes(
                                "text-[11px] font-mono gc-muted mt-1"
                            )
                            ui.label(
                                f"Tests: {r.test_summary.get('passed', 0)}P/{r.test_summary.get('failed', 0)}F • "
                                f"Diags: {len(r.diagnostics)}"
                            ).classes("text-[10px] gc-muted")

        def redraw_detail(target: str | None) -> None:
            right.clear()
            with right:
                if target:
                    _render_run_detail(target)
                else:
                    with ui.card().classes("gc-card p-8 w-full text-center"):
                        ui.label("Run `spec run` to collect real verification evidence.").classes(
                            "text-sm gc-muted"
                        )

        redraw(selected_run_id)
        live.on_change(redraw)


def register_verification_pages() -> None:
    @ui.page("/verification")
    @loading_page
    def verification_list_page() -> None:
        _verification_view(None)

    @ui.page("/runs/{run_id}")
    @loading_page
    def run_detail_page(run_id: str) -> None:
        _verification_view(run_id)
