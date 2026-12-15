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

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")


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
                for test in (graph, hierarchy):
                    page = browser.new_page(viewport={"width": 1560, "height": 970})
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
