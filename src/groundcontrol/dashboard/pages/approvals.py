"""Approvals & Notifications page (`/approvals`, `/approvals/{id}`): HITL Diff & Consent Queue."""

from __future__ import annotations

import json
from typing import Any

from nicegui import ui

from groundcontrol.dashboard.components.diff_viewer import render_approval_diff
from groundcontrol.dashboard.layout import (
    app_shell,
    loading_page,
    render_pagination_bar,
    status_badge,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import ApprovalCategory, ApprovalRequest, ApprovalStatus
from groundcontrol.services.approvals import ApprovalError

_APPROVALS_PAGE_SIZE = 15


def _render_approval_detail(
    req: ApprovalRequest,
    *,
    read_only: bool,
    on_resolved: Any,
) -> None:
    ctx = get_context()
    eng = ctx.engine()
    freshness = eng.approvals.check_freshness(req.id) if req.status == ApprovalStatus.pending else {"fresh": True, "conflicts": []}
    # Reload in case check_freshness marked it stale
    req = eng.approvals.get_request(req.id) or req

    with ui.column().classes("w-full gap-4"):
        # Header card
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-start justify-between w-full gap-3"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.badge(req.id, color="indigo").classes("font-mono text-xs")
                        ui.badge(req.category.value, color="slate").props("outline").classes("text-xs")
                        status_badge(req.status.value)
                    ui.label(req.title).classes("text-lg font-bold gc-heading")
                    ui.label(
                        f"Created: {req.created_at[:19].replace('T', ' ')} UTC • "
                        f"Command: {req.source.command or req.action.operation} • "
                        f"Policy trigger: {req.trigger.policy} ({req.trigger.policy_source or 'default'})"
                    ).classes("text-xs gc-muted font-mono")
                if req.source.task_id:
                    ui.link(f"Task {req.source.task_id} ->", f"/tasks/{req.source.task_id}").classes(
                        "text-xs font-semibold gc-link"
                    )

        # Alerts: Policy Relaxation & Staleness Conflict
        if req.impact.policy_relaxed:
            with ui.row().classes("w-full items-center gap-3 p-3 gc-alert-danger"):
                ui.icon("gpp_maybe", size="24px").classes("gc-text-danger")
                ui.label(
                    "Policy Relaxation Detected: this proposal reduces governance protection on a specification."
                ).classes("text-xs font-semibold gc-heading")

        if req.status == ApprovalStatus.stale or not freshness.get("fresh", True):
            with ui.row().classes("w-full items-center gap-3 p-3 gc-alert-danger"):
                ui.icon("sync_problem", size="24px").classes("gc-text-danger")
                ui.label(
                    "Revision Conflict (Stale): target entities changed since this proposal was created. "
                    + "; ".join(freshness.get("conflicts", []))
                ).classes("text-xs font-semibold gc-heading")

        # Separate untrusted agent narrative from deterministic diff
        with ui.card().classes("w-full gc-card-subtle shadow-none p-3"):
            with ui.row().classes("items-center gap-2 mb-1"):
                ui.icon("smart_toy", size="16px").classes("gc-muted")
                ui.label("Agent Rationale (Narrative Context)").classes(
                    "text-xs font-bold uppercase tracking-wide gc-muted"
                )
            ui.label(req.rationale or "No rationale supplied.").classes(
                "text-sm gc-heading whitespace-pre-wrap"
            )

        # Decision options (for agent_decision_request)
        selected_option_state = {"value": None}
        if req.diff.options:
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Proposed Options").classes("text-sm font-bold gc-heading mb-2")
                opt_map = {
                    str(opt.get("id", idx)): f"{opt.get('label', opt.get('id'))} — {opt.get('description', '')}"
                    for idx, opt in enumerate(req.diff.options)
                }
                radio = ui.radio(opt_map, value=next(iter(opt_map))).classes("text-sm")
                selected_option_state["value"] = radio.value
                radio.on_value_change(lambda e: selected_option_state.__setitem__("value", e.value))

        # Deterministic Before / After Diff Viewer
        with ui.card().classes("gc-card p-4 w-full"):
            render_approval_diff(req)

        # Impact Analysis Panel
        with ui.card().classes("gc-card p-4 w-full"):
            with ui.row().classes("items-center justify-between w-full mb-2"):
                ui.label("Impact Analysis").classes("text-sm font-bold gc-heading")
                if req.action.target_ids:
                    ui.link(
                        "Inspect in Knowledge Graph ->",
                        f"/graph?impact={req.action.target_ids[0]}",
                    ).classes("text-xs font-semibold gc-link")
            with ui.grid(columns=3).classes("w-full gap-3"):
                with ui.column().classes("gap-1"):
                    ui.label("Direct Impact").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(", ".join(req.impact.direct) or "None").classes("text-xs font-mono gc-heading")
                with ui.column().classes("gap-1"):
                    ui.label("Transitive Impact").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(", ".join(req.impact.transitive) or "None").classes("text-xs font-mono gc-heading")
                with ui.column().classes("gap-1"):
                    ui.label("Invalidated Evidence").classes("text-[11px] font-bold uppercase gc-muted")
                    ui.label(", ".join(req.impact.invalidated_evidence) or "None").classes(
                        "text-xs font-mono gc-text-warning"
                    )

        # Transparent Command Payload Inspector
        with ui.expansion("Command Payload to Execute on Approval", icon="terminal").classes(
            "w-full gc-expansion"
        ):
            ui.code(
                json.dumps(req.action.model_dump(mode="json"), indent=2, sort_keys=True, ensure_ascii=False),
                language="json",
            ).classes("w-full text-xs")

        # Resolution summary or Action Bar
        if req.resolution is not None:
            with ui.card().classes("gc-card-subtle shadow-none p-4 w-full"):
                ui.label("Resolution Recorded").classes("text-sm font-bold gc-heading mb-1")
                ui.label(
                    f"Decision: {req.resolution.decision.value.upper()} by {req.resolution.decided_by} "
                    f"at {req.resolution.decided_at[:19].replace('T', ' ')} UTC"
                ).classes("text-xs font-mono gc-muted")
                if req.resolution.note:
                    ui.label(f"Note: {req.resolution.note}").classes("text-sm gc-heading mt-1")
                if req.resolution.execution_result:
                    ui.code(
                        json.dumps(req.resolution.execution_result, indent=2, ensure_ascii=False),
                        language="json",
                    ).classes("w-full text-xs mt-2")
        elif req.status == ApprovalStatus.pending:
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Decision").classes("text-sm font-bold gc-heading mb-2")
                note_input = ui.textarea(
                    label="Note / Feedback (optional for approval, recommended for rejection or change requests)",
                    placeholder="Provide context or guidance for the agent...",
                ).props("outlined dense rows=2").classes("w-full")

                def do_approve() -> None:
                    if read_only:
                        ui.notify("Dashboard is in read-only mode.", type="warning")
                        return
                    try:
                        ctx.engine().approvals.approve(
                            req.id,
                            note=note_input.value or "",
                            selected_option=selected_option_state["value"],
                        )
                        ui.notify(f"Approved and applied {req.id}.", type="positive")
                        on_resolved(req.id)
                    except ApprovalError as exc:
                        ui.notify(f"Approval failed ({exc.code}): {exc.message}", type="negative")
                        on_resolved(req.id)

                def do_request_changes() -> None:
                    if read_only:
                        ui.notify("Dashboard is in read-only mode.", type="warning")
                        return
                    try:
                        ctx.engine().approvals.request_changes(
                            req.id, feedback=note_input.value or "Please revise the proposal."
                        )
                        ui.notify(f"Requested changes on {req.id}.", type="info")
                        on_resolved(req.id)
                    except ApprovalError as exc:
                        ui.notify(exc.message, type="negative")

                def do_reject() -> None:
                    if read_only:
                        ui.notify("Dashboard is in read-only mode.", type="warning")
                        return
                    try:
                        ctx.engine().approvals.reject(
                            req.id, reason=note_input.value or "Rejected by user."
                        )
                        ui.notify(f"Rejected {req.id}.", type="warning")
                        on_resolved(req.id)
                    except ApprovalError as exc:
                        ui.notify(exc.message, type="negative")

                with ui.row().classes("items-center justify-end gap-2 w-full mt-3"):
                    reject_btn = ui.button("Reject", icon="close", on_click=do_reject).props(
                        "outline no-caps color=negative"
                    )
                    changes_btn = ui.button(
                        "Request Changes", icon="edit_note", on_click=do_request_changes
                    ).props("outline no-caps color=warning")
                    approve_btn = ui.button(
                        "Approve & Apply", icon="check", on_click=do_approve
                    ).props("unelevated no-caps color=positive")
                    if read_only:
                        for btn in (reject_btn, changes_btn, approve_btn):
                            btn.disable()
                            btn.tooltip("Disabled in --read-only mode")


def _approvals_view(selected_id: str | None = None) -> None:
    ctx = get_context()
    state: dict[str, Any] = {
        "tab": "pending",
        "category": "all",
        "selected": selected_id,
        "page": 1,
        "detail_sig": None,
    }

    list_container: ui.column | None = None
    detail_container: ui.column | None = None
    tabs: ui.toggle | None = None

    def handle_resolved(aid: str) -> None:
        all_pending = ctx.engine().approvals.list_requests(status=ApprovalStatus.pending)
        remaining = [
            r
            for r in all_pending
            if state["category"] == "all" or r.category.value == state["category"]
        ]
        if remaining:
            state["tab"] = "pending"
            if tabs is not None:
                tabs.set_value("pending")
            refresh_all(remaining[0].id)
            return
        state["tab"] = "history"
        if tabs is not None:
            tabs.set_value("history")
        refresh_all(aid)

    def refresh_all(select_id: str | None = None, *, live_sync: bool = False) -> None:
        if select_id is not None:
            state["selected"] = select_id
        eng = ctx.engine()
        all_reqs = eng.approvals.list_requests()
        if state["tab"] == "pending":
            filtered = [r for r in all_reqs if r.status == ApprovalStatus.pending]
        elif state["tab"] == "history":
            filtered = [r for r in all_reqs if r.status != ApprovalStatus.pending]
        else:
            filtered = all_reqs

        if state["category"] != "all":
            filtered = [r for r in filtered if r.category.value == state["category"]]

        filtered_ids = {r.id for r in filtered}
        if state["tab"] != "notifications":
            if state["selected"] not in filtered_ids and (
                select_id is None or eng.approvals.get_request(select_id) is None
            ):
                state["selected"] = filtered[0].id if filtered else None

        if list_container is not None:
            list_container.clear()
            with list_container:
                if state["tab"] == "notifications":
                    def mark_all() -> None:
                        if ctx.read_only:
                            ui.notify("Disabled in --read-only mode.", type="warning")
                            return
                        ctx.engine().approvals.mark_all_notifications_read()
                        refresh_all()

                    mark_button = ui.button("Mark all read", on_click=mark_all).props("flat no-caps dense")
                    if ctx.read_only:
                        mark_button.disable()
                    notifs = eng.approvals.list_notifications()
                    if not notifs:
                        ui.label("No notifications recorded.").classes("text-xs gc-muted italic p-3")
                    else:
                        page_notifs, cur_p, _ = render_pagination_bar(
                            notifs,
                            page=int(state["page"]),
                            page_size=_APPROVALS_PAGE_SIZE,
                            on_page_change=lambda p: (state.__setitem__("page", p), refresh_all()),
                            item_label="notification(s)",
                        )
                        state["page"] = cur_p
                        for n in page_notifs:
                            with ui.card().classes("gc-card w-full p-3 shadow-none"):
                                with ui.row().classes("items-center justify-between w-full"):
                                    ui.label(n.title).classes("text-xs font-bold gc-heading")
                                    ui.badge(n.severity.upper(), color="indigo").classes("text-[9px]")
                                ui.label(n.message).classes("text-xs gc-muted mt-1")
                                if not n.read:
                                    ui.label("New").classes("text-xs gc-text-primary")
                                if n.run_id:
                                    ui.link(f"View run {n.run_id}", f"/runs/{n.run_id}").classes("gc-link text-xs")
                                if n.approval_id:
                                    ui.link(f"Open {n.approval_id} ->", f"/approvals/{n.approval_id}").classes(
                                        "text-xs gc-link font-semibold mt-1"
                                    )
                elif not filtered:
                    ui.label("No approval requests in this view.").classes(
                        "text-xs gc-muted italic p-3"
                    )
                else:
                    page_items, cur_p, _ = render_pagination_bar(
                        filtered,
                        page=int(state["page"]),
                        page_size=_APPROVALS_PAGE_SIZE,
                        on_page_change=lambda p: (state.__setitem__("page", p), refresh_all()),
                        item_label="request(s)",
                    )
                    state["page"] = cur_p
                    for item in page_items:
                        is_sel = item.id == state["selected"]
                        cls = "w-full p-3 cursor-pointer " + (
                            "gc-list-item-active" if is_sel else "gc-list-item"
                        )
                        with ui.column().classes(cls).on(
                            "click", lambda _, aid=item.id: refresh_all(aid)
                        ):
                            with ui.row().classes("items-center justify-between w-full"):
                                ui.label(item.id).classes("text-xs font-mono font-bold gc-text-primary")
                                status_badge(item.status.value)
                            ui.label(item.title).classes("text-xs font-semibold gc-heading mt-1")
                            with ui.row().classes("items-center justify-between w-full mt-1"):
                                ui.label(item.category.value).classes("text-[10px] gc-muted")
                                ui.label(item.created_at[:16].replace("T", " ")).classes(
                                    "text-[10px] font-mono gc-muted"
                                )

        if detail_container is not None:
            target_req = eng.approvals.get_request(state["selected"]) if state["selected"] else None
            new_sig = (
                (
                    target_req.id,
                    target_req.status.value,
                    target_req.resolution.decision.value if target_req.resolution else None,
                )
                if target_req is not None
                else None
            )
            # Non-destructive live sync: preserve active review notes when selected item is unchanged
            if live_sync and new_sig == state["detail_sig"]:
                return
            state["detail_sig"] = new_sig
            detail_container.clear()
            with detail_container:
                if target_req is None:
                    with ui.card().classes("gc-card p-8 w-full items-center text-center"):
                        ui.icon("verified_user", size="42px").classes("gc-muted")
                        ui.label("Select an approval request to inspect its Before/After diff.").classes(
                            "text-sm gc-muted mt-2"
                        )
                else:
                    _render_approval_detail(
                        target_req,
                        read_only=ctx.read_only,
                        on_resolved=handle_resolved,
                    )

    with app_shell(
        "/approvals",
        "Approvals & Notifications",
        on_live_change=lambda: refresh_all(live_sync=True),
    ):
        with ui.row().classes("items-center justify-between w-full flex-wrap gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Approvals & Notifications").classes("text-2xl font-bold gc-heading")
                ui.label(
                    "Review comparative Before/After diffs and approve or reject gated agent operations."
                ).classes("text-xs gc-muted")
            with ui.row().classes("items-center gap-2"):
                cat_options = {"all": "All categories"} | {
                    c.value: c.value.replace("_", " ") for c in ApprovalCategory
                }
                cat_sel = ui.select(cat_options, value="all").props("dense outlined").classes("w-48 text-xs")
                cat_sel.on_value_change(
                    lambda e: (state.__setitem__("category", e.value), state.__setitem__("page", 1), refresh_all())
                )
                tabs = ui.toggle(
                    {"pending": "Pending", "history": "History", "notifications": "All Notifications"},
                    value="pending",
                ).props("dense no-caps unelevated toggle-color=indigo")
                tabs.on_value_change(
                    lambda e: (state.__setitem__("tab", e.value), state.__setitem__("page", 1), refresh_all())
                )

        with ui.element("div").classes("gc-split-view"):
            list_container = ui.column().classes("w-80 shrink-0 gap-2 gc-master-pane")
            detail_container = ui.column().classes("flex-1 min-w-0 gap-3")

        # If opened directly with a resolved ID, switch tab so it appears in the left list
        if selected_id:
            direct = ctx.engine().approvals.get_request(selected_id)
            if direct and direct.status != ApprovalStatus.pending:
                state["tab"] = "history"
                tabs.set_value("history")
        refresh_all(selected_id)


def register_approvals_pages() -> None:
    @ui.page("/approvals")
    @loading_page
    def approvals_list_page() -> None:
        _approvals_view(None)

    @ui.page("/approvals/{approval_id}")
    @loading_page
    def approval_detail_page(approval_id: str) -> None:
        _approvals_view(approval_id)
