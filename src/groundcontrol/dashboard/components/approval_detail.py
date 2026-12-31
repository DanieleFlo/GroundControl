"""One approval request in a fixed order, with the decision always in view (S005)."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.components.approval_changes import (
    closed_section,
    render_changes,
    render_entry,
    render_text,
)
from groundcontrol.dashboard.components.neighbor_texts import render_conflict
from groundcontrol.dashboard.layout import local_time
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import ApprovalRequest, ApprovalStatus
from groundcontrol.services.approval_review import (
    ApprovalReview,
    review_request,
    revision_changes,
    revision_prompt,
    stale_reasons,
)
from groundcontrol.services.approvals import CONFLICT, ApprovalError

STATUS_WORDS = {
    ApprovalStatus.pending: "Waiting for you",
    ApprovalStatus.approved: "Approved",
    ApprovalStatus.rejected: "Rejected",
    ApprovalStatus.changes_requested: "Changes requested",
    ApprovalStatus.stale: "Out of date",
    ApprovalStatus.expired: "Expired",
    ApprovalStatus.cancelled: "Cancelled",
}
# How the known choices of a suggestion look. Any other choice is a plain approval button.
_OPTION_BUTTONS = {
    "dismiss": (ActionKind.reject, "Dismiss"),
    "backlog": (ActionKind.postpone, "Defer"),
    "implement": (ActionKind.approve, "Implement"),
    "reject_new": (ActionKind.reject, "Reject new"),
    "change_existing": (ActionKind.revise, "Change existing"),
}
REJECT_QUESTION = "Why do you reject it?"
# Choices that carry the text written in the form.
_WRITTEN_OPTIONS = ("reject_new", "change_existing")
_OPTION_WORDS = {
    "backlog": "Deferred",
    "dismiss": "Dismissed",
    "approve_new": "New text approved",
    "reject_new": "New text rejected",
    "change_existing": "Existing text must change",
}


def status_words(req: ApprovalRequest) -> str:
    """Name the state of a request, using the word of the button for a choice."""
    option = req.resolution.selected_option if req.resolution else None
    return _OPTION_WORDS.get(option or "", STATUS_WORDS[req.status])


@dataclass(frozen=True)
class DetailActions:
    """What the detail asks of its page."""

    refresh: Callable[[], None]
    show_next: Callable[[], None]
    pending_left: Callable[[], int]


class _DecisionBar:
    """Decision buttons, the mandatory feedback form, and the recorded result."""

    def __init__(self, req: ApprovalRequest, review: ApprovalReview, conflicts: list[str], actions: DetailActions) -> None:
        self.ctx = get_context()
        self.req = req
        self.review = review
        self.conflicts = conflicts
        self.actions = actions
        self.buttons: list[ui.button] = []
        self.note = ""
        self.selected: set[str] = set()
        self.bar = ui.element("div").classes("gc-review-bar").props('role="group" aria-label="Decision"')
        if req.status == ApprovalStatus.pending:
            self.show_buttons()
        else:
            self._show_result()

    def _button(self, kind: ActionKind, on_click: Callable[..., Any], label: str) -> ui.button:
        button = action_button(kind, on_click, label=label, read_only=self.ctx.read_only)
        self.buttons.append(button)
        return button

    def _restart(self) -> ui.element:
        self.bar.clear()
        self.buttons = []
        return self.bar

    def show_buttons(self) -> None:
        options = [str(option.get("id")) for option in self.req.diff.options]
        with self._restart():
            self.message = ui.label("").classes("gc-review-say gc-muted").props('role="status"')
            if self.req.action.operation == CONFLICT:
                self._show_conflict_buttons()
                return
            if "dismiss" not in options:
                self._button(ActionKind.reject, self._ask_reason, "Reject")
                self._button(ActionKind.revise, self._ask_changes, "Request changes")
            if not options:
                self._button(ActionKind.approve, lambda: self._approve(None), "Approve and apply")
            for option in reversed(self.req.diff.options):
                key = str(option.get("id"))
                kind, label = _OPTION_BUTTONS.get(key, (ActionKind.approve, str(option.get("label") or key)))
                self._button(kind, lambda key=key: self._approve(key), label)

    def _show_conflict_buttons(self) -> None:
        """Offer the three decisions of a conflict. Two of them need a text."""
        for option in sorted(self.req.diff.options, key=lambda option: option["id"] == "approve_new"):
            key = str(option["id"])
            kind, label = _OPTION_BUTTONS.get(key, (ActionKind.approve, str(option["label"])))
            choices = option.get("choices") or []
            if choices or option.get("refuses"):
                question = "What must change in them?" if choices else REJECT_QUESTION
                send = "Send to the agent" if choices else label
                self._button(
                    kind,
                    lambda key=key, kind=kind, question=question, send=send, choices=choices: self.show_form(
                        kind, question, send, partial(self._approve, key), choices
                    ),
                    label,
                )
            else:
                self._button(kind, lambda key=key: self._approve(key), label)

    def _ask_reason(self) -> None:
        self.show_form(ActionKind.reject, REJECT_QUESTION, "Reject", self._reject)

    def _ask_changes(self) -> None:
        self.show_form(
            ActionKind.revise, "What should the agent change?", "Send to the agent", self._request_changes
        )

    def show_form(
        self,
        kind: ActionKind,
        question: str,
        send_label: str,
        submit: Callable[[], Awaitable[None]],
        choices: Sequence[str] = (),
    ) -> None:
        """Ask for the text that the agent reads. Sending stays disabled while something is missing."""
        titles = {entry.entity_id: entry.entity_title for entry in self.req.diff.entries}
        if len(choices) == 1:
            self.selected = set(choices)

        def check() -> None:
            send.set_enabled(bool(self.note.strip()) and (not choices or bool(self.selected)))

        def choose(sid: str, chosen: bool) -> None:
            (self.selected.add if chosen else self.selected.discard)(sid)
            check()

        def typed(event) -> None:
            self.note = event.value or ""
            check()

        with self._restart():
            if choices:
                ui.label("Which existing specifications must change?").classes("w-full font-bold text-sm")
                for sid in choices:
                    ui.checkbox(
                        f"{sid}: {titles[sid]}",
                        value=sid in self.selected,
                        on_change=lambda event, sid=sid: choose(sid, event.value),
                    ).classes("w-full")
            ui.label(question).classes("w-full font-bold text-sm")
            ui.textarea(value=self.note, placeholder="The agent reads this text.", on_change=typed).props(
                f'outlined dense autogrow autofocus aria-label="{question}"'
            ).classes("w-full")
            self.message = ui.label("").classes("gc-review-say gc-muted").props('role="status"')
            self._button(ActionKind.cancel, self.show_buttons, "Cancel")
            send = self._button(kind, submit, send_label)
            check()

    async def _approve(self, option: str | None) -> None:
        note = self.note if option in _WRITTEN_OPTIONS else ""
        selected = sorted(self.selected) if option == "change_existing" else []
        await self._decide(
            lambda service: service.approve(self.req.id, note=note, selected_option=option, selected_ids=selected)
        )

    async def _reject(self) -> None:
        await self._decide(lambda service: service.reject(self.req.id, reason=self.note))

    async def _request_changes(self) -> None:
        await self._decide(lambda service: service.request_changes(self.req.id, feedback=self.note))

    async def _decide(self, change: Callable[[Any], object]) -> None:
        """Apply one decision once, and keep the typed text if it fails."""
        for button in self.buttons:
            button.disable()
        self.message.set_text("Applying…")
        try:
            await asyncio.to_thread(change, self.ctx.engine().approvals)
        except (ApprovalError, OSError, sqlite3.Error) as exc:
            for button in self.buttons:
                button.enable()
            self.message.set_text(f"Nothing was changed. {exc}")
            self.message.classes(add="gc-text-danger", remove="gc-muted")
        self.actions.refresh()

    def _show_result(self) -> None:
        req, resolution = self.req, self.req.resolution
        with self._restart():
            with ui.element("div").classes("gc-review-say").props('role="status"'):
                ui.label(status_words(req)).classes("font-bold")
                if resolution is not None:
                    who = "you" if resolution.decided_by == "user" else resolution.decided_by
                    ui.label(f"By {who}, {local_time(resolution.decided_at)}").classes("gc-muted text-xs")
                    created = (resolution.execution_result or {}).get("created_spec_id")
                    if created:
                        ui.link(f"Open the new specification {created}", f"/specs/{created}").classes("gc-link text-sm")
                    if resolution.selected_ids:
                        ui.label(
                            f"To change: {', '.join(resolution.selected_ids)}. You approve the new text before it applies."
                        ).classes("text-sm")
                    if resolution.note:
                        render_text(resolution.note)
            if req.status in (ApprovalStatus.stale, ApprovalStatus.changes_requested):
                prompt = revision_prompt(req, self.conflicts)
                action_button(ActionKind.copy, lambda: _copy(prompt), label="Copy prompt for the agent")
            left = self.actions.pending_left()
            if left:
                action_button(ActionKind.view, self.actions.show_next, label=f"Next request ({left})")
            else:
                ui.label("No more requests.").classes("gc-muted text-sm")


def _copy(text: str) -> None:
    ui.clipboard.write(text)
    ui.notify("Prompt copied", type="positive")


def _alert(text: str, icon: str) -> None:
    with ui.element("div").classes("gc-review-alert"):
        ui.icon(icon, size="20px").props('aria-hidden="true"')
        ui.label(text)


def _section(title: str) -> None:
    with ui.element("h3"):
        ui.label(title)


def _render_heading(req: ApprovalRequest, review: ApprovalReview) -> None:
    ui.label(
        f"{req.id} · {review.question} · asked by the {req.source.actor}, {local_time(req.created_at)}"
    ).classes("gc-muted text-sm")
    with ui.element("h2").classes("gc-heading"):
        ui.label(review.headline)
    with ui.element("p").classes("gc-review-ask"):
        if review.summary:
            ui.label(f"{review.summary}.").classes("font-bold")
        ui.label(review.effect)
    with ui.element("div").classes("gc-review-links"):
        if req.source.todo_id:
            ui.link(f"For {req.source.todo_id}", f"/todos/{req.source.todo_id}").classes("gc-link text-sm")
        if req.source.task_id:
            ui.link(f"For task {req.source.task_id}", f"/tasks/{req.source.task_id}").classes("gc-link text-sm")


def _render_earlier(req: ApprovalRequest) -> None:
    """Show the feedback that this proposal answers, and what differs from the version it was about."""
    earlier = get_context().engine().approvals.get_request(req.revises) if req.revises else None
    if earlier is None:
        return
    with ui.element("div").classes("gc-review-earlier"):
        ui.link(f"New version of {earlier.id}", f"/approvals/{earlier.id}").classes("gc-link font-bold")
        note = earlier.resolution.note if earlier.resolution else ""
        if note:
            ui.label("Your feedback on it").classes("gc-muted text-xs")
            render_text(note)
        entries = revision_changes(earlier, req)
        if not entries:
            ui.label("It proposes the same as before.").classes("text-sm")
            return

        def build() -> None:
            view = get_context().engine().get_ui_preferences().diff_mode
            for entry in entries:
                if len(entries) > 1:
                    ui.label(f"{entry.entity_id} {entry.title}").classes("font-bold")
                render_entry(entry, view)

        closed_section(
            f"What differs from {earlier.id}", build, caption="; ".join(entry.summary for entry in entries[:3])
        )


def _render_impact(review: ApprovalReview) -> None:
    def build() -> None:
        for title, groups in (("Linked directly", review.direct), ("Reached through other links", review.transitive)):
            if groups:
                ui.label(title).classes("font-bold text-sm")
            for name, ids in groups.items():
                ui.label(f"{name} ({len(ids)}): {', '.join(ids)}").classes("text-sm gc-review-ids")

    if review.direct or review.transitive:
        groups = (review.transitive or review.direct).items()
        counts = (f"{len(ids)} {name.lower() if len(ids) > 1 else name.lower().removesuffix('s')}" for name, ids in groups)
        closed_section("Impact", build, caption=", ".join(counts))


def _render_technical(req: ApprovalRequest) -> None:
    def build() -> None:
        ui.label(f"Rule that asked for approval: {req.trigger.policy} ({req.trigger.policy_source or 'default'})")
        ui.label(f"Command: {req.source.command or req.action.operation}")
        data = req.model_dump(mode="json", include={"action", "diff", "impact", "resolution"})
        ui.code(json.dumps(data, indent=2, ensure_ascii=False), language="json").classes("w-full text-xs")

    closed_section("Technical details", build)


def _render_body(req: ApprovalRequest, review: ApprovalReview) -> None:
    payload = req.action.payload
    if req.action.operation == "agent.decision" and payload.get("proposal"):
        for title in ("problem", "proposal"):
            _section(title.capitalize())
            render_text(str(payload.get(title) or "Not stated."))
        return
    if req.action.operation == CONFLICT:
        render_conflict(req)
    elif review.entries:
        render_changes(review.entries)
    for option in req.diff.options:
        ui.label(f"{option.get('label') or option.get('id')}: {option.get('description', '')}").classes("text-sm")
    _section("Why, in the agent's words")
    render_text(review.rationale or "The agent gave no reason.")


def render_approval_detail(req: ApprovalRequest, actions: DetailActions) -> None:
    """Show one request of any operation in the order of S005."""
    ctx = get_context()
    conflicts: list[str] = []
    if req.status in (ApprovalStatus.pending, ApprovalStatus.stale):
        service = ctx.engine().approvals
        conflicts = service.check_freshness(req.id, record=not ctx.read_only)["conflicts"]
        req = service.get_request(req.id) or req
    review = review_request(req)
    with ui.element("article").classes("gc-review"):
        _render_heading(req, review)
        if conflicts or req.status == ApprovalStatus.stale:
            _alert(stale_reasons(conflicts), "sync_problem")
        for warning in review.warnings:
            _alert(warning, "warning")
        _render_earlier(req)
        _render_body(req, review)
        _render_impact(review)
        _render_technical(req)
        _DecisionBar(req, review, conflicts, actions)
