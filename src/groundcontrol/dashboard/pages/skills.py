"""Skills pages (`/skills`, `/skills/{target}/{name}`): the agent skills of the project (S063)."""

from __future__ import annotations

import re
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


# The Markdown renderer knows only backtick fences.
_TILDE_FENCE = re.compile(r"^( {0,3})(~{3,})", re.MULTILINE)
_INLINE_CODE = re.compile(r"`([^`]+)`")

# A plain click selects in place; with a modifier key, or while disconnected, the link opens as usual.
_SELECT_JS = (
    "(e) => { if (e.ctrlKey || e.metaKey || e.shiftKey || !window.socket?.connected) return; "
    "e.preventDefault(); emit(); }"
)

# Only the list scrolls, so that the page itself stays where it is.
_REVEAL_JS = """
const list = document.querySelector(".gc-skill-items");
const item = list?.querySelector("[aria-current]");
if (item) {
  const outer = list.getBoundingClientRect(), inner = item.getBoundingClientRect();
  if (inner.top < outer.top || inner.bottom > outer.bottom) list.scrollTop += inner.top - outer.top - 8;
}
"""

_DROP_ZONE = """
<q-btn flat no-caps class="gc-skill-drop" icon="upload_file" @click="props.pickFiles">
  <span>Choose a SKILL.md or .zip, or drop it here</span>
  <q-uploader-add-trigger />
</q-btn>
"""


def _url(target: str, name: str) -> str:
    return f"/skills/{target}/{name}"


def _file_size(size: int) -> str:
    return f"{size} B" if size < 1024 else f"{size / 1024:.1f} KB"


def _render_files(files: list[dict]) -> None:
    for file in files:
        with ui.element("div").classes("gc-skill-file text-xs"):
            ui.label(file["path"]).classes("font-mono gc-heading")
            note = " · can be executed" if file.get("executable") else ""
            ui.label(f"{_file_size(file['size'])}{note}").classes("gc-muted gc-tabular")


def _render_description(text: str) -> None:
    """Show a description as plain text, with its `inline code` in a code style."""
    with ui.element("p").classes("text-sm gc-skill-description"):
        for index, part in enumerate(_INLINE_CODE.split(text)):
            if part:
                ui.label(part).classes("gc-skill-code" if index % 2 else "")


def _destination_select() -> ui.select:
    return ui.select(SKILL_FOLDERS, value="agents", label="Destination").props("outlined dense").classes("w-full")


class _SkillActions:
    """Buttons and dialogs that change skills."""

    def __init__(
        self, refresh: Callable[[], None], select: Callable[[str, str], None], dialogs: ui.element
    ) -> None:
        self.ctx = get_context()
        self.refresh = refresh
        self.select = select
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
            name = ui.input("Name", validation=name_problem).props(
                'autofocus hint="Lowercase letters, digits and hyphens, such as release-notes"'
            )
            description = ui.textarea("Description", validation=description_problem).props(
                f"autogrow counter maxlength={MAX_DESCRIPTION} "
                'hint="Say what the skill does and when an agent should use it"'
            )
            instructions = ui.textarea("Instructions (Markdown)", validation=instructions_problem).props(
                'hint="The steps and rules that the agent follows"'
            )
            controls = (name, description, instructions)
            for control in controls:
                control.props("outlined dense").classes("w-full")
            target = _destination_select()

            def save() -> None:
                if not all([control.validate() for control in controls]):
                    return
                values = (target.value, name.value, description.value, instructions.value)
                if self._apply(lambda library: library.create(*values), f"{name.value} created"):
                    self.select(target.value, name.value)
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
                self.select("", "")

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
                    self.select(target.value, name)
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
                f"A .zip holds one skill, with at most {MAX_FILES} files and {MAX_BYTES // 1024**2} MB. "
                "Import only from sources you trust, because agents follow these instructions."
            ).classes("text-sm gc-muted")
            upload = (
                ui.upload(
                    auto_upload=True,
                    max_file_size=MAX_BYTES,
                    on_upload=choose,
                    on_rejected=reject,
                )
                .props('accept=".md,.zip" flat bordered')
                .classes("w-full gc-skill-upload")
            )
            upload.add_slot("header", _DROP_ZONE)
            preview = ui.column().classes("w-full gap-2")
            with ui.row().classes("w-full justify-end") as footer:
                self.button(ActionKind.cancel, "Cancel", dialog.close)

    def _render_package(self, package: SkillPackage, dialog: ui.dialog) -> None:
        """Show what would be installed, and install it only on request."""
        ui.label(package.name).classes("font-semibold gc-heading")
        _render_description(package.description)
        with ui.expansion("Instructions").classes("w-full gc-expansion"):
            ui.label(package.instructions).classes("text-xs font-mono gc-heading gc-skill-text")
        files = package.listing()
        with ui.expansion(f"Files ({len(files)})", value=True).classes("w-full gc-expansion"):
            _render_files(files)
        target = _destination_select()

        def install() -> None:
            if self._apply(lambda library: library.add(target.value, package.files), f"{package.name} imported"):
                self.select(target.value, package.name)
                dialog.close()

        self._dialog_actions(dialog, ActionKind.save, "Import skill", install)


