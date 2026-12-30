"""The texts that the copy buttons give to agents (S021, S072)."""

from __future__ import annotations

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales.preferences import AGENT_PROMPTS
from groundcontrol.config.ui.preferences import PROMPT_DEFAULTS
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.components.setting_rows import follow_preferences, settings_card
from groundcontrol.dashboard.state import get_context
from groundcontrol.ir.models import UiPreferences
from groundcontrol.services.preferences import fill_prompt, prompt_problem, prompt_warnings


class _PromptEditor:
    """One prompt: a draft, what will be copied, and its own Save, Cancel and Reset."""

    def __init__(self, name: str, title: str, hint: str, sample: tuple[str, str], *, opened: bool) -> None:
        self.name, self.sample = name, sample
        self.stored = PROMPT_DEFAULTS[name]
        self.section = ui.expansion(value=opened).props('group="prompts"').classes("gc-prompt")
        with self.section.add_slot("header"), ui.element("div").classes("gc-prompt-head"):
            with ui.element("div").classes("gc-prompt-text"):
                ui.label(title).classes("gc-setting-name")
                ui.label(hint).classes("gc-setting-hint")
            self.state = ui.label().classes("text-sm gc-text-warning")
        with self.section:
            self.field = (
                ui.textarea(f"{title} prompt", value=self.stored, on_change=self.show)
                .props("outlined autogrow")
                .classes("w-full")
            )
            self.messages = ui.column().classes("w-full gap-1 text-sm").props('role="status"')
            ui.label("What you copy").classes("gc-setting-name text-sm")
            self.preview = ui.label().classes("gc-prompt-preview")
            with ui.row().classes("w-full items-center gap-2"):
                self.save_button = action_button(ActionKind.save, self.save)
                self.cancel_button = action_button(ActionKind.cancel, self.cancel)
                ui.space()
                self.reset_button = action_button(ActionKind.reset, self.reset, label="Reset to default")
        self.show()

    @property
    def is_draft(self) -> bool:
        return self.field.value != self.stored

    def show(self) -> None:
        """Say what the text in the field will do."""
        text, default = self.field.value, PROMPT_DEFAULTS[self.name]
        problem = prompt_problem(text)
        self.preview.set_text(fill_prompt(text, *self.sample))
        self.messages.clear()
        with self.messages:
            if problem:
                ui.label(problem).classes("gc-text-danger")
            for warning in prompt_warnings(self.name, text) if not problem else ():
                ui.label(warning).classes("gc-text-warning")
            if self.name == "flow_prompt_create":
                ui.label("No flow exists yet when this is copied, so {title} stays empty.").classes("gc-muted")
        state = "Not saved" if self.is_draft else "Changed from the default" if text != default else ""
        self.state.set_text(state)
        # shortcuts.js asks before the page is left while a draft exists.
        self.section.classes(**{"add" if self.is_draft else "remove": "gc-draft"})
        self.save_button.set_enabled(self.is_draft and not problem)
        self.cancel_button.set_enabled(self.is_draft)
        self.reset_button.set_enabled(text != default or self.is_draft)

    def follow(self, stored: str) -> None:
        """Show a text stored elsewhere, unless the user is writing another one."""
        if stored != self.stored and not self.is_draft:
            self.stored = stored
            self.field.set_value(stored)
            self.show()

    def cancel(self) -> None:
        self.field.set_value(self.stored)
        self.show()

    def save(self) -> None:
        self._store(self.field.value, "Prompt saved")

    def reset(self) -> None:
        self._store(PROMPT_DEFAULTS[self.name], "Prompt reset to its default")

    def _store(self, text: str, message: str) -> None:
        engine = get_context().engine()
        current = getattr(engine.get_ui_preferences(), self.name)
        if current != self.stored:
            self.stored = current
            self.show()
            ui.notify(f"Not saved: the prompt was changed elsewhere to: {current} Save again to replace it.",
                      type="warning", multi_line=True)
            return
        try:
            engine.update_ui_preferences(**{self.name: text})
        except (OSError, ValueError) as error:
            ui.notify(f"Not saved: {error}", type="negative")
            return
        self.stored = text
        self.field.set_value(text)
        self.show()
        ui.notify(message, type="positive")


def _samples() -> dict[str, tuple[str, str]]:
    """Use a real Todo and a real flow, so that the user recognizes the copied text."""
    engine = get_context().engine()
    todos = engine.todos.search(limit=1)["items"]
    flows = engine.list_flows()
    found = {"Todos": todos, "Project Flows": flows}
    examples = {"Todos": ("TD-0001", "Example Todo"), "Project Flows": ("FLW-0001", "Example flow")}
    return {
        group: (items[0]["id"], items[0]["title"]) if items else examples[group] for group, items in found.items()
    }


def render_prompts() -> None:
    """Show both groups with one prompt open at a time."""
    samples = _samples()
    editors: list[_PromptEditor] = []
    for group, prompts in AGENT_PROMPTS.items():
        with settings_card(group):
            for name, (title, hint) in prompts.items():
                # The page of the flows copies this one while there is no flow to name.
                sample = ("", "") if name == "flow_prompt_create" else samples[group]
                editors.append(_PromptEditor(name, title, hint, sample, opened=not editors))

    def show(preferences: UiPreferences) -> None:
        for editor in editors:
            editor.follow(getattr(preferences, editor.name))

    follow_preferences(show)
