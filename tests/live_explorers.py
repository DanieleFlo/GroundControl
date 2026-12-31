"""Live browser regressions for TSK-019/020. Run with uv run --no-project --with playwright python tests/live_explorers.py."""

import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import Lockfile, TaskRecord
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
TASK_STATES = {
    "proposed": "mutable", "active": "info", "blocked_on_approval": "warning",
    "completed": "positive", "cancelled": "neutral",
}
TODO_STATES = {
    "new": ("NEW", "mutable"), "pending": ("PLANNED", "info"), "in_progress": ("IN PROGRESS", "info"),
    "blocked": ("BLOCKED", "warning"), "failed": ("FAILED", "negative"), "done": ("COMPLETED", "positive"),
}


def add_todo(engine, title, status):
    """Create a Todo whose only plan task has the given status, or an unplanned one for "new"."""
    key = engine.todos.create(title)["id"]
    if status != "new":
        engine.todos.change(key, "publish", 1, plan={
            "problem": "Browser check", "outcome": "Browser check",
            "tasks": [{
                "id": f"{key}-T1", "title": title, "workflow_id": "feature", "status": status,
                "approval_id": "APR-999" if status == "blocked" else None,
                "acceptance": ["ok"], "verification": ["ok"],
            }],
        })
    return key


def mark_verified(engine):
    """Let finished plans complete without a full verification run in the project copy."""
    engine.repo.save_lockfile(Lockfile(
        verified_run="R001", verified_snapshot=engine.repo.compute_snapshot(),
        verification_digest=engine.repo.verification_digest(),
    ))


def assert_badge(badge, text, tone):
    """Check the badge text and that it renders the theme tokens; return its background."""
    expect(badge).to_have_text(text, timeout=30000)
    rendered = badge.evaluate("""(el, tone) => {
        const style = getComputedStyle(el);
        const expected = document.createElement('span');
        expected.style.backgroundColor = `var(--gc-badge-${tone}-bg)`;
        expected.style.color = `var(--gc-badge-${tone}-fg)`;
        el.append(expected);
        const token = getComputedStyle(expected);
        const result = [style.backgroundColor, style.color, token.backgroundColor, token.color];
        expected.remove();
        return result;
    }""", tone)
    assert rendered[:2] == rendered[2:], (text, rendered)
    return rendered[0]



def fresh_mobile_navigation(page, base, project):
    page.set_viewport_size({"width": 430, "height": 870})
    page.goto(base + "/")
    menu = page.get_by_role("button", name="Toggle navigation")
    expect(menu).to_be_visible(timeout=30000)
    expect(page.locator(".gc-preview-title").get_by_text("Todos", exact=True)).to_be_visible(timeout=30000)
    sidebar = page.locator(".gc-sidebar")
    expect(sidebar).not_to_be_in_viewport()
    menu.click()
    expect(sidebar).to_be_in_viewport()
    sidebar.get_by_text("Settings", exact=True).click()
    expect(page.get_by_text("The interface is in English.")).to_be_visible()
    expect(sidebar).not_to_be_in_viewport()
    page.set_viewport_size({"width": 1560, "height": 970})
    page.goto(base + "/")
    kpis = page.locator(".gc-overview-kpis > .gc-overview-kpi")
    expect(kpis).to_have_count(6, timeout=30000)
    expect(page.locator(".gc-sidebar")).to_be_in_viewport()
    complexity_nav = page.locator('.gc-sidebar a[href="/complexity"]')
    icon = complexity_nav.locator(".q-icon")
    expect(icon).to_have_text("assessment")
    assert icon.evaluate("el => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect().width <= el.getBoundingClientRect().width + 1; }")
    boxes = kpis.evaluate_all("elements => elements.map(el => el.getBoundingClientRect().top)")
    assert max(boxes) - min(boxes) < 2
    kpis.get_by_role("link", name="Open Code Complexity").click()
    expect(page.get_by_text(re.compile(r"files? above the limit$"))).to_be_visible()

    # Leave each route immediately after its initial shell attaches, including
    # a mobile route while the preceding page is still loading its report.
    for width in (430, 1560, 430, 1560):
        page.set_viewport_size({"width": width, "height": 870})
        page.goto(base + "/", wait_until="domcontentloaded")
        page.goto(base + "/settings", wait_until="domcontentloaded")
        expect(page.get_by_text("The interface is in English.")).to_be_visible(timeout=30000)
        if width == 430:
            expect(page.locator(".gc-sidebar")).not_to_be_in_viewport()
            page.get_by_role("button", name="Toggle navigation").click()
            expect(page.locator(".gc-sidebar")).to_be_in_viewport()
        else:
            expect(page.locator(".gc-sidebar")).to_be_in_viewport()


