"""Overview: compact KPIs, grouped Todos feed, and verification history."""

from __future__ import annotations

from nicegui import run, ui

from groundcontrol.dashboard.layout import app_shell, loading_page, preview_heading, status_badge
from groundcontrol.dashboard.pages.overview_flows import render_flows_overview
from groundcontrol.dashboard.pages.overview_history import render_verification_history
from groundcontrol.dashboard.pages.overview_todos import render_todo_feed
from groundcontrol.dashboard.state import get_context


def register_overview_page() -> None:

    @ui.page("/")
    @loading_page
    def overview_page() -> None:

        ctx = get_context()
        client = ui.context.client

        with app_shell("/", "Overview") as live:
            with ui.row().classes("items-center justify-between w-full"):
                with ui.column().classes("gap-0"):
                    ui.label("Project Overview").classes("text-2xl font-bold gc-heading")

                    subtitle_lbl = ui.label("").classes("text-xs gc-muted font-mono")

                with ui.row().classes("gap-2"):
                    ui.button(
                        "Approvals",
                        icon="fact_check",
                        on_click=lambda: ui.navigate.to("/approvals"),
                    ).props("outline no-caps color=indigo size=sm")

                    ui.button(
                        "Verification",
                        icon="verified",
                        on_click=lambda: ui.navigate.to("/verification"),
                    ).props("unelevated no-caps color=indigo size=sm")

            body_box = ui.column().classes("w-full gap-3")

            render_flows_overview(live)

            render_todo_feed(live)

            history_box = ui.column().classes("w-full")

            def redraw(ov: dict, complexity: dict) -> None:

                eng = ctx.engine()

                st = ov["status"]

                counts = ov["counts"]

                cov = ov["coverage"]

                full_cov = ov["report"]

                spec_g = full_cov["spec_grounding"]

                formal_cov = full_cov["formal"]

                runs = eng.list_runs()

                last_run = runs[0] if runs else None

                formal_count = formal_cov["formal_models"] + formal_cov["theorems"]

                subtitle_lbl.set_text(
                    f"Snapshot {st['current_snapshot']} ({'VERIFIED' if st['is_verified'] else 'STALE'}) • Last verified: "
                    f"{st['last_verified']['run_id'] if st['last_verified'] else 'None'}"
                )

                body_box.clear()

                with body_box:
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
                                    on_click=lambda: ui.navigate.to("/specs"),
                                ).props("outline no-caps color=negative size=sm")

                    # Separate KPI cards (never collapsed into a single correctness percentage)

                    with ui.element("div").classes("gc-overview-kpis"):
                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Spec Tree Grounding", "/specs", compact=True)

                            ui.label(f"{spec_g['grounding_pct']:.0f}%").classes(
                                "text-xl font-bold gc-tabular mt-1 "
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

                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Code Bindings", "/bindings", compact=True)

                            ui.label(f"{cov['resolved_bindings']}/{cov['total_bindings']}").classes(
                                "text-xl font-bold gc-heading gc-tabular mt-1"
                            )

                            ui.label(
                                f"Missing: {cov['missing_bindings']} • Ambiguous: {cov['ambiguous_bindings']}"
                            ).classes("text-xs gc-muted mt-1")

                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Lean & Formal", "/lean", compact=True)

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

                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Application Tests", "/verification", compact=True)

                            if last_run:
                                passed = last_run.test_summary.get("passed", 0)

                                failed = last_run.test_summary.get("failed", 0)

                                ui.label(f"{passed} pass / {failed} fail").classes(
                                    "text-lg font-bold gc-tabular mt-1 "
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

                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Approvals & Notifications", "/approvals", compact=True)

                            pending = st["pending_approvals"]

                            ui.label(str(pending)).classes(
                                "text-xl font-bold gc-tabular "
                                + ("gc-text-warning" if pending else "gc-heading")
                            )

                            ui.label(
                                f"{pending} approval request(s) awaiting your decision"
                            ).classes("text-xs gc-muted")

                            ui.label(
                                f"{len(eng.approvals.list_notifications(unread_only=True))} unread notifications"
                            ).classes("text-xs gc-muted")

                        with ui.card().classes("gc-card gc-overview-kpi"):
                            preview_heading("Code Complexity", "/complexity", compact=True)

                            maximum = complexity["maximum"]

                            ui.label(
                                "Unavailable"
                                if maximum is None
                                else f"{maximum:.2f} / {complexity['limit']}"
                            ).classes(
                                "text-xl font-bold gc-tabular "
                                + ("gc-text-danger" if complexity["exceeded"] else "gc-heading")
                            )

                            ui.label(
                                f"Threshold {complexity['limit']} · {complexity['exceeded']} files above limit"
                            ).classes("text-xs gc-muted")

                history_box.clear()

                with history_box:
                    render_verification_history(runs)

            async def refresh() -> None:

                eng = ctx.engine()

                overview = await run.io_bound(lambda: eng.overview(include_grounding=True))

                complexity = await run.io_bound(eng.complexity_report)

                if not client.is_deleted:
                    redraw(overview, complexity)

            redraw(
                ui.context.client.storage.pop("gc_overview"),
                ui.context.client.storage.pop("gc_complexity"),
            )

            live.on_change(refresh)
