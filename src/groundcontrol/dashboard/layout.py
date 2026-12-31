"""Persistent NiceGUI App Shell: Header, Grouped Sidebar, Notification Center, and Live Toasts."""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import partial, wraps
from html import escape
from inspect import isawaitable
from typing import Any

from nicegui import background_tasks, run, ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales.navigation import NAV_GROUPS
from groundcontrol.config.locales.settings import SETTINGS_GROUPS, SETTINGS_ROOT
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.assets.loader import LOGO_URL
from groundcontrol.dashboard.skeleton import render_skeleton
from groundcontrol.dashboard.state import get_context
from groundcontrol.dashboard.styles import get_dashboard_head
from groundcontrol.ir.models import NotificationEvent
from groundcontrol.services.shared_reads import CHECK_SECONDS, LiveState


@dataclass(frozen=True)
class _Navigation:
    header: ui.header
    approval_badge: ui.badge | None
    audit_badge: ui.badge | None
    sync_label: ui.label
    drawer: ui.left_drawer


def _responsive_drawer() -> ui.left_drawer:
    # An explicit value avoids NiceGUI's connect-time JavaScript state query.
    # Quasar still opens the drawer automatically above its responsive breakpoint.
    return ui.left_drawer(value=False).props("show-if-above")


def _nav_group(title: str) -> None:
    ui.label(title).classes("text-[11px] font-bold uppercase tracking-wider gc-muted px-2 mt-3 mb-1")


def _nav_link(label: str, route: str, icon: str, *, active: bool = False) -> ui.link:
    link = ui.link(target=route).classes("gc-nav-link" + (" gc-nav-active" if active else ""))
    if active:
        link.props('aria-current="page"')
    with link, ui.row().classes("items-center gap-2.5 flex-nowrap"):
        ui.icon(icon, size="18px").props('aria-hidden="true"')
        ui.label(label)
    return link


def _nav_badge() -> ui.badge:
    badge = ui.badge("", color=None).classes("text-[10px] font-bold gc-badge-protected")
    badge.set_visibility(False)
    return badge


def _dashboard_menu(active_path: str) -> dict[str, ui.badge]:
    badges: dict[str, ui.badge] = {}
    for group_label, items in NAV_GROUPS:
        _nav_group(group_label)
        for label, route, icon in items:
            active = active_path == route or (route != "/" and active_path.startswith(route))
            with _nav_link(label, route, icon, active=active):
                if route in ("/approvals", "/audits"):
                    badges[route] = _nav_badge()
    return badges


def _settings_menu(active_path: str) -> dict[str, ui.badge]:
    """Show the settings pages in place of the dashboard pages, with the way back (S072)."""
    with ui.row().classes("w-full items-center flex-nowrap gap-1"):
        # shortcuts.js replaces the target with the page the user came from.
        _nav_link("Back to dashboard", "/", "arrow_back").classes("gc-settings-back flex-1")
        with ui.link(target="/approvals").props('aria-label="Pending approvals"') as pending:
            badge = _nav_badge()
            ui.tooltip("Pending approvals")
        pending.bind_visibility_from(badge)
    for title, hint, pages in SETTINGS_GROUPS:
        with ui.element("div").classes("w-full"):
            _nav_group(title)
            ui.label(hint).classes("text-xs gc-muted px-2")
        for page in pages:
            _nav_link(page.title, page.route, page.icon, active=page.route == active_path)
    return {"/approvals": badge}


def _loading_navigation(active_path: str, project_name: str, read_only: bool) -> _Navigation:
    """Create the permanent navigation before page-specific work begins."""
    # Left Sidebar
    menu = _settings_menu if active_path.startswith(SETTINGS_ROOT) else _dashboard_menu
    with _responsive_drawer().classes("gc-sidebar px-3 py-4 w-60") as navigation:
        badges = menu(active_path)
        ui.separator().classes("my-4")
        sync_label = ui.label("Loading...").classes("text-[11px] gc-text-success px-2 font-medium")

    with ui.header().classes("gc-header px-4 py-2 items-center justify-between shadow-sm") as header:
        with ui.row().classes("items-center gap-3"):
            ui.button(icon="menu", on_click=navigation.toggle).props(
                'flat round dense color=white aria-label="Toggle navigation"'
            ).classes("gc-navigation-toggle")
            # The product name follows, so the logo is decorative for screen readers.
            ui.element("img").props(f'src="{LOGO_URL}" alt="" width="36" height="36"').classes("gc-header-logo")
            ui.link("GroundControl", "/").classes("text-base font-bold gc-header-title no-underline")
            ui.label(f"|  {project_name}").classes("text-sm gc-header-muted font-medium")
            if read_only:
                ui.badge("READ-ONLY").classes("text-[11px] font-bold gc-badge-warning")

    return _Navigation(header, badges.get("/approvals"), badges.get("/audits"), sync_label, navigation)


