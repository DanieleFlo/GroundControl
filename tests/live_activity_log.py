"""Live browser checks for the Activity Log page. Run with uv run --no-sync --with playwright python tests/live_activity_log.py [screenshot-dir]."""

import re
import sys
import tempfile
from pathlib import Path

from live_activity import FIRST_ROW, box, dashboard, menu, menu_fits, rows, seed, spec
from live_audits import LOW_CONTRAST, SIZES, button
from playwright.sync_api import expect, sync_playwright

from groundcontrol.config.activity import EVENT_LOOKS


def themes_and_sizes(page, base, engine, shots):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            page.goto(base + "/activity")
            expect(rows(page).first).to_be_visible()
            for opened in (False, True):
                if opened:
                    menu_fits(page, width)
                page.wait_for_timeout(400)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), width
                assert not (low := page.evaluate(LOW_CONTRAST)), (dark, width, low)
                if shots:
                    name = f"log-{'dark' if dark else 'light'}-{width}{'-menu' if opened else ''}.png"
                    page.screenshot(path=shots / name)


def the_page_is_reached_from_the_menu_and_from_overview(page, base):
    page.goto(base)
    page.get_by_role("link", name="Open Activity Log").click()
    page.wait_for_url("**/activity")
    page.goto(base)
    page.locator(".gc-sidebar").get_by_role("link", name="Activity Log").click()
    page.wait_for_url("**/activity")
    expect(rows(page).first).to_be_visible()


def checkboxes_choose_what_is_shown(page, engine):
    expect(menu(page)).to_contain_text("All types")
    menu(page).click()
    expect(page.locator(".gc-activity-choices input")).to_have_count(len(EVENT_LOOKS) + 1)
    box(page, "Link").uncheck()
    expect(rows(page).filter(has_text="accounts.login")).to_have_count(0)
    expect(rows(page).filter(has_text="Add the login page")).to_have_count(1)
    expect(menu(page)).to_contain_text(f"{len(EVENT_LOOKS) - 1} of {len(EVENT_LOOKS)} types")
    assert box(page, "All types").evaluate("(all) => all.indeterminate")
    box(page, "All types").check()
    expect(rows(page).filter(has_text="accounts.login").first).to_be_visible()
    box(page, "All types").uncheck()
    expect(page.get_by_text("No type is checked.")).to_be_visible()
    box(page, "Git").check()
    expect(rows(page)).to_have_count(1)
    # News of an unchecked type stays out, of a checked one comes in.
    spec(engine.project_root, "status").wait()
    page.wait_for_timeout(3500)
    expect(rows(page)).to_have_count(1)
    box(page, "Read").check()
    expect(rows(page).first).to_contain_text("spec status")
    spec(engine.project_root, "todo", "list").wait()
    expect(rows(page).first).to_contain_text("spec todo list", timeout=8000)


def the_menu_works_with_the_keyboard_and_closes(page):
    choices = page.locator(".gc-activity-choices")
    page.keyboard.press("Escape")
    expect(choices).to_be_hidden()
    expect(menu(page)).to_be_focused()
    page.keyboard.press("Enter")
    expect(choices).to_be_visible()
    page.keyboard.press("Tab")
    expect(box(page, "All types")).to_be_focused()
    page.locator(".gc-heading").first.click()
    expect(choices).to_be_hidden()


def the_choice_is_found_again(page, base):
    """Runs in a new browser, after the dashboard was started again."""
    page.goto(base + "/activity")
    expect(menu(page)).to_contain_text(f"2 of {len(EVENT_LOOKS)} types")
    menu(page).click()
    for look in EVENT_LOOKS.values():
        expect(box(page, look.label)).to_be_checked(checked=look.label in ("Git", "Read"))
    expect(rows(page).filter(has_text="Add the login page")).to_have_count(1)
    # Overview shares the choice, in both directions.
    page.goto(base)
    expect(menu(page)).to_contain_text(f"2 of {len(EVENT_LOOKS)} types")
    expect(rows(page).filter(has_text="Add the login page")).to_have_count(1)
    expect(rows(page).filter(has_text="accounts.login")).to_have_count(0)
    menu(page).click()
    box(page, "Todo").check()
    expect(rows(page).filter(has_text="Ship the first version")).to_have_count(1)
    page.goto(base + "/activity")
    expect(menu(page)).to_contain_text(f"3 of {len(EVENT_LOOKS)} types")
    page.goto(base + "/settings/views")
    expect(page.get_by_label("Left out").first).to_be_visible()


def reading_is_not_disturbed(page, base, engine):
    engine.update_ui_preferences(activity_hidden_types=["read"])
    page.goto(base + "/activity")
    expect(rows(page).first).to_be_visible()
    page.locator(".gc-activity-list").evaluate("(list) => { list.scrollTop = 500; }")
    page.wait_for_timeout(300)
    before = page.evaluate(FIRST_ROW)
    engine.update_node("D001", {"title": "Accounts"})
    expect(button(page, re.compile("1 new event"))).to_be_visible(timeout=8000)
    assert page.evaluate(FIRST_ROW) == before
    page.locator(".gc-activity-list").evaluate("(list) => { list.scrollTop = list.scrollHeight; }")
    # The first event of the project is on the second page.
    expect(rows(page).filter(has_text="Feature Development")).to_be_attached()


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    errors = []

    def visit(pw):
        page = pw.chromium.launch(channel="chrome", headless=True).new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(6000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        return page

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        engine = seed(Path(directory))
        with dashboard(directory) as base, sync_playwright() as pw:
            page = visit(pw)
            themes_and_sizes(page, base, engine, shots)
            page.set_viewport_size({"width": 1440, "height": 1000})
            the_page_is_reached_from_the_menu_and_from_overview(page, base)
            checkboxes_choose_what_is_shown(page, engine)
            the_menu_works_with_the_keyboard_and_closes(page)
        with dashboard(directory) as base, sync_playwright() as pw:
            page = visit(pw)
            the_choice_is_found_again(page, base)
            reading_is_not_disturbed(page, base, engine)
    assert not errors, errors
    print("Activity Log checks passed")


if __name__ == "__main__":
    main()