def consistent_previews(page, base, project):
    engine = GroundControlEngine(project)
    for state in TASK_STATES:
        engine.repo.save_task(TaskRecord(id=f"TSK-UI-{state}", goal=f"Browser history {state}",
                                         workflow_id="feature", stage="guidance", state=state))
    engine.repo.rebuild_index()
    mark_verified(engine)
    todos = {status: add_todo(engine, f"Badge {status}", status) for status in TODO_STATES}
    headings = {
        "Spec Tree Grounding": "/specs", "Code Bindings": "/bindings", "Lean & Formal": "/lean",
        "Application Tests": "/verification", "Approvals & Notifications": "/approvals",
        "Code Complexity": "/complexity", "Project Flows": "/flows", "Todos": "/todos",
        "Verification History": "/verification",
    }

    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        page.set_viewport_size({"width": 430 if dark else 1560, "height": 870 if dark else 970})
        page.goto(base + "/")
        # Live Activity draws its own heading, and its page has another name.
        expect(page.locator(".gc-preview-link")).to_have_count(len(headings) + 1, timeout=30000)
        log = page.get_by_role("link", name="Open Activity Log", exact=True)
        expect(log).to_have_attribute("href", "/activity")
        assert log.evaluate("el => el.getBoundingClientRect().width") >= 32
        for title, route in headings.items():
            link = page.get_by_role("link", name=f"Open {title}", exact=True)
            expect(link).to_have_attribute("href", route)
            expect(link.locator(".q-icon")).to_have_text("arrow_forward")
            assert link.evaluate("el => el.getBoundingClientRect().width") >= 32
            heading = link.locator("..")
            expect(heading.locator(".gc-preview-title")).to_have_text(title)
            expect(heading.locator(".gc-preview-title")).not_to_have_attribute("href", re.compile(".*"))
        page.get_by_role("checkbox", name="Show New Todos").click()
        colors = {}
        for status, (text, tone) in TODO_STATES.items():
            row = page.locator(".gc-todo-feed-row").filter(has=page.locator(f'a[href^="/todos/{todos[status]}"]'))
            colors[tone] = assert_badge(row.locator(".q-badge"), text, tone)
        assert len(set(colors.values())) == len(colors), colors
        first = page.get_by_role("link", name="Open Spec Tree Grounding", exact=True)
        first.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        assert first.evaluate("el => el.matches(':focus-visible') && getComputedStyle(el).outlineWidth !== '0px'")
        if dark:
            page.get_by_role("link", name="Open Code Complexity", exact=True).tap()
            expect(page).to_have_url(base + "/complexity")
        colors = []
        for state, tone in TASK_STATES.items():
            page.goto(f"{base}/tasks/TSK-UI-{state}")
            text = state.upper().replace("_", " ")
            colors.append(assert_badge(page.locator(".gc-workflow-state"), text, tone))
        assert len(set(colors)) == len(colors), colors


