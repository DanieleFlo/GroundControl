"""Local dashboard preferences and current project configuration."""

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.locales import preferences as labels
from groundcontrol.config.ui import preferences as ui_defaults
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import ShownParts, app_shell, loading_page, preview_heading
from groundcontrol.dashboard.state import get_context


def register_settings_page() -> None:
    @ui.page("/settings")
    @loading_page
    def settings_page() -> None:
        ctx = get_context()
        engine = ctx.engine()
        prefs = engine.get_ui_preferences()
        with app_shell("/settings", "Settings") as live:
            ui.label("Settings").classes("text-2xl font-bold gc-heading")
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Appearance & language").classes("text-base font-bold gc-heading")

                def change_theme(event) -> None:
                    ctx.engine().update_ui_preferences(dark_mode=event.value)
                    ui.context.client.storage["gc_theme"].set_value(event.value)

                ui.switch("Dark theme", value=prefs.dark_mode, on_change=change_theme)
                ui.label(f"Language: {labels.LANGUAGE}").classes("gc-muted text-sm")
            with ui.card().classes("gc-card p-4 w-full"):
                ui.label("Viewing preferences").classes("text-base font-bold gc-heading")
                choices = {
                    "diff_mode": ("Edits in approvals", labels.DIFF_MODES),
                    "search_mode": ("Search mode", labels.SEARCH_MODES),
                    "report_view": ("Report view", labels.REPORT_VIEWS),
                    "report_format": ("Report format", labels.REPORT_FORMATS),
                }
                with ui.element("div").classes("gc-settings-grid"):
                    for key, (title, options) in choices.items():
                        ui.select(
                            options,
                            label=title,
                            value=getattr(prefs, key)
                            if getattr(prefs, key) in options
                            else next(iter(options)),
                            on_change=lambda event, name=key: ctx.engine().update_ui_preferences(
                                **{name: event.value}
                            ),
                        ).classes("w-full")
                    ui.switch(
                        "Open unchanged values",
                        value=prefs.diff_show_unchanged,
                        on_change=lambda e: ctx.engine().update_ui_preferences(
                            diff_show_unchanged=e.value
                        ),
                    )
            with ui.card().classes("gc-card p-4 w-full"):
                prompt_defaults = {
                    "todo_prompt_create": ui_defaults.TODO_PROMPT_CREATE,
                    "todo_prompt_modify": ui_defaults.TODO_PROMPT_MODIFY,
                    "todo_prompt_implement": ui_defaults.TODO_PROMPT_IMPLEMENT,
                }
                prompt_inputs: dict[str, ui.textarea] = {}

                def reset_prompts() -> None:
                    ctx.engine().update_ui_preferences(**prompt_defaults)
                    for key, control in prompt_inputs.items():
                        control.set_value(prompt_defaults[key])
                    ui.notify("Todo Agent Prompts reset to defaults", type="positive")

                with ui.row().classes("w-full items-center justify-between gap-2"):
                    ui.label("Todo Agent Prompts").classes("text-base font-bold gc-heading")
                    action_button(
                        ActionKind.reset, reset_prompts, label="Reset to defaults"
                    )
                ui.label(labels.TODO_PROMPT_PLACEHOLDERS_HINT).classes("text-xs gc-muted")
                with ui.column().classes("w-full gap-3"):
                    for key, (field_label, hint) in labels.TODO_AGENT_PROMPTS.items():
                        prompt_inputs[key] = (
                            ui.textarea(
                                label=field_label,
                                value=getattr(prefs, key),
                                on_change=lambda event, name=key: (
                                    ctx.engine().update_ui_preferences(**{name: event.value})
                                ),
                            )
                            .props(f'outlined dense rows=2 hint="{hint}"')
                            .classes("w-full")
                        )
            with ui.card().classes("gc-card p-4 w-full"):
                flow_prompt_defaults = {
                    "flow_prompt_sync": ui_defaults.FLOW_PROMPT_SYNC,
                    "flow_prompt_create": ui_defaults.FLOW_PROMPT_CREATE,
                    "flow_prompt_modify": ui_defaults.FLOW_PROMPT_MODIFY,
                }
                flow_prompt_inputs: dict[str, ui.textarea] = {}

                def reset_flow_prompts() -> None:
                    ctx.engine().update_ui_preferences(**flow_prompt_defaults)
                    for key, control in flow_prompt_inputs.items():
                        control.set_value(flow_prompt_defaults[key])
                    ui.notify("Project Flow Agent Prompts reset to defaults", type="positive")

                with ui.row().classes("w-full items-center justify-between gap-2"):
                    ui.label("Project Flow Agent Prompts").classes(
                        "text-base font-bold gc-heading"
                    )
                    action_button(
                        ActionKind.reset, reset_flow_prompts, label="Reset to defaults"
                    )
                ui.label(labels.FLOW_PROMPT_PLACEHOLDERS_HINT).classes("text-xs gc-muted")
                with ui.column().classes("w-full gap-3"):
                    for key, (field_label, hint) in labels.FLOW_AGENT_PROMPTS.items():
                        flow_prompt_inputs[key] = (
                            ui.textarea(
                                label=field_label,
                                value=getattr(prefs, key),
                                on_change=lambda event, name=key: (
                                    ctx.engine().update_ui_preferences(**{name: event.value})
                                ),
                            )
                            .props(f'outlined dense rows=2 hint="{hint}"')
                            .classes("w-full")
                        )
            config_box = ui.column().classes("w-full gap-2")
            shown = ShownParts()

            def refresh_config() -> None:
                config = ctx.engine().get_config().model_dump(mode="json")
                if not shown.changed("config", config):
                    return
                groups = {
                    "General & paths": (
                        "project_name",
                        "description",
                        "schema_version",
                        "docs_dir",
                        "formal_dir",
                        "manage_agents_md",
                    ),
                    "Verification & coverage": (
                        "complexity_limit",
                        "require_lean",
                        "require_sdd_schema",
                        "require_todo_traceability",
                        "required_coverage_paths",
                        "required_coverage_extensions",
                        "testing",
                    ),
                    "Governance": ("default_policy", "approval_modes", "exclusions"),
                    "Semantic search": ("embedding",),
                }
                config_box.clear()
                with config_box, ui.card().classes("gc-card p-4 w-full"):
                    ui.label("Project configuration").classes("text-base font-bold gc-heading")
                    ui.label("Current authoritative settings").classes("text-xs gc-muted")
                    for title, keys in groups.items():
                        with ui.expansion(title).classes("w-full gc-expansion"):
                            ui.json_editor(
                                {
                                    "content": {"json": {key: config[key] for key in keys}},
                                    "readOnly": True,
                                }
                            ).classes("w-full gc-scroll-pane-sm")
                    preview_heading("Exclusions", "/exclusions")

            refresh_config()
            live.on_change(refresh_config)
