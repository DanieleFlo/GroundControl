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

from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import TaskRecord
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")



def fresh_mobile_navigation(page, base, project):
    page.set_viewport_size({"width": 430, "height": 870})
    page.goto(base + "/")
    menu = page.get_by_role("button", name="Toggle navigation")
    expect(menu).to_be_visible(timeout=30000)
    expect(page.get_by_text("Workflow Tasks", exact=True)).to_be_visible(timeout=30000)
    sidebar = page.locator(".gc-sidebar")
    expect(sidebar).not_to_be_in_viewport()
    menu.click()
    expect(sidebar).to_be_in_viewport()
    sidebar.get_by_text("Settings", exact=True).click()
    expect(page.get_by_text("Appearance & language")).to_be_visible()
    expect(page.get_by_text("Language: English")).to_be_visible()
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
    expect(page.get_by_text(re.compile(r"Threshold:"))).to_be_visible()

    # Leave each route immediately after its initial shell attaches, including
    # a mobile route while the preceding page is still loading its report.
    for width in (430, 1560, 430, 1560):
        page.set_viewport_size({"width": width, "height": 870})
        page.goto(base + "/", wait_until="domcontentloaded")
        page.goto(base + "/settings", wait_until="domcontentloaded")
        expect(page.get_by_text("Appearance & language")).to_be_visible(timeout=30000)
        if width == 430:
            expect(page.locator(".gc-sidebar")).not_to_be_in_viewport()
            page.get_by_role("button", name="Toggle navigation").click()
            expect(page.locator(".gc-sidebar")).to_be_in_viewport()
        else:
            expect(page.locator(".gc-sidebar")).to_be_in_viewport()


def consistent_previews(page, base, project):
    engine = GroundControlEngine(project)
    states = {
        "proposed": "mutable", "active": "info", "blocked_on_approval": "warning",
        "completed": "positive", "cancelled": "neutral",
    }
    for i in range(65):
        engine.repo.save_task(TaskRecord(id=f"TSK-UI-{i:03}", goal=f"Browser history {i}",
                                         workflow_id="feature", stage="guidance",
                                         state=list(states)[i % len(states)]))
    engine.repo.rebuild_index()
    headings = {
        "Spec Tree Grounding": "/specs", "Code Bindings": "/bindings", "Lean & Formal": "/lean",
        "Application Tests": "/verification", "Approvals & Notifications": "/approvals",
        "Code Complexity": "/complexity", "Workflow Tasks": "/workflows", "Verification History": "/verification",
    }

    def assert_badges(container):
        colors = []
        for state, tone in states.items():
            badge = container.locator(f".gc-workflow-state.gc-badge-{tone}").first
            expect(badge).to_have_text(state.upper().replace("_", " "))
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
            assert rendered[:2] == rendered[2:], (state, rendered)
            colors.append(rendered[0])
        assert len(set(colors)) == len(states)

    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        page.set_viewport_size({"width": 430 if dark else 1560, "height": 870 if dark else 970})
        page.goto(base + "/")
        expect(page.locator(".gc-preview-link")).to_have_count(8, timeout=30000)
        for title, route in headings.items():
            link = page.get_by_role("link", name=f"Open {title}", exact=True)
            expect(link).to_have_attribute("href", route)
            expect(link.locator(".q-icon")).to_have_text("arrow_forward")
            assert link.evaluate("el => el.getBoundingClientRect().width") >= 32
            heading = link.locator("..")
            expect(heading.locator(".gc-preview-title")).to_have_text(title)
            expect(heading.locator(".gc-preview-title")).not_to_have_attribute("href", re.compile(".*"))
        assert_badges(page.locator(".gc-task-feed"))
        first = page.get_by_role("link", name="Open Spec Tree Grounding", exact=True)
        first.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        assert first.evaluate("el => el.matches(':focus-visible') && getComputedStyle(el).outlineWidth !== '0px'")
        if dark:
            page.get_by_role("link", name="Open Code Complexity", exact=True).tap()
            expect(page).to_have_url(base + "/complexity")
        page.goto(base + "/workflows")
        expect(page.locator(".gc-workflow-state").first).to_be_visible(timeout=30000)
        assert_badges(page)
        page.goto(base + "/tasks/TSK-UI-064")
        expect(page.locator(".gc-workflow-state")).to_have_text("CANCELLED", timeout=30000)


def continuous_task_history(page, base, project):
    engine = GroundControlEngine(project)
    for i in range(137):
        engine.repo.save_task(TaskRecord(id=f"TSK-SCROLL-{i:03}", goal=f"Scroll regression {i}",
                                         workflow_id="feature", stage="guidance"))
    engine.repo.rebuild_index()
    expected_order = [task.id for task in engine.task_feed(offset=0, limit=1000)["items"]]
    feed = page.locator(".gc-task-feed")
    records = feed.locator('a[href^="/tasks/"]')
    viewport = feed.locator(".q-scrollarea__container")

    def loaded_ids():
        return records.evaluate_all("links => links.map(link => link.getAttribute('href').split('/').pop())")

    for width in (1560, 430):
        page.set_viewport_size({"width": width, "height": 870})
        page.goto(base + "/")
        expect(records).to_have_count(45, timeout=30000)
        expect(page.get_by_role("button", name="Load more")).to_have_count(0)
        expect(page.get_by_role("button", name="Previous tasks")).to_have_count(0)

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

    # A live insertion at the bottom must not clear, reorder, or jump the loaded history.
    before = viewport.evaluate("el => el.scrollTop")
    engine.repo.save_task(TaskRecord(id="TSK-SCROLL-NEW", goal="New task during refresh",
                                     workflow_id="feature", stage="guidance"))
    expect(page.get_by_text(re.compile(rf"of {len(expected_order) + 1} tasks"))).to_be_visible(timeout=10000)
    assert loaded_ids() == expected_order
    assert viewport.evaluate("el => el.scrollTop") == before
    feed.hover()
    page.mouse.wheel(0, -100000)
    expect(records.first).to_be_in_viewport()
    page.mouse.wheel(0, 100000)
    expect(records).to_have_count(len(expected_order) + 1)
    assert loaded_ids() == expected_order + ["TSK-SCROLL-NEW"]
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


