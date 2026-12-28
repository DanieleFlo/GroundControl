"""Live browser checks for Project Flows. Run with uv run --no-project --with playwright python tests/live_flows.py [screenshot-dir]."""

import socket
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
MAIN = "FLW-0001"
OTHERS = 120
BATCH = 45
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
    for index in range(2, OTHERS + 2):
        engine.create_flow(f"Secondary flow {index}", *before)
    engine.update_ui_preferences(favorite_flow_ids=[MAIN])
    return engine


def compare_select(page):
    return page.get_by_label("Compare with", exact=True)


def clear_button(page):
    return page.get_by_role("button", name="Clear comparison")


def fit_button(page):
    return page.get_by_role("button", name="Fit", exact=True)


def tones(page, node_id):
    return page.locator(f'[data-node="{node_id}"]')


def open_flow(page, base, flow_id=MAIN):
    page.goto(f"{base}/flows/{flow_id}")
    expect(page.locator("[data-node]").first).to_be_visible(timeout=30000)


def table_and_favorites(page, base, engine):
    open_flow(page, base)
    rows = page.locator(".gc-flow-table-scroll tbody tr")
    cards = page.locator(".gc-flow-card-wrap")
    expect(rows).to_have_count(BATCH)
    expect(cards).to_have_count(1)
    expect(page.get_by_text(f"1–{BATCH} of {OTHERS} flows")).to_be_visible()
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
    expect(rows).to_have_count(BATCH)
    expect(page.get_by_role("button", name="Add to favorites: Secondary flow 12")).to_have_count(0)
    unstar = page.get_by_role("button", name="Remove from favorites: Secondary flow 12")
    expect(unstar).to_be_focused()
    assert box.evaluate("el => el.scrollTop") > 100
    assert page.url.endswith(MAIN)
    page.keyboard.press("Enter")
    expect(cards).to_have_count(1)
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


def batches_and_deep_links(page, base, engine):
    last = f"FLW-{OTHERS + 1:04d}"
    open_flow(page, base, last)
    expect(page.locator(".gc-flow-svg-viewport")).to_have_attribute("aria-label", f"Secondary flow {OTHERS + 1} logical diagram")
    rows, box = page.locator(".gc-flow-table-scroll tbody tr"), page.locator(".gc-flow-table-scroll")
    height = box.bounding_box()["height"]
    page.route("**/gc-flow", lambda route: route.abort())
    box.evaluate("el => { el.scrollTop = el.scrollHeight; }")
    page.get_by_role("button", name="Retry").wait_for()
    page.unroute("**/gc-flow")
    page.get_by_role("button", name="Retry").click()
    expect(rows).to_have_count(2 * BATCH)
    page.evaluate("window.dispatchEvent(new Event('gc-flows-refresh'))")
    page.wait_for_timeout(400)
    expect(rows).to_have_count(2 * BATCH)
    box.evaluate("el => { el.scrollTop = el.scrollHeight; }")
    expect(rows).to_have_count(OTHERS)
    ids = page.locator(".gc-flow-table-scroll .gc-flow-row-id").all_inner_texts()
    assert len(set(ids)) == OTHERS and ids == sorted(ids)
    assert box.bounding_box()["height"] == height
    assert page.get_by_role("button", name=f"{last} Secondary").get_attribute("aria-current") == "true"

    # An unknown flow gives way to the first one.
    open_flow(page, base, "FLW-9999")
    expect(page.locator(".gc-flow-svg-viewport")).to_have_attribute("aria-label", "Request pipeline logical diagram")
    expect(page.get_by_role("alert")).to_have_count(0)

    # The Overview table grows in the same way.
    page.goto(base)
    table = page.locator(".gc-overview-flows-scroll")
    expect(table.locator("tbody tr")).to_have_count(BATCH, timeout=30000)
    for count in (2 * BATCH, OTHERS + 1):
        table.evaluate("el => { el.scrollTop = el.scrollHeight; }")
        expect(table.locator("tbody tr")).to_have_count(count)
    assert table.evaluate("el => el.clientHeight") <= 330


