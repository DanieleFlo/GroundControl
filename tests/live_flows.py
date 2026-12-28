"""Live browser checks for TD-0025. Run with uv run --no-project --with playwright python tests/live_flows.py [screenshot-dir]."""

import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
MAIN = "FLW-0001"
STATUS_DESCRIPTION = "Advance task statuses and subtask checkboxes atomically"


def graph_before():
    nodes = [
        {"id": "start", "label": "Receive", "kind": "start", "spec_ids": ["S001"]},
        {"id": "work", "label": "Process", "description": f"{STATUS_DESCRIPTION}.", "spec_ids": ["S001"]},
        {"id": "check", "label": "Valid?", "kind": "decision", "spec_ids": ["S002"]},
        {"id": "cache", "label": "Old Cache", "kind": "store", "spec_ids": ["S002"]},
        {"id": "end", "label": "Respond", "kind": "end", "spec_ids": ["S001"]},
    ]
    edges = [
        {"id": "e1", "source": "start", "target": "work"},
        {"id": "e2", "source": "work", "target": "check"},
        {"id": "e3", "source": "check", "target": "work", "label": "retry"},
        {"id": "e4", "source": "check", "target": "cache"},
        {"id": "e5", "source": "cache", "target": "end"},
    ]
    return nodes, edges


def graph_now():
    nodes, edges = graph_before()
    nodes[1] = {**nodes[1], "description": f"{STATUS_DESCRIPTION}; then record the audit trail.", "spec_ids": ["S001", "S002"]}
    nodes[3] = {"id": "audit", "label": "Audit", "kind": "io", "spec_ids": ["S002"]}
    edges[2] = {**edges[2], "target": "start"}
    edges[3:] = [{"id": "e6", "source": "check", "target": "audit"}, {"id": "e7", "source": "audit", "target": "end"}]
    return nodes, edges


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Flow browser", write_docs=False, write_skills=False)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Handle requests")
    engine.create_node(node_id="S002", kind=NodeKind.spec, title="Validate requests")
    before, now = graph_before(), graph_now()
    engine.create_flow("Request pipeline", *before)
    engine.sync_flow(MAIN, *before, summary="Baseline only")
    engine.sync_flow(MAIN, *now, summary="Audit replaces cache")
    engine.sync_flow(MAIN, *now, summary="Baseline again")
    for index in range(2, 42):
        engine.create_flow(f"Secondary flow {index}", *before)
    engine.update_ui_preferences(favorite_flow_ids=[MAIN])
    return engine


def compare_select(page):
    return page.get_by_label("Compare with", exact=True)


def tones(page, node_id):
    return page.locator(f'[data-node="{node_id}"]')


def open_flow(page, base, flow_id=MAIN):
    page.goto(f"{base}/flows/{flow_id}")
    expect(page.locator("[data-node]").first).to_be_visible(timeout=30000)


def table_and_favorites(page, base, engine):
    open_flow(page, base)
    rows = page.locator(".gc-flow-table-scroll tbody tr")
    cards = page.locator(".gc-flow-card-wrap")
    expect(rows).to_have_count(40)
    expect(cards).to_have_count(1)
    box = page.locator(".gc-flow-table-scroll")
    assert box.evaluate("el => el.scrollHeight > el.clientHeight && el.clientHeight <= 260")
    assert box.bounding_box()["y"] < page.locator(".gc-flow-strip").bounding_box()["y"]
    expect(rows.locator("svg")).to_have_count(0)

    # Favorite round trip by keyboard: the open diagram and keyboard focus are kept.
    box.evaluate("el => { el.scrollTop = 300; }")
    star = page.get_by_role("button", name="Add to favorites: Secondary flow 12")
    star.focus()
    page.keyboard.press("Enter")
    expect(cards).to_have_count(2)
    expect(rows).to_have_count(39)
    unstar = page.get_by_role("button", name="Remove from favorites: Secondary flow 12")
    expect(unstar).to_be_focused()
    assert box.evaluate("el => el.scrollTop") > 100
    assert page.url.endswith(MAIN)
    page.keyboard.press("Enter")
    expect(rows).to_have_count(40)
    expect(page.get_by_role("button", name="Add to favorites: Secondary flow 12")).to_be_focused()

    # A row opens by keyboard and is marked as current.
    opener = page.get_by_role("button", name="FLW-0005 Secondary flow 5", exact=True)
    opener.focus()
    page.keyboard.press("Enter")
    expect(opener).to_have_attribute("aria-current", "true")
    expect(compare_select(page)).to_be_disabled()
    expect(compare_select(page)).to_contain_text("Only one version available")

    engine.update_ui_preferences(favorite_flow_ids=[])
    page.reload()
    expect(page.get_by_text("No favorites yet.")).to_be_visible(timeout=30000)
    engine.update_ui_preferences(favorite_flow_ids=[f["id"] for f in engine.list_flows()])
    page.reload()
    expect(page.get_by_text("All flows are in your favorites.")).to_be_visible(timeout=30000)
    engine.update_ui_preferences(favorite_flow_ids=[MAIN])


