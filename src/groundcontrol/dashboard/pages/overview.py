"""Overview page (`/`): separate KPI categories, pending approvals banner, active tasks, trends."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.dashboard.layout import app_shell, loading_page, status_badge
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import ApprovalStatus


def register_overview_page() -> None:
    @ui.page("/")
    @loading_page
    def overview_page() -> None:
        ctx = get_context()

        with app_shell("/", "Overview") as live:
            with ui.row().classes("items-center justify-between w-full"):
                with ui.column().classes("gap-0"):
                    ui.label("Project Overview").classes("text-2xl font-bold gc-heading")
                    subtitle_lbl = ui.label("").classes("text-xs gc-muted font-mono")
                with ui.row().classes("gap-2"):
                    ui.button(
                        "Approvals", icon="fact_check", on_click=lambda: ui.navigate.to("/approvals")
                    ).props("outline no-caps color=indigo size=sm")
                    ui.button(
                        "Verification", icon="verified", on_click=lambda: ui.navigate.to("/verification")
                    ).props("unelevated no-caps color=indigo size=sm")

            body_box = ui.column().classes("w-full gap-4")

            def redraw() -> None:
                eng = ctx.engine()
                ov = ui.context.client.storage.pop("gc_overview", None) or eng.overview(include_grounding=True)
                st = ov["status"]
                counts = ov["counts"]
                cov = ov["coverage"]
                full_cov = ov["report"]
                spec_g = full_cov["spec_grounding"]
                formal_cov = full_cov["formal"]
                runs = eng.list_runs()
                last_run = runs[0] if runs else None
                pending_approvals = eng.approvals.list_requests(status=ApprovalStatus.pending)
                tasks = [
                    t for t in eng.list_tasks() if t.state in ("active", "blocked_on_approval")
                ]
                formal_count = formal_cov["formal_models"] + formal_cov["theorems"]

                subtitle_lbl.set_text(
                    f"Snapshot {st['current_snapshot']} • Last verified: "
                    f"{st['last_verified']['run_id'] if st['last_verified'] else 'None'}"
                )

                body_box.clear()
                with body_box:
                    # Priority Banner for Pending Human Approvals
                    if pending_approvals:
                        with ui.card().classes("w-full gc-alert-warning shadow-none p-4"):
                            with ui.row().classes("items-center justify-between w-full"):
                                with ui.row().classes("items-center gap-3"):
                                    ui.icon("notification_important", size="28px").classes(
                                        "gc-text-warning"
                                    )
                                    with ui.column().classes("gap-0"):
                                        ui.label(
                                            f"{len(pending_approvals)} approval request(s) awaiting your decision"
                                        ).classes("text-base font-bold gc-heading")
                                        ui.label(
                                            "Protected specification updates or workflow gates are paused until reviewed."
                                        ).classes("text-xs gc-muted")
                                ui.button(
                                    "Review Approvals",
                                    on_click=lambda: ui.navigate.to("/approvals"),
                                ).props("unelevated no-caps color=deep-orange")
                            with ui.column().classes("w-full gap-1 mt-3"):
                                for req in pending_approvals[:3]:
                                    with ui.row().classes(
                                        "items-center justify-between w-full gc-card px-3 py-1.5"
                                    ):
                                        with ui.row().classes("items-center gap-2"):
                                            ui.badge(req.id, color="deep-orange").classes(
                                                "text-[10px] font-mono"
                                            )
                                            ui.badge(req.category.value, color="indigo").props(
                                                "outline"
                                            ).classes("text-[10px]")
                                            ui.label(req.title).classes(
                                                "text-xs font-medium gc-heading"
                                            )
                                        ui.link("Inspect diff ->", f"/approvals/{req.id}").classes(
                                            "text-xs font-semibold gc-link"
                                        )

                    # Ungrounded Specs / Formal Islands Alert Banner (S023)
                    if spec_g["ungrounded_specs"] or formal_cov["ungrounded_formal"]:
                        with ui.card().classes("w-full gc-alert-danger shadow-none p-4"):
                            with ui.row().classes("items-center justify-between w-full"):
                                with ui.column().classes("gap-0"):
                                    ui.label(
                                        "Ungrounded Knowledge Tree Nodes Detected (E502 / E503)"
                                    ).classes("text-sm font-bold gc-heading")
                                    ui.label(
                                        f"Ungrounded specs: {', '.join(spec_g['ungrounded_specs']) or 'None'} • "
                                        f"Ungrounded Lean artifacts: {', '.join(formal_cov['ungrounded_formal']) or 'None'}"
                                    ).classes("text-xs font-mono gc-muted")
                                ui.button(
                                    "Inspect Tree",
                                    on_click=lambda: ui.navigate.to("/graph"),
                                ).props("outline no-caps color=negative size=sm")

                    # Separate KPI cards (never collapsed into a single correctness percentage)
                    with ui.element("div").classes("gc-kpi-grid"):
                        with ui.card().classes("gc-card p-4"):
                            ui.label("Spec Tree Grounding").classes(
                                "text-xs font-semibold uppercase gc-muted"
                            )
                            ui.label(f"{spec_g['grounding_pct']:.0f}%").classes(
                                "text-3xl font-bold gc-tabular mt-1 "
                                + (
                                    "gc-text-success"
                                    if not spec_g["ungrounded_specs"]
                                    else "gc-text-danger"
                                )
                            )
                            ui.label(
                                f"{spec_g['grounded_specs']}/{spec_g['total_active_specs']} grounded • "
                                f"{spec_g['leaf_specs']} leaves • {counts['edges']} edges"
                            ).classes("text-xs gc-muted mt-1")

                        with ui.card().classes("gc-card p-4"):
                            ui.label("Code Bindings").classes(
                                "text-xs font-semibold uppercase gc-muted"
                            )
                            ui.label(f"{cov['resolved_bindings']}/{cov['total_bindings']}").classes(
                                "text-3xl font-bold gc-heading gc-tabular mt-1"
                            )
                            ui.label(
                                f"Missing: {cov['missing_bindings']} • Ambiguous: {cov['ambiguous_bindings']}"
                            ).classes("text-xs gc-muted mt-1")

                        with ui.card().classes("gc-card p-4"):
                            ui.label("Lean & Formal").classes(
                                "text-xs font-semibold uppercase gc-muted"
                            )
                            lean_state = (
                                last_run.checks.get("lean_build").value
                                if last_run and "lean_build" in last_run.checks
                                else "not_configured"
                            )
                            with ui.row().classes("items-center gap-2 mt-2"):
                                status_badge(lean_state)
                                ui.label(f"{formal_cov['formal_coverage_pct']:.0f}%").classes(
                                    "text-sm font-bold gc-heading gc-tabular"
                                )
                            ui.label(
                                f"{formal_count} artifact(s) • {formal_cov['grounding_pct']:.0f}% dual-tree grounded"
                            ).classes("text-xs gc-muted mt-2")

                        with ui.card().classes("gc-card p-4"):
                            ui.label("Application Tests").classes(
                                "text-xs font-semibold uppercase gc-muted"
                            )
                            if last_run:
                                passed = last_run.test_summary.get("passed", 0)
                                failed = last_run.test_summary.get("failed", 0)
                                ui.label(f"{passed} pass / {failed} fail").classes(
                                    "text-2xl font-bold gc-tabular mt-1 "
                                    + (
                                        "gc-text-success"
                                        if failed == 0 and last_run.ok
                                        else "gc-text-danger"
                                    )
                                )
                                ui.label(
                                    f"Run {last_run.id} on snapshot {last_run.snapshot}"
                                ).classes("text-xs gc-muted font-mono mt-1")
                            else:
                                ui.label("No runs yet").classes("text-2xl font-bold gc-muted mt-1")
                                ui.label("Run `spec run` to collect evidence").classes(
                                    "text-xs gc-muted mt-1"
                                )

                    # Active Tasks + Recent Diagnostics
                    with ui.grid(columns=2).classes("w-full gap-4"):
                        with ui.card().classes("gc-card p-4"):
                            with ui.row().classes("items-center justify-between w-full mb-2"):
                                ui.label("Active Workflow Tasks").classes(
                                    "text-sm font-bold gc-heading"
                                )
                                ui.link("All workflows ->", "/workflows").classes(
                                    "text-xs font-semibold gc-link"
                                )
                            if not tasks:
                                ui.label(
                                    "No active tasks. Start one with `spec workflow start`."
                                ).classes("text-xs gc-muted italic py-4")
                            else:
                                for t in tasks:
                                    with ui.row().classes(
                                        "items-center justify-between w-full py-2 gc-row-divider"
                                    ):
                                        with ui.column().classes("gap-0.5"):
                                            ui.link(f"{t.id} — {t.goal}", f"/tasks/{t.id}").classes(
                                                "text-sm font-semibold gc-link"
                                            )
                                            ui.label(
                                                f"Workflow: {t.workflow_id} • Stage: {t.stage} • Checkpoint #{t.checkpoint}"
                                            ).classes("text-xs gc-muted")
                                        status_badge(t.state)

                        with ui.card().classes("gc-card p-4"):
                            with ui.row().classes("items-center justify-between w-full mb-2"):
                                ui.label("Latest Run Diagnostics").classes(
                                    "text-sm font-bold gc-heading"
                                )
                                ui.link("Verification history ->", "/verification").classes(
                                    "text-xs font-semibold gc-link"
                                )
                            if not last_run:
                                ui.label("No verification runs recorded yet.").classes(
                                    "text-xs gc-muted italic py-4"
                                )
                            elif not last_run.diagnostics:
                                ui.label(
                                    f"Run {last_run.id} completed with 0 diagnostics."
                                ).classes("text-xs gc-text-success font-medium py-4")
                            else:
                                for d in last_run.diagnostics[:6]:
                                    with ui.row().classes(
                                        "items-start justify-between w-full py-1.5 gc-row-divider gap-2"
                                    ):
                                        with ui.row().classes("items-center gap-2"):
                                            ui.badge(
                                                d.code,
                                                color="negative"
                                                if d.severity == "error"
                                                else "warning",
                                            ).classes("text-[10px] font-mono")
                                            ui.label(d.message).classes("text-xs gc-heading")

                    # Verification History Chart
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label("Verification History").classes(
                            "text-sm font-bold gc-heading mb-2"
                        )
                        if not runs:
                            ui.label(
                                "Execute `spec run` to populate real verification history."
                            ).classes("text-xs gc-muted italic py-3")
                        else:
                            ordered = list(reversed(runs[:15]))
                            ui.echart(
                                {
                                    "tooltip": {"trigger": "axis"},
                                    "xAxis": {
                                        "type": "category",
                                        "data": [r.id for r in ordered],
                                    },
                                    "yAxis": {"type": "value", "name": "Duration (s)"},
                                    "series": [
                                        {
                                            "name": "Run Duration",
                                            "type": "bar",
                                            "data": [
                                                {
                                                    "value": r.duration_seconds,
                                                    "itemStyle": {
                                                        "color": "#10b981" if r.ok else "#ef4444"
                                                    },
                                                }
                                                for r in ordered
                                            ],
                                        }
                                    ],
                                }
                            ).classes("w-full h-56")

            redraw()
            live.on_change(redraw)
