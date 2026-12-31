"""S072: the settings catalog against the Lean model, accepted changes, and the settings pages."""

import asyncio
import re
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from nicegui.testing.user_interaction import UserInteraction

from groundcontrol.config.locales.settings import (
    APPROVAL_CATEGORIES,
    PROJECT_SETTINGS,
    SETTINGS_GROUPS,
    SETTINGS_PAGES,
    SettingKind,
)
from groundcontrol.config.project.embedding import (
    GEMINI_MODEL,
    GEMINI_PROVIDER,
    LOCAL_MODEL,
    LOCAL_PROVIDER,
)
from groundcontrol.config.ui.preferences import PROMPT_DEFAULTS
from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.actions import READ_ONLY_HINT
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import ApprovalCategory, ExclusionKind, ProjectConfig, UiPreferences
from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.preferences import fill_prompt, prompt_warnings
from groundcontrol.services.project_settings import (
    SettingChange,
    SettingError,
    StaleSettingError,
    WeakerSettingError,
    setting_value,
    setting_words,
)
from tests.dashboard_tick import tick

ROOT = Path(__file__).resolve().parent.parent
LEAN = (ROOT / "formal/GroundControl/Settings.lean").read_text(encoding="utf-8")
CHOSEN_ELSEWHERE = {"favorite_flow_ids"}  # With the stars on /flows.


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Settings", write_docs=False, write_skills=False)
    (tmp_path / "src/app").mkdir(parents=True)
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    return eng


def _change(engine, key, value, *, confirmed=False):
    seen = setting_value(engine.get_config(), key)
    engine.change_project_settings([SettingChange(key, seen, value)], confirmed=confirmed)


# --- Catalog ---


def test_pages_match_the_lean_model():
    """THM093 is about these pages, so the names, the order and the groups must be the same."""
    shown = LEAN.split("def Page.settings", 1)[1].split("/--", 1)[0]
    model = {
        page: tuple(re.sub(r"[A-Z]", lambda m: "_" + m[0].lower(), name) for name in re.findall(r"\.(\w+)", names))
        for page, names in re.findall(r"\| \.(\w+) => \[(.*?)\]", shown, re.DOTALL)
    }
    assert {page.key: set(page.settings) for page in SETTINGS_PAGES.values()} == {k: set(v) for k, v in model.items()}
    personal = re.findall(r"\.(\w+)", LEAN.split("def Page.personal", 1)[1].split("=> true", 1)[0])
    assert [page.key for page in SETTINGS_GROUPS[0][2]] == personal


def test_every_setting_is_on_exactly_one_page():
    listed = [name for page in SETTINGS_PAGES.values() for name in page.settings]
    known = (set(UiPreferences.model_fields) | set(ProjectConfig.model_fields)) - CHOSEN_ELSEWHERE
    assert len(listed) == len(set(listed))
    assert set(listed) == known, f"Without a page, or unknown: {set(listed) ^ known}"
    values = ProjectConfig().model_dump(mode="json")
    for group in ("testing", "embedding", "approval_modes"):
        rows = {key.split(".")[1] for key in PROJECT_SETTINGS if key.startswith(f"{group}.")}
        assert rows == set(values[group])
    assert set(APPROVAL_CATEGORIES) == {category.value for category in ApprovalCategory}


# --- Prompts ---


def test_an_empty_prompt_is_refused_and_an_old_one_reads_as_its_default(engine):
    engine.update_ui_preferences(flow_prompt_modify="Change {id}: ")
    with pytest.raises(ValueError, match="Write a prompt"):
        engine.update_ui_preferences(flow_prompt_modify="  ", dark_mode=True)
    stored = engine.get_ui_preferences()
    assert stored.flow_prompt_modify == "Change {id}: " and not stored.dark_mode
    engine.repo.ui_preferences_path.write_text('{"flow_prompt_create": " ", "dark_mode": true}', encoding="utf-8")
    assert engine.get_ui_preferences().flow_prompt_create == PROMPT_DEFAULTS["flow_prompt_create"]
    assert engine.get_ui_preferences().dark_mode


