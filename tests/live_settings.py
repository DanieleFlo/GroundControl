"""Real usage of Settings in a browser. Run with uv run --no-sync --with playwright==1.63.0 python tests/live_settings.py [screenshot-dir]."""

import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple
from urllib.request import urlopen

from approval_cases import seed_project
from live_audits import LOW_CONTRAST, PYTHON
from playwright.sync_api import expect, sync_playwright

from groundcontrol.config.locales.settings import SETTINGS_PAGES
from groundcontrol.config.project.embedding import GEMINI_MODEL, GEMINI_PROVIDER
from groundcontrol.config.ui.preferences import PROMPT_DEFAULTS

SIZES = ((1440, 900), (390, 844))
FLOW_NODES = [{"id": "a", "label": "Start", "kind": "start"}, {"id": "b", "label": "End", "kind": "end"}]
FLOW_EDGES = [{"id": "e", "source": "a", "target": "b"}]


class Area(NamedTuple):
    """What a person must be able to read on a settings page."""

    control: str  # The text that shows the reader has arrived.
    answers: tuple[str, ...]


AREAS = {
    "appearance": Area("Light", ("Dark", "on this computer")),
    "views": Area("Show edits", ("SHALL write amounts", "Unified Search", "Docs & Reports")),
    "prompts": Area("Create plan", ("What you copy", "TD-0001", "Export faster", "Synchronize flow")),
    "general": Area("Name", ("Approval bench", "Documentation folder", "Formal folder")),
    "verification": Area("Lean proofs", ("Test command", "Complexity limit", "spec run fails")),
    "governance": Area("Exclusions", ("Needs your approval", "Rules for agents", "active rules")),
    "semantic": Area("Search by meaning", ("Not available", "GEMINI_API_KEY", "Indexed parts")),
}


def seed(root):
    engine = seed_project(root, dependents=2)
    payload = engine.get_node("S001").payload
    payload["requirements"][1]["statement"] = "The system SHALL write amounts with three decimals."
    engine.update_node("S001", {"payload": payload}, rationale="Prices need it.")
    engine.todos.create("Export faster")
    engine.create_flow("Billing", FLOW_NODES, FLOW_EDGES)
    # Without a key search by meaning is off, whether or not this computer has the local model.
    config = engine.get_config()
    config.embedding.enabled = True
    config.embedding.provider, config.embedding.model = GEMINI_PROVIDER, GEMINI_MODEL
    engine.repo.save_config(config)
    return engine


def open_area(page, base, name):
    page.goto(base + SETTINGS_PAGES[name].route)
    expect(page.get_by_role("heading", name=SETTINGS_PAGES[name].title, exact=True)).to_be_visible(timeout=20000)
    expect(page.locator(".gc-loading")).to_have_count(0)


def choose(page, label, option):
    page.get_by_label(label, exact=True).click()
    page.get_by_role("option", name=option, exact=True).click()


def stored(engine, name, value):
    """The choice reaches the file shortly after the click."""
    for _ in range(40):
        if getattr(engine.get_ui_preferences(), name) == value:
            return
        time.sleep(0.05)
    raise AssertionError((name, getattr(engine.get_ui_preferences(), name), value))


def config_becomes(engine, read, value):
    for _ in range(40):
        if read(engine.get_config()) == value:
            return
        time.sleep(0.05)
    raise AssertionError((read(engine.get_config()), value))


def go_in_and_out(page, base, engine):
    """The menu changes only in Settings, and the way back leads to the page the user came from."""
    page.goto(base + "/todos/TD-0001")
    menu = page.locator(".gc-sidebar")
    menu.get_by_text("Settings", exact=True).click()
    page.wait_for_url("**/settings/appearance")
    expect(menu.get_by_text("Agent prompts")).to_be_visible()
    expect(menu.get_by_text("Specifications")).to_have_count(0)
    for key in ("views", "prompts", "general", "verification", "governance", "semantic"):
        menu.get_by_text(SETTINGS_PAGES[key].title, exact=True).click()
        page.wait_for_url("**" + SETTINGS_PAGES[key].route)
        expect(menu.locator('[aria-current="page"]')).to_have_text(re.compile(SETTINGS_PAGES[key].title))
    page.go_back()
    page.wait_for_url("**/settings/governance")
    expect(page.get_by_role("heading", name="Governance", exact=True)).to_be_visible()
    expect(menu.get_by_role("link", name="Pending approvals")).to_have_text(re.compile("1"))
    menu.get_by_text("Back to dashboard").click()
    page.wait_for_url("**/todos/TD-0001")
    expect(menu.get_by_text("Specifications")).to_be_visible()


def switch_the_theme(page, base, engine):
    open_area(page, base, "appearance")
    page.get_by_role("button", name="Dark").click()
    expect(page.locator("body")).to_have_class(re.compile("body--dark"))
    stored(engine, "dark_mode", True)
    page.goto(base + "/todos")
    expect(page.locator("body")).to_have_class(re.compile("body--dark"))
    open_area(page, base, "appearance")
    engine.update_ui_preferences(dark_mode=False)  # As another tab would.
    expect(page.locator("body")).not_to_have_class(re.compile("body--dark"))
    expect(page.get_by_role("button", name="Light")).to_have_attribute("aria-pressed", "true")


