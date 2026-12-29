"""S061: Audit Reminders pages, badge and due toast."""

import asyncio
from datetime import timedelta

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from nicegui.testing.user_interaction import UserInteraction

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard import layout
from groundcontrol.dashboard.pages.audits import _load, _visible
from groundcontrol.dashboard.state import configure_context
from groundcontrol.services.engine import GroundControlEngine

SETTINGS = {
    "title": "Security <b>review</b>",
    "prompt": "Look for flaws.",
    "workflow_ids": ["security_audit"],
    "every_days": 30,
}


@pytest.fixture
def engine(tmp_path):
    eng = GroundControlEngine(tmp_path)
    eng.init_project(project_name="Audit UI", write_docs=False, write_skills=False)
    return eng


def _age(engine, key="AUD-0001", days=31):
    with engine.audits.store.session(write=True) as db:
        reminder = engine.audits.store.read(db, key)
        reminder.reset_at -= timedelta(days=days)
        engine.audits.store.save(db, reminder)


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


def _set(user, label, value):
    for element in user.find(label).elements:
        if isinstance(element, (ui.input, ui.textarea, ui.select, ui.number)):
            with user.client:
                element.set_value(value)
            return
    raise AssertionError(label)


def _label(element):
    if isinstance(element, ui.menu_item):
        return next((child.text for child in element.descendants() if hasattr(child, "text")), "")
    return element.text


def _press(user, label):
    """Click the newest button or menu item with exactly this label, such as the one in a dialog."""
    matches = [
        e for e in user.client.elements.values() if isinstance(e, (ui.button, ui.menu_item)) and _label(e) == label
    ]
    UserInteraction(user, {max(matches, key=lambda e: e.id)}, None).click()


def _badge(user):
    return user.client.storage["gc_navigation"].audit_badge


def test_create_edit_and_validation(engine):
    async def scenario(user):
        await user.open("/audits")
        await user.should_see("No audit reminders yet")
        assert not _badge(user).visible
        _press(user, "Create a reminder")
        await user.should_see("New audit reminder")
        _press(user, "Save")
        for message in ("Enter a title", "Enter a prompt", "Choose at least one workflow", "Set at least one limit"):
            await user.should_see(message)
        assert engine.audits.list_reminders() == []
        _set(user, "Title", "Bug hunt")
        _set(user, "Prompt for the agent", "Find bugs")
        _set(user, "Agent Workflows", ["bugfix"])
        _set(user, "Every (change points)", 60)
        _press(user, "Save")
        await user.should_see("0 of 60 points")
        await user.should_not_see("New audit reminder")

        await user.open("/audits/AUD-0001")
        await user.should_see("Find bugs")
        await user.should_see("create by dashboard")
        _press(user, "Edit")
        await user.should_see("Edit AUD-0001")
        # A change from the CLI refreshes the page and leaves the open form alone.
        _set(user, "Title", "Typed title")
        engine.audits.edit("AUD-0001", 1, {"prompt": "Changed elsewhere"})
        _tick(user)
        await user.should_see("Changed elsewhere")
        await user.should_see("Edit AUD-0001")
        _press(user, "Save")
        await user.should_see("Stale revision 1")
        assert engine.audits.show("AUD-0001")["title"] == "Bug hunt"
        await user.open("/audits/AUD-0001")
        _press(user, "Edit")
        _set(user, "Title", "Better title")
        _set(user, "Every (days)", 10)
        _press(user, "Save")
        await user.should_see("0 of 10 days")
        _press(user, "Edit")
        _press(user, "Cancel")
        await user.should_not_see("Edit AUD-0001")
        assert engine.audits.show("AUD-0001")["title"] == "Better title"

    _browse(engine, scenario)