def test_prompt_warnings_name_the_placeholders():
    assert prompt_warnings("todo_prompt_create", PROMPT_DEFAULTS["todo_prompt_create"]) == []
    unknown, missing = prompt_warnings("todo_prompt_create", "Do {this} with {that} for {id}")
    assert "{this}, {that} are not replaced" in unknown and "Without {title}" in missing
    assert prompt_warnings("flow_prompt_create", "{title} {x}") == [
        "{x} is not replaced: only {id} and {title} are."
    ]
    assert fill_prompt("{id} {title} {id}", "TD-1", "A $& b") == "TD-1 A $& b TD-1"


# --- Accepted changes ---


@pytest.mark.parametrize(
    ("key", "entered", "stored"),
    [
        ("project_name", "  New name ", "New name"),
        ("description", "", ""),
        ("docs_dir", "./manual/", "manual"),
        ("testing.cwd", "src", "src"),
        ("testing.cwd", ".", "."),
        ("testing.command", r'C:\tools\pytest -k "a b" # c', [r"C:\tools\pytest", "-k", "a b", "#", "c"]),
        ("testing.timeout_seconds", 600.0, 600),
        ("required_coverage_paths", "src, src/app,, src", ["src", "src/app"]),
        ("required_coverage_extensions", "PY, .js", [".py", ".js"]),
        ("embedding.output_dimensionality", 256, 256),
    ],
)
def test_an_entered_value_is_stored_and_shown_as_entered(engine, key, entered, stored):
    value = engine.parse_setting(key, entered)
    assert value == stored
    _change(engine, key, value, confirmed=True)
    assert setting_value(GroundControlEngine(engine.project_root).get_config(), key) == stored


@pytest.mark.parametrize(
    ("key", "entered", "reason"),
    [
        ("project_name", " ", "Enter a value"),
        ("docs_dir", "../other", "outside the project"),
        ("formal_dir", ".", "folder of its own"),
        ("docs_dir", ".spec/docs", "folder of its own"),
        ("docs_dir", "notes.txt", "is a file"),
        ("testing.cwd", "nowhere", "does not exist"),
        ("testing.command", 'pytest "a', "quotation mark"),
        ("testing.timeout_seconds", None, "whole number"),
        ("testing.timeout_seconds", 1.5, "whole number"),
        ("testing.timeout_seconds", 0, "at least 1 second"),
        ("embedding.chunk_size", 0, "at least 1"),
        ("embedding.model", "other", "only google/embeddinggemma-2"),
        ("embedding.output_dimensionality", 1536, "128, 256, 512, 768"),
        ("embedding.chunk_overlap", 5000, "shorter than each part"),
        ("required_coverage_paths", "src, nowhere", "does not exist"),
        ("required_coverage_extensions", "p y", "not a file type"),
    ],
)
def test_an_invalid_value_changes_nothing(engine, key, entered, reason):
    before = engine.repo.compute_snapshot()
    with pytest.raises(SettingError, match=reason):
        _change(engine, key, engine.parse_setting(key, entered), confirmed=True)
    assert engine.repo.compute_snapshot() == before


def test_settings_with_another_owner_cannot_be_changed_here(engine):
    for key in ("schema_version", "complexity_limit", "exclusions"):
        with pytest.raises(SettingError, match="cannot be changed here"):
            _change(engine, key, 1, confirmed=True)


def test_only_a_weaker_value_needs_a_confirmation(engine):
    """THM094: without a confirmation no protection becomes weaker."""
    config = engine.get_config()
    config.required_coverage_paths = ["src/app"]
    engine.repo.save_config(config)
    for key, stricter, weaker in (
        ("require_lean", True, False),
        ("approval_modes.high_impact_action", "approval_gated", "automatic"),
        ("default_policy", "immutable", "approval_required"),
        ("required_coverage_paths", ["src"], ["src/app"]),
        ("required_coverage_extensions", [".py", ".js"], [".js"]),
    ):
        _change(engine, key, stricter)
        with pytest.raises(WeakerSettingError):
            _change(engine, key, weaker)
        assert setting_value(engine.get_config(), key) == stricter
        _change(engine, key, weaker, confirmed=True)
        assert setting_value(engine.get_config(), key) == weaker
    _change(engine, "manage_agents_md", False)
    # Nothing is stricter than an inherited policy that allows changes.
    _change(engine, "default_policy", "inherit", confirmed=True)
    _change(engine, "default_policy", "mutable")