def version_choice(page, base, engine):
    open_flow(page, base)
    select, version = compare_select(page), page.get_by_label("Select flow version")
    note = page.locator(".gc-flow-diff-note")
    expect(select).to_have_value("")
    expect(note).to_have_count(0)
    assert select.locator("option").count() == 4
    select.select_option("1")
    expect(note).to_contain_text("Before: v1 → Now: v4")
    select.select_option("3")
    expect(note).to_contain_text("No structural changes")
    expect(page.locator(".gc-flow-changes")).to_have_count(0)

    # An older version is compared with the latest one, and can be shown alone.
    select.select_option("")
    version.select_option("2")
    expect(select).to_have_value("4")
    expect(note).to_contain_text("Before: v2 → Now: v4")
    select.select_option("")
    expect(note).to_have_count(0)
    expect(tones(page, "cache")).to_have_count(1)
    expect(tones(page, "audit")).to_have_count(0)

    # Selecting the compared version never compares a version with itself.
    select.select_option("3")
    version.select_option("3")
    expect(select).to_have_value("4")

    # A live refresh keeps the versions and the view mode.
    select.select_option("1")
    page.get_by_role("button", name="Before", exact=True).click()
    page.evaluate("window.dispatchEvent(new Event('gc-flows-refresh'))")
    page.wait_for_timeout(500)
    expect(select).to_have_value("1")
    expect(page.get_by_role("button", name="Before", exact=True)).to_have_attribute("aria-pressed", "true")

    page.locator(".gc-flow-row-open").first.click()
    expect(note).to_have_count(0)


def before_and_now(page, base, engine):
    open_flow(page, base)
    compare_select(page).select_option("1")
    work, cache, audit = (tones(page, node) for node in ("work", "cache", "audit"))
    expect(work).to_contain_text("NOW · v4")
    expect(work).to_contain_text("BEFORE · v1")
    expect(cache).to_contain_text("ONLY IN v1")
    expect(audit).to_contain_text("NEW · v4")
    old_route = page.locator('[data-edge="me:check->work:before"]')
    new_route = page.locator('[data-edge="me:check->start:now"]')
    expect(old_route).to_contain_text("before: retry")
    expect(new_route).to_contain_text("now: retry")
    assert "danger" not in page.locator(".gc-flow-graph-layer").inner_html()

    page.wait_for_timeout(700)
    place = work.locator(".gc-flow-diff-pair-halo").bounding_box()
    page.get_by_role("button", name="Before", exact=True).click()
    expect(audit).to_have_count(0)
    expect(new_route).to_have_count(0)
    expect(cache).to_have_count(1)
    expect(work).not_to_contain_text("NOW")
    page.get_by_role("button", name="Now", exact=True).click()
    expect(cache).to_have_count(0)
    expect(old_route).to_have_count(0)
    expect(work).not_to_contain_text("BEFORE")
    assert work.locator(".gc-flow-diff-pair-halo").bounding_box() == place

    # The table holds the text that boxes truncate, and a row leads to its box.
    changes = page.locator(".gc-flow-changes")
    expect(changes).to_contain_text(f"{STATUS_DESCRIPTION}.")
    expect(changes).to_contain_text(f"{STATUS_DESCRIPTION}; then record the audit trail.")
    expect(changes).to_contain_text("Valid? → Process")
    changes.get_by_role("button", name="Old Cache", exact=True).click()
    expect(cache).to_have_class("gc-flow-node-group gc-flow-node-highlighted")

    page.get_by_role("button", name="Macro", exact=True).click()
    expect(page.locator(".gc-flow-graph-layer")).to_contain_text("~1")


def legend(page):
    return set(page.locator("[data-legend]").evaluate_all("items => items.map(i => i.dataset.legend)"))