def assert_graph_toolbar(page):
    panel = page.locator(".gc-graph-map")
    toolbar = panel.get_by_role("group", name="Graph navigation")
    expect(toolbar.get_by_role("button")).to_have_count(3)
    for label in ("Back", "Full graph", "Reset view"):
        expect(toolbar.get_by_text(label, exact=True)).to_be_visible()
    # Sample all bounds in one frame after the responsive drawer releases its width.
    page.wait_for_function(
        """() => {
            const panel = document.querySelector('.gc-graph-map');
            const canvas = panel.querySelector('canvas')?.getBoundingClientRect();
            const button = panel.querySelector('.gc-graph-actions button:last-of-type')?.getBoundingClientRect();
            const box = panel.getBoundingClientRect();
            if (!canvas || !button || box.width < Math.min(300, innerWidth * .65)) return false;
            const gap = box.right - button.right;
            return gap >= 0 && gap <= 20 && button.top >= box.top &&
                   button.top - box.top <= 60 && button.bottom <= canvas.top &&
                   canvas.left >= box.left && canvas.right <= box.right && box.right <= innerWidth &&
                   canvas.width >= box.width - 40;
        }"""
    )


def graph(page, base, project):
    start = time.monotonic()
    page.goto(base + "/graph")
    summary = page.get_by_text(re.compile(r"Showing \d+ nodes"))
    expect(summary).to_be_visible(timeout=30000)
    print("Graph ready", round(time.monotonic() - start, 2), summary.inner_text(), flush=True)
    assert int(summary.inner_text().split()[1]) <= 16
    expect(page.locator("canvas").first).to_be_visible()
    assert_graph_toolbar(page)
    page.get_by_text("Full graph", exact=True).click()
    expect(summary).to_contain_text(
        f"Showing {len(list((project / '.spec/nodes').glob('*.json')))} nodes"
    )
    directory = page.locator(".gc-graph-directory")
    expect(directory.get_by_role("button")).to_have_count(
        len(list((project / ".spec/nodes").glob("*.json")))
    )
    directory.get_by_text(re.compile(r"Route-specific dashboard loading skeletons .*S032")).click()
    expect(summary).to_contain_text("S032 and direct neighbors")
    page.locator(".gc-graph-link").get_by_text(re.compile(r"\(S007\)$")).first.click()
    expect(summary).to_contain_text("S007 and direct neighbors")
    trail = page.locator(".gc-graph-path")
    page.locator(".gc-graph-link").get_by_text(re.compile(r"\(DOM003\)$")).first.click()
    expect(trail).to_contain_text(re.compile("S032.*S007.*DOM003"))
    expect(trail.locator("[aria-current=step]")).to_contain_text("DOM003")
    page.set_viewport_size({"width": 430, "height": 870})
    expect(page.locator("canvas").first).to_be_visible()
    assert_graph_toolbar(page)
    trail.get_by_role("button", name=re.compile("S007")).click()
    expect(trail).not_to_contain_text("DOM003")
    page.set_viewport_size({"width": 1560, "height": 970})
    page.get_by_text("Back", exact=True).click()
    expect(summary).to_contain_text("S032 and direct neighbors")
    page.get_by_text("Back", exact=True).click()
    expect(summary).to_contain_text("Full graph")
    search = page.get_by_placeholder("Find by ID or title")
    search.fill("dashboard loading skeletons")
    page.get_by_text("Explore", exact=True).click()
    expect(summary).to_contain_text("S032")
    page.get_by_text("Full graph", exact=True).click()
    expect(summary).to_contain_text("Full graph")
    search.fill("s032")
    search.press("Enter")
    expect(summary).to_contain_text("S032")
    page.get_by_text("Run Impact", exact=True).click()
    expect(page.get_by_text("Impact Summary (S032)", exact=True)).to_be_visible()
    page.get_by_text("Reset view", exact=True).click()
    expect(summary).to_contain_text("Overview")
    expect(search).to_have_value("")
    search.fill("nonexistent-node")
    search.press("Enter")
    expect(page.get_by_text("No matching node.", exact=True)).to_be_visible()


def main():
    with tempfile.TemporaryDirectory() as directory, socket.socket() as sock:
        project = Path(directory)
        for folder in (".spec", "src", "formal"):
            shutil.copytree(
                ROOT / folder,
                project / folder,
                ignore=shutil.ignore_patterns(".lake", "cache", "*.db*", "__pycache__"),
            )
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
                for test in (fresh_mobile_navigation, graph, hierarchy, consistent_previews, continuous_task_history):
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