def loading_page(build: Callable | None = None, *, load: Callable[..., Any] | None = None) -> Callable:
    """Send the shell first. Build the route only on the first client handshake.

    `load` receives the arguments of the page and reads what it shows, outside the event loop.
    The page takes the result with `loaded_data`.
    """
    if build is None:
        return partial(loading_page, load=load)

    @wraps(build)
    def show(*args, **kwargs):
        client = ui.context.client
        ui.add_head_html(get_dashboard_head())
        context = get_context()
        engine = context.engine()
        client.storage["gc_theme"] = ui.dark_mode(value=engine.get_ui_preferences().dark_mode)
        path = "/" + client.page.path.strip("/").split("/")[0]
        if path == SETTINGS_ROOT:
            path = client.page.path  # Every settings page has its own menu entry and skeleton.
        active = {"/tasks": "/workflows", "/runs": "/verification"}.get(path, path)
        client.storage["gc_navigation"] = _loading_navigation(active, engine.get_config().project_name, context.read_only)
        overlay = render_skeleton(active if path == "/runs" else path)

        def read():
            return context.live.now(), load(*args, **kwargs) if load else None

        async def connected():
            if overlay.is_deleted:
                return
            try:
                client.storage["gc_live"], client.storage["gc_loaded"] = await asyncio.to_thread(read)
                if client.is_deleted or overlay.is_deleted:
                    return
                build(*args, **kwargs)
            except Exception:
                logging.getLogger(__name__).exception("Dashboard page failed to load")
                if client.is_deleted:
                    return
                navigation = client.storage["gc_navigation"]
                navigation.sync_label.set_text("Load failed")
                ui.label("Could not load this page.").props('role="alert"')
                action_button(ActionKind.retry, ui.navigate.reload)
            overlay.delete()

        client.on_connect(connected)

    return show


def loaded_data() -> Any:
    """Return what the `load` function of the page has read."""
    return ui.context.client.storage.pop("gc_loaded")


def reload_with(load: Callable[[], Any], show: Callable[[Any], None]) -> Callable[[], Awaitable[None]]:
    """Return a refresh that reads outside the event loop, then shows the result of the latest request only."""
    client = ui.context.client
    latest = 0

    async def refresh() -> None:
        nonlocal latest
        latest += 1
        request = latest
        data = await run.io_bound(load)
        if request == latest and not client.is_deleted:
            show(data)

    return refresh


class _LiveSyncHandle:
    """Lightweight subscription handle returned by `app_shell` for non-destructive live refreshes."""

    def __init__(self) -> None:
        self._callbacks: list[Callable[[], None]] = []
        self._activity_callbacks: list[Callable[[], None]] = []

    def on_change(self, callback: Callable[[], None]) -> None:
        self._callbacks.append(callback)

    def on_activity(self, callback: Callable[[], None]) -> None:
        """Subscribe to new events of Live Activity, which leave every other panel as it is."""
        self._activity_callbacks.append(callback)

    def notify(self) -> None:
        self._call(self._callbacks)

    def notify_activity(self) -> None:
        self._call(self._activity_callbacks)

    @staticmethod
    def _call(callbacks: list[Callable[[], None]]) -> None:
        for cb in list(callbacks):
            try:
                result = cb()
            except Exception:
                # One failing panel must not stop the others from showing current data.
                logging.getLogger(__name__).exception("Live refresh of a dashboard panel failed")
                continue
            if isawaitable(result):
                background_tasks.create(result)


class ShownParts:
    """Remember what each part of a page shows, so that a live refresh leaves unchanged parts alone.

    Rendering a part again closes its expansions and loses scroll position, focus and typed text.
    """

    def __init__(self) -> None:
        self._shown: dict[str, object] = {}

    def changed(self, part: str, state: object) -> bool:
        """Record the data for a part and tell whether it must be rendered."""
        if part in self._shown and self._shown[part] == state:
            return False
        self._shown[part] = state
        return True


def list_item(
    key: str,
    on_select: Callable[[str], object],
    *,
    selected: bool,
    classes: str = "p-2.5",
    tones: tuple[str, str] = ("gc-list-item", "gc-list-item-active"),
) -> ui.column:
    """Create a master-list entry that mouse and keyboard can both open."""
    item = ui.column().classes(f"w-full cursor-pointer {classes} {tones[selected]}")
    item.props(f'role="button" tabindex="0" data-gc-item="{escape(key)}"')
    if selected:
        item.props('aria-current="true"')

    client = ui.context.client

    async def select() -> None:
        result = on_select(key)
        if isawaitable(result):
            await result
        # The list was rendered again, so return the focus to the same entry.
        client.run_javascript(f"gcFocusItem({json.dumps(key)})")

    item.on("click", select)
    item.on("keydown.enter", select)
    item.on("keydown.space.prevent", select)
    return item


def local_time(iso: str | None) -> str:
    """Show a stored UTC timestamp in the time zone of this computer, as `/todos` does."""
    return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M") if iso else ""


