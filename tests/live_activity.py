"""Live browser checks for Live Activity. Run with uv run --no-sync --with playwright python tests/live_activity.py [screenshot-dir]."""

import re
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from live_audits import LOW_CONTRAST, PYTHON, SIZES, button
from playwright.sync_api import expect, sync_playwright

from groundcontrol.config.activity import EventType
from groundcontrol.ir.models import NodeKind, PolicyConfig, PolicyMode, RunRecord
from groundcontrol.services.activity_events import Event
from groundcontrol.services.engine import GroundControlEngine

FIRST_ROW = """() => {
  const list = document.querySelector(".gc-activity-list"), top = list.getBoundingClientRect().top;
  const row = [...list.querySelectorAll("li")].find((item) => item.getBoundingClientRect().bottom > top + 4);
  return [row.textContent, Math.round(row.getBoundingClientRect().top - top)];
}"""


def spec(project, *args):
    """Run the CLI as an agent does, in a process of its own."""
    code = "from groundcontrol.cli.app import app; app()"
    return subprocess.Popen(
        [str(PYTHON), "-c", code, "-p", str(project), *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Activity browser", write_skills=False)
    search_by_words(engine)
    log = project / ".git/logs/HEAD"
    log.parent.mkdir(parents=True)
    log.write_text(f"{'0' * 40} {'a' * 40} Name <mail> {int(time.time())} +0000\tcommit: Add the login page\n", "utf-8")
    protected = PolicyConfig(mode=PolicyMode.approval_required)
    engine.create_node(node_id="D001", kind=NodeKind.domain, title="Accounts")
    engine.create_node(node_id="D002", kind=NodeKind.domain, title="Payments", policy=protected)
    for number in range(90):
        engine.activity.add(Event(EventType.link, "D001", f"accounts.login.step_{number}", "linked"))
    engine.update_node("D001", {"title": "Accounts and sign-in"})
    engine.approvals.approve(engine.update_node("D002", {"title": "Payments and refunds"})["approval_id"])
    engine.todos.create("Ship the first version")
    engine.repo.save_run(RunRecord(id="R001", ok=True, snapshot="a", test_summary={"passed": 12}))
    engine.repo.save_run(RunRecord(id="R002", ok=False, snapshot="a", checks={"lean_build": "failed"}))
    return engine


@contextmanager
def dashboard(directory):
    """Run the dashboard in a process of its own and give its address."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    code = f"from groundcontrol.dashboard.app import run_dashboard; run_dashboard(project_root='.',port={port},show=False)"
    server = subprocess.Popen([str(PYTHON), "-c", code], cwd=directory)
    try:
        for _ in range(200):
            try:
                with urlopen(base + "/", timeout=1):
                    break
            except OSError:
                time.sleep(0.1)
        yield base
    finally:
        server.terminate()
        server.wait(timeout=10)


def menu(page):
    return page.locator(".gc-activity-menu > summary")


def box(page, label):
    return page.get_by_role("checkbox", name=label, exact=True)


def menu_fits(page, width):
    """Open the menu and check that all of it is on the screen from left to right."""
    menu(page).click()
    choices = page.locator(".gc-activity-choices").bounding_box()
    assert choices["x"] >= 0 and choices["x"] + choices["width"] <= width, (width, choices)


def bar_is_in_order(page):
    """Title and filter on the left; Pause, Live and the arrow on the right, the arrow under that of Project Flows."""
    parts = [".gc-activity-heading", ".gc-activity-menu > summary", ".gc-activity-controls .gc-action",
             ".gc-activity-status", ".gc-activity-controls .gc-preview-link"]
    places = [page.locator(part).bounding_box() for part in parts]
    for group in (places[:2], places[2:]):
        for left, right in zip(group, group[1:], strict=False):
            assert left["x"] + left["width"] <= right["x"], places
            assert abs(left["y"] + left["height"] / 2 - right["y"] - right["height"] / 2) < 2, places
    ends = [place["x"] + place["width"] for place in (
        places[-1], page.locator(".gc-overview-pair .gc-preview-link").first.bounding_box())]
    cards = [page.locator(f".gc-overview-pair > :nth-child({n})").bounding_box() for n in (2, 1)]
    gaps = [card["x"] + card["width"] - end for card, end in zip(cards, ends, strict=True)]
    assert abs(gaps[0] - gaps[1]) < 2, gaps


def choose(page, label):
    """Show one type only."""
    if not page.locator(".gc-activity-choices").is_visible():
        menu(page).click()
    box(page, "All types").check()
    box(page, "All types").uncheck()
    box(page, label).check()


def rows(page):
    return page.locator(".gc-activity-row")


def themes_and_sizes(page, base, engine, shots):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            page.goto(base)
            expect(rows(page).first).to_be_visible()
            page.wait_for_timeout(500)
            boxes = [page.locator(f".gc-overview-pair > :nth-child({n})").bounding_box() for n in (1, 2)]
            assert abs(boxes[0]["width"] - boxes[1]["width"]) < 2 and abs(boxes[0]["height"] - boxes[1]["height"]) < 2
            assert (boxes[0]["y"] == boxes[1]["y"]) == (width > 1100), (width, boxes)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), width
            assert not (low := page.evaluate(LOW_CONTRAST)), (dark, width, low)
            bar_is_in_order(page)
            if shots:
                page.locator(".gc-activity").scroll_into_view_if_needed()
                page.screenshot(path=shots / f"activity-{'dark' if dark else 'light'}-{width}.png")
            menu_fits(page, width)
            page.wait_for_timeout(200)
            assert not (low := page.evaluate(LOW_CONTRAST)), (dark, width, low)
            if shots:
                page.screenshot(path=shots / f"activity-{'dark' if dark else 'light'}-{width}-menu.png")


def changes_are_told_apart(page, base):
    page.goto(base)
    direct = page.locator(".gc-activity-direct").filter(has_text="Accounts and sign-in")
    approved = page.locator(".gc-activity-approved").filter(has_text="Payments and refunds")
    expect(direct.get_by_text("Changed directly")).to_be_visible()
    expect(approved.get_by_text("Changed after approval")).to_be_visible()
    expect(approved.get_by_role("link", name=re.compile("APR-"))).to_have_attribute("href", re.compile("/approvals/APR-"))
    colors = [row.evaluate("(row) => getComputedStyle(row).backgroundColor") for row in (direct, approved)]
    assert colors[0] != colors[1]


def commands_appear_while_the_page_is_open(page, engine):
    spec(engine.project_root, "status").wait()
    expect(rows(page).first).to_contain_text("spec status", timeout=8000)
    for _ in range(2):
        spec(engine.project_root, "status").wait()
    expect(rows(page).first).to_contain_text("×3", timeout=8000)


def reading_older_events_is_not_disturbed(page, engine):
    page.locator(".gc-activity-list").evaluate("(list) => { list.scrollTop = 700; }")
    page.wait_for_timeout(300)
    before = page.evaluate(FIRST_ROW)
    engine.update_node("D001", {"title": "Accounts"})
    expect(button(page, "1 new event")).to_be_visible(timeout=8000)
    assert page.evaluate(FIRST_ROW) == before
    button(page, "1 new event").click()
    expect(rows(page).first).to_contain_text("Changed directly")
    assert page.locator(".gc-activity-list").evaluate("(list) => list.scrollTop") == 0
    # The end of the list brings the older ones.
    count = rows(page).count()
    page.locator(".gc-activity-list").evaluate("(list) => { list.scrollTop = list.scrollHeight; }")
    expect(rows(page).nth(count + 5)).to_be_attached()


def pause_and_filters(page, base, engine):
    page.goto(base)
    expect(rows(page).first).to_be_visible()
    pause = button(page, "Pause").bounding_box()
    button(page, "Pause").click()
    resume = button(page, "Resume").bounding_box()
    assert resume["x"] <= pause["x"] and abs(resume["x"] + resume["width"] - pause["x"] - pause["width"]) < 2
    engine.update_node("D001", {"title": "Accounts and roles"})
    expect(button(page, "1 new event")).to_be_visible(timeout=8000)
    expect(rows(page).first).not_to_contain_text("Accounts and roles")
    button(page, "Resume").click()
    expect(rows(page).first).to_contain_text("Accounts and roles")
    choose(page, "Git")
    expect(rows(page)).to_have_count(1)
    expect(rows(page)).to_contain_text("Add the login page")
    choose(page, "Read")
    expect(rows(page).first).to_contain_text("spec status")
    # An event of another type does not enter a filtered list.
    engine.update_node("D001", {"title": "Accounts"})
    page.wait_for_timeout(3000)
    expect(page.locator(".gc-activity-row.gc-activity-direct")).to_have_count(0)
    box(page, "All types").check()
    page.keyboard.press("Escape")
    expect(rows(page).first).to_contain_text("Changed directly")


def a_long_command_is_shown_and_then_interrupted(page, engine):
    code = (
        "import pathlib, sys, time; from groundcontrol.services.activity import ActivityService;"
        "ActivityService(pathlib.Path(sys.argv[1])).begin('run', ''); time.sleep(60)"
    )
    command = subprocess.Popen([str(PYTHON), "-c", code, str(engine.project_root)])
    try:
        expect(rows(page).first).to_contain_text("Running", timeout=15000)
    finally:
        command.kill()
        command.wait()
    expect(rows(page).first).to_contain_text("Interrupted", timeout=60000)


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        engine = seed(Path(directory))
        with dashboard(directory) as base, sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.set_default_timeout(6000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            themes_and_sizes(page, base, engine, shots)
            page.set_viewport_size({"width": 1440, "height": 1000})
            changes_are_told_apart(page, base)
            commands_appear_while_the_page_is_open(page, engine)
            reading_older_events_is_not_disturbed(page, engine)
            pause_and_filters(page, base, engine)
            a_long_command_is_shown_and_then_interrupted(page, engine)
            assert not errors, errors
            browser.close()
    print("Live Activity checks passed")


if __name__ == "__main__":
    main()
