"""Instructions & Governance page (`/instructions`): catalog, guide simulator, protected map, rules."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.locales.settings import APPROVAL_CATEGORIES, APPROVAL_WORDS
from groundcontrol.config.project.defaults import APPROVAL_GATED
from groundcontrol.dashboard.layout import (
    ShownParts,
    app_shell,
    loading_page,
    preview_heading,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import PolicyMode
from groundcontrol.services.project_settings import setting_value


def register_instructions_page() -> None:
    @ui.page("/instructions")
    @loading_page
    def instructions_page() -> None:
        ctx = get_context()
        eng = ctx.engine()
        shown = ShownParts()

        def catalog_title() -> str:
            return f"Instructions Catalog ({len(eng.list_instructions())})"

        with app_shell("/instructions", "Instructions & Governance") as live:
            with ui.column().classes("gap-0"):
                ui.label("Instructions & Governance").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "Query persistent agent instructions, simulate `spec guide`, inspect protected specs, and view HITL rules."
                ).classes("text-xs gc-muted")

            with ui.tabs().classes("w-full") as tabs:
                t_cat = ui.tab("catalog", label=catalog_title())
                t_gov = ui.tab("Protected Entities Map")
                t_hitl = ui.tab("Approval Trigger Rules")

            with ui.tab_panels(tabs, value=t_cat).classes("w-full bg-transparent p-0"):
                # Tab 1: Instructions Catalog + Simulator
                with ui.tab_panel(t_cat).classes("p-0 pt-3 gap-4"):
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label("Simulate `spec instructions query`").classes(
                            "text-sm font-bold gc-heading mb-2"
                        )
                        with ui.row().classes("items-center gap-2 w-full mb-3 flex-wrap"):
                            lang_in = ui.input(placeholder="Language (e.g. python, lean)").props(
                                "dense outlined clearable"
                            ).classes("w-48 text-xs")
                            stage_in = ui.input(placeholder="Stage (e.g. implementation)").props(
                                "dense outlined clearable"
                            ).classes("w-48 text-xs")
                            cat_in = ui.input(placeholder="Category (e.g. coding_convention)").props(
                                "dense outlined clearable"
                            ).classes("w-52 text-xs")

                        results_col = ui.column().classes("w-full gap-2 gc-scroll-pane")

                        def redraw_inst() -> None:
                            items = ctx.engine().query_instructions(
                                language=(lang_in.value or "").strip() or None,
                                stage=(stage_in.value or "").strip() or None,
                                category=(cat_in.value or "").strip() or None,
                            )
                            if not shown.changed("instructions", items):
                                return
                            results_col.clear()
                            with results_col:
                                if not items:
                                    ui.label("No active instructions match these filters.").classes(
                                        "text-xs gc-muted italic py-2"
                                    )
                                for i in items:
                                    with ui.card().classes("gc-card-subtle shadow-none w-full p-3"):
                                        with ui.row().classes("items-center justify-between w-full"):
                                            with ui.row().classes("items-center gap-2"):
                                                ui.badge(i.id, color="indigo").classes("font-mono text-[10px]")
                                                ui.badge(i.category, color="slate").props("outline").classes("text-[10px]")
                                                ui.badge(
                                                    i.priority.value.upper(),
                                                    color="deep-orange" if i.priority.value == "required" else "teal",
                                                ).classes("text-[10px]")
                                            status_badge(i.policy.value)
                                        ui.label(i.instruction).classes("text-sm font-medium gc-heading mt-1")
                                        if i.reason:
                                            ui.label(f"Reason: {i.reason}").classes("text-xs gc-muted mt-0.5")
                                        if i.stages or i.scope:
                                            ui.label(
                                                f"Scope: {i.scope or 'global'} • Stages: {', '.join(i.stages) or 'all'}"
                                            ).classes("text-[11px] font-mono gc-muted mt-1")

                        lang_in.on_value_change(lambda _: redraw_inst())
                        stage_in.on_value_change(lambda _: redraw_inst())
                        cat_in.on_value_change(lambda _: redraw_inst())
                        redraw_inst()

                # Tab 2: Protected Entities Map (searchable + bounded scroll)
                with ui.tab_panel(t_gov).classes("p-0 pt-3"):
                    with ui.card().classes("gc-card p-4 w-full"):
                        with ui.row().classes("items-center justify-between w-full flex-wrap gap-2 mb-2"):
                            ui.label("Protected Specifications (`approval_required` / `immutable`)").classes(
                                "text-sm font-bold gc-heading"
                            )
                            prot_search = ui.input(
                                placeholder="Filter protected entities..."
                            ).props("dense outlined clearable").classes("w-64 text-xs")
                        prot_col = ui.column().classes("w-full gc-scroll-pane")

                        def redraw_protected() -> None:
                            fresh_eng = ctx.engine()
                            policies = fresh_eng.graph.effective_policies()
                            protected_rows = [
                                (n, policies[n.id])
                                for n in fresh_eng.list_nodes()
                                if n.id in policies  # A node may be created between the two reads.
                                and policies[n.id].effective in (PolicyMode.approval_required, PolicyMode.immutable)
                            ]
                            q = (prot_search.value or "").strip().lower()
                            matches = [
                                (n, pol)
                                for n, pol in protected_rows
                                if not q or q in n.id.lower() or q in n.title.lower()
                            ]
                            if not shown.changed("protected", matches):
                                return
                            prot_col.clear()
                            with prot_col:
                                if not matches:
                                    ui.label("No protected specifications match this filter.").classes(
                                        "text-xs gc-muted italic"
                                    )
                                for n, pol in matches:
                                    with ui.row().classes(
                                        "items-center justify-between w-full py-2 gc-row-divider"
                                    ):
                                        with ui.column().classes("gap-0"):
                                            ui.link(f"{n.id} — {n.title}", f"/specs/{n.id}").classes(
                                                "text-sm font-semibold gc-link"
                                            )
                                            ui.label(
                                                f"Declared: {pol.declared.value} • Effective source: {pol.source} • {pol.reason}"
                                            ).classes("text-xs gc-muted font-mono")
                                        status_badge(pol.effective.value)

                        prot_search.on_value_change(lambda _: redraw_protected())
                        redraw_protected()

                # Tab 3: HITL Approval Trigger Rules
                with ui.tab_panel(t_hitl).classes("p-0 pt-3"):
                    with ui.card().classes("gc-card p-4 w-full"):
                        ui.label("Human-in-the-Loop Approval Categories").classes(
                            "text-sm font-bold gc-heading mb-2"
                        )
                        ui.label(
                            "An action that needs your approval waits in Approvals & Notifications, with what it changes."
                        ).classes("text-xs gc-muted")
                        preview_heading("Change these rules", "/settings/governance", destination="Governance settings")
                        hitl_col = ui.column().classes("w-full")

                        def redraw_hitl() -> None:
                            fresh_cfg = ctx.engine().get_config()
                            if not shown.changed("rules", fresh_cfg):
                                return
                            hitl_col.clear()
                            with hitl_col:
                                for category, (name, _) in APPROVAL_CATEGORIES.items():
                                    gated = setting_value(fresh_cfg, f"approval_modes.{category}") == APPROVAL_GATED
                                    with ui.row().classes(
                                        "items-center justify-between w-full py-2 gc-row-divider"
                                    ):
                                        ui.label(name).classes("text-sm font-semibold gc-heading")
                                        ui.badge(APPROVAL_WORDS[not gated], color=None).classes(
                                            "text-[11px] font-semibold "
                                            + ("gc-badge-protected" if gated else "gc-badge-mutable")
                                        )

                        redraw_hitl()

            def refresh() -> None:
                t_cat.props["label"] = catalog_title()
                redraw_inst()
                redraw_protected()
                redraw_hitl()

            live.on_change(refresh)
