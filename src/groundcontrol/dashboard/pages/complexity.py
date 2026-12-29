"""Browse exact verification complexity metrics by project-relative source path."""

from pathlib import PurePosixPath

from nicegui import run, ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import app_shell, loading_page
from groundcontrol.dashboard.state import get_context


def _file_tree(files: list[dict]) -> dict:
    root = {"folders": {}, "files": []}
    for file in files:
        parts = PurePosixPath(file["path"]).parts
        branch = root
        for folder in parts[:-1]:
            branch = branch["folders"].setdefault(folder, {"folders": {}, "files": []})
        branch["files"].append(file)
    return root


def _render_tree(tree: dict, expanded: dict[str, bool], prefix: str = "") -> None:
    for name, child in tree["folders"].items():
        path = f"{prefix}/{name}" if prefix else name
        with ui.expansion(
            name,
            icon="folder",
            value=expanded.get(path, not prefix),
            on_value_change=lambda e, key=path: expanded.__setitem__(key, e.value),
        ).classes("w-full gc-expansion"):
            _render_tree(child, expanded, path)
    for child in tree["files"]:
        path = child["path"]
        with ui.row().classes("w-full items-center justify-between gc-row-divider py-2 gap-2"):
            with ui.column().classes("flex-1 min-w-0 gap-0"):
                ui.label(PurePosixPath(path).name).classes("font-medium gc-heading break-all")
                ui.label(child["status"]).classes("text-xs gc-muted break-all")
                if child["score"] is not None:
                    ui.label(
                        f"{child['logical_lines']} statements · {child['distinct_specifications']} specs · {child['cyclomatic_complexity']} cyclomatic"
                    ).classes("text-xs gc-muted")
            score = (
                "Unavailable"
                if child["score"] is None
                else f"{child['score']:.2f} / {child['limit']}"
            )
            ui.label(score).classes(
                "font-mono font-semibold gc-tabular "
                + ("gc-text-danger" if child["status"] == "exceeded" else "gc-heading")
            )
            action_button(
                ActionKind.copy,
                lambda _, value=path: (
                    ui.clipboard.write(value),
                    ui.notify("Relative path copied"),
                ),
                label=f"Copy relative path {path}",
                icon_only=True,
            )


def register_complexity_page() -> None:
    @ui.page("/complexity")
    @loading_page
    def complexity_page() -> None:
        ctx = get_context()
        client = ui.context.client
        expanded: dict[str, bool] = {}
        with app_shell("/complexity", "Code Complexity") as live:
            ui.label("Code Complexity").classes("text-2xl font-bold gc-heading")
            summary = ui.label("").classes("gc-muted text-sm")
            with ui.card().classes("gc-card p-4 w-full"):
                panel = ui.column().classes("gc-master-pane w-full gap-1")

            def render(report: dict) -> None:
                summary.set_text(
                    f"Threshold: {report['limit']} · {report['exceeded']} files above threshold"
                )
                panel.clear()
                with panel:
                    if report["files"]:
                        _render_tree(_file_tree(report["files"]), expanded)
                    else:
                        ui.label("No source files to measure.").classes("gc-muted")

            async def refresh() -> None:
                report = await run.io_bound(ctx.engine().complexity_report)
                if not client.is_deleted:
                    render(report)

            render(ui.context.client.storage.pop("gc_complexity"))
            live.on_change(refresh)