def choose_how_edits_are_shown(page, base, engine):
    open_area(page, base, "views")
    choose(page, "Show edits", "Before and after")
    stored(engine, "diff_mode", "side_by_side")
    expect(page.locator(".gc-review-side").first).to_contain_text("Before")
    page.get_by_role("switch", name="Open unchanged values").click()
    stored(engine, "diff_show_unchanged", True)
    page.goto(f"{base}/approvals/{engine.approvals.list_requests()[0].id}")
    expect(page.locator(".gc-review-side").first).to_contain_text("Before")


def choose_search_and_report(page, base, engine):
    open_area(page, base, "views")
    expect(page.get_by_text("Search by meaning is not available")).to_be_visible()
    choose(page, "Search mode", "Words only")
    stored(engine, "search_mode", "lexical")
    expect(page.get_by_text("Search by meaning is not available")).to_be_hidden()
    choose(page, "Report", "Verification Report")
    stored(engine, "report_view", "verification")
    choose(page, "Format", "Safe HTML")
    stored(engine, "report_format", "html")
    page.goto(base + "/search")
    expect(page.get_by_text("Words only")).to_be_visible()
    page.goto(base + "/docs")
    page.get_by_role("tab").last.click()
    expect(page.get_by_text("Safe HTML")).to_be_visible()