def _origin_badge(row: dict) -> None:
    ui.badge(row["origin"].upper(), color=None).classes(
        f"text-[11px] font-semibold px-2 py-0.5 {_ORIGIN_TONES[row['origin']]}"
    )


def _render_problems(row: dict) -> None:
    for problem in row["problems"]:
        ui.label(problem).classes("text-xs gc-text-danger gc-skill-text")


def _matches(row: dict, query: str) -> bool:
    text = f"{row['name']} {row['path']} {row['origin']} {row['description']}".casefold()
    return all(word in text for word in query.casefold().split())


def _render_empty(actions: _SkillActions) -> None:
    with ui.card().classes("gc-card p-6 w-full items-center"):
        ui.label("No skills installed yet").classes("font-semibold gc-heading")
        ui.label("A skill gives agents instructions for one kind of work, loaded only when needed.").classes(
            "text-sm gc-muted text-center"
        )
        with ui.row().classes("gap-2 justify-center"):
            actions.button(ActionKind.create, "Create a skill", actions.open_create)
            actions.button(ActionKind.upload, "Import a skill", actions.open_import)


def _render_notice() -> ui.element:
    with ui.element("div").classes("gc-card gc-skill-notice").props('role="status"') as notice:
        ui.label("AGENTS.md does not list the current skills.").classes("text-sm gc-heading")
        ui.link("Regenerate it in Docs & Reports", "/docs").classes("gc-link text-sm")
    return notice


def _render_item(row: dict, actions: _SkillActions) -> ui.link:
    target, folder = row["target"], row["folder"]
    link = ui.link(target=_url(target, folder)).classes("gc-skill-item")
    link.on("click", lambda: actions.select(target, folder), js_handler=_SELECT_JS)
    with link:
        with ui.element("div").classes("gc-skill-item-head"):
            ui.label(row["name"]).classes("text-sm gc-skill-title")
            _origin_badge(row)
        ui.label(row["description"].replace("`", "")).classes("text-xs gc-muted gc-skill-summary")
        _render_problems(row)
    return link


def _render_list(data: dict, query: str, actions: _SkillActions) -> dict[tuple[str, str], ui.link]:
    """Show the skills that match, and return the link of each one."""
    links: dict[tuple[str, str], ui.link] = {}
    rows = [row for row in data["skills"] if _matches(row, query)]
    if data["skills"] and not rows:
        ui.label("No skill matches the filter.").classes("text-sm gc-muted")
    for target, folder in SKILL_FOLDERS.items():
        group = [row for row in rows if row["target"] == target]
        if group:
            ui.label(f"{folder} ({len(group)})").classes("text-xs font-mono gc-muted")
        for row in group:
            links[target, row["folder"]] = _render_item(row, actions)
    if data["missing"]:
        ui.label("Bundled skills not installed").classes("text-xs font-bold gc-muted mt-2")
    for item in data["missing"]:
        with ui.element("div").classes("gc-card gc-skill-missing"):
            with ui.element("div"):
                ui.label(item["name"]).classes("text-sm gc-heading gc-skill-title")
                ui.label(item["description"].replace("`", "")).classes("text-xs gc-muted gc-skill-summary")
            actions.button(ActionKind.add, "Install", lambda name=item["name"]: actions.open_install(name)).props(
                f'aria-label="Install {item["name"]}"'
            )
    return links


def _render_detail(row: dict, actions: _SkillActions) -> None:
    with ui.element("div").classes("gc-card gc-skill-panel"):
        with ui.element("div").classes("gc-skill-panel-head"):
            with ui.element("div").classes("gc-skill-meta"):
                ui.label(row["name"]).classes("text-lg gc-heading gc-skill-title").props('role="heading" aria-level="2"')
                _origin_badge(row)
            if not row["linked"]:
                with ui.element("div").classes("gc-skill-meta"):
                    actions.button(ActionKind.edit, "Edit", lambda: actions.open_edit(row))
                    if row["origin"] == "modified":
                        actions.button(ActionKind.reset, "Restore", lambda: actions.confirm_restore(row))
                    actions.button(ActionKind.delete, "Delete", lambda: actions.confirm_delete(row))
        _render_description(row["description"])
        ui.label(row["path"]).classes("text-xs font-mono gc-muted gc-skill-text")
        if row["linked"]:
            ui.label("Reached through a link: change it in its original folder.").classes("text-xs gc-muted")
        _render_problems(row)
        if len(row["files"]) > 1:
            with ui.expansion(f"Files ({len(row['files'])})").classes("w-full gc-expansion"):
                _render_files(row["files"])
    with ui.element("div").classes("gc-card gc-skill-panel"):
        instructions = _TILDE_FENCE.sub(lambda match: match[1] + "`" * len(match[2]), row["instructions"])
        ui.markdown(instructions, extras=["tables", "fenced-code-blocks"], sanitize=True).classes(
            "w-full gc-skill-markdown"
        )