def continuous_todo_feed(page, base, project):
    engine = GroundControlEngine(project)
    mark_verified(engine)
    for i in range(95):
        add_todo(engine, f"Scroll regression {i}", ("pending", "in_progress", "done")[i % 3])
    expected_order = [todo["id"] for todo in engine.todo_feed(limit=1000)["items"]]
    feed = page.locator(".gc-todo-feed")
    records = feed.locator('a[href^="/todos/"]')
    viewport = feed.locator(".q-scrollarea__container")

    def loaded_ids():
        return records.evaluate_all("links => links.map(link => link.getAttribute('href').split('/').pop().split('#')[0])")

    for width in (1560, 430):
        page.set_viewport_size({"width": width, "height": 870})
        page.goto(base + "/")
        expect(records).to_have_count(45, timeout=30000)
        expect(page.get_by_role("button", name="Load more")).to_have_count(0)
        expect(page.get_by_role("button", name="Previous Todos")).to_have_count(0)

        assert loaded_ids() == expected_order[:45]
        for count in range(45, len(expected_order), 45):
            feed.scroll_into_view_if_needed()
            feed.hover()
            page.mouse.wheel(0, 100000)
            next_count = min(count + 45, len(expected_order))
            expect(records).to_have_count(next_count, timeout=15000)
            assert loaded_ids() == expected_order[:next_count]
            assert viewport.evaluate("el => el.scrollTop") > 0, "Appending reset the scrollbar"

        expect(page.get_by_text(re.compile("End of list"))).to_be_visible()
        feed.hover()
        page.mouse.wheel(0, 100000)
        expect(records.last).to_be_in_viewport()
        # Return through the entire loaded history, not just the previous batch.
        page.mouse.wheel(0, -100000)
        expect(records.first).to_be_in_viewport()
        assert loaded_ids() == expected_order
        assert viewport.evaluate("el => el.scrollTop") == 0
        page.mouse.wheel(0, 100000)
        expect(records.last).to_be_in_viewport()
        assert loaded_ids() == expected_order

    # Who reads the end of the list sees a new Todo without scrolling, and the rows do not move.
    before = viewport.evaluate("el => el.scrollTop")
    new_id = add_todo(engine, "New Todo during refresh", "done")
    expect(records).to_have_count(len(expected_order) + 1, timeout=10000)
    assert loaded_ids() == expected_order + [new_id]
    assert viewport.evaluate("el => el.scrollTop") == before
    feed.hover()
    page.mouse.wheel(0, -100000)
    expect(records.first).to_be_in_viewport()
    # Elsewhere it is loaded by the next scroll at the latest. At the very top it is already in its place.
    last_id = add_todo(engine, "Another Todo during refresh", "done")
    expect(page.get_by_text(re.compile(rf"of {len(expected_order) + 2} todos"))).to_be_visible(timeout=10000)
    page.mouse.wheel(0, 100000)
    expect(records).to_have_count(len(expected_order) + 2)
    assert sorted(loaded_ids()) == sorted([*expected_order, new_id, last_id])
    page.mouse.wheel(0, -100000)
    expect(records.first).to_be_in_viewport()

def hierarchy(page, base, project):
    start = time.monotonic()
    page.goto(base + "/specs/S032")
    tree = page.locator(".q-tree")
    expect(tree).to_be_visible(timeout=30000)
    print("Hierarchy ready", round(time.monotonic() - start, 2), flush=True)
    leaf = tree.get_by_text(re.compile(r"\(S032\)$"))
    expect(leaf).to_be_in_viewport()
    expect(tree.locator(".q-tree__node--selected")).to_contain_text("S032")
    page.get_by_text("Expand all", exact=True).click()
    sibling = tree.get_by_text(re.compile(r"\(S001\)$"))
    expect(sibling).to_be_visible()
    start = time.monotonic()
    sibling.click()
    expect(tree.locator(".q-tree__node--selected")).to_contain_text("S001")
    expect(leaf).to_be_visible()
    print("Selection", round(time.monotonic() - start, 2), flush=True)
    leaf.click()
    expect(tree.locator(".q-tree__node--selected")).to_contain_text("S032")
    search = page.get_by_placeholder("Filter by ID, title, or scope...")
    search.fill("S032")
    expect(tree).to_have_count(0)
    search.fill("")
    expect(leaf).to_be_visible()
    expect(sibling).to_be_visible()
    (project / "README.md").write_text("Live refresh", encoding="utf-8")
    expect(page.get_by_text(re.compile(r"Sync: Live \("))).to_be_visible(timeout=10000)
    expect(sibling).to_be_visible()
    expect(leaf).to_be_in_viewport()
    expect(tree.locator(".q-tree__node--selected")).to_contain_text("S032")


def main():
    with tempfile.TemporaryDirectory() as directory, socket.socket() as sock:
        project = Path(directory)
        for folder in (".spec", "src", "formal"):
            shutil.copytree(
                ROOT / folder,
                project / folder,
                ignore=shutil.ignore_patterns(".lake", "cache", "*.db*", "__pycache__", "todos", "audits"),
            )
        search_by_words(GroundControlEngine(project))
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        base = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [
                str(PYTHON),
                "-c",
                "from groundcontrol.dashboard.app import run_dashboard; "
                f"run_dashboard(project_root='.',port={port},read_only=True,show=False)",
            ],
            cwd=project,
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(base + "/", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            failures = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                for test in (fresh_mobile_navigation, hierarchy, consistent_previews, continuous_todo_feed):
                    page = browser.new_page(viewport={"width": 1560, "height": 970},
                                            has_touch=test is consistent_previews)
                    page.set_default_timeout(6000)
                    try:
                        test(page, base, project)
                        print(test.__name__, "PASS")
                    except Exception as exc:
                        print(test.__name__, str(exc)[:650])
                        failures.append(test.__name__)
                    finally:
                        page.close()
                browser.close()
            assert not failures, failures
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