def edit_and_copy_a_prompt(page, base, engine):
    open_area(page, base, "prompts")
    create = page.locator(".gc-prompt").filter(has_text="Create plan")
    create.get_by_label("Create plan prompt").fill("")
    expect(create.get_by_text("Write a prompt")).to_be_visible()
    expect(create.get_by_role("button", name="Save")).to_be_disabled()
    create.get_by_label("Create plan prompt").fill("Plan {id}, called {name}.")
    expect(create.get_by_text("{name} is not replaced")).to_be_visible()
    expect(create.get_by_text("Without {title}")).to_be_visible()
    asked = []
    page.once("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    page.locator(".gc-sidebar").get_by_text("General", exact=True).click()
    page.wait_for_timeout(300)
    assert asked == ["beforeunload"] and page.url.endswith("/settings/prompts"), (asked, page.url)
    create.get_by_label("Create plan prompt").fill("Plan {id}, called {title}.")
    expect(create.locator(".gc-prompt-preview")).to_have_text("Plan TD-0001, called Export faster.")
    create.get_by_role("button", name="Save").click()
    stored(engine, "todo_prompt_create", "Plan {id}, called {title}.")
    modify = page.locator(".gc-prompt").filter(has_text="Modify flow")
    modify.get_by_text("Modify flow", exact=True).click()
    modify.get_by_label("Modify flow prompt").fill("Change {id} ({title}): ")
    modify.get_by_role("button", name="Save").click()
    stored(engine, "flow_prompt_modify", "Change {id} ({title}): ")
    page.goto(base + "/todos/TD-0001")
    page.get_by_role("button", name="Copy create plan prompt").first.click()
    page.wait_for_function("navigator.clipboard.readText().then(t => t === 'Plan TD-0001, called Export faster.')")
    page.goto(base + "/flows/FLW-0001")
    expect(page.get_by_text("Billing").first).to_be_visible()
    page.get_by_role("button", name="Copy modify prompt").click()
    page.wait_for_function("navigator.clipboard.readText().then(t => t === 'Change FLW-0001 (Billing): ')")
    open_area(page, base, "prompts")
    create.get_by_role("button", name="Reset to default").click()
    stored(engine, "todo_prompt_create", PROMPT_DEFAULTS["todo_prompt_create"])
    stored(engine, "flow_prompt_modify", "Change {id} ({title}): ")


def change_a_value_with_the_keyboard(page, base, engine):
    """Only keys: open the field, change it, save it, and find the focus on the same row again."""
    before = engine.status()["current_snapshot"]
    limit = engine.get_config().testing.timeout_seconds
    open_area(page, base, "verification")
    pencil = page.get_by_role("button", name="Edit Time limit")
    pencil.focus()
    page.keyboard.press("Enter")
    field = page.get_by_label("Time limit", exact=True)
    expect(field).to_be_focused()
    page.keyboard.press("Control+a")
    page.keyboard.type("0")
    page.keyboard.press("Enter")
    expect(page.get_by_text("at least 1 second")).to_be_visible()
    page.keyboard.press("Control+a")
    page.keyboard.type("600")
    page.keyboard.press("Enter")
    config_becomes(engine, lambda config: config.testing.timeout_seconds, 600)
    expect(pencil).to_be_focused()
    expect(page.get_by_text("600 seconds")).to_be_visible()
    expect(page.get_by_text("Run spec run to verify it again")).to_be_visible()
    assert engine.status()["current_snapshot"] != before
    page.keyboard.press("Enter")
    expect(field).to_be_focused()
    page.keyboard.type("9")
    page.keyboard.press("Escape")
    expect(field).to_have_count(0)
    page.get_by_role("button", name="Undo changes").click()
    config_becomes(engine, lambda config: config.testing.timeout_seconds, limit)
    expect(page.get_by_text("Run spec run to verify it again")).to_be_hidden()
    assert engine.status()["current_snapshot"] == before


def make_a_check_weaker(page, base, engine):
    open_area(page, base, "governance")
    control = page.get_by_role("switch", name="High-impact actions")
    control.click()
    expect(page.get_by_text("Agents will take high-impact actions without asking you.")).to_be_visible()
    page.get_by_role("button", name="Keep it as it is").click()
    expect(control).to_have_attribute("aria-checked", "true")
    assert engine.get_config().approval_modes["high_impact_action"] == "approval_gated"
    page.get_by_role("switch", name="High-impact actions").click()
    page.get_by_role("button", name="Make it weaker").click()
    config_becomes(engine, lambda config: config.approval_modes["high_impact_action"], "automatic")
    expect(page.get_by_text("Allowed without asking")).to_be_visible()
    page.get_by_role("button", name="Undo changes").click()
    config_becomes(engine, lambda config: config.approval_modes["high_impact_action"], "approval_gated")


def someone_else_changes_the_value(page, base, engine):
    open_area(page, base, "general")
    page.get_by_role("button", name="Edit Description").click()
    field = page.get_by_label("Description", exact=True)
    field.fill("Mine")
    config = engine.get_config()
    config.description, config.docs_dir = "Theirs", "documents"
    engine.repo.save_config(config)
    expect(page.get_by_text("documents", exact=True)).to_be_visible()  # Other rows follow at once.
    expect(field).to_have_value("Mine")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Someone else changed this value to: Theirs.")).to_be_visible()
    assert engine.get_config().description == "Theirs"
    page.get_by_role("button", name="Cancel").click()
    expect(page.get_by_text("Theirs", exact=True)).to_be_visible()


def use_the_menu_on_a_phone(page, base, engine):
    page.set_viewport_size({"width": 390, "height": 844})
    open_area(page, base, "general")
    page.get_by_role("button", name="Toggle navigation").click()
    page.locator(".gc-sidebar").get_by_text("Governance", exact=True).click()
    page.wait_for_url("**/settings/governance")
    page.set_viewport_size({"width": 1440, "height": 900})


JOURNEYS = (
    go_in_and_out,
    switch_the_theme,
    choose_how_edits_are_shown,
    choose_search_and_report,
    edit_and_copy_a_prompt,
    use_the_menu_on_a_phone,
)
PROJECT_JOURNEYS = (change_a_value_with_the_keyboard, make_a_check_weaker, someone_else_changes_the_value)

MEASURE = """text => {
  const found = [...document.querySelectorAll('.q-page *')].find(
    e => [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim() === text) && e.checkVisibility());
  return {height: document.documentElement.scrollHeight,
          control: found ? Math.round(found.getBoundingClientRect().top + scrollY) : null};
}"""


def read_every_area(page, base, shots, theme):
    """Look for the answers of each area as a reader does, and measure how far they are."""
    result = {}
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        for name, area in AREAS.items():
            open_area(page, base, name)
            measured = page.evaluate(MEASURE, area.control)
            measured["clicks"] = 1 if name == "appearance" else 2  # From the menu of any page.
            text = page.locator(".q-page").inner_text()
            missing = [answer for answer in area.answers if answer not in text]
            assert not missing, (name, missing, text)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (name, width)
            low = page.evaluate(LOW_CONTRAST)
            assert not low, (name, theme, width, low)
            result[f"{name}-{width}"] = measured
            if shots:
                page.screenshot(path=shots / f"{name}-{theme}-{width}.png", full_page=True)
    return result


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, socket.socket() as sock:
        engine = seed(Path(directory))
        snapshot = engine.status()["current_snapshot"]
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        base = f"http://127.0.0.1:{port}"
        code = f"from groundcontrol.dashboard.app import run_dashboard; run_dashboard(project_root='.',port={port},show=False)"
        server = subprocess.Popen([str(PYTHON), "-c", code], cwd=directory, stdout=subprocess.DEVNULL)
        try:
            for _ in range(200):
                try:
                    with urlopen(base + "/", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"]
                )
                page = context.new_page()
                page.set_default_timeout(8000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                measures = read_every_area(page, base, shots, "light")
                engine.update_ui_preferences(dark_mode=True)
                read_every_area(page, base, shots, "dark")
                engine.update_ui_preferences(dark_mode=False)
                page.set_viewport_size({"width": 1440, "height": 900})
                for journey in JOURNEYS:
                    journey(page, base, engine)
                    print("passed", journey.__name__)
                assert not errors, errors
                assert engine.status()["current_snapshot"] == snapshot, "Preferences changed the snapshot"
                for journey in PROJECT_JOURNEYS:
                    journey(page, base, engine)
                    print("passed", journey.__name__)
                assert not errors, errors
                print(json.dumps(measures))
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
