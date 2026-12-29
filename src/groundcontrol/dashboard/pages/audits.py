"""Audit Reminders pages (`/audits`, `/audits/{id}`): timers that suggest an audit (S061)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import app_shell, loading_page, status_badge
from groundcontrol.dashboard.state import get_context

_POSTPONE_DAYS = {"1 day": 1, "1 week": 7, "1 month": 30}


def _local_time(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d %H:%M")


def _required(message: str) -> dict[str, Callable[[Any], bool]]:
    return {message: lambda value: bool(value.strip() if isinstance(value, str) else value)}


def _agent_prompt(row: dict) -> str:
    """Return one sentence that is enough for an agent to carry out the audit."""
    key = row["id"]
    return (
        f"Run the GroundControl audit {key} ({row['title']}): read it with `spec reminder show {key}`, "
        "track it in a Todo with its workflows, finish with a passing `spec run`, "
        f"then restart its timer with `spec reminder reset {key}`."
    )


def _copy(text: str, message: str) -> None:
    ui.clipboard.write(text)
    ui.notify(message, type="positive")


def _dialog_actions(cancel: Callable[[], Any], kind: ActionKind, label: str, apply: Callable[[], Any]) -> None:
    with ui.row().classes("w-full justify-end gap-2"):
        action_button(ActionKind.cancel, lambda: cancel())
        action_button(kind, lambda: apply(), label=label)


def _render_limit(done: float, limit: int, unit: str) -> None:
    percent = min(100, int(100 * done / limit))
    text = f"{done:g} of {limit} {unit}"
    with ui.element("div"):
        ui.label(text).classes("text-xs gc-muted gc-tabular")
        ui.element("div").classes(
            "gc-audit-bar" + (" gc-audit-bar-full" if percent == 100 else "")
        ).style(f"--gc-audit-pct: {percent}%").props(
            f'role="progressbar" aria-label="{text}" aria-valuemin="0" aria-valuemax="100" '
            f'aria-valuenow="{percent}"'
        )


def _render_timer(row: dict) -> None:
    """Show state, workflows and progress in the same way in the list and in the detail."""
    key = row["id"]
    with ui.element("div").classes("gc-audit-meta"):
        with ui.element("div").classes("gc-audit-id"):
            ui.label(key).classes("text-xs font-mono gc-muted")
            action_button(
                ActionKind.copy, lambda: _copy(key, f"{key} copied"), label=f"Copy ID {key}", icon_only=True
            )
        status_badge(row["state"])
        if row["state"] == "postponed":
            ui.label(f"until {_local_time(row['postponed_until'])}").classes("text-xs gc-muted")
        for workflow in row["workflow_ids"]:
            ui.link(workflow, f"/workflows/{workflow}").classes("text-xs gc-link font-mono")
    with ui.element("div").classes("gc-audit-limits"):
        if row["every_days"]:
            _render_limit(row["elapsed_days"], row["every_days"], "days")
        if row["every_points"]:
            _render_limit(row["points"], row["every_points"], "points")


class _AuditActions:
    """Buttons and dialogs that change reminders."""

    def __init__(self, refresh: Callable[[], None], dialogs: ui.element) -> None:
        self.ctx = get_context()
        self.refresh = refresh
        # Dialogs live outside the refreshed content, so a live change never closes an open form.
        self.dialogs = dialogs

    def _apply(self, operation: Callable[[Any], Any], message: str) -> bool:
        """Run one write, report the outcome and show the current data."""
        if self.ctx.read_only:
            ui.notify("Disabled in --read-only mode.", type="warning")
            return False
        try:
            operation(self.ctx.engine().audits)
        except ValueError as exc:
            ui.notify(str(exc), type="negative")
            self.refresh()
            return False
        ui.notify(message, type="positive")
        self.refresh()
        return True

    def button(self, kind: ActionKind, on_click: Callable[[], Any], label: str | None = None) -> ui.button:
        return action_button(kind, lambda: on_click(), label=label, read_only=self.ctx.read_only)

    def _confirm(
        self, title: str, text: str, kind: ActionKind, action: str, apply: Callable[[], Any]
    ) -> None:
        with self.dialogs, ui.dialog(value=True) as dialog, ui.card().classes("gc-card p-4"):
            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
            ui.label(title).classes("text-base font-bold gc-heading")
            ui.label(text).classes("text-sm gc-muted")
            _dialog_actions(dialog.close, kind, action, lambda: (apply(), dialog.close()))

    def confirm_reset(self, row: dict) -> None:
        self._confirm(
            f"Reset {row['id']}?",
            "Days and change points restart from zero.",
            ActionKind.reset,
            "Reset timer",
            lambda: self._apply(
                lambda audits: audits.reset(row["id"], row["revision"], actor="dashboard"),
                f"{row['id']} restarted",
            ),
        )

    def confirm_delete(self, row: dict) -> None:
        def apply() -> None:
            if self._apply(
                lambda audits: audits.delete(row["id"], row["revision"]), f"{row['id']} deleted"
            ):
                ui.navigate.to("/audits")

        self._confirm(
            f"Delete {row['id']}?", f"“{row['title']}” and its history are removed.", ActionKind.delete, "Delete", apply
        )

    def _postpone(self, row: dict, until: str | datetime) -> bool:
        return self._apply(
            lambda audits: audits.postpone(row["id"], row["revision"], until, actor="dashboard"),
            f"{row['id']} postponed",
        )

    def _choose_date(self, row: dict) -> None:
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        with self.dialogs, ui.dialog(value=True) as dialog, ui.card().classes("gc-card p-4"):
            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
            ui.label(f"Postpone {row['id']}").classes("text-base font-bold gc-heading")
            date = ui.input("Until", value=tomorrow, validation=_required("Choose a date")).props(
                f"type=date outlined dense min={tomorrow}"
            )

            def save() -> None:
                if date.validate() and self._postpone(row, date.value):
                    dialog.close()

            _dialog_actions(dialog.close, ActionKind.postpone, "Postpone", save)

    def main_buttons(self, row: dict) -> None:
        self.button(
            ActionKind.copy,
            lambda: _copy(_agent_prompt(row), f"{row['id']} audit prompt copied"),
            "Copy audit prompt",
        )
        self.button(ActionKind.reset, lambda: self.confirm_reset(row), "Reset timer")
        with self.button(ActionKind.postpone, lambda: None), ui.menu():
            for label, days in _POSTPONE_DAYS.items():
                ui.menu_item(
                    label,
                    lambda days=days: self._postpone(row, datetime.now(UTC) + timedelta(days=days)),
                )
            ui.menu_item("Choose a date…", lambda: self._choose_date(row))

    def open_form(self, row: dict | None = None) -> None:
        """Create a reminder, or edit the given one."""
        values = row or {"title": "", "prompt": "", "workflow_ids": [], "every_days": None, "every_points": None}
        workflows = [workflow.id for workflow in self.ctx.engine().list_workflows()]
        with self.dialogs, ui.dialog(value=True).props("persistent") as dialog, ui.card().classes("gc-card p-4 gc-audit-form"):
            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
            ui.label(f"Edit {row['id']}" if row else "New audit reminder").classes(
                "text-base font-bold gc-heading"
            )
            title = ui.input("Title", value=values["title"], validation=_required("Enter a title"))
            prompt = ui.textarea(
                "Prompt for the agent", value=values["prompt"], validation=_required("Enter a prompt")
            )
            chosen = ui.select(
                workflows,
                value=[key for key in values["workflow_ids"] if key in workflows],
                multiple=True,
                label="Agent Workflows",
                validation=_required("Choose at least one workflow"),
            ).props("use-chips")
            days = ui.number("Every (days)", value=values["every_days"], min=1, precision=0)
            points = ui.number("Every (change points)", value=values["every_points"], min=1, precision=0)
            for control in (title, prompt, chosen, days, points):
                control.props("outlined dense").classes("w-full")
            ui.label(
                "The first limit reached makes the audit due; leave one empty to ignore it. Each passing "
                "spec run adds about 1 to 2 points for every changed file and affected specification."
            ).classes("text-xs gc-muted")
            limit_error = ui.label("Set at least one limit").classes("text-xs gc-text-danger")
            limit_error.props('role="alert"').set_visibility(False)

            def save() -> None:
                valid = [control.validate() for control in (title, prompt, chosen)]
                has_limit = bool(days.value or points.value)
                limit_error.set_visibility(not has_limit)
                if not (all(valid) and has_limit):
                    return
                data = {
                    "title": title.value,
                    "prompt": prompt.value,
                    "workflow_ids": chosen.value,
                    "every_days": int(days.value) if days.value else None,
                    "every_points": int(points.value) if points.value else None,
                }
                if row:
                    done = self._apply(
                        lambda audits: audits.edit(row["id"], row["revision"], data, actor="dashboard"),
                        f"{row['id']} saved",
                    )
                else:
                    done = self._apply(lambda audits: audits.create(data, actor="dashboard"), "Reminder created")
                if done:
                    dialog.close()

            _dialog_actions(dialog.close, ActionKind.save, "Save", save)


def _render_list(rows: list[dict], actions: _AuditActions) -> None:
    if not rows:
        with ui.card().classes("gc-card p-6 w-full items-center"):
            ui.label("No audit reminders yet").classes("font-semibold gc-heading")
            ui.label(
                "A reminder suggests repeating an audit, such as a bug hunt or a security review, "
                "after some days or enough changes."
            ).classes("text-sm gc-muted text-center")
            actions.button(ActionKind.create, actions.open_form, "Create a reminder")
        return
    for row in rows:
        due = " gc-audit-due" if row["state"] == "due" else ""
        with ui.element("div").classes(f"gc-card gc-audit-row{due}"):
            with ui.element("div").classes("gc-audit-main"):
                ui.link(row["title"], f"/audits/{row['id']}").classes("gc-link gc-audit-title")
                _render_timer(row)
            with ui.element("div").classes("gc-audit-actions"):
                actions.main_buttons(row)


def _render_changes(row: dict) -> None:
    ui.label("Changes counted since the last reset").classes("text-sm font-bold gc-heading")
    if not row["changes"]:
        ui.label("None yet. Changes are counted when spec run passes.").classes("text-xs gc-muted")
    for entry in row["changes"]:
        title = f"{_local_time(entry['at'])} · {entry['points']:g} points"
        with ui.expansion(title).classes("w-full gc-expansion"):
            ui.link(f"View run {entry['run_id']}", f"/runs/{entry['run_id']}").classes("gc-link text-xs")
            for item in entry["items"]:
                with ui.element("div").classes("gc-audit-change text-xs"):
                    if item["kind"] == "spec":
                        ui.link(item["id"], f"/specs/{item['id']}").classes("gc-link font-mono")
                    else:
                        ui.label(item["id"]).classes("font-mono gc-heading")
                    ui.label(f"{item['points']:g}").classes("gc-muted gc-tabular")


def _render_detail(row: dict, actions: _AuditActions) -> None:
    with ui.element("div").classes("gc-card gc-audit-row"):
        with ui.element("div").classes("gc-audit-main"):
            ui.label(row["title"]).classes("text-lg gc-heading gc-audit-title")
            _render_timer(row)
            ui.label(f"Last reset {_local_time(row['reset_at'])}").classes("text-xs gc-muted")
        with ui.element("div").classes("gc-audit-actions"):
            actions.main_buttons(row)
            actions.button(ActionKind.edit, lambda: actions.open_form(row))
            actions.button(ActionKind.delete, lambda: actions.confirm_delete(row))
    with ui.element("div").classes("gc-audit-detail"):
        with ui.card().classes("gc-card p-4"):
            ui.label("Prompt").classes("text-sm font-bold gc-heading")
            ui.label(row["prompt"]).classes("text-sm gc-heading gc-audit-prompt")
            ui.label("History").classes("text-sm font-bold gc-heading mt-2")
            for item in row["activity"]:
                note = f" · {item['note']}" if item["note"] else ""
                ui.label(f"{_local_time(item['at'])} · {item['action']} by {item['actor']}{note}").classes(
                    "text-xs gc-muted"
                )
        with ui.card().classes("gc-card p-4"):
            _render_changes(row)


def _load(audits: Any, reminder_id: str) -> Any:
    """Return the list, one reminder, or None when it does not exist."""
    if not reminder_id:
        return audits.list_reminders()
    try:
        return audits.show(reminder_id)
    except ValueError:
        return None


def _visible(data: Any) -> Any:
    """Drop the continuous progress, which changes at every read, to detect real changes."""
    rows = data if isinstance(data, list) else [data] if data else []
    return [{key: value for key, value in row.items() if key != "progress"} for row in rows]


def register_audits_pages() -> None:
    """Register the reminder list and detail."""

    @ui.page("/audits")
    @ui.page("/audits/{reminder_id}")
    @loading_page
    def audits_page(reminder_id: str = "") -> None:
        ctx = get_context()
        shown: dict[str, Any] = {}

        def refresh() -> None:
            data = _load(ctx.engine().audits, reminder_id)
            visible = _visible(data)
            if shown.get("data") == visible:
                return
            shown["data"] = visible
            content.clear()
            with content:
                if data is None:
                    ui.label(f"Audit reminder {reminder_id} was not found.").classes("gc-muted")
                elif reminder_id:
                    _render_detail(data, actions)
                else:
                    _render_list(data, actions)

        with app_shell("/audits", "Audit Reminders") as live:
            with ui.row().classes("items-center justify-between w-full gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("Audit Reminders").classes("text-2xl font-bold gc-heading")
                    ui.label("Suggestions to repeat an audit, by time or by amount of change.").classes(
                        "text-xs gc-muted"
                    )
                    if reminder_id:
                        ui.link("← All reminders", "/audits").classes("gc-link text-xs")
                actions = _AuditActions(refresh, ui.element("div"))
                actions.button(ActionKind.create, actions.open_form, "New reminder")
            content = ui.column().classes("w-full gap-3")
            refresh()
            live.on_change(refresh)
