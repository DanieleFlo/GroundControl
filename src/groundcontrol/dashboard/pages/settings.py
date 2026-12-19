"""Local dashboard preferences and current project configuration."""

from nicegui import ui

from groundcontrol.config.locales import preferences as labels
from groundcontrol.config.ui import preferences as defaults
from groundcontrol.dashboard.layout import app_shell, loading_page, preview_heading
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
                    "diff_mode": ("Diff mode", labels.DIFF_MODES),
                    "search_mode": ("Search mode", labels.SEARCH_MODES),
                    "graph_layout": ("Graph layout", labels.GRAPH_LAYOUTS),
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
                    ui.select(
                        list(range(defaults.GRAPH_MIN_DEPTH, defaults.GRAPH_MAX_DEPTH + 1)),
                        label="Graph depth",
                        value=prefs.graph_depth,
                        on_change=lambda e: ctx.engine().update_ui_preferences(graph_depth=e.value),
                    ).classes("w-full")
                    ui.switch(
                        "Show unchanged diff lines",
                        value=prefs.diff_show_unchanged,
                        on_change=lambda e: ctx.engine().update_ui_preferences(
                            diff_show_unchanged=e.value
                        ),
                    )
            config_box = ui.column().classes("w-full gap-2")

            def refresh_config() -> None:
                config = ctx.engine().get_config().model_dump(mode="json")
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
