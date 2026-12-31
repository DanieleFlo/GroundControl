"""Approvals & Notifications page (`/approvals`, `/approvals/{id}`): one queue and one request."""

from __future__ import annotations

from collections import Counter

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.components.approval_detail import (
    DetailActions,
    render_approval_detail,
    status_words,
)
from groundcontrol.dashboard.layout import (
    ShownParts,
    app_shell,
    list_item,
    loading_page,
    local_time,
    render_pagination_bar,
)
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import (
    ApprovalCategory,
    ApprovalRequest,
    ApprovalStatus,
    NotificationEvent,
)
from groundcontrol.services.approval_review import review_request

_PAGE_SIZE = 15
_TABS = {"pending": "Pending", "history": "History", "notifications": "All Notifications"}


def _render_notification(notif: NotificationEvent) -> None:
    links = {
        "run": (notif.run_id, f"/runs/{notif.run_id}"),
        "audit": (notif.entity_id if notif.kind == "audit_due" else None, f"/audits/{notif.entity_id}"),
        "approval": (notif.approval_id, f"/approvals/{notif.approval_id}"),
    }
    with ui.element("div").classes("gc-card gc-notification"):
        state = "" if notif.read else " · New"
        ui.label(f"{local_time(notif.created_at)}{state}").classes("gc-muted text-xs")
        ui.label(notif.title).classes("text-sm font-bold gc-heading")
        ui.label(notif.message).classes("text-sm gc-review-clamp")
        for key, target in links.values():
            if key:
                ui.link(f"Open {key}", target).classes("gc-link text-sm")


def _by_todo(requests: list[ApprovalRequest]) -> list[tuple[str | None, ApprovalRequest]]:
    """Put pending requests of the same Todo next to each other, at the place of the first one (S006)."""
    pending = (r.source.todo_id for r in requests if r.status == ApprovalStatus.pending)
    shared = {todo for todo, count in Counter(pending).items() if todo and count > 1}
    keyed = [(r.source.todo_id if r.source.todo_id in shared else None, r) for r in requests]
    first: dict[str, int] = {}
    for index, (todo, _) in enumerate(keyed):
        if todo:
            first.setdefault(todo, index)
    order = sorted(range(len(keyed)), key=lambda i: (first.get(keyed[i][0] or "", i), i))
    return [keyed[i] for i in order]