def fit_reflects_the_camera(page, base, engine):
    open_flow(page, base)
    fit = fit_button(page)

    def enabled():
        expect(fit).to_have_attribute("aria-disabled", "false")

    def disabled():
        expect(fit).to_have_attribute("aria-disabled", "true")

    disabled()
    page.get_by_role("button", name="Zoom in").click()
    enabled()
    fit.focus()
    page.keyboard.press("Enter")
    disabled()
    expect(fit).to_be_focused()
    page.locator(".gc-flow-stage").evaluate("el => el.scrollIntoView({ block: 'center' })")
    stage = page.locator(".gc-flow-stage").bounding_box()
    page.mouse.move(stage["x"] + 300, stage["y"] + stage["height"] - 120)
    page.mouse.down()
    page.mouse.move(stage["x"] + 340, stage["y"] + stage["height"] - 140)
    page.mouse.up()
    enabled()
    page.get_by_role("button", name="Macro", exact=True).click()
    disabled()
    page.evaluate("window.dispatchEvent(new Event('gc-flows-refresh'))")
    page.wait_for_timeout(400)
    disabled()
    page.get_by_role("button", name="Collapse flow metadata panel").click()
    disabled()
    icons = page.locator(".gc-flow-toolbar .material-icons").all_inner_texts()
    assert icons[:2] == ["fit_screen", "crop_square"] and icons[-1] == "apps", icons


def assert_actions_in_top_right(page):
    panel = page.locator(".gc-flow-overlay").bounding_box()
    badge = page.locator(".gc-flow-overlay .gc-flow-badge").bounding_box()
    buttons = [b.bounding_box() for b in page.locator(".gc-flow-overlay-row button").all()]
    middle = badge["y"] + badge["height"] / 2
    assert len(buttons) >= 3 and all(abs(b["y"] + b["height"] / 2 - middle) <= 2 for b in buttons), buttons
    assert panel["x"] + panel["width"] - max(b["x"] + b["width"] for b in buttons) <= 16
    assert min(b["x"] for b in buttons) > badge["x"] + badge["width"]


def panel_actions(page, base, engine):
    page.add_init_script("Object.defineProperty(navigator, 'clipboard', {value: {writeText: async t => { window.copied = t; }}})")
    open_flow(page, base)
    sync = page.get_by_role("button", name="Copy sync prompt")
    expect(page.get_by_role("button", name="Copy modify prompt")).to_be_visible()
    expect(sync).to_have_count(0)  # The flow is in sync.
    engine.update_node("S001", {"title": "Handle requests again"})
    open_flow(page, base)
    expect(sync).to_be_visible()
    for name, icon in (("Copy sync prompt", "play_arrow"), ("Copy modify prompt", "edit_note")):
        button = page.get_by_role("button", name=name)
        expect(button.locator(".material-icons")).to_have_text(icon)
        button.click()
        expect(button.locator(".material-icons")).to_have_text("check")
        assert MAIN in page.evaluate("window.copied")
    expect(page.get_by_role("button", name="Delete flow")).to_have_count(0)  # Read-only dashboard.


def skeleton_covers_loading(page, base, engine):
    empty = page.get_by_text("All flows are in your favorites.").or_(page.get_by_text("No favorites yet."))
    seen = []

    def slow(route):
        seen.append(empty.count())
        page.wait_for_timeout(500)
        if '"feed"' in route.request.post_data:
            seen.append(page.locator(".gc-flow-loading").count())
        route.continue_()

    page.route("**/gc-flow", slow)
    open_flow(page, base)
    page.unroute("**/gc-flow")
    assert seen and seen[0] == 0 and 1 in seen, seen
    expect(page.locator(".gc-loading")).to_have_count(0)

    held = []
    page.route("**/gc-flow", lambda route: held.append(route))
    page.locator(".gc-flow-row-open").first.click()
    expect(page.locator(".gc-flow-stage-loading")).to_be_visible()
    expect(page.locator(".gc-flow-table-scroll")).to_be_visible()
    held.pop().abort()
    expect(page.locator(".gc-flow-stage-loading")).to_have_count(0)
    expect(page.get_by_role("alert")).to_be_visible()
    page.evaluate("window.dispatchEvent(new Event('gc-flows-refresh'))")
    page.wait_for_timeout(300)
    expect(page.locator(".gc-loading")).to_have_count(0)