def test_due_toast_postpone_reset_copy_and_delete(engine, monkeypatch):
    toasts = []
    monkeypatch.setattr(layout.ui, "notify", lambda message, **options: toasts.append((message, options)))
    engine.audits.create(SETTINGS)

    async def scenario(user):
        await user.open("/audits")
        await user.should_see("WAITING")
        _age(engine)
        _tick(user)
        await user.should_see("DUE")
        assert _badge(user).visible and _badge(user).text == "1"
        due = [(message, options) for message, options in toasts if "Audit suggested" in message]
        assert len(due) == 1 and due[0][1]["html"] is True
        assert "&lt;b&gt;" in due[0][0] and 'href="/audits/AUD-0001"' in due[0][0]
        _tick(user)
        assert len([m for m, _ in toasts if "Audit suggested" in m]) == 1

        copy = next(e for e in user.client.elements.values() if e.props.get("aria-label") == "Copy ID AUD-0001")
        UserInteraction(user, {copy}, None).click()
        assert toasts[-1][0] == "AUD-0001 copied"
        _press(user, "1 week")
        await user.should_see("POSTPONED")
        assert engine.audits.show("AUD-0001")["activity"][0]["actor"] == "dashboard"

        _press(user, "Choose a date…")
        await user.should_see("Postpone AUD-0001")
        _set(user, "Until", "")
        _press(user, "Postpone")
        await user.should_see("Choose a date")
        _set(user, "Until", "2999-01-01")
        _press(user, "Postpone")
        await user.should_see("until 2999-01-01")

        _press(user, "Reset timer")
        await user.should_see("Reset AUD-0001?")
        _press(user, "Cancel")
        await user.should_not_see("Reset AUD-0001?")
        assert engine.audits.show("AUD-0001")["state"] == "postponed"
        _press(user, "Reset timer")
        await user.should_see("Reset AUD-0001?")
        _press(user, "Reset timer")
        await user.should_see("WAITING")
        _tick(user)
        assert not _badge(user).visible

        await user.open("/audits/AUD-0001")
        engine.audits.edit("AUD-0001", 4, {"title": "Changed"})
        _press(user, "Delete")
        await user.should_see("Delete AUD-0001?")
        _press(user, "Delete")
        assert "Stale revision" in toasts[-1][0]
        _press(user, "Delete")
        await user.should_see("Delete AUD-0001?")
        _press(user, "Delete")
        assert engine.audits.list_reminders() == []
        await user.should_see("No audit reminders yet")

    _browse(engine, scenario)


def test_changes_history_and_missing_reminder(engine):
    from groundcontrol.ir.audits import ChangeEntry, ChangeItem

    engine.audits.create({**SETTINGS, "every_points": 2})
    items = [ChangeItem(kind="file", id="src/a.py", points=150), ChangeItem(kind="spec", id="S001", points=100)]
    with engine.audits.store.session(write=True) as db:
        engine.audits.store.add_change(db, ChangeEntry(run_id="R7", at=engine.audits.clock(), items=items))
    engine.audits.notify_due()

    async def scenario(user):
        await user.open("/audits/AUD-0001")
        for text in ("2.5 of 2 points", "View run R7", "src/a.py", "S001", "Last reset"):
            await user.should_see(text)
        await user.open("/audits/AUD-0404")
        await user.should_see("AUD-0404 was not found")
        await user.open("/approvals")
        with user.client:
            for toggle in user.find(ui.toggle).elements:
                toggle.set_value("notifications")
        await user.should_see("Open AUD-0001")

    _browse(engine, scenario)


def test_read_only_shows_due_without_writing(engine):
    engine.audits.create(SETTINGS)
    _age(engine)
    token = engine.state_token()

    async def scenario(user):
        await user.open("/audits/AUD-0001")
        await user.should_see("DUE")
        assert _badge(user).text == "1"
        _tick(user)
        buttons = {b.text: b.enabled for b in user.client.elements.values() if isinstance(b, ui.button) and b.text}
        for label in ("Reset timer", "Postpone", "Edit", "Delete", "New reminder"):
            assert buttons[label] is False
        _press(user, "1 day")
        assert "Disabled in --read-only mode." in user.notify.messages

    _browse(engine, scenario, read_only=True)
    assert engine.state_token() == token and engine.approvals.list_notifications() == []


@pytest.mark.parametrize("path", ["/audits", "/audits/AUD-0001"])
@pytest.mark.parametrize("read_only", [False, True])
def test_copy_audit_prompt_gives_the_agent_every_step(engine, monkeypatch, path, read_only):
    copied = []
    monkeypatch.setattr(ui.clipboard, "write", copied.append)
    engine.audits.create(SETTINGS)
    before = engine.state_token()

    async def scenario(user):
        await user.open(path)
        _press(user, "Copy audit prompt")
        await user.should_see("AUD-0001 audit prompt copied")

    _browse(engine, scenario, read_only=read_only)
    (sentence,) = copied
    assert "AUD-0001 (Security <b>review</b>)" in sentence and "\n" not in sentence
    steps = ["spec reminder show AUD-0001", "Todo", "workflows", "spec run", "spec reminder reset AUD-0001"]
    positions = [sentence.index(step) for step in steps]
    assert positions == sorted(positions)
    assert engine.state_token() == before


def test_continuous_progress_is_not_a_visible_change(engine):
    engine.audits.create(SETTINGS)
    first = _load(engine.audits, "AUD-0001")
    engine.audits.clock = lambda now=engine.audits.clock() + timedelta(hours=1): now
    second = _load(engine.audits, "AUD-0001")
    assert first != second and _visible(first) == _visible(second)
    assert _load(engine.audits, "AUD-0002") is None and _visible(None) == []
