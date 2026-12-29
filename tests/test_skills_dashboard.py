"""S063: Skills pages, dialogs, import and read-only mode."""

import asyncio
import io
import zipfile

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from nicegui.testing.user_interaction import UserInteraction

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.skill_library import compose_skill

BUNDLED = "groundcontrol-todos"


class Upload:
    """The part of a NiceGUI file upload that the page uses."""

    def __init__(self, name, data):
        self.name, self.data = name, data

    async def read(self):
        return self.data


class UploadEvent:
    def __init__(self, name, data):
        self.file = Upload(name, data)


@pytest.fixture
def engine(tmp_path):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Skills UI", write_docs=False, write_skills=False)
    return eng


def _browse(engine, scenario, *, read_only=False):
    async def run():
        async with user_simulation() as user:
            configure_context(engine.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await scenario(user)

    asyncio.run(run())


def _tick(user):
    with user.client:
        for timer in list(user.find(ui.timer).elements):
            timer.callback()


def _newest(user, kind, matches):
    return max((e for e in user.client.elements.values() if isinstance(e, kind) and matches(e)), key=lambda e: e.id)


def _set(user, label, value):
    field = _newest(user, (ui.input, ui.textarea, ui.select), lambda e: e.props.get("label") == label)
    with user.client:
        field.set_value(value)


def _press(user, label):
    """Click the newest button with exactly this label, such as the one in a dialog."""
    UserInteraction(user, {_newest(user, ui.button, lambda e: e.text == label)}, None).click()


def _buttons(user):
    return {b.text: b.enabled for b in user.client.elements.values() if isinstance(b, ui.button) and b.text}


async def _upload(user, name, data):
    upload = _newest(user, ui.upload, lambda e: True)
    with user.client:
        for handler in upload._upload_handlers:
            await handler(UploadEvent(name, data))


def _text(engine, target, name):
    return (engine.project_root / f".{target}" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def test_create_validates_filters_and_opens_the_detail(engine):
    async def scenario(user):
        await user.open("/skills")
        await user.should_see("No skills installed yet")
        await user.should_see("Bundled skills not installed")
        _press(user, "Create a skill")
        await user.should_see(kind=ui.label, content="New skill")
        _press(user, "Create")
        for message in ("lowercase letters", "Enter a description", "Enter the instructions"):
            await user.should_see(message)
        assert engine.skill_library.list_skills() == []
        _set(user, "Name", "release-notes")
        _set(user, "Description", "Write <b>notes</b>")
        _set(user, "Instructions (Markdown)", "# Steps\n\n<script>alert(1)</script>")
        _set(user, "Destination", "claude")
        _press(user, "Create")
        await user.should_see("← All skills")
        await user.should_see("Write <b>notes</b>")
        await user.should_see(".claude/skills/release-notes/SKILL.md")
        assert _newest(user, ui.markdown, lambda e: True).props.get("sanitize") is not False

        await user.open("/skills")
        await user.should_see("release-notes")
        _press(user, "New skill")
        _set(user, "Name", "release-notes")
        _set(user, "Description", "Other")
        _set(user, "Instructions (Markdown)", "Other")
        _set(user, "Destination", "claude")
        _press(user, "Create")
        assert "already exists" in user.notify.messages[-1]
        await user.should_see(kind=ui.label, content="New skill")
        _press(user, "Cancel")
        await user.should_not_see(kind=ui.label, content="New skill")

        _set(user, "Filter skills", "notes CLAUDE")
        await user.should_not_see("No skill matches")
        _set(user, "Filter skills", "zzz")
        await user.should_see("No skill matches the filter.")
        _set(user, "Filter skills", None)
        await user.should_not_see("No skill matches")

    _browse(engine, scenario)


def test_selection_keeps_the_filter_and_changes_only_the_detail(engine):
    for target, name in (("claude", "alpha"), ("agents", "beta"), ("agents", "gamma")):
        engine.skill_library.create(target, name, f"About `{name}` files", f"Body of {name}")

    def current(user):
        links = [e for e in user.client.elements.values() if isinstance(e, ui.link)]
        return [e.props["href"] for e in links if e.props.get("aria-current") and "/skills/" in e.props["href"]]

    async def scenario(user):
        await user.open("/skills")
        # The list groups by destination, and the preview is its first entry.
        await user.should_see("Body of beta")
        assert current(user) == ["/skills/agents/beta"]
        _set(user, "Filter skills", "alpha")
        await user.should_see("Body of alpha")
        _set(user, "Filter skills", "a")
        await user.should_see("Body of beta")
        links = {e.id for e in user.client.elements.values() if isinstance(e, ui.link)}
        gamma = _newest(user, ui.link, lambda e: e.props.get("href") == "/skills/agents/gamma")
        UserInteraction(user, {gamma}, None).click()
        await user.should_see("Body of gamma")
        await user.should_not_see("Body of beta")
        assert current(user) == ["/skills/agents/gamma"]
        assert links == {e.id for e in user.client.elements.values() if isinstance(e, ui.link)}
        user.find("← All skills").click()
        await user.should_see("Body of beta")

    _browse(engine, scenario)


def test_tilde_fences_render_as_code(engine):
    engine.skill_library.create("agents", "notes", "First", "~~~bash\nspec run\n~~~")

    async def scenario(user):
        await user.open("/skills/agents/notes")
        await user.should_see("First")
        assert _newest(user, ui.markdown, lambda e: True).content.strip() == "```bash\nspec run\n```"

    _browse(engine, scenario)


def test_edit_survives_live_changes_and_detects_conflicts(engine):
    engine.skill_library.create("agents", "notes", "First", "Body")
    path = engine.project_root / ".agents" / "skills" / "notes" / "SKILL.md"

    async def scenario(user):
        await user.open("/skills/agents/notes")
        await user.should_see("First")
        _press(user, "Edit")
        await user.should_see("Edit notes")
        _set(user, "SKILL.md", compose_skill("notes", "Typed", "Body"))
        path.write_text(compose_skill("notes", "Changed elsewhere", "Body"), encoding="utf-8", newline="\n")
        _tick(user)
        await user.should_see("Changed elsewhere")
        _press(user, "Save")
        assert "changed on disk" in user.notify.messages[-1]
        assert "Typed" in _newest(user, ui.textarea, lambda e: True).value
        assert "Changed elsewhere" in path.read_text(encoding="utf-8")
        _press(user, "Cancel")

        _press(user, "Edit")
        _set(user, "SKILL.md", compose_skill("renamed", "Typed", "Body"))
        _press(user, "Save")
        assert "must equal its folder" in user.notify.messages[-1]
        _set(user, "SKILL.md", compose_skill("notes", "Typed", "Body"))
        _press(user, "Save")
        await user.should_see("Typed")
        await user.should_not_see("Edit notes")

        await user.open("/skills/agents/missing")
        await user.should_see("Skill missing was not found in agents.")

    _browse(engine, scenario)


def test_install_restore_and_delete(engine):
    async def scenario(user):
        await user.open("/skills")
        install = _newest(user, ui.button, lambda e: e.props.get("aria-label") == f"Install {BUNDLED}")
        UserInteraction(user, {install}, None).click()
        await user.should_see(f"Install {BUNDLED}")
        _press(user, "Install")
        await user.should_see("BUNDLED")
        original = _text(engine, "agents", BUNDLED)

        await user.open(f"/skills/agents/{BUNDLED}")
        assert "Restore" not in _buttons(user)
        _press(user, "Edit")
        await user.should_see("This is a bundled skill")
        _set(user, "SKILL.md", original + "\nMine\n")
        _press(user, "Save")
        await user.should_see("MODIFIED")
        _press(user, "Restore")
        await user.should_see(f"Restore {BUNDLED}?")
        _press(user, "Restore")
        await user.should_see("BUNDLED")
        assert _text(engine, "agents", BUNDLED) == original

        _press(user, "Delete")
        await user.should_see("and its 1 file are removed")
        await user.should_see("installs this bundled skill again")
        (engine.project_root / ".agents" / "skills" / BUNDLED / "extra.md").write_text("x")
        _press(user, "Delete")
        assert "changed on disk" in user.notify.messages[-1]
        _press(user, "Delete")
        await user.should_see("and its 2 files are removed")
        _press(user, "Delete")
        await user.should_see("No skills installed yet")
        assert engine.skill_library.list_skills() == []

    _browse(engine, scenario)


def test_import_preview_errors_and_confirmation(engine):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("charts/SKILL.md", compose_skill("charts", "Draw charts", "Use the script."))
        zf.writestr("charts/scripts/draw.py", "print(1)" * 200)

    async def scenario(user):
        await user.open("/skills")
        _press(user, "Import a skill")
        await user.should_see("Import only from sources you trust")
        await _upload(user, "x.zip", b"broken")
        await user.should_see("damaged")
        await _upload(user, "charts.zip", buffer.getvalue())
        await user.should_not_see("damaged")
        for text in ("Draw charts", "Use the script.", "Files (2)", "scripts/draw.py", "1.6 KB · can be executed"):
            await user.should_see(text)
        assert engine.skill_library.list_skills() == []
        _press(user, "Import skill")
        await user.should_see("← All skills")
        assert engine.skill_library.show("agents", "charts")["files"][1]["path"] == "scripts/draw.py"

        await user.open("/skills")
        _press(user, "Import skill")
        await _upload(user, "charts.zip", buffer.getvalue())
        _press(user, "Import skill")
        assert "already exists" in user.notify.messages[-1]
        await user.should_see("Files (2)")
        upload = _newest(user, ui.upload, lambda e: True)
        UserInteraction(user, {upload}, None).trigger("rejected")
        assert "at most 10 MB" in user.notify.messages[-1]
        _press(user, "Cancel")
        await user.should_not_see(kind=ui.label, content="Import a skill")

    _browse(engine, scenario)


def test_problems_links_and_outdated_agents_md(engine, monkeypatch):
    engine.wiki.compile_agents_md()
    path = engine.project_root / ".agents" / "skills" / "draft" / "SKILL.md"
    path.parent.mkdir(parents=True)
    path.write_text("Just text", encoding="utf-8")

    async def scenario(user):
        await user.open("/skills")
        await user.should_see("AGENTS.md does not list the current skills.")
        await user.should_see("must start with frontmatter")
        engine.wiki.compile_agents_md()
        _tick(user)
        await user.should_not_see("AGENTS.md does not list the current skills.")
        monkeypatch.setattr(type(engine.skill_library), "_linked", lambda self, folder: True)
        await user.open("/skills/agents/draft")
        await user.should_see("Reached through a link")
        assert "Edit" not in _buttons(user)

    _browse(engine, scenario)


def test_read_only_never_writes(engine):
    engine.skill_library.create("agents", "notes", "First", "Body")
    token = engine.state_token()

    async def scenario(user):
        await user.open("/skills")
        buttons = _buttons(user)
        for label in ("Import skill", "New skill", "Install"):
            assert buttons[label] is False
        await user.open("/skills/agents/notes")
        await user.should_see("First")
        assert _buttons(user)["Edit"] is False and _buttons(user)["Delete"] is False
        # A request that skips the disabled button is refused too.
        _newest(user, ui.button, lambda e: e.text == "Delete").enable()
        _press(user, "Delete")
        await user.should_see("Delete notes?")
        _newest(user, ui.button, lambda e: e.text == "Delete").enable()
        _press(user, "Delete")
        assert "Disabled in --read-only mode." in user.notify.messages

    _browse(engine, scenario, read_only=True)
    assert engine.state_token() == token