def delete_dialog(page, base, engine):
    """Uses a second, writable server on the same temporary project."""
    engine.create_flow("Disposable", *graph_before())
    target = engine.list_flows()[-1]["id"]
    engine.update_node("S001", {"title": "Handle requests again"})  # Out of sync shows all four buttons.
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        open_flow(page, base, target)
        delete = page.get_by_role("button", name="Delete flow")
        assert_actions_in_top_right(page)
        delete.click()
        dialog = page.get_by_role("dialog", name="Delete Project Flow?")
        box = dialog.bounding_box()
        view = page.evaluate("[document.documentElement.clientWidth, window.innerHeight]")
        assert abs(box["x"] + box["width"] / 2 - view[0] / 2) <= 8, (box, view)
        assert abs(box["y"] + box["height"] / 2 - view[1] / 2) <= 2, (box, view)
        backdrop = dialog.evaluate("el => getComputedStyle(el, '::backdrop').backgroundColor")
        assert "0.65" in backdrop, backdrop
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(delete).to_be_focused()
    delete.click()
    page.get_by_role("button", name="Delete Flow", exact=True).click()
    expect(page.locator(".gc-flow-svg-viewport")).to_have_attribute("aria-label", "Request pipeline logical diagram")
    assert engine.flows.get_flow(target) is None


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
    clear_button(page).click()
    expect(clear_button(page)).to_have_count(0)
    expect(select).to_be_focused()
    version.select_option("2")
    expect(select).to_have_value("4")
    expect(note).to_contain_text("Before: v2 → Now: v4")
    clear_button(page).click()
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
    for _ in range(20):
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
    for _ in range(30):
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
    assert results["level button"] == 1
    assert min(results.values()) > 0, results


def wide_graph(steps=36):
    nodes = [
        {"id": f"s{i:02d}", "label": f"Step {i:02d}", "spec_ids": ["S001" if i % 2 else "S002"]}
        for i in range(steps)
    ]
    edges = [
        {"id": f"e{i}", "source": f"s{i:02d}", "target": f"s{i + 1:02d}"} for i in range(steps - 1)
    ]
    return nodes, edges


def camera(page):
    """Active level, zoom, on-screen size of the smallest title, and the steps near the stage center."""
    return page.evaluate(
        """() => {
          const texts = [...document.querySelectorAll('[data-node] text')]
            .filter(t => ['600', '700'].includes(t.getAttribute('font-weight')) && +t.getAttribute('font-size') > 10);
          const zoom = texts[0].getScreenCTM().a;
          const active = document.querySelector('.gc-flow-btn-icon.gc-flow-btn-primary');
          const s = document.querySelector('.gc-flow-stage').getBoundingClientRect();
          const steps = texts.filter(t => /Step/.test(t.textContent)).map(t => {
            const b = t.getBoundingClientRect();
            return [Math.hypot(b.x + b.width / 2 - s.x - s.width / 2, b.y + b.height / 2 - s.y - s.height / 2), t.textContent.trim()];
          }).sort((a, b) => a[0] - b[0]);
          return {
            level: active.lastChild.textContent.trim(), zoom,
            title: Math.min(...texts.map(t => +t.getAttribute('font-size'))) * zoom,
            near: steps.slice(0, 3).map(s => +s[1].match(/\\d+$/)[0]),
          };
        }"""
    )


