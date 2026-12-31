"""Live browser checks for the way from a flow to the code. Run with uv run --no-sync --with playwright python tests/live_descent.py [screenshot-dir]."""

import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from live_audits import LOW_CONTRAST
from live_flows import PYTHON
from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import EdgeType, NodeKind
from groundcontrol.services.engine import GroundControlEngine

FLOW = "FLW-0001"


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Descent browser", write_docs=False, write_skills=False)
    search_by_words(engine)
    (project / "src").mkdir()
    for number in range(12):
        body = "".join(f"def step_{n}():\n    return {n}\n\n\n" for n in range(6))
        (project / f"src/part_{number}.py").write_text(body, encoding="utf-8")
    for spec_id, title in (
        ("S001", "Handle requests"), ("S002", "Read requests"), ("S003", "Check the format"), ("S004", "Gone later"),
        ("S005", "Without anything below"),
    ):
        engine.create_node(node_id=spec_id, kind=NodeKind.spec, title=title, payload={"intent": f"{title} in time."})
    engine.add_edge(source="S001", target="S002", edge_type=EdgeType.parent_of)
    engine.add_edge(source="S003", target="S002", edge_type=EdgeType.refines)
    engine.add_edge(source="S002", target="S001", edge_type=EdgeType.depends_on)
    for number in range(12):
        engine.bindings.register_binding("S001", f"src/part_{number}.py", f"part_{number}.step_0")
    engine.bindings.register_binding("S003", "src/part_0.py", "part_0.step_1")
    engine.bindings.register_binding("S003", "src/part_0.py", "part_0.step_2")
    nodes = [
        {"id": "start", "label": "Receive", "kind": "start", "spec_ids": ["S001"]},
        {"id": "work", "label": "Process", "spec_ids": ["S004", "S005"]},
        {"id": "end", "label": "Respond", "kind": "end", "spec_ids": ["S001"]},
    ]
    edges = [{"id": "e1", "source": "start", "target": "work"}, {"id": "e2", "source": "work", "target": "end"}]
    engine.create_flow("Request pipeline", nodes, edges)
    engine.repo.delete_node("S004")
    return engine


def columns(page):
    return page.locator(".gc-descent-column")


def open_spec(page, base, spec_id):
    page.goto(f"{base}/flows/{FLOW}")
    page.get_by_role("button", name="Full Detail").click(timeout=30000)
    chip = page.locator(f'[data-spec="{spec_id}"]').first
    expect(chip).to_be_attached(timeout=30000)
    page.wait_for_timeout(500)
    chip.focus()
    page.keyboard.press("Enter")
    expect(columns(page).first).to_have_attribute("aria-busy", "false")


def choose(page, *names):
    for name in names:
        columns(page).last.locator(".gc-descent-item").filter(has_text=name).first.click()
        expect(columns(page).last).to_have_attribute("aria-busy", "false")


def descend_to_the_source(page, base):
    open_spec(page, base, "S001")
    expect(columns(page).last.locator(".gc-descent-item")).to_have_count(13)
    expect(columns(page).last.locator(".gc-descent-item").first).to_contain_text("1 below")
    # A dependency is not below.
    choose(page, "S002")
    expect(columns(page).last.locator(".gc-descent-item")).to_have_count(1)
    choose(page, "S003", "src/part_0.py", "step_2")
    expect(columns(page)).to_have_count(5)
    expect(page.locator(".gc-descent pre")).to_contain_text("def step_2():")
    for index in range(5):
        expect(columns(page).nth(index)).to_be_visible()
    # The whole diagram stays above the panel.
    canvas = page.locator(".gc-flow-canvas").bounding_box()
    for node in page.locator("[data-node]").all():
        box = node.bounding_box()
        assert box["y"] >= canvas["y"] and box["y"] + box["height"] <= canvas["y"] + canvas["height"], (box, canvas)
    panel = page.locator(".gc-descent").bounding_box()
    assert panel["y"] >= canvas["y"] + canvas["height"] - 1
    # One action goes back to any earlier step.
    page.get_by_role("navigation", name="Opened steps").get_by_role("button", name="S002").click()
    expect(columns(page)).to_have_count(2)


def keyboard_only(page, base):
    open_spec(page, base, "S001")
    expect(columns(page).first).to_be_focused()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    expect(columns(page).nth(1)).to_be_focused()
    page.keyboard.press("Escape")
    expect(columns(page)).to_have_count(1)
    expect(page.locator('[data-key="spec:S002"]')).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.locator(".gc-descent-item").nth(1)).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator(".gc-descent")).to_have_count(0)
    expect(page.locator('[data-spec="S001"]').first).to_be_focused()


def missing_and_empty_parts(page, base):
    open_spec(page, base, "S004")
    expect(page.get_by_text("This specification no longer exists.")).to_be_visible()
    open_spec(page, base, "S005")
    expect(page.get_by_text("Nothing is linked below this specification.")).to_be_visible()


def refresh_keeps_what_still_exists(page, base, engine):
    open_spec(page, base, "S001")
    choose(page, "S002", "S003", "src/part_0.py", "step_2")
    engine.create_node(node_id="S006", kind=NodeKind.spec, title="Unrelated")
    page.wait_for_timeout(3000)
    expect(columns(page)).to_have_count(5)
    link = next(b for b in engine.repo.list_bindings() if b.qualified_name.endswith("step_2"))
    engine.repo.delete_binding(link.id)
    expect(columns(page)).to_have_count(4, timeout=10000)
    expect(page.get_by_text("step_2 is no longer here")).to_be_visible()


def themes_and_sizes(page, base, engine, shots):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in ((1440, 1000), (1100, 800), (390, 844)):
            page.set_viewport_size({"width": width, "height": height})
            open_spec(page, base, "S001")
            choose(page, "S002", "S003", "src/part_0.py", "step_1")
            page.wait_for_timeout(500)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), width
            assert not (low := page.evaluate(LOW_CONTRAST)), (dark, width, low)
            assert columns(page).last.bounding_box()["width"] >= 220, width
            assert sum(column.is_visible() for column in columns(page).all()) == (5 if width > 900 else 1)
            if shots:
                page.locator(".gc-flow-stage").screenshot(path=shots / f"descent-{'dark' if dark else 'light'}-{width}.png")


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, socket.socket() as sock:
        engine = seed(Path(directory))
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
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
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 1000})
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                descend_to_the_source(page, base)
                keyboard_only(page, base)
                missing_and_empty_parts(page, base)
                themes_and_sizes(page, base, engine, shots)
                page.set_viewport_size({"width": 1440, "height": 1000})
                refresh_keeps_what_still_exists(page, base, engine)
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Descent checks passed")


if __name__ == "__main__":
    main()
