"""Settings shared through Git, readable and editable in their rows (S072)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales.settings import (
    POLICY_WORDS,
    PROJECT_SETTINGS,
    ProjectSetting,
    SettingKind,
    SettingsPage,
)
from groundcontrol.dashboard.actions import READ_ONLY_HINT, action_button
from groundcontrol.dashboard.components.setting_rows import link_icon, setting_text, settings_card
from groundcontrol.dashboard.layout import ShownParts
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.project_settings import (
    SettingChange,
    StaleSettingError,
    WeakerSettingError,
    setting_entry,
    setting_value,
    setting_words,
)


class ProjectSettings:
    """The rows of one project page, the open field, and the changes that can be undone."""

    def __init__(self, page: SettingsPage) -> None:
        self.ctx = get_context()
        self.shown = ShownParts()
        self.rows: dict[str, ui.element] = {}
        self.editing = ""
        self.changed: dict[str, tuple[Any, Any]] = {}  # Setting: value before this page, value stored by it.
        with ui.element("div").classes("w-full grid gap-4") as self.box:
            with ui.element("div").classes("gc-settings-shared"):
                ui.icon("group", size="18px").props('aria-hidden="true"')
                ui.label("Shared with everyone who uses this project")
                ui.switch(
                    "Show names in config.json",
                    on_change=lambda event: self.box.classes(
                        **{"add" if event.value else "remove": "gc-settings-keys"}
                    ),
                ).props("dense")
            with ui.element("div").classes("gc-settings-need").props('role="status"') as self.need:
                ui.label("The project changed. Run spec run to verify it again.")
                action_button(ActionKind.reset, self.undo, label="Undo changes")
            self.availability = None
            if page.key == "semantic":
                with settings_card("Status"):
                    self.availability = ui.element("div").classes("w-full")
                ui.timer(_STATUS_SECONDS, self._show_availability, immediate=False)  # A download makes progress.
            for section in page.sections:
                with settings_card(section.title):
                    for row in section.rows:
                        self.rows[row.key] = ui.element("div").classes("gc-setting")
                    for name, effect, title, route in section.related:
                        with ui.element("div").classes("gc-setting"):
                            setting_text(name, effect)
                            ui.element("div")
                            with ui.element("div").classes("gc-setting-action"):
                                link_icon(title, route)
        self.refresh()

    def refresh(self) -> None:
        """Show values that changed, without touching the field the user is editing."""
        config = self.ctx.engine().get_config()
        for key in self.rows:
            value = setting_value(config, key)
            if key != self.editing and self.shown.changed(key, value):
                self._show_value(key, value)
        # What someone else changed afterwards is theirs, so there is nothing left to undo.
        self.changed = {
            key: pair for key, pair in self.changed.items() if setting_value(config, key) == pair[1]
        }
        self.need.set_visibility(bool(self.changed))
        if self.availability is not None:
            self._show_availability()

    def _show_availability(self) -> None:
        status = self.ctx.engine().rag.status()
        if not self.shown.changed("availability", status):
            return
        available = status["available"]
        reason = "" if available else status["availability_reason"].replace("`", "")
        key_hint = "" if status["private"] else "The key is never shown here."
        updated = "Updated automatically." if status["private"] else "Created on Unified Search with Rebuild RAG Index."
        rows = (
            ("Search by meaning", " ".join(filter(None, (reason, key_hint))), "Available" if available else "Not available"),
            ("Indexed parts", updated, str(status["indexed_chunks"])),
        )
        self.availability.clear()
        with self.availability:
            for name, hint, value in rows:
                with ui.element("div").classes("gc-setting"):
                    setting_text(name, hint)
                    ui.label(value).classes("gc-setting-value")

    def _show_value(self, key: str, value: Any) -> None:
        setting = PROJECT_SETTINGS[key]
        row = self.rows[key]
        row.clear()
        with row:
            setting_text(setting.name, setting.effect, key)
            ui.label(setting_words(setting, value)).classes("gc-setting-value")
            with ui.element("div").classes("gc-setting-action"):
                if setting.link:
                    link_icon(*setting.link)
                elif setting.kind == SettingKind.switch:
                    self._switch(setting, value)
                elif setting.kind != SettingKind.fixed:
                    action_button(
                        ActionKind.edit, lambda: self._open_field(setting), label=f"Edit {setting.name}",
                        icon_only=True, read_only=self.ctx.read_only,
                    ).classes(replace="gc-action gc-action-quiet gc-action-compact").props(f'data-gc-item="{key}"')

    def _switch(self, setting: ProjectSetting, value: Any) -> None:
        on, off = setting.stored

        async def choose(event) -> None:
            change = SettingChange(setting.key, value, on if event.value else off)
            if problem := await self._store(self.ctx.engine().with_related_changes(change), "Saved"):
                self._show_current(setting.key, problem)

        control = ui.switch(value=value == on, on_change=choose).props(f'dense aria-label="{setting.name}"')
        if self.ctx.read_only:
            control.disable()
            control.tooltip(READ_ONLY_HINT)

    def _show_current(self, key: str, problem: str) -> None:
        """Return a control to the stored value, and say why unless the user decided it."""
        with self.box:
            if problem != _KEPT:
                ui.notify(problem, type="negative")
        value = setting_value(self.ctx.engine().get_config(), key)
        self.shown.changed(key, value)
        self._show_value(key, value)

    def _open_field(self, setting: ProjectSetting) -> None:
        if self.editing:
            self._close_field()
        self.editing = setting.key
        seen = setting_value(self.ctx.engine().get_config(), setting.key)
        row = self.rows[setting.key]
        row.clear()

        async def save() -> None:
            nonlocal seen
            try:
                value = self.ctx.engine().parse_setting(setting.key, field.value)
            except ValueError as error:
                field.error = str(error)
                return
            problem = await self._store([SettingChange(setting.key, seen, value)], "Saved", self._close_field)
            if problem and problem != _KEPT:
                current = setting_value(self.ctx.engine().get_config(), setting.key)
                field.error = problem if current == seen else f"{problem} Save again to replace it."
                seen = current

        with row:
            setting_text(setting.name, setting.effect, setting.key)
            with ui.element("div").classes("gc-setting-field"):
                with ui.element("div").classes("gc-setting-form"):
                    field = _field(setting, seen)
                    action_button(ActionKind.save, save, label=f"Save {setting.name}", icon_only=True)
                    action_button(ActionKind.cancel, self._close_field, icon_only=True)
                if setting.note:
                    ui.label(setting.note).classes("gc-setting-hint")
        if setting.kind != SettingKind.policy:  # Enter opens the choices of a list.
            field.on("keydown.enter", save)
        field.on("keydown.escape", self._close_field)

    def _close_field(self) -> None:
        key, self.editing = self.editing, ""
        value = setting_value(self.ctx.engine().get_config(), key)
        self.shown.changed(key, value)
        self._show_value(key, value)
        with self.box:
            ui.run_javascript(f"gcFocusItem({json.dumps(key)})")

    async def _store(
        self, changes: list[SettingChange], message: str, done: Callable[[], None] = lambda: None
    ) -> str:
        """Store the changes, asking first if they make a check weaker. Return why nothing was stored."""
        changes = [change for change in changes if change.value != change.seen]
        engine = self.ctx.engine()
        if self.ctx.read_only:
            return READ_ONLY_HINT  # The controls are disabled, so only a forged event gets here.
        if not changes:
            done()
            return ""
        try:
            try:
                engine.change_project_settings(changes)
            except WeakerSettingError as effect:
                if not await self._confirm_weaker(str(effect)):
                    return _KEPT
                engine.change_project_settings(changes, confirmed=True)
        except StaleSettingError as error:
            return str(error)
        except (OSError, ValueError) as error:
            return f"Not saved: {error}"
        if any(change.key.startswith("embedding.") for change in changes):
            self.ctx.engine().rag.start()
        for change in changes:
            before = self.changed.pop(change.key, (change.seen,))[0]
            if change.value != before:
                self.changed[change.key] = (before, change.value)
        with self.box:
            ui.notify(message, type="positive")
        done()
        self.refresh()
        return ""

    async def _confirm_weaker(self, effect: str) -> bool:
        with self.box, ui.dialog() as dialog, ui.card().classes("gc-card p-5 gap-3"):
            ui.label("Make this check weaker?").classes("text-base font-bold gc-heading")
            ui.label(effect)
            with ui.row().classes("w-full justify-end gap-2"):
                action_button(ActionKind.cancel, lambda: dialog.submit(False), label="Keep it as it is")
                action_button(ActionKind.save, lambda: dialog.submit(True), label="Make it weaker")
        confirmed = bool(await dialog)
        dialog.delete()
        return confirmed

    async def undo(self) -> None:
        """Bring back the values from before this page changed them."""
        changes = [SettingChange(key, stored, before) for key, (before, stored) in self.changed.items()]
        problem = await self._store(changes, "Changes undone")
        if problem and problem != _KEPT:
            with self.box:
                ui.notify(problem, type="negative")


_KEPT = "Kept as it is"
_STATUS_SECONDS = 3.0


def _field(setting: ProjectSetting, value: Any) -> ui.element:
    """Create the field that fits the kind of a setting."""
    if setting.kind == SettingKind.policy:
        field = ui.select(POLICY_WORDS, value=value if value in POLICY_WORDS else "mutable")
    elif setting.kind == SettingKind.number:
        field = ui.number(value=value, min=0, precision=0, suffix=setting.unit or None)
    else:
        field = ui.input(value=setting_entry(setting, value))
    return field.props(f'outlined dense autofocus aria-label="{setting.name}"')