def legend_matches_the_diagram(page, base, engine):
    open_flow(page, base)
    page.get_by_role("button", name="Full Detail", exact=True).click()
    page.wait_for_timeout(700)
    assert legend(page) == {"neutral"}
    page.get_by_role("button", name="Macro", exact=True).click()
    page.wait_for_timeout(700)
    assert "cluster" in legend(page)
    compare_select(page).select_option("1")
    page.wait_for_timeout(700)
    assert legend(page) == {"before", "now", "added", "neutral"}
    page.get_by_role("button", name="Now", exact=True).click()
    page.wait_for_timeout(200)
    assert legend(page) == {"now", "added", "neutral"}


def visible_share(page):
    """Share of diagram boxes that show at least 40 px of each side inside the stage."""
    page.wait_for_timeout(900)
    return page.evaluate(
        """() => {
          const s = document.querySelector('.gc-flow-stage').getBoundingClientRect();
          const boxes = [...document.querySelectorAll('[data-node]')].map(n => n.getBoundingClientRect());
          const inside = boxes.filter(b => {
            const w = Math.min(b.right, s.right) - Math.max(b.left, s.left);
            const h = Math.min(b.bottom, s.bottom) - Math.max(b.top, s.top);
            return w >= 40 && h >= 40;
          });
          return boxes.length ? inside.length / boxes.length : 0;
        }"""
    )


def zoom_keeps_the_graph_visible(page, base, engine):
    macro, detail, zoom_in = (
        page.get_by_role("button", name=name, exact=True) for name in ("Macro", "Full Detail", "Zoom in")
    )
    results = {}
    # Buttons: zoom in from Macro until the detailed level takes over.
    open_flow(page, base)
    macro.click()
    page.wait_for_timeout(900)
    for _ in range(12):
        if "gc-flow-btn-primary" in detail.get_attribute("class"):
            break
        zoom_in.click()
        page.wait_for_timeout(60)
    results["buttons"] = visible_share(page)

    # Buttons at a fixed level zoom around the middle of the stage.
    detail.click()
    page.wait_for_timeout(900)
    zoom_in.click()
    zoom_in.click()
    results["two steps"] = visible_share(page)

    # A fast wheel burst from a corner crosses every level.
    macro.click()
    page.wait_for_timeout(900)
    stage = page.locator(".gc-flow-stage").bounding_box()
    page.mouse.move(stage["x"] + 60, stage["y"] + stage["height"] - 90)
    for _ in range(14):
        page.mouse.wheel(0, -100)
        page.wait_for_timeout(25)
    results["wheel"] = visible_share(page)

    # Zoom in, then pick the detailed level by hand.
    macro.click()
    page.wait_for_timeout(900)
    zoom_in.click()
    detail.click()
    results["level button"] = visible_share(page)

    # Dragging far away cannot lose the diagram.
    for _ in range(4):
        page.mouse.move(stage["x"] + 60, stage["y"] + 90)
        page.mouse.down()
        page.mouse.move(stage["x"] + 900, stage["y"] + stage["height"] - 10, steps=4)
        page.mouse.up()
    results["drag"] = visible_share(page)
    print("visible share", results)
    assert results["buttons"] == results["level button"] == 1
    assert min(results.values()) > 0, results


def themes_and_narrow_screen(page, base, engine):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in ((1440, 1000), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            open_flow(page, base)
            compare_select(page).select_option("1")
            expect(tones(page, "cache")).to_contain_text("ONLY IN v1")
            page.wait_for_timeout(700)
            page.get_by_role("button", name="Now", exact=True).click(trial=True)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            star = page.locator(".gc-flow-star-inline").first
            star.scroll_into_view_if_needed()
            right = star.bounding_box()
            assert right["x"] + right["width"] <= width
            if len(sys.argv) > 1:
                name = f"{'dark' if dark else 'light'}-{width}"
                page.screenshot(path=Path(sys.argv[1]) / f"{name}.png", full_page=True)
                page.locator(".gc-flow-stage").screenshot(path=Path(sys.argv[1]) / f"{name}-stage.png")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, socket.socket() as sock:
        project = Path(directory)
        engine = seed(project)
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
                for test in (table_and_favorites, version_choice, before_and_now, legend_matches_the_diagram, zoom_keeps_the_graph_visible, themes_and_narrow_screen):
                    page = browser.new_page(viewport={"width": 1440, "height": 1000})
                    page.set_default_timeout(6000)
                    errors = []
                    page.on("pageerror", lambda exc, found=errors: found.append(str(exc)))
                    try:
                        test(page, base, engine)
                        assert not errors, errors
                        print(test.__name__, "PASS")
                    except Exception as exc:
                        print(test.__name__, str(exc)[:900], errors[:3])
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