class _ApprovalsPage:
    """Keep the address, the selected row and the shown request in agreement."""

    def __init__(self, selected: str | None) -> None:
        self.ctx = get_context()
        self.selected = selected
        self.category = "all"
        self.page = 1
        self.shown = ShownParts()
        request = self.ctx.engine().approvals.get_request(selected) if selected else None
        self.tab = "history" if request and request.status != ApprovalStatus.pending else "pending"
        with app_shell("/approvals", "Approvals & Notifications", on_live_change=self.refresh):
            self._build(opened=selected is not None)

    def _build(self, *, opened: bool) -> None:
        with ui.element("div").classes("gc-review-page" + (" gc-review-open" if opened else "")) as self.root:
            with ui.element("div").classes("gc-review-header"):
                with ui.element("h1").classes("text-2xl font-bold gc-heading"):
                    ui.label("Approvals & Notifications")
                categories = {"all": "All categories"} | {c.value: c.value.replace("_", " ") for c in ApprovalCategory}
                ui.select(categories, value="all", on_change=lambda e: self._filter(category=e.value)).props(
                    'dense outlined aria-label="Category"'
                ).classes("w-48")
                self.tabs = ui.toggle(_TABS, value=self.tab, on_change=lambda e: self._filter(tab=e.value)).props(
                    "dense no-caps unelevated"
                ).classes("gc-review-views")
            with ui.element("div").classes("gc-review-split"):
                self.queue = ui.element("div").classes("gc-review-queue").props('role="region" aria-label="Requests"')
                with ui.element("div").classes("gc-review-detail"):
                    with ui.element("div").classes("gc-review-back"):
                        action_button(ActionKind.previous, self.show_queue, label="All requests")
                    self.detail = ui.element("div")
        # The address changes without a page load, so Back and Forward load the page of their address.
        ui.run_javascript("window.addEventListener('popstate', () => location.reload())")
        self.refresh(first=True)

    # --- Data ---

    def _in_category(self) -> list[ApprovalRequest]:
        requests = self.ctx.engine().approvals.list_requests()
        return [r for r in requests if self.category in ("all", r.category.value)]

    def _pending(self) -> list[ApprovalRequest]:
        return [r for _, r in _by_todo([r for r in self._in_category() if r.status == ApprovalStatus.pending])]

    def _rows(self) -> list[tuple[str | None, ApprovalRequest]]:
        """List the requests of the tab. A request decided while it is open keeps its row."""
        pending = self.tab == "pending"
        return _by_todo(
            [
                r
                for r in self._in_category()
                if (r.status == ApprovalStatus.pending) == pending or r.id == self.selected
            ]
        )

    # --- Actions ---

    def _filter(self, **changes: str) -> None:
        vars(self).update(changes)
        self.page = 1
        requests = [r for r in self._in_category() if (r.status == ApprovalStatus.pending) == (self.tab == "pending")]
        if self.tab != "notifications" and self.selected not in {r.id for r in requests}:
            self.selected = None
        self.refresh(first=True)

    def _address(self, *, push: bool) -> None:
        history = ui.navigate.history
        (history.push if push else history.replace)(f"/approvals/{self.selected}" if self.selected else "/approvals")

    def select(self, approval_id: str) -> None:
        """Open one request from its beginning, at its own address."""
        self.selected = approval_id
        self.root.classes(add="gc-review-open")
        self._address(push=True)
        ui.run_javascript("window.scrollTo(0, 0)")
        self.refresh()

    def show_queue(self) -> None:
        """Return from a request to the queue on a narrow screen."""
        self.root.classes(remove="gc-review-open")
        ui.navigate.history.push("/approvals")
        ui.run_javascript("window.scrollTo(0, 0)")

    def show_next(self) -> None:
        pending = self._pending()
        if pending:
            self.tabs.set_value("pending")
            self.page = [r.id for _, r in self._rows()].index(pending[0].id) // _PAGE_SIZE + 1
            self.select(pending[0].id)

    def _turn_page(self, page: int) -> None:
        self.page = page
        self.refresh()

    # --- Rendering ---

    def refresh(self, *, first: bool = False) -> None:
        """Render what changed. Never move the reader to another request."""
        if self.tab == "notifications":
            self._show_notifications()
            self._show_detail()  # The open request can still be decided beside the notifications.
            return
        rows = self._rows()
        if first and self.selected is None and rows:
            self.selected = rows[0][1].id
        if first:
            ids = [r.id for _, r in rows]
            self.page = ids.index(self.selected) // _PAGE_SIZE + 1 if self.selected in ids else 1
            self._address(push=False)
        state = [(todo, r.id, r.status, r.resolution, r.title) for todo, r in rows]
        if self.shown.changed("queue", (self.tab, self.page, self.selected, state)):
            self.queue.clear()
            with self.queue:
                self._render_rows(rows)
            ui.run_javascript("gcRevealSelected('.gc-review-queue')")
        self._show_detail()

    def _render_rows(self, rows: list[tuple[str | None, ApprovalRequest]]) -> None:
        if not rows:
            ui.label("No request is waiting for you." if self.tab == "pending" else "No request here.").classes(
                "gc-muted text-sm"
            )
            return
        page_rows, self.page, _ = render_pagination_bar(
            rows, page=self.page, page_size=_PAGE_SIZE, on_page_change=self._turn_page, item_label="requests"
        )
        group = None
        for todo, req in page_rows:
            if todo and todo != group:
                count = sum(1 for key, _ in rows if key == todo)
                ui.label(f"{todo} {self._todo_title(todo)} ({count})").classes("gc-review-group")
            group = todo
            review = review_request(req)
            tones = ("gc-review-row", "gc-review-row gc-list-item-active")
            with list_item(req.id, self.select, selected=req.id == self.selected, classes="", tones=tones):
                state = local_time(req.created_at) if req.status == ApprovalStatus.pending else status_words(req)
                ui.label(f"{req.id} · {state}").classes("gc-muted text-xs")
                ui.label(review.headline).classes("gc-review-row-title")
                ui.label(review.summary or review.question).classes("gc-muted text-xs gc-review-clamp")

    def _todo_title(self, todo_id: str) -> str:
        """Read a Todo title. Todos are local, so another computer may not have it."""
        try:
            return self.ctx.engine().todos.show(todo_id)["title"]
        except (KeyError, ValueError):
            return ""

    def _show_detail(self) -> None:
        req = self.ctx.engine().approvals.get_request(self.selected) if self.selected else None
        # Typed feedback and open sections stay while the request is unchanged.
        if not self.shown.changed("detail", (self.selected, req and req.status, req and req.resolution)):
            return
        self.detail.clear()
        with self.detail:
            if req is None:
                text = f"{self.selected} does not exist." if self.selected else "Nothing to review."
                ui.label(text).classes("gc-muted")
                return
            render_approval_detail(
                req, DetailActions(self.refresh, self.show_next, lambda: len(self._pending()))
            )

    def _show_notifications(self) -> None:
        notifs = self.ctx.engine().approvals.list_notifications()
        if not self.shown.changed("queue", (self.tab, self.page, [(n.id, n.read) for n in notifs])):
            return
        self.queue.clear()
        with self.queue:
            action_button(
                ActionKind.complete, self._read_all, label="Mark all read", read_only=self.ctx.read_only
            )
            if not notifs:
                ui.label("No notifications.").classes("gc-muted text-sm")
                return
            page_notifs, self.page, _ = render_pagination_bar(
                notifs, page=self.page, page_size=_PAGE_SIZE, on_page_change=self._turn_page, item_label="notifications"
            )
            for notif in page_notifs:
                _render_notification(notif)
        ui.run_javascript("gcRevealSelected('.gc-review-queue')")

    def _read_all(self) -> None:
        self.ctx.engine().approvals.mark_all_notifications_read()
        self.refresh()


def register_approvals_pages() -> None:
    @ui.page("/approvals")
    @loading_page
    def approvals_list_page() -> None:
        _ApprovalsPage(None)

    @ui.page("/approvals/{approval_id}")
    @loading_page
    def approval_detail_page(approval_id: str) -> None:
        _ApprovalsPage(approval_id)
