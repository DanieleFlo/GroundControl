"""Skills pages (`/skills`, `/skills/{target}/{name}`): the agent skills of the project (S063)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import events, ui

from groundcontrol.config.conventions import ActionKind
from groundcontrol.dashboard.actions import action_button
from groundcontrol.dashboard.layout import app_shell, loading_page
from groundcontrol.dashboard.state import get_context
from groundcontrol.services.skill_import import (
    MAX_BYTES,
    MAX_FILES,
    SkillPackage,
    read_skill_upload,
)
from groundcontrol.services.skill_library import (
    MAX_DESCRIPTION,
    description_problem,
    instructions_problem,
    name_problem,
)
from groundcontrol.storage.repository import SKILL_FOLDERS

_ORIGIN_TONES = {
    "custom": "gc-badge-info",
    "bundled": "gc-badge-neutral",
    "modified": "gc-badge-warning",
}


def _url(row: dict) -> str:
    return f"/skills/{row['target']}/{row['folder']}"


def _file_size(size: int) -> str:
    return f"{size} B" if size < 1024 else f"{size / 1024:.1f} KB"


def _render_files(files: list[dict]) -> None:
    for file in files:
        with ui.element("div").classes("gc-skill-file text-xs"):
            ui.label(file["path"]).classes("font-mono gc-heading")
            note = " · can be executed" if file.get("executable") else ""
            ui.label(f"{_file_size(file['size'])}{note}").classes("gc-muted gc-tabular")


def _destination_select() -> ui.select:
    return ui.select(SKILL_FOLDERS, value="agents", label="Destination").props("outlined dense").classes("w-full")


class _SkillActions:
    """Buttons and dialogs that change skills."""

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
            operation(self.ctx.engine().skill_library)
        except (ValueError, OSError) as exc:
            ui.notify(str(exc), type="negative")
            self.refresh()
            return False
        ui.notify(message, type="positive")
        self.refresh()
        return True

    def button(self, kind: ActionKind, label: str, on_click: Callable[[], Any]) -> ui.button:
        return action_button(kind, lambda: on_click(), label=label, read_only=self.ctx.read_only)

    def _dialog(self, title: str, *, persistent: bool = False) -> tuple[ui.dialog, ui.card]:
        with self.dialogs, ui.dialog(value=True).props("persistent" if persistent else "") as dialog:
            dialog.on_value_change(lambda e: None if e.value else dialog.delete())
            with ui.card().classes("gc-card p-4 gc-skill-dialog") as card:
                ui.label(title).classes("text-base font-bold gc-heading")
        return dialog, card

    def _dialog_actions(self, dialog: ui.dialog, kind: ActionKind, label: str, apply: Callable[[], Any]) -> None:
        with ui.row().classes("w-full justify-end gap-2"):
            self.button(ActionKind.cancel, "Cancel", dialog.close)
            self.button(kind, label, apply)

    def open_create(self) -> None:
        dialog, card = self._dialog("New skill", persistent=True)
        with card:
            name = ui.input("Name", placeholder="release-notes", validation=name_problem)
            description = ui.textarea("Description", validation=description_problem).props(
                f"autogrow counter maxlength={MAX_DESCRIPTION}"
            )
            ui.label("Say what the skill does and when an agent should use it.").classes("text-xs gc-muted")
            instructions = ui.textarea("Instructions (Markdown)", validation=instructions_problem)
            controls = (name, description, instructions)
            for control in controls:
                control.props("outlined dense").classes("w-full")
            target = _destination_select()

            def save() -> None:
                if not all([control.validate() for control in controls]):
                    return
                values = (target.value, name.value, description.value, instructions.value)
                if self._apply(lambda library: library.create(*values), f"{name.value} created"):
                    ui.navigate.to(f"/skills/{target.value}/{name.value}")
                    dialog.close()

            self._dialog_actions(dialog, ActionKind.create, "Create", save)

    def open_edit(self, row: dict) -> None:
        dialog, card = self._dialog(f"Edit {row['folder']}", persistent=True)
        with card:
            if row["origin"] != "custom":
                ui.label(
                    "This is a bundled skill. The command spec skills sync --force replaces your changes, "
                    "unless you remove the managed-by line."
                ).classes("text-xs gc-muted")
            source = (
                ui.textarea("SKILL.md", value=row["source"])
                .props("outlined dense spellcheck=false")
                .classes("w-full gc-skill-source")
            )

            def save() -> None:
                if self._apply(
                    lambda library: library.edit(row["target"], row["folder"], row["digest"], source.value),
                    f"{row['folder']} saved",
                ):
                    dialog.close()

            self._dialog_actions(dialog, ActionKind.save, "Save", save)

    def _confirm(self, title: str, lines: list[str], kind: ActionKind, label: str, apply: Callable[[], Any]) -> None:
        dialog, card = self._dialog(title)

        def confirm() -> None:
            # Closing deletes the dialog, and with it the context that the operation reports to.
            apply()
            dialog.close()

        with card:
            for line in lines:
                ui.label(line).classes("text-sm gc-muted gc-skill-text")
            self._dialog_actions(dialog, kind, label, confirm)

    def confirm_delete(self, row: dict) -> None:
        def apply() -> None:
            if self._apply(
                lambda library: library.delete(row["target"], row["folder"], row["digest"]),
                f"{row['folder']} deleted",
            ):
                ui.navigate.to("/skills")

        count = len(row["files"])
        lines = [
            f"{SKILL_FOLDERS[row['target']]}/{row['folder']} and its {count} file{'s' if count != 1 else ''} "
            "are removed. This cannot be undone from the dashboard."
        ]
        if row["origin"] != "custom":
            lines.append("The command spec skills sync installs this bundled skill again.")
        self._confirm(f"Delete {row['folder']}?", lines, ActionKind.delete, "Delete", apply)

    def confirm_restore(self, row: dict) -> None:
        self._confirm(
            f"Restore {row['folder']}?",
            ["Your changes to SKILL.md are replaced by the bundled version. Other files stay as they are."],
            ActionKind.reset,
            "Restore",
            lambda: self._apply(
                lambda library: library.restore(row["target"], row["folder"], row["digest"]),
                f"{row['folder']} restored",
            ),
        )

    def open_install(self, name: str) -> None:
        dialog, card = self._dialog(f"Install {name}")
        with card:
            target = _destination_select()

            def install() -> None:
                if self._apply(
                    lambda library: library.install_bundled(target.value, name), f"{name} installed"
                ):
                    dialog.close()

            self._dialog_actions(dialog, ActionKind.create, "Install", install)

    def open_import(self) -> None:
        dialog, card = self._dialog("Import a skill", persistent=True)

        async def choose(event: events.UploadEventArguments) -> None:
            upload.reset()
            preview.clear()
            footer.set_visibility(True)
            try:
                package = read_skill_upload(event.file.name, await event.file.read())
            except ValueError as exc:
                with preview:
                    ui.label(str(exc)).classes("text-sm gc-text-danger gc-skill-text").props('role="alert"')
                return
            with preview:
                self._render_package(package, dialog)
            footer.set_visibility(False)

        def reject() -> None:
            ui.notify(f"Choose one .md or .zip file of at most {MAX_BYTES // 1024**2} MB", type="negative")

        with card:
            ui.label(
                f"Choose a SKILL.md, or a .zip with one skill: at most {MAX_BYTES // 1024**2} MB and {MAX_FILES} "
                "files. Import only from sources you trust, because agents follow these instructions."
            ).classes("text-sm gc-muted")
            upload = (
                ui.upload(
                    label="SKILL.md or .zip",
                    auto_upload=True,
                    max_file_size=MAX_BYTES,
                    on_upload=choose,
                    on_rejected=reject,
                )
                .props('accept=".md,.zip" flat bordered')
                .classes("w-full gc-skill-upload")
            )
            preview = ui.column().classes("w-full gap-2")
            with ui.row().classes("w-full justify-end") as footer:
                self.button(ActionKind.cancel, "Cancel", dialog.close)

    def _render_package(self, package: SkillPackage, dialog: ui.dialog) -> None:
        """Show what would be installed, and install it only on request."""
        ui.label(package.name).classes("font-semibold gc-heading")
        ui.label(package.description).classes("text-sm gc-heading gc-skill-text")
        with ui.expansion("Instructions").classes("w-full gc-expansion"):
            ui.label(package.instructions).classes("text-xs font-mono gc-heading gc-skill-text")
        files = package.listing()
        with ui.expansion(f"Files ({len(files)})", value=True).classes("w-full gc-expansion"):
            _render_files(files)
        target = _destination_select()

        def install() -> None:
            if self._apply(lambda library: library.add(target.value, package.files), f"{package.name} imported"):
                ui.navigate.to(f"/skills/{target.value}/{package.name}")
                dialog.close()

        self._dialog_actions(dialog, ActionKind.save, "Import skill", install)


def _render_meta(row: dict) -> None:
    """Show origin, path and problems in the same way in the list and in the detail."""
    with ui.element("div").classes("gc-skill-meta"):
        ui.badge(row["origin"].upper(), color=None).classes(
            f"text-[11px] font-semibold px-2 py-0.5 {_ORIGIN_TONES[row['origin']]}"
        )
        ui.label(row["path"]).classes("text-xs font-mono gc-muted gc-skill-text")
    if row["linked"]:
        ui.label("Reached through a link: change it in its original folder.").classes("text-xs gc-muted")
    for problem in row["problems"]:
        ui.label(problem).classes("text-xs gc-text-danger gc-skill-text")


def _render_empty(actions: _SkillActions) -> None:
    with ui.card().classes("gc-card p-6 w-full items-center"):
        ui.label("No skills installed yet").classes("font-semibold gc-heading")
        ui.label("A skill gives agents instructions for one kind of work, loaded only when needed.").classes(
            "text-sm gc-muted text-center"
        )
        with ui.row().classes("gap-2"):
            actions.button(ActionKind.create, "Create a skill", actions.open_create)
            actions.button(ActionKind.upload, "Import a skill", actions.open_import)


def _render_list(data: dict, query: str, actions: _SkillActions) -> None:
    if data["agents_outdated"]:
        with ui.element("div").classes("gc-card gc-skill-notice").props('role="status"'):
            ui.label("AGENTS.md does not list the current skills.").classes("text-sm gc-heading")
            ui.link("Regenerate it in Docs & Reports", "/docs").classes("gc-link text-sm")
    if not data["skills"]:
        _render_empty(actions)
    words = query.casefold().split()
    rows = [
        row
        for row in data["skills"]
        if all(word in f"{row['name']} {row['path']} {row['origin']} {row['description']}".casefold() for word in words)
    ]
    if data["skills"] and not rows:
        ui.label("No skill matches the filter.").classes("text-sm gc-muted")
    for row in rows:
        with ui.element("div").classes("gc-card gc-skill-row"):
            ui.link(row["name"], _url(row)).classes("gc-link gc-skill-title")
            ui.label(row["description"]).classes("text-sm gc-heading gc-skill-text")
            _render_meta(row)
    if data["missing"]:
        ui.label("Bundled skills not installed").classes("text-sm font-bold gc-heading mt-2")
    for item in data["missing"]:
        with ui.element("div").classes("gc-card gc-skill-row gc-skill-row-action"):
            with ui.element("div"):
                ui.label(item["name"]).classes("gc-heading gc-skill-title")
                ui.label(item["description"]).classes("text-xs gc-muted gc-skill-text")
            actions.button(ActionKind.create, "Install", lambda name=item["name"]: actions.open_install(name)).props(
                f'aria-label="Install {item["name"]}"'
            )


def _render_detail(row: dict, actions: _SkillActions) -> None:
    with ui.element("div").classes("gc-card gc-skill-row"):
        ui.label(row["name"]).classes("text-lg gc-heading gc-skill-title")
        ui.label(row["description"]).classes("text-sm gc-heading gc-skill-text")
        _render_meta(row)
        if not row["linked"]:
            with ui.element("div").classes("gc-skill-meta"):
                actions.button(ActionKind.edit, "Edit", lambda: actions.open_edit(row))
                if row["origin"] == "modified":
                    actions.button(ActionKind.reset, "Restore", lambda: actions.confirm_restore(row))
                actions.button(ActionKind.delete, "Delete", lambda: actions.confirm_delete(row))
    with ui.element("div").classes("gc-skill-detail"):
        with ui.card().classes("gc-card p-4 min-w-0"):
            ui.label("Instructions").classes("text-sm font-bold gc-heading")
            ui.markdown(row["instructions"], extras=["tables", "fenced-code-blocks"], sanitize=True).classes(
                "w-full gc-heading gc-skill-markdown"
            )
        with ui.card().classes("gc-card p-4 min-w-0"):
            ui.label("Files").classes("text-sm font-bold gc-heading")
            _render_files(row["files"])


def _load(engine: Any, target: str, name: str) -> dict | None:
    """Return the data of the list, of one skill, or None when it does not exist."""
    library = engine.skill_library
    if not name:
        return {
            "skills": library.list_skills(),
            "missing": library.missing_bundled(),
            "agents_outdated": engine.wiki.agents_skills_outdated(),
        }
    try:
        return library.show(target, name)
    except ValueError:
        return None


def register_skills_pages() -> None:
    """Register the skill list and detail."""

    @ui.page("/skills")
    @ui.page("/skills/{target}/{name}")
    @loading_page
    def skills_page(target: str = "", name: str = "") -> None:
        ctx = get_context()
        shown: dict[str, Any] = {}
        search: ui.input | None = None

        def refresh() -> None:
            query = (search.value or "") if search else ""
            state = (_load(ctx.engine(), target, name), query)
            if shown.get("state") == state:
                return
            shown["state"] = state
            data = state[0]
            content.clear()
            with content:
                if data is None:
                    ui.label(f"Skill {name} was not found in {target}.").classes("gc-muted")
                elif name:
                    _render_detail(data, actions)
                else:
                    _render_list(data, query, actions)

        with app_shell("/skills", "Skills") as live:
            with ui.row().classes("items-center justify-between w-full gap-2"):
                with ui.column().classes("gap-0"):
                    ui.label("Skills").classes("text-2xl font-bold gc-heading")
                    ui.label("Instructions that agents load for one kind of work.").classes("text-xs gc-muted")
                    if name:
                        ui.link("← All skills", "/skills").classes("gc-link text-xs")
                actions = _SkillActions(refresh, ui.element("div"))
                with ui.row().classes("gap-2"):
                    actions.button(ActionKind.upload, "Import skill", actions.open_import)
                    actions.button(ActionKind.create, "New skill", actions.open_create)
            if not name:
                search = (
                    ui.input("Filter skills", on_change=refresh)
                    .props("outlined dense clearable debounce=200")
                    .classes("w-full gc-skill-filter")
                )
            content = ui.column().classes("w-full gap-3")
            refresh()
            live.on_change(refresh)
