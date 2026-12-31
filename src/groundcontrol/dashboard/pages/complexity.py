"""Code Complexity page: folder statistics, the file tree and the editable limit (S067)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import PurePosixPath

from nicegui import ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.config.project.defaults import COMPLEXITY_LIMIT
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import app_shell, loaded_data, loading_page, reload_with
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.complexity import files_above, limit_problem

# Statistic of a folder -> column heading, in display order.
_COLUMNS = {
    "measured": "Files",
    "mean": "Mean",
    "deviation": "Std dev",
    "median": "Median",
    "minimum": "Min",
    "maximum": "Max",
}
_BY_NAME = "name"
_ORDERS = {
    "maximum": "Highest maximum",
    "mean": "Highest mean",
    "median": "Highest median",
    "deviation": "Highest std dev",
    "minimum": "Highest minimum",
    "measured": "Most files",
    _BY_NAME: "Name",
}


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _file_tree(files: list[dict]) -> dict:
    """Nest files by folder. A folder that contains only one folder is joined with it."""
    root = {"path": "", "folders": {}, "files": []}
    for file in files:
        branch = root
        for folder in reversed(PurePosixPath(file["path"]).parents[:-1]):
            branch = branch["folders"].setdefault(
                folder.name, {"path": str(folder), "folders": {}, "files": []}
            )
        branch["files"].append(file)
    return _joined(root)


def _joined(tree: dict) -> dict:
    folders = {}
    for name, child in tree["folders"].items():
        while len(child["folders"]) == 1 and not child["files"]:
            ((inner, child),) = child["folders"].items()
            name = f"{name}/{inner}"
        folders[name] = _joined(child)
    return {**tree, "folders": folders}


def _matching(tree: dict, matches: Callable[[dict], bool]) -> dict:
    """Keep the files that match and the folders that lead to them, under their usual names."""
    folders = {name: _matching(child, matches) for name, child in tree["folders"].items()}
    return {
        **tree,
        "folders": {name: child for name, child in folders.items() if child["folders"] or child["files"]},
        "files": [file for file in tree["files"] if matches(file)],
    }


def _folder_paths(tree: dict) -> list[str]:
    children = tree["folders"].values()
    return [child["path"] for child in children] + [
        path for child in children for path in _folder_paths(child)
    ]


def _render_limit_facts(report: dict) -> None:
    exceeded, maximum = report["exceeded"], report["maximum"]
    with ui.element("div").classes("gc-cx-limit-value"):
        ui.label("Complexity limit").classes("text-xs font-semibold uppercase gc-muted")
        ui.label(str(report["limit"])).classes("text-2xl font-bold gc-heading gc-tabular")
    with ui.element("div").classes("gc-cx-limit-facts"):
        above = f"{_count(exceeded, 'file')} above the limit"
        ui.label(above).classes(
            "text-sm font-semibold " + ("gc-text-danger" if exceeded else "gc-heading")
        )
        if maximum is not None:
            share = f"{maximum / report['limit']:.0%} of the limit"
            ui.label(f"Highest score {maximum:.2f}, {share}").classes("text-sm gc-heading")
        ui.label("Score = statements / 20 + cyclomatic complexity / 6 + 3 × specifications").classes(
            "text-xs gc-muted"
        )


class _ComplexityBrowser:
    """The limit, the controls and the tree. Folders are filled when they are first opened."""

    def __init__(self, report: dict) -> None:
        self.ctx = get_context()
        self.report = report
        self.refresh = reload_with(_load_complexity, self.update)
        # Folders that the user sees open. The first files that arrive open the top level.
        self.open: set[str] | None = None

    # --- Layout ---

    def build(self) -> None:
        # The dialog lives outside the refreshed content, so a live change never closes it.
        self.dialogs = ui.element("div").classes("hidden")
        with ui.column().classes("gap-0"):
            ui.label("Code Complexity").classes("text-2xl font-bold gc-heading")
            ui.label(
                "Each folder summarizes all files inside it, at any depth. Open it to see them."
            ).classes("text-xs gc-muted")
        with ui.element("div").classes("gc-card gc-cx-limit"):
            self.facts = ui.element("div").classes("gc-cx-limit-text")
            action_button(
                ActionKind.edit, self.open_limit, label="Change limit", read_only=self.ctx.read_only
            )
        with ui.element("div").classes("gc-cx-tools"):
            self.search = (
                ui.input("Filter by path", on_change=self.render_tree)
                .props("outlined dense clearable debounce=200")
                .classes("gc-cx-search")
            )
            self.order = (
                ui.select(_ORDERS, value="maximum", label="Order", on_change=self.render_tree)
                .props("outlined dense")
                .classes("gc-cx-order")
            )
            self.only_above = ui.switch("Only above the limit", on_change=self.render_tree)
            with ui.element("div").classes("gc-cx-folding"):
                action_button(ActionKind.expand, lambda: self.fold(closed=False))
                action_button(ActionKind.collapse, lambda: self.fold(closed=True))
        self.tree = ui.element("div").classes("gc-card gc-cx-tree")
        self.show(self.report)

    def update(self, report: dict) -> None:
        if report != self.report:
            self.show(report)

    def show(self, report: dict) -> None:
        self.report = report
        self.files = _file_tree(report["files"])
        if self.open is None and report["files"]:
            self.open = {child["path"] for child in self.files["folders"].values()}
        self.facts.clear()
        with self.facts:
            _render_limit_facts(report)
        self.render_tree()

    # --- Tree ---

    @property
    def filtering(self) -> bool:
        return bool(self.search.value or self.only_above.value)

    def _matches(self, file: dict) -> bool:
        words = (self.search.value or "").casefold().split()
        return all(word in file["path"].casefold() for word in words) and (
            not self.only_above.value or file["status"] == "exceeded"
        )

    def fold(self, *, closed: bool) -> None:
        self.open = set() if closed else set(_folder_paths(self.files))
        self.render_tree()

    def render_tree(self) -> None:
        tree = _matching(self.files, self._matches)
        self.tree.clear()
        with self.tree:
            if not self.report["files"]:
                ui.label("No source files to measure.").classes("gc-muted gc-cx-empty")
            elif not tree["folders"] and not tree["files"]:
                ui.label("No file matches the filter.").classes("gc-muted gc-cx-empty")
            else:
                self._render_header()
                if len(tree["folders"]) + len(tree["files"]) > 1 and not self.filtering:
                    with ui.element("div").classes("gc-cx-row gc-cx-total"):
                        self._render_folder_cells("All files", ".", icon="functions")
                self._render_branch(tree, 0)

    def _render_header(self) -> None:
        # Every value repeats its heading for screen readers and for narrow screens.
        with ui.element("div").classes("gc-cx-row gc-cx-header").props('aria-hidden="true"'):
            ui.label("Folder or file")
            with ui.element("div").classes("gc-cx-axis"):
                ui.label("0")
                ui.label("min · median · max")
                ui.label(f"{self._scale():g}")
            for heading in _COLUMNS.values():
                ui.label(heading).classes("gc-cx-number")

    def _scale(self) -> float:
        return max(self.report["limit"], self.report["maximum"] or 0)

    def _folder_order(self, item: tuple[str, dict]) -> tuple:
        name, child = item
        if self.order.value == _BY_NAME:
            return (0, name.casefold())
        value = self.report["folders"][child["path"]][self.order.value]
        return (-value if value is not None else 1, name.casefold())

    def _file_order(self, file: dict) -> tuple:
        ranked = self.order.value != _BY_NAME and file["score"] is not None
        unmeasured = self.order.value != _BY_NAME and file["score"] is None
        return (unmeasured, -file["score"] if ranked else 0, file["path"].casefold())

    def _render_branch(self, tree: dict, depth: int) -> None:
        for name, child in sorted(tree["folders"].items(), key=self._folder_order):
            self._render_folder(name, child, depth)
        for file in sorted(tree["files"], key=self._file_order):
            self._render_file(file, depth)

    def _render_folder(self, name: str, tree: dict, depth: int) -> None:
        path = tree["path"]
        opened = self.filtering or path in self.open
        with ui.element("details").classes("gc-cx-folder") as folder:
            if opened:
                folder.props("open")
            with (
                ui.element("summary")
                .classes("gc-cx-row gc-cx-summary")
                .style(f"--gc-cx-depth: {depth}")
            ):
                self._render_folder_cells(name, path, icon="folder")
            body = ui.element("div")

        def fill() -> None:
            with body:
                self._render_branch(tree, depth + 1)

        def toggled(is_open: bool) -> None:
            if not self.filtering:
                (self.open.add if is_open else self.open.discard)(path)
            if is_open and not body.default_slot.children:
                fill()

        if opened:
            fill()
        folder.on(
            "toggle", lambda event: toggled(event.args), js_handler="(e) => emit(e.target.open)"
        )

    def _render_folder_cells(self, name: str, path: str, *, icon: str) -> None:
        stats = self.report["folders"][path]
        with ui.element("div").classes("gc-cx-name"):
            ui.icon(icon, size="18px").props('aria-hidden="true"')
            ui.label(name).classes("font-semibold gc-heading")
            if stats["exceeded"]:
                ui.badge(f"{stats['exceeded']} above limit", color=None).classes("gc-badge-negative")
            if stats["unmeasured"]:
                ui.badge(f"{stats['unmeasured']} not measured", color=None).classes("gc-badge-neutral")
        self._render_bar(stats["minimum"], stats["maximum"], stats["median"])
        for key, heading in _COLUMNS.items():
            value = stats[key]
            text = "–" if value is None else str(value) if key == "measured" else f"{value:.2f}"
            with ui.element("div").classes("gc-cx-stat gc-cx-number"):
                ui.label(heading).classes("gc-cx-heading gc-muted")
                ui.label(text).classes(
                    "gc-text-danger font-semibold"
                    if key == "maximum" and stats["exceeded"]
                    else "gc-heading"
                )

    def _render_bar(self, low: float | None, high: float | None, middle: float | None = None) -> None:
        """Draw a range from `low` to `high`, with an optional mark, on a scale that starts at 0."""
        bar = ui.element("div").classes("gc-cx-bar").props('aria-hidden="true"')
        if low is None or high is None:
            return
        scale = self._scale()
        exceeded = high > self.report["limit"]
        with bar:
            ui.element("div").classes("gc-cx-range" + (" gc-cx-range-above" if exceeded else "")).style(
                f"inset-inline: {low / scale:.2%} {1 - high / scale:.2%}"
            )
            if middle is not None:
                ui.element("div").classes("gc-cx-mark").style(
                    f"inset-inline-start: {middle / scale:.2%}"
                )
            if scale > self.report["limit"]:
                ui.element("div").classes("gc-cx-limit-mark").style(
                    f"inset-inline-start: {self.report['limit'] / scale:.2%}"
                )

    def _render_file(self, file: dict, depth: int) -> None:
        path, score = file["path"], file["score"]
        with ui.element("div").classes("gc-cx-row gc-cx-file").style(f"--gc-cx-depth: {depth}"):
            with ui.element("div").classes("gc-cx-name"):
                ui.label(PurePosixPath(path).name).classes("gc-heading")
                action_button(
                    ActionKind.copy,
                    lambda: (ui.clipboard.write(path), ui.notify("Relative path copied")),
                    label=f"Copy relative path {path}",
                    icon_only=True,
                )
            self._render_bar(None if score is None else 0, score)
            with ui.element("div").classes("gc-cx-metrics"):
                if score is None:
                    ui.label(file["status"]).classes("text-xs gc-muted")
                    return
                ui.label(
                    f"{_count(file['logical_lines'], 'statement')} · "
                    f"{file['cyclomatic_complexity']} cyclomatic · "
                    f"{_count(file['distinct_specifications'], 'spec')}"
                ).classes("text-xs gc-muted")
                ui.label(f"{score:.2f} / {file['limit']}").classes(
                    "font-semibold gc-tabular gc-cx-score "
                    + ("gc-text-danger" if file["status"] == "exceeded" else "gc-heading")
                )

    # --- Limit ---

    def open_limit(self) -> None:
        with self.dialogs, ui.dialog(value=True) as dialog, ui.card().classes("gc-card p-4 gc-cx-dialog"):
            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
            ui.label("Change the complexity limit").classes("text-base font-bold gc-heading")
            field = (
                ui.number(
                    "Complexity limit",
                    value=self.report["limit"],
                    min=1,
                    step=1,
                    validation=limit_problem,
                    on_change=lambda: preview(),
                )
                .props(f'autofocus outlined dense hint="A whole number. The default is {COMPLEXITY_LIMIT}"')
                .classes("w-full")
            )
            effect = ui.label().classes("text-sm font-semibold").props('role="status"')
            ui.label(
                "spec run fails while a file is above the limit, and it is needed again after a change. "
                "Audit reminders use the new limit for later changes and keep the points already counted."
            ).classes("text-xs gc-muted")

            def preview() -> None:
                valid = limit_problem(field.value) is None
                effect.set_visibility(valid)
                if valid:
                    above = files_above(self.report["files"], int(field.value))
                    effect.set_text(f"{_count(above, 'file')} would be above this limit")
                    effect.classes(
                        add="gc-text-danger" if above else "gc-heading",
                        remove="gc-heading" if above else "gc-text-danger",
                    )

            async def save() -> None:
                if not field.validate():
                    return
                limit = self.ctx.engine().set_complexity_limit(field.value)
                ui.notify(f"Complexity limit is now {limit}. Run spec run to verify again.", type="positive")
                dialog.close()
                await self.refresh()

            field.on("keydown.enter", save)
            with ui.row().classes("w-full justify-end gap-2"):
                action_button(ActionKind.cancel, dialog.close)
                action_button(ActionKind.save, save, read_only=self.ctx.read_only)
            preview()


def _load_complexity() -> dict:
    return get_context().reports.get("complexity")


def register_complexity_page() -> None:
    @ui.page("/complexity")
    @loading_page(load=_load_complexity)
    def complexity_page() -> None:
        with app_shell("/complexity", "Code Complexity") as live:
            browser = _ComplexityBrowser(loaded_data())
            browser.build()
            live.on_change(browser.refresh)