def preview_heading(title: str, target: str, *, compact: bool = False, destination: str = "") -> None:
    """Render a plain panel heading with a consistent link to its full view."""
    name = f"Open {destination or title}"
    with ui.element("div").classes("gc-preview-heading"):
        title_classes = (
            "text-xs font-semibold uppercase gc-muted" if compact else "text-sm font-bold gc-heading"
        )
        ui.label(title).classes(f"{title_classes} gc-preview-title")
        with ui.link(target=target).classes("gc-preview-link").props(f'aria-label="{name}"'):
            ui.icon("arrow_forward", size="18px").props('aria-hidden="true"')
            ui.tooltip(name)


def workflow_state_badge(state: str) -> None:
    """Distinguish workflow states consistently across each task view."""
    tone = {
        "proposed": "gc-badge-mutable",
        "active": "gc-badge-info",
        "blocked_on_approval": "gc-badge-warning",
        "completed": "gc-badge-positive",
        "cancelled": "gc-badge-neutral",
    }.get(state, "gc-badge-neutral")
    _render_status_badge(state, f"{tone} gc-workflow-state")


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
        "due": "gc-badge-warning",
        "postponed": "gc-badge-info",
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
    _render_status_badge(status, classes_map.get(status, "gc-badge-neutral"))


def _render_status_badge(status: str, badge_cls: str) -> None:
    # Omit Quasar's default primary color class so semantic tokens own the palette.
    ui.badge(status.upper().replace("_", " "), color=None).classes(
        f"text-[11px] font-semibold px-2 py-0.5 {badge_cls}"
    )


def _show_count(badge: ui.badge | None, count: int) -> None:
    if badge is not None:
        badge.set_text(str(count))
        badge.set_visibility(count > 0)


def _toast(notif: NotificationEvent) -> None:
    """Announce a new notification, with the way to act on it."""
    if notif.approval_id or notif.kind == "audit_due":
        page, key = ("approvals", notif.approval_id) if notif.approval_id else ("audits", notif.entity_id)
        link = f'<a class="gc-toast-link" href="/{page}/{escape(str(key))}">Open {escape(str(key))}</a>'
        ui.notify(
            escape(notif.title) + link,
            html=True,
            type="warning" if notif.approval_id else "info",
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


@contextmanager
def app_shell(
    active_path: str,
    page_title: str,
    *,
    on_live_change: Callable[[], None] | None = None,
) -> Iterator[_LiveSyncHandle]:
    """Render the persistent GroundControl header, sidebar, notification drawer, and live poller."""
    ctx = get_context()
    client = ui.context.client
    known: LiveState = client.storage.pop("gc_live")
    seen_notif_ids = {n.id for n in known.notifications}

    ui.page_title(f"{page_title} — GroundControl")
    navigation = client.storage["gc_navigation"]
    sync_label = navigation.sync_label
    _show_count(navigation.approval_badge, known.pending_approvals)
    _show_count(navigation.audit_badge, known.due_audits)
    sync_label.set_text("Sync: Live")

    # Live state polling timer for real-time notifications, header badges & page content updates
    live_handle = _LiveSyncHandle()
    if on_live_change is not None:
        live_handle.on_change(on_live_change)

    async def poll_updates() -> None:
        nonlocal known
        current = await asyncio.to_thread(ctx.live.periodic)
        if client.is_deleted or current == known:
            return
        earlier, known = known, current
        if current.activity != earlier.activity:
            live_handle.notify_activity()
        if current.token == earlier.token:
            return
        _show_count(navigation.approval_badge, current.pending_approvals)
        _show_count(navigation.audit_badge, current.due_audits)

        # Pop toast for newly arrived notifications
        for notif in current.notifications:
            if notif.id not in seen_notif_ids:
                seen_notif_ids.add(notif.id)
                # The approvals page shows each decision where it is taken.
                if active_path != "/approvals" or notif.kind != "approval_resolved":
                    _toast(notif)
        sync_label.set_text(f"Sync: Live ({datetime.now().strftime('%H:%M:%S')})")
        live_handle.notify()

    ui.timer(CHECK_SECONDS, poll_updates)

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
        with ui.row().classes("items-center justify-between w-full flex-nowrap gap-1 text-center gc-pagination-bar"):
            prev_btn = action_button(
                ActionKind.previous, lambda: on_page_change(max(1, cur_page - 1))
            )
            ui.label(
                f"Page {cur_page} of {total_pages} ({len(items)} {item_label})"
            ).classes("text-[11px] font-mono gc-muted gc-tabular")
            next_btn = action_button(
                ActionKind.next, lambda: on_page_change(min(total_pages, cur_page + 1))
            )
            if cur_page <= 1:
                prev_btn.disable()
            if cur_page >= total_pages:
                next_btn.disable()

    return page_items, cur_page, total_pages