def test_a_value_changed_meanwhile_is_not_overwritten(engine):
    engine.change_project_settings([SettingChange("description", "", "Theirs")])
    changes = [SettingChange("project_name", "Settings", "Mine"), SettingChange("description", "", "Mine")]
    with pytest.raises(StaleSettingError, match="Theirs"):
        engine.change_project_settings(changes)
    assert engine.get_config().project_name == "Settings"  # All or nothing.


def test_a_category_missing_from_the_file_waits_for_the_user(engine):
    config = engine.get_config()
    config.approval_modes = {}
    engine.repo.save_config(config)
    assert setting_value(engine.get_config(), "approval_modes.process_modification") == "approval_gated"
    result = engine.exclusions.add_rule(kind=ExclusionKind.path_glob, pattern="a/**", reason="Generated")
    assert result["status"] == "pending_approval"


def test_values_are_said_in_words():
    words = {
        ("exclusions", ()): "0 active rules",
        ("required_coverage_paths", ()): "None",
        ("testing.cwd", "."): "Project folder",
        ("testing.cwd", "src"): "src",
        ("testing.timeout_seconds", 300): "300 seconds",
        ("testing.command", ("uv", "run", "a b")): "uv run 'a b'",
        ("default_policy", "inherit"): "Can be changed freely",
        ("approval_modes.high_impact_action", "other"): "Allowed without asking",
    }
    for (key, value), text in words.items():
        assert setting_words(PROJECT_SETTINGS[key], value) == text
    assert setting_words(PROJECT_SETTINGS["exclusions"], [{"enabled": True}, {"enabled": False}]) == "1 active rule"


# --- Pages ---


