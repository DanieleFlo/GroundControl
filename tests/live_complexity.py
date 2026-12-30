"""Live browser checks for Code Complexity. Run with uv run --no-sync --with playwright python tests/live_complexity.py [screenshot-dir]."""

import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from live_audits import LOW_CONTRAST, PYTHON, SIZES, button
from playwright.sync_api import expect, sync_playwright

from groundcontrol.services.engine import GroundControlEngine

LONG = "a_module_with_quite_a_long_name_for_a_narrow_screen.py"


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Complexity browser", write_docs=False, write_skills=False)
    search_by_words(engine)
    sizes = {f"src/app/core/module_{n:02}.py": 40 * n for n in range(1, 30)}
    sizes |= {"src/app/main.py": 60, f"src/app/ui/{LONG}": 300, "tools/run.py": 10}
    for path, lines in sizes.items():
        file = project / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("x = 1\n" * lines, encoding="utf-8")
    (project / "tools/broken.py").write_text("def broken(", encoding="utf-8")
    config = engine.get_config()
    config.required_coverage_paths = ["src", "tools"]
    engine.repo.save_config(config)
    return engine


def folder(page, name):
    return page.locator(".gc-cx-summary", has=page.get_by_text(name, exact=True))


def navigate_with_the_keyboard(page, base, engine):
    page.goto(base + "/complexity")
    core = folder(page, "core")
    # The statistics are visible before the folder is opened.
    expect(core).to_contain_text("29")
    expect(core).to_contain_text("58.17")
    expect(page.get_by_text("module_29.py")).to_have_count(0)
    core.focus()
    page.keyboard.press("Enter")
    expect(page.get_by_text("module_29.py")).to_be_visible()
    # A change elsewhere updates the values and leaves the folder open.
    engine.set_complexity_limit(50)
    expect(page.get_by_text("5 files above the limit")).to_be_visible(timeout=8000)
    expect(page.get_by_text("module_29.py")).to_be_visible()
    page.keyboard.press("Tab")
    button(page, "Collapse all").click()
    expect(page.locator(".gc-cx-folder[open]")).to_have_count(0)
    button(page, "Expand all").click()
    expect(page.get_by_text(LONG)).to_be_visible()
    folder(page, "core").click()
    expect(page.get_by_text("module_29.py")).to_be_hidden()
    button(page, "Collapse all").click()
    folder(page, "tools").click()
    button(page, "Copy relative path tools/run.py").click()
    expect(page.get_by_text("Relative path copied")).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == "tools/run.py"


def filter_and_order(page, base, engine):
    page.goto(base + "/complexity")
    page.get_by_label("Filter by path").fill("module_0")
    expect(page.locator(".gc-cx-file")).to_have_count(9)
    expect(page.locator(".gc-cx-file").first).to_contain_text("module_09.py")
    expect(folder(page, "core")).to_contain_text("29")
    page.get_by_label("Order").click()
    page.get_by_role("option", name="Name").click()
    expect(page.locator(".gc-cx-file").first).to_contain_text("module_01.py")
    page.get_by_label("Filter by path").fill("")
    page.get_by_text("Only above the limit").click()
    expect(page.locator(".gc-cx-file")).to_have_count(5)
    page.get_by_text("Only above the limit").click()
    expect(page.get_by_text("module_01.py")).to_have_count(0)


def change_the_limit(page, base, engine):
    page.goto(base + "/complexity")
    button(page, "Change limit").click()
    dialog = page.get_by_role("dialog")
    field = dialog.get_by_label("Complexity limit")
    expect(field).to_be_focused()
    field.fill("0.5")
    button(dialog, "Save").click()
    expect(dialog.get_by_text("Enter a whole number of at least 1")).to_be_visible()
    field.fill("57")
    expect(dialog.get_by_text("1 file would be above this limit")).to_be_visible()
    assert engine.get_config().complexity_limit == 50
    page.keyboard.press("Enter")
    expect(dialog).to_have_count(0)
    expect(page.get_by_text("1 file above the limit")).to_be_visible()
    expect(folder(page, "core")).to_contain_text("1 above limit")
    assert engine.get_config().complexity_limit == 57


def themes_and_narrow_screen(page, base, engine, shots):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in (*SIZES, (1000, 800)):
            page.set_viewport_size({"width": width, "height": height})
            for name in ("closed", "open", "limit"):
                page.goto(base + "/complexity")
                expect(folder(page, "core")).to_be_visible()
                if name == "open":
                    button(page, "Expand all").click()
                    expect(page.get_by_text(LONG)).to_be_visible()
                if name == "limit":
                    button(page, "Change limit").click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                # A focused label fades to its color after the dialog has opened.
                page.wait_for_timeout(900 if name == "limit" else 400)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (name, width)
                assert page.evaluate("(e => e.scrollWidth <= e.clientWidth)(document.querySelector('.gc-cx-tree'))"), (name, width)
                assert page.get_by_text("All files", exact=True).evaluate("e => e.offsetHeight") < 30, (name, width)
                assert not (low := page.evaluate(LOW_CONTRAST)), (name, dark, width, low)
                if shots:
                    page.screenshot(path=shots / f"{name}-{'dark' if dark else 'light'}-{width}.png")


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
                context = browser.new_context(
                    viewport={"width": 1440, "height": 1000}, permissions=["clipboard-read", "clipboard-write"]
                )
                page = context.new_page()
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                navigate_with_the_keyboard(page, base, engine)
                filter_and_order(page, base, engine)
                change_the_limit(page, base, engine)
                themes_and_narrow_screen(page, base, engine, shots)
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Complexity checks passed")


if __name__ == "__main__":
    main()