def zoom_waits_for_readable_text(page, base, engine):
    wide = engine.create_flow("Very wide flow", *wide_graph()).id
    macro = page.get_by_role("button", name="Macro", exact=True)
    levels = page.locator(".gc-flow-toolbar .gc-flow-btn-icon").all_inner_texts

    for width, step in ((1440, "wheel"), (1440, "button"), (390, "button")):
        page.set_viewport_size({"width": width, "height": 1000})
        open_flow(page, base, wide)
        page.locator(".gc-flow-stage").evaluate("el => el.scrollIntoView({ block: 'center' })")
        stage = page.locator(".gc-flow-stage").bounding_box()
        middle = (stage["x"] + stage["width"] / 2, stage["y"] + stage["height"] / 2)

        def zoom(direction, step=step):
            if step == "wheel":
                page.mouse.wheel(0, -100 * direction)
            else:
                page.get_by_role("button", name="Zoom in" if direction > 0 else "Zoom out").click()
            page.wait_for_timeout(40)

        macro.click()
        page.mouse.move(*middle)
        page.wait_for_timeout(600)
        before, readable, switches = camera(page), 0, []
        for _ in range(60):
            zoom(1)
            now = camera(page)
            if now["level"] != before["level"]:
                page.wait_for_timeout(600)
                now = camera(page)
                switches.append((before, now))
                assert before["title"] >= 12 and readable >= 2, (width, step, before, readable)
                assert now["title"] >= 11.9, (width, step, now)
                assert abs(before["near"][0] - now["near"][0]) <= 3, (before, now)
                readable = 0
            readable += now["title"] >= 11.9
            before = now
        assert len(switches) == len(levels()) - 2, switches  # Fit is the other icon button.
        assert before["zoom"] <= 2.61

        # Small movements after the last switch do not flip the level; a long zoom out reaches Macro.
        zoom(-1)
        zoom(1)
        assert camera(page)["level"] == before["level"]
        for _ in range(90):
            if camera(page)["level"] == "Macro":
                break
            zoom(-1)
        page.wait_for_timeout(500)
        assert camera(page)["level"] == "Macro", camera(page)

    # A diagram that is readable at the fit position still switches at 1.42 times the fit zoom.
    page.set_viewport_size({"width": 1440, "height": 1000})
    open_flow(page, base)
    macro.click()
    page.wait_for_timeout(600)
    fit = camera(page)
    assert fit["title"] >= 12, fit
    zooms = []
    while camera(page)["level"] == "Macro" and len(zooms) < 6:
        zooms.append(camera(page)["zoom"])
        page.get_by_role("button", name="Zoom in").click()
        page.wait_for_timeout(100)
    assert zooms[-1] <= 1.42 * fit["zoom"] < zooms[-1] * 1.2, (fit, zooms)


def overlaps(page, first, second):
    a, b = page.locator(first).bounding_box(), page.locator(second).bounding_box()
    return (
        min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]) > 1
        and min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"]) > 1
    )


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
            assert page.locator(".gc-flow-stage .gc-flow-legend").count() == 1
            assert not overlaps(page, ".gc-flow-legend", ".gc-flow-toolbar")
            assert not overlaps(page, ".gc-flow-legend", ".gc-flow-overlay")
            page.locator(".gc-flow-spec-chip").first.dispatch_event("click")
            page.wait_for_timeout(350)
            assert not overlaps(page, ".gc-flow-legend", ".gc-flow-spec-popover")
            page.get_by_role("button", name="Close specification popover").click()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            star = page.locator(".gc-flow-star-inline").first
            star.scroll_into_view_if_needed()
            right = star.bounding_box()
            assert right["x"] + right["width"] <= width
            if len(sys.argv) > 1:
                name = f"{'dark' if dark else 'light'}-{width}"
                page.screenshot(path=Path(sys.argv[1]) / f"{name}.png", full_page=True)
                page.locator(".gc-flow-stage").screenshot(path=Path(sys.argv[1]) / f"{name}-stage.png")


READ_ONLY = (
    (table_and_favorites, fit_reflects_the_camera),
    (batches_and_deep_links, panel_actions, skeleton_covers_loading),
    (version_choice, before_and_now, legend_matches_the_diagram),
    (zoom_keeps_the_graph_visible,),
    (themes_and_narrow_screen,),
    (zoom_waits_for_readable_text,),
)
WRITABLE = (delete_dialog,)


def run_group(tests, read_only):
    """Run one group on its own project and server, so that groups can run at the same time."""
    failures = []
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
                f"run_dashboard(project_root='.',port={port},read_only={read_only},show=False)",
            ],
            cwd=project,
        )
        try:
            for _ in range(200):
                try:
                    with urlopen(base + "/", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                for test in tests:
                    page = browser.new_page(viewport={"width": 1440, "height": 1000})
                    page.set_default_timeout(6000)
                    errors = []
                    page.on("pageerror", lambda exc, found=errors: found.append(str(exc)))
                    try:
                        test(page, base, engine)
                        assert not errors, errors
                        print(test.__name__, "PASS", flush=True)
                    except Exception as exc:
                        line = traceback.extract_tb(exc.__traceback__)[1].lineno
                        print(test.__name__, f"line {line}", str(exc)[:900], errors[:3], flush=True)
                        failures.append(test.__name__)
                    finally:
                        page.close()
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    return failures


def main():
    groups = [(tests, True) for tests in READ_ONLY] + [(WRITABLE, False)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        failures = [name for found in pool.map(run_group, *zip(*groups, strict=True)) for name in found]
    assert not failures, failures


if __name__ == "__main__":
    main()