def _browse(engine, route, scenario, *, read_only=False):
    async def run():
        async with user_simulation() as user:
            configure_context(engine.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await user.open(route)
            await scenario(user)

    asyncio.run(run())


def _named(user, name):
    """The visible control with this accessible name."""
    return next(
        e for e in user.client.elements.values() if name in (e.props.get("aria-label"), e.props.get("label"))
    )


async def _press(user, element, event="click"):
    UserInteraction(user, {element}, None).trigger(event)
    await asyncio.sleep(0.05)


async def _set(user, name, value):
    with user.client:
        _named(user, name).set_value(value)
    await asyncio.sleep(0.05)


async def _button(user, text):
    await _press(user, next(b for b in user.find(ui.button).elements if b.text == text))


def test_the_menu_changes_only_in_settings(engine):
    def links(user):
        return {link.props["href"] for link in user.find(ui.link).elements}

    async def scenario(user):
        await user.should_see("The interface is in English.")
        routes = {page.route for page in SETTINGS_PAGES.values()}
        assert routes <= links(user) and "/specs" not in links(user)
        for page in SETTINGS_PAGES.values():
            await user.open(page.route)
            await user.should_see(page.lead)
            current = [e for e in user.find(ui.link).elements if e.props.get("aria-current")]
            assert [link.props["href"] for link in current] == [page.route]
        await user.open("/")
        assert "/specs" in links(user) and not routes & links(user)

    _browse(engine, "/settings", scenario)


def test_choices_are_confirmed_followed_and_restored(engine, monkeypatch):
    async def scenario(user):
        await user.should_see("Search by meaning is not available")
        await _set(user, "Show edits", "side_by_side")
        assert engine.get_ui_preferences().diff_mode == "side_by_side"
        assert user.notify.messages == ["Saved"]
        await tick(user)
        await user.should_see("Before")
        await _set(user, "Left out", ["read"])
        assert engine.get_ui_preferences().activity_hidden_types == ["read"]
        # Another tab chooses, and an old file holds a choice that no longer exists.
        engine.update_ui_preferences(diff_mode="raw", search_mode="lexical", activity_hidden_types=["git", "gone"])
        await tick(user)
        assert _named(user, "Left out").value == ["git"]
        assert _named(user, "Show edits").value == "unified"
        await user.should_not_see("Search by meaning is not available")
        assert engine.get_ui_preferences().diff_mode == "unified"

        def fail(*_args, **_kwargs):
            raise OSError("disk full")

        monkeypatch.setattr(GroundControlEngine, "update_ui_preferences", fail)
        await _set(user, "Format", "html")
        assert _named(user, "Format").value == "markdown"
        assert user.notify.messages[-1] == "Not saved: disk full"

    _browse(engine, "/settings/views", scenario, read_only=True)


def test_a_prompt_is_a_draft_until_saved(engine, monkeypatch):
    engine.todos.create("Real one")
    name = "Create plan prompt"

    async def scenario(user):
        await user.should_see("plan for TD-0001 (Real one)")
        await user.should_see("so {title} stays empty")
        section = next(e for e in user.find(ui.expansion).elements if _named(user, name) in e.descendants())
        await _set(user, name, "")
        await user.should_see("Write a prompt")
        await _set(user, name, "Do {id}")
        await user.should_see("Without {title}")
        await user.should_see("Not saved")
        assert "gc-draft" in section.classes
        assert engine.get_ui_preferences().todo_prompt_create == PROMPT_DEFAULTS["todo_prompt_create"]
        # Another tab stores two prompts: the draft stays, the other one follows.
        engine.update_ui_preferences(todo_prompt_create="Theirs", todo_prompt_implement="Go {id} {title}")
        await tick(user)
        assert _named(user, name).value == "Do {id}"
        assert _named(user, "Implement plan prompt").value == "Go {id} {title}"
        buttons = [b for b in section.descendants() if isinstance(b, ui.button)]
        save, cancel, reset = buttons
        await _press(user, save)
        assert engine.get_ui_preferences().todo_prompt_create == "Theirs"
        assert "changed elsewhere to: Theirs" in user.notify.messages[-1]
        await _press(user, save)
        assert engine.get_ui_preferences().todo_prompt_create == "Do {id}"
        await user.should_see("Changed from the default")
        await _set(user, name, "Other")
        await _press(user, cancel)
        assert _named(user, name).value == "Do {id}" and "gc-draft" not in section.classes
        with monkeypatch.context() as patch:
            patch.setattr(GroundControlEngine, "update_ui_preferences", lambda *_a, **_k: (_ for _ in ()).throw(OSError("full")))
            await _press(user, reset)
        assert user.notify.messages[-1] == "Not saved: full"
        await _press(user, reset)
        stored = engine.get_ui_preferences()
        assert stored.todo_prompt_create == PROMPT_DEFAULTS["todo_prompt_create"]
        assert stored.todo_prompt_implement == "Go {id} {title}"

    _browse(engine, "/settings/prompts", scenario, read_only=True)


def test_a_field_opens_in_its_row_and_can_be_undone(engine):
    before = engine.repo.compute_snapshot()

    async def scenario(user):
        await user.should_see("300 seconds")
        await user.should_not_see("Run spec run to verify it again")
        await _press(user, _named(user, "Edit Test folder"))
        await _press(user, _named(user, "Edit Time limit"))  # Closes the other field.
        await user.should_see("Project folder")
        await _set(user, "Time limit", None)
        await _press(user, _named(user, "Time limit"), "keydown.enter")
        assert _named(user, "Time limit").error == "Enter a whole number"
        await _set(user, "Time limit", 0)
        await _press(user, _named(user, "Save Time limit"))
        assert "at least 1 second" in _named(user, "Time limit").error
        await _set(user, "Time limit", 600)
        await _press(user, _named(user, "Save Time limit"))
        assert engine.get_config().testing.timeout_seconds == 600
        await user.should_see("600 seconds")
        await user.should_see("Run spec run to verify it again")
        await _button(user, "Undo changes")
        assert engine.repo.compute_snapshot() == before
        await user.should_not_see("Run spec run to verify it again")
        # Saving the same value stores nothing.
        await _press(user, _named(user, "Edit Time limit"))
        await _press(user, _named(user, "Save Time limit"))
        await user.should_not_see("Run spec run to verify it again")
        with user.client:
            next(s for s in user.find(ui.switch).elements if s.text == "Show names in config.json").set_value(True)
        assert any("gc-settings-keys" in e.classes for e in user.client.elements.values())

    _browse(engine, "/settings/verification", scenario)


def test_a_weaker_choice_is_explained_first(engine):
    _change(engine, "default_policy", "immutable")

    async def scenario(user):
        name, key = "High-impact actions", "approval_modes.high_impact_action"
        await _set(user, name, False)
        await user.should_see("Agents will take high-impact actions without asking you.")
        await _button(user, "Keep it as it is")
        assert _named(user, name).value is True
        await _press(user, _named(user, "Edit Without a rule of their own"))
        await _set(user, "Without a rule of their own", "mutable")
        await _press(user, _named(user, "Save Without a rule of their own"))
        await _button(user, "Keep it as it is")
        assert not _named(user, "Without a rule of their own").error
        assert engine.get_config().default_policy == "immutable"
        await _press(user, _named(user, "Cancel"))
        await _set(user, name, False)
        await _button(user, "Make it weaker")
        assert setting_value(engine.get_config(), key) == "automatic"
        await user.should_see("Allowed without asking")
        # Someone else decides in the meantime, so there is nothing left to undo.
        _change(engine, key, "approval_gated")
        await _button(user, "Undo changes")
        assert "Someone else changed this value to: Needs your approval." in user.notify.messages[-1]
        # The row still shows the old choice, so the next click is based on a value that is gone.
        await _set(user, name, True)
        assert "Someone else" in user.notify.messages[-1]
        assert _named(user, name).value is True

    _browse(engine, "/settings/governance", scenario)


def test_an_open_field_survives_a_change_elsewhere(engine):
    async def scenario(user):
        await _press(user, _named(user, "Edit Description"))
        await _set(user, "Description", "Mine")
        _change(engine, "description", "Theirs")
        _change(engine, "docs_dir", "manual")
        await tick(user)
        await user.should_see("manual")
        await _press(user, _named(user, "Save Description"))
        assert "Theirs. Save again to replace it." in _named(user, "Description").error
        assert engine.get_config().description == "Theirs"
        await _press(user, _named(user, "Save Description"))
        assert engine.get_config().description == "Mine"

    _browse(engine, "/settings/general", scenario)


def use_gemini(engine):
    config = engine.get_config()
    config.embedding.provider, config.embedding.model = GEMINI_PROVIDER, GEMINI_MODEL
    config.embedding.output_dimensionality = 1536
    engine.repo.save_config(config)


def test_undo_leaves_alone_a_value_that_someone_else_changed(engine):
    async def scenario(user):
        await _press(user, _named(user, "Edit Time limit"))
        await _set(user, "Time limit", 600)
        await _press(user, _named(user, "Save Time limit"))
        await user.should_see("Undo changes")
        _change(engine, "testing.timeout_seconds", 700)
        await tick(user)
        await user.should_see("700 seconds")
        await user.should_not_see("Undo changes")
        assert engine.get_config().testing.timeout_seconds == 700

    _browse(engine, "/settings/verification", scenario)


def test_the_provider_brings_its_own_model_and_both_can_be_undone(engine, started_processes):
    use_gemini(engine)
    stored = lambda: engine.get_config().embedding  # noqa: E731

    async def scenario(user):
        await user.should_see("Google Gemini")
        await _set(user, "Where texts are read", True)
        assert (stored().provider, stored().model, stored().output_dimensionality) == (LOCAL_PROVIDER, LOCAL_MODEL, 768)
        assert started_processes  # The download does not wait for the next start.
        await user.should_see(LOCAL_MODEL)
        await _button(user, "Undo changes")
        assert (stored().model, stored().output_dimensionality) == (GEMINI_MODEL, 1536)

    _browse(engine, "/settings/search", scenario)
    changes = engine.with_related_changes(SettingChange("embedding.provider", LOCAL_PROVIDER, GEMINI_PROVIDER))
    assert [change.value for change in changes] == [GEMINI_PROVIDER, GEMINI_MODEL, 1536]


def test_read_only_shows_project_settings_and_disables_them(engine):
    async def scenario(user):
        await user.should_see("On this computer nothing is sent outside")
        assert not _named(user, "Edit Model").enabled
        assert not _named(user, "Semantic search").enabled
        await _set(user, "Semantic search", False)
        assert user.notify.messages == [READ_ONLY_HINT]
        assert engine.get_config().embedding.enabled

    _browse(engine, "/settings/search", scenario, read_only=True)


def test_an_available_search_says_so_without_the_key(engine, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-value")
    use_gemini(engine)

    async def scenario(user):
        await user.should_see("Available")
        await user.should_not_see("secret-value")
        _change(engine, "embedding.chunk_size", 900)  # The status stays the same.
        await tick(user)
        await user.should_see("900 characters")
        await user.should_see("Available")

    _browse(engine, "/settings/search", scenario)
    assert PROJECT_SETTINGS["embedding.provider"].kind == SettingKind.switch