def _load_skill(library: Any, target: str, name: str) -> dict | None:
    try:
        return library.show(target, name)
    except ValueError:
        return None


class _SkillBrowser:
    """The list beside the selected skill. Without a selection, a wide screen previews the first one."""

    def __init__(self, target: str, name: str) -> None:
        self.ctx = get_context()
        self.selected = (target, name)
        self.shown: dict[str, Any] = {}

    def build(self) -> None:
        self.actions = _SkillActions(self.refresh, self.select, ui.element("div").classes("hidden"))
        with ui.row().classes("items-center justify-between w-full gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Skills").classes("text-2xl font-bold gc-heading")
                ui.label("Instructions that agents load for one kind of work.").classes("text-xs gc-muted")
            with ui.row().classes("gap-2"):
                self.actions.button(ActionKind.upload, "Import skill", self.actions.open_import)
                self.actions.button(ActionKind.create, "New skill", self.actions.open_create)
        self.notice = _render_notice()
        with ui.element("div").classes("gc-skill-split") as self.split:
            with ui.element("div").classes("gc-skill-side"):
                self.search = (
                    ui.input("Filter skills", on_change=self.refresh)
                    .props("outlined dense clearable debounce=200")
                    .classes("w-full")
                )
                self.items = ui.element("div").classes("gc-skill-items")
            with ui.element("div").classes("gc-skill-view"):
                ui.link("← All skills", "/skills").classes("gc-link text-sm gc-skill-back").on(
                    "click", lambda: self.select("", ""), js_handler=_SELECT_JS
                )
                self.detail = ui.element("div").classes("gc-skill-detail")
        # The address changes without a page load, so Back and Forward load the page of their address.
        ui.run_javascript("window.addEventListener('popstate', () => location.reload())")
        self.refresh()

    def select(self, target: str, name: str) -> None:
        """Show one skill, or only the list when the name is empty, and give it its own address."""
        self.selected = (target, name)
        ui.navigate.history.push(_url(target, name) if name else "/skills")
        ui.run_javascript("window.scrollTo(0, 0)")
        self.refresh()

    def _changed(self, part: str, state: object) -> bool:
        """Tell whether a part of the page shows other data, so that an unchanged part is left alone."""
        if part in self.shown and self.shown[part] == state:
            return False
        self.shown[part] = state
        return True

    def refresh(self) -> None:
        engine = self.ctx.engine()
        skills = sorted(engine.skill_library.list_skills(), key=lambda row: list(SKILL_FOLDERS).index(row["target"]))
        data = {"skills": skills, "missing": engine.skill_library.missing_bundled()}
        query = self.search.value or ""
        preview = next(((r["target"], r["folder"]) for r in skills if _matches(r, query)), ("", ""))
        chosen = bool(self.selected[1])
        target, name = self.selected if chosen else preview
        if chosen or not skills:
            self.split.classes("gc-skill-open")
        else:
            self.split.classes(remove="gc-skill-open")
        outdated = engine.wiki.agents_skills_outdated()
        self.notice.set_visibility(outdated)
        if self._changed("items", (data, query)):
            self.items.clear()
            with self.items:
                self.links = _render_list(data, query, self.actions)
        self._mark(target, name)
        row = _load_skill(engine.skill_library, target, name) if name else None
        if self._changed("detail", (row, name, bool(skills))):
            self.detail.clear()
            with self.detail:
                self._render_view(row, name, bool(skills))

    def _mark(self, target: str, name: str) -> None:
        """Mark the shown skill without rendering the list again, which would lose its scroll position."""
        for key, link in self.links.items():
            if key == (target, name):
                link.props('aria-current="page"')
            else:
                link.props(remove="aria-current")
        ui.run_javascript(_REVEAL_JS)

    def _render_view(self, row: dict | None, name: str, installed: bool) -> None:
        if row:
            _render_detail(row, self.actions)
        elif name:
            ui.label(f"Skill {name} was not found in {self.selected[0]}.").classes("gc-muted gc-skill-gone")
        elif not installed:
            _render_empty(self.actions)


def register_skills_pages() -> None:
    """Register the skill list and detail."""

    @ui.page("/skills")
    @ui.page("/skills/{target}/{name}")
    @loading_page
    def skills_page(target: str = "", name: str = "") -> None:
        with app_shell("/skills", "Skills") as live:
            browser = _SkillBrowser(target, name)
            browser.build()
            live.on_change(browser.refresh)
