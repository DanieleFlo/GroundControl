"""Persistent NiceGUI App Shell: Header, Grouped Sidebar, Notification Center, and Live Toasts."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from urllib.parse import quote_plus

from nicegui import ui

from groundcontrol.dashboard.skeleton import render_skeleton
from groundcontrol.dashboard.state import get_context
from groundcontrol.dashboard.styles import get_dashboard_head


def _loading_navigation(active_path: str):
    """Create the permanent navigation before page-specific work begins."""
    with ui.header().classes("gc-header px-4 py-2 items-center justify-between shadow-sm") as header:
        with ui.row().classes("items-center gap-3"):
            ui.icon("radar", size="24px").classes("gc-header-accent")
            ui.link("GroundControl", "/").classes("text-base font-bold gc-header-title no-underline")
        ui.element("div").classes("gc-loading-bar gc-loading-actions")
    # Left Sidebar
    sidebar_approval_badge: ui.badge | None = None
    with ui.left_drawer(value=True).classes("gc-sidebar px-3 py-4 w-60"):
        for group_label, items in NAV_GROUPS:
            ui.label(group_label).classes(
                "text-[11px] font-bold uppercase tracking-wider gc-muted px-2 mt-3 mb-1"
            )
            for label, route, icon in items:
                is_active = active_path == route or (
                    route != "/" and active_path.startswith(route)
                )
                row_cls = "gc-nav-link" + (" gc-nav-active" if is_active else "")
                with ui.link(target=route).classes(row_cls):
                    with ui.row().classes("items-center gap-2.5"):
                        ui.icon(icon, size="18px")
                        ui.label(label)
                    if route == "/approvals":
                        sidebar_approval_badge = ui.badge("").classes(
                            "text-[10px] font-bold gc-badge-protected"
                        )
                        sidebar_approval_badge.set_visibility(False)

        ui.separator().classes("my-4")
        sync_label = ui.label("Loading...").classes("text-[11px] gc-text-success px-2 font-medium")

    return header, sidebar_approval_badge, sync_label


def loading_page(build: Callable) -> Callable:
    """Send the shell first. Build the route only on the first client handshake."""
    @wraps(build)
    def show(*args, **kwargs):
        client = ui.context.client
        ui.add_head_html(get_dashboard_head())
        engine = get_context().engine()
        client.storage["gc_theme"] = ui.dark_mode(value=engine.get_ui_preferences().dark_mode)
        path = "/" + client.page.path.strip("/").split("/")[0]
        active = {"/tasks": "/workflows", "/runs": "/verification"}.get(path, path)
        client.storage["gc_navigation"] = _loading_navigation(active)
        overlay = render_skeleton(
            active if path == "/runs" else path,
            pending=engine.approvals.pending_count() if path == "/" else 0,
        )

        def render(error: Exception | None = None):
            if overlay.is_deleted:
                return
            try:
                if error:
                    raise error
                build(*args, **kwargs)
            except Exception:
                logging.getLogger(__name__).exception("Dashboard page failed to load")
                header, _, sync_label = client.storage["gc_navigation"]
                sync_label.set_text("Load failed")
                for child in list(header):
                    if "gc-loading-bar" in child.classes:
                        child.delete()
                ui.label("Could not load this page.").props('role="alert"')
                ui.button("Retry", on_click=ui.navigate.reload)
            finally:
                overlay.delete()

        async def load_overview():
            try:
                data = await asyncio.to_thread(engine.overview, include_grounding=True)
            except Exception as exc:
                render(exc)
            else:
                if not client.is_deleted:
                    client.storage["gc_overview"] = data
                    render()

        def connected():
            if path == "/" and not overlay.is_deleted:
                return load_overview()
            render()

        client.on_connect(connected)

    return show


class _LiveSyncHandle:
    """Lightweight subscription handle returned by `app_shell` for non-destructive live refreshes."""

    def __init__(self) -> None:
        self._callbacks: list[Callable[[], None]] = []

    def on_change(self, callback: Callable[[], None]) -> None:
        self._callbacks.append(callback)

    def notify(self) -> None:
        for cb in list(self._callbacks):
            cb()

NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Supervision",
        [
            ("Overview", "/", "dashboard"),
            ("Approvals & Notifications", "/approvals", "fact_check"),
        ],
    ),
    (
        "Knowledge",
        [
            ("Specifications", "/specs", "description"),
            ("Knowledge Graph", "/graph", "hub"),
            ("Lean & Formal", "/lean", "functions"),
            ("Code Bindings", "/bindings", "code"),
        ],
    ),
    (
        "Process",
        [
            ("Workflows & Tasks", "/workflows", "account_tree"),
            ("Instructions & Governance", "/instructions", "gavel"),
            ("Exclusions & Ignores", "/exclusions", "visibility_off"),
        ],
    ),
    (
        "Verification & Output",
        [
            ("Verification & Runs", "/verification", "verified"),
            ("Unified Search", "/search", "search"),
            ("Docs & Reports", "/docs", "article"),
        ],
    ),
]


def status_badge(status: str) -> None:
    """Render an EN 301 549 / WCAG 2.1 AA high-contrast status pill."""
    classes_map = {
        "passed": "gc-badge-positive",
        "approved": "gc-badge-positive",
        "active": "gc-badge-positive",
        "resolved": "gc-badge-positive",
        "verified": "gc-badge-positive",
        "completed": "gc-badge-positive",
        "leaf": "gc-badge-positive",
        "spec_grounded": "gc-badge-positive",
        "trunk": "gc-badge-info",
        "branch": "gc-badge-info",
        "supporting": "gc-badge-info",
        "failed": "gc-badge-negative",
        "rejected": "gc-badge-negative",
        "error": "gc-badge-negative",
        "missing": "gc-badge-negative",
        "ungrounded": "gc-badge-negative",
        "stale": "gc-badge-warning",
        "pending": "gc-badge-warning",
        "blocked": "gc-badge-warning",
        "blocked_on_approval": "gc-badge-warning",
        "changes_requested": "gc-badge-warning",
        "disabled": "gc-badge-neutral",
        "ambiguous": "gc-badge-warning",
        "approval_required": "gc-badge-protected",
        "immutable": "gc-badge-negative",
        "mutable": "gc-badge-mutable",
        "inherit": "gc-badge-neutral",
        "not_required": "gc-badge-neutral",
        "not_configured": "gc-badge-neutral",
    }
    badge_cls = classes_map.get(status, "gc-badge-neutral")
    ui.badge(status.upper().replace("_", " ")).classes(
        f"text-[11px] font-semibold px-2 py-0.5 {badge_cls}"
    )


@contextmanager
def app_shell(
    active_path: str,
    page_title: str,
    *,
    on_live_change: Callable[[], None] | None = None,
) -> Iterator[_LiveSyncHandle]:
    """Render the persistent GroundControl header, sidebar, notification drawer, and live poller."""
    ctx = get_context()
    eng = ctx.engine()
    initial = ui.context.client.storage.get("gc_overview")
    st = initial["status"] if initial else eng.status()
    pending = st["pending_approvals"]
    initial_token = eng.state_token()
    seen_notif_ids = {n.id for n in eng.approvals.list_notifications()}

    ui.page_title(f"{page_title} — GroundControl")
    dark_mode = ui.context.client.storage["gc_theme"]

    # Right-side Notification Drawer
    notif_drawer = ui.right_drawer(value=False).classes("gc-drawer-right p-4 w-96")

    def mark_all() -> None:
        if ctx.read_only:
            ui.notify("Disabled in --read-only mode.", type="warning")
            return
        ctx.engine().approvals.mark_all_notifications_read()
        populate_notifications()

    with notif_drawer:
        with ui.row().classes("items-center justify-between w-full mb-3"):
            ui.label("Notifications").classes("text-base font-bold gc-heading")
            with ui.row().classes("gap-1"):
                mark_all_btn = ui.button("Mark all read", on_click=mark_all).props(
                    "flat dense size=sm no-caps"
                )
                if ctx.read_only:
                    mark_all_btn.disable()
                    mark_all_btn.tooltip("Disabled in --read-only mode")
                ui.button(icon="close", on_click=lambda: notif_drawer.set_value(False)).props(
                    "flat round dense size=sm"
                )
        notif_list_container = ui.column().classes("w-full gap-2")

    def populate_notifications() -> None:
        notif_list_container.clear()
        fresh_eng = ctx.engine()
        notifs = fresh_eng.approvals.list_notifications()[:25]
        with notif_list_container:
            if not notifs:
                ui.label("No notifications yet.").classes("text-sm gc-muted italic py-4")
                return
            for n in notifs:
                card_cls = (
                    "w-full p-3 cursor-pointer "
                    + (
                        "gc-alert-warning"
                        if n.severity == "action_required" and not n.read
                        else "gc-card-subtle"
                    )
                )
                with ui.column().classes(card_cls):
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(n.title).classes("text-xs font-semibold gc-heading")
                        if not n.read:
                            ui.badge("NEW", color="indigo").classes("text-[9px]")
                    if n.message:
                        ui.label(n.message).classes("text-xs gc-muted line-clamp-2")
                    with ui.row().classes("items-center justify-between w-full mt-1"):
                        ui.label(n.created_at[:19].replace("T", " ")).classes(
                            "text-[10px] font-mono gc-muted"
                        )
                        if n.approval_id:
                            ui.link("Inspect diff ->", f"/approvals/{n.approval_id}").classes(
                                "text-xs font-semibold gc-link"
                            )
                        elif n.run_id:
                            ui.link("View run ->", f"/runs/{n.run_id}").classes(
                                "text-xs font-semibold gc-link"
                            )

    populate_notifications()

    def _header_badge_values(status_data: dict) -> tuple[str, str, str, str]:
        s_cls = "gc-badge-positive" if status_data["is_verified"] else "gc-badge-warning"
        s_label = (
            f"Snap {status_data['current_snapshot']} (VERIFIED)"
            if status_data["is_verified"]
            else f"Snap {status_data['current_snapshot']} (STALE)"
        )
        lr = status_data["last_run"]
        if lr is None:
            r_label, r_cls = "Last run: NONE", "gc-badge-neutral"
        elif lr["ok"]:
            r_label, r_cls = f"Last run: {lr['id']} PASS", "gc-badge-positive"
        else:
            r_label, r_cls = f"Last run: {lr['id']} FAIL", "gc-badge-negative"
        return s_label, s_cls, r_label, r_cls

    snap_label, snap_cls, run_pill_text, run_pill_cls = _header_badge_values(st)

    # Header Bar
    header, sidebar_approval_badge, sync_label = ui.context.client.storage["gc_navigation"]
    header.clear()
    with header:
        with ui.row().classes("items-center gap-3"):
            ui.icon("radar", size="24px").classes("gc-header-accent")
            ui.link("GroundControl", "/").classes("text-base font-bold gc-header-title no-underline")
            ui.label(f"|  {st['project']}").classes("text-sm gc-header-muted font-medium")

            snap_badge = ui.badge(snap_label).classes(f"text-[11px] font-mono font-semibold {snap_cls}")

            with ui.link(target="/verification").classes("no-underline"):
                run_badge = ui.badge(run_pill_text).classes(
                    f"text-[11px] font-mono font-semibold {run_pill_cls}"
                )

            if ctx.read_only:
                ui.badge("READ-ONLY").classes("text-[11px] font-bold gc-badge-warning")

        with ui.row().classes("items-center gap-2"):
            search_input = (
                ui.input(placeholder="Quick search (Ctrl+K)...")
                .props("dense outlined dark clearable")
                .classes("w-56 text-xs gc-quick-search")
            )
            search_input.on(
                "keydown.enter",
                lambda: ui.navigate.to(
                    f"/search?q={quote_plus((search_input.value or '').strip())}"
                ),
            )

            def toggle_theme() -> None:
                new_val = not bool(dark_mode.value)
                dark_mode.set_value(new_val)
                theme_btn.props(f"icon={'light_mode' if new_val else 'dark_mode'}")
                ctx.engine().update_ui_preferences(dark_mode=new_val)

            theme_btn = ui.button(
                icon="light_mode" if dark_mode.value else "dark_mode",
                on_click=toggle_theme,
            ).props("flat round color=white")
            theme_btn.tooltip("Toggle light / dark theme (persisted)")

            ui.button(
                icon="notifications",
                on_click=lambda: (populate_notifications(), notif_drawer.toggle()),
            ).props("flat round color=white")
            bell_badge = ui.badge(str(pending)).classes(
                "text-[10px] font-bold -ml-3 -mt-4 gc-badge-protected"
            )
            bell_badge.set_visibility(pending > 0)

    if sidebar_approval_badge is not None:
        sidebar_approval_badge.set_text(str(pending))
        sidebar_approval_badge.set_visibility(pending > 0)
    sync_label.set_text("Sync: Live")

    # Live state polling timer for real-time notifications, header badges & page content updates
    live_handle = _LiveSyncHandle()
    if on_live_change is not None:
        live_handle.on_change(on_live_change)
    poller_state = {"token": initial_token}

    def poll_updates() -> None:
        fresh_eng = ctx.engine()
        new_token = fresh_eng.state_token()
        if new_token == poller_state["token"]:
            return
        poller_state["token"] = new_token
        fresh_st = fresh_eng.status()
        s_lbl, s_cls, r_lbl, r_cls = _header_badge_values(fresh_st)
        snap_badge.set_text(s_lbl)
        snap_badge.classes(
            replace=f"text-[11px] font-mono font-semibold {s_cls}"
        )
        run_badge.set_text(r_lbl)
        run_badge.classes(
            replace=f"text-[11px] font-mono font-semibold {r_cls}"
        )

        new_pending = fresh_st["pending_approvals"]
        bell_badge.set_text(str(new_pending))
        bell_badge.set_visibility(new_pending > 0)
        if sidebar_approval_badge is not None:
            sidebar_approval_badge.set_text(str(new_pending))
            sidebar_approval_badge.set_visibility(new_pending > 0)

        # Pop toast for newly arrived notifications
        for notif in fresh_eng.approvals.list_notifications():
            if notif.id not in seen_notif_ids:
                seen_notif_ids.add(notif.id)
                if notif.approval_id:
                    ui.notify(
                        f"{notif.title} — Open /approvals/{notif.approval_id}",
                        type="warning",
                        position="top-right",
                        timeout=8000,
                        close_button="Close",
                    )
                else:
                    ui.notify(
                        notif.title,
                        type="negative" if notif.severity == "error" else "info",
                        position="top-right",
                        timeout=4500,
                    )
        populate_notifications()
        sync_label.set_text(f"Sync: Live ({datetime.now().strftime('%H:%M:%S')})")
        live_handle.notify()

    ui.timer(1.5, poll_updates)

    with ui.column().classes("gc-shell-main gap-4"):
        yield live_handle


def render_pagination_bar[T](
    items: list[T],
    *,
    page: int,
    page_size: int,
    on_page_change: Callable[[int], None],
    item_label: str = "item(s)",
    always_show: bool = False,
) -> tuple[list[T], int, int]:
    """Slice `items` deterministically and render a compact Previous/Next bar (S007)."""
    total_pages = max(1, math.ceil(len(items) / page_size))
    cur_page = max(1, min(page, total_pages))
    start = (cur_page - 1) * page_size
    page_items = items[start : start + page_size]

    if always_show or total_pages > 1:
        with ui.row().classes("items-center justify-between w-full gc-pagination-bar"):
            prev_btn = ui.button(
                "Previous",
                on_click=lambda: on_page_change(max(1, cur_page - 1)),
            ).props("flat dense no-caps size=xs")
            ui.label(
                f"Page {cur_page} of {total_pages} ({len(items)} {item_label})"
            ).classes("text-[11px] font-mono gc-muted gc-tabular")
            next_btn = ui.button(
                "Next",
                on_click=lambda: on_page_change(min(total_pages, cur_page + 1)),
            ).props("flat dense no-caps size=xs")
            if cur_page <= 1:
                prev_btn.disable()
            if cur_page >= total_pages:
                next_btn.disable()

    return page_items, cur_page, total_pages
