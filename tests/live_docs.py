"""Live browser checks for the wiki pages. Run with uv run --no-sync --with playwright python tests/live_docs.py [screenshot-dir]."""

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

from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Wiki browser", write_skills=False)
    search_by_words(engine)
    for number in range(1, 31):
        engine.create_node(
            node_id=f"S{number:03}",
            kind=NodeKind.spec,
            title=f"Handle request number {number}",
            payload={"intent": "Answer every request.", "rules": [f"Rule {i} of the request." for i in range(80)]},
        )
    engine.wiki.compile_wiki()
    text = "Every group of tests runs in its own process, so a failure in one does not stop the others. " * 40
    for title, subtitle in (("Run the tests in parallel", "Commands and time"), ("Store local records", "")):
        engine.chapters.write("working-here", title, text, subtitle=subtitle, about=["S001"], page_summary="Practices.")
    return engine


def browse_from_index_to_chapter(page, base):
    page.goto(base + "/docs")
    content = page.locator(".nicegui-markdown")
    expect(content.get_by_text("Run the tests in parallel — Commands and time")).to_be_visible()
    content.get_by_role("link", name="Entities (Domains, Specs, Contracts, Models)").click()
    page.wait_for_url("**/docs?page=index/entities.md")
    content.get_by_role("link", name="S001 — Handle request number 1", exact=True).click()
    expect(content.get_by_role("heading", name="S001 — Handle request number 1")).to_be_visible()
    page.goto(base + "/docs")
    content.get_by_role("link", name="Working here").click()
    expect(content.get_by_role("heading", name="Store local records")).to_be_visible()
    expect(content.get_by_text("category: guides")).to_have_count(0)


def lint_and_follow_a_new_chapter(page, base, engine):
    page.goto(base + "/docs?page=wiki/guides/working-here.md")
    engine.chapters.write("working-here", "Added by an agent", "The open page shows it.")
    expect(page.get_by_role("heading", name="Added by an agent")).to_be_visible(timeout=8000)
    button(page, "Lint Wiki").click()
    expect(page.get_by_text("Wrong ranges: 0")).to_be_visible()


def themes_and_narrow_screen(page, base, engine, shots):
    views = {"index": "index.md", "category": "index/entities.md", "guide": "wiki/guides/working-here.md"}
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            for name, path in views.items():
                page.goto(f"{base}/docs?page={path}")
                expect(page.locator(".nicegui-markdown h1").first).to_be_visible()
                page.wait_for_timeout(400)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (name, width)
                assert not (low := page.evaluate(LOW_CONTRAST)), (name, dark, width, low)
                if shots:
                    page.screenshot(path=shots / f"{name}-{'dark' if dark else 'light'}-{width}.png")


def write_the_todo_file(page, base, engine, shots):
    target = engine.repo.project_root / "TODO.md"
    engine.todos.create("Ship the first version")
    target.write_text("my own list", encoding="utf-8")
    page.goto(base + "/docs")
    button(page, "Generate TODO.md").click()
    expect(page.get_by_text("Replace TODO.md?")).to_be_visible()
    expect(button(page, "Cancel")).to_be_focused()
    if shots:
        page.screenshot(path=shots / "todo-file-question.png")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Replace TODO.md?")).to_have_count(0)
    assert target.read_text(encoding="utf-8") == "my own list"
    button(page, "Generate TODO.md").click()
    button(page, "Replace file").click()
    expect(page.get_by_text("Generated TODO.md (1 Todos).")).to_be_visible()
    page.get_by_text("Todos (TODO.md)", exact=True).click()
    expect(page.locator(".nicegui-markdown").get_by_text("Ship the first version")).to_be_visible()
    if shots:
        page.screenshot(path=shots / "todo-file.png")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/docs")
    expect(button(page, "Generate TODO.md")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    if shots:
        page.screenshot(path=shots / "todo-file-390.png")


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
                themes_and_narrow_screen(page, base, engine, shots)
                page.set_viewport_size({"width": 1440, "height": 1000})
                browse_from_index_to_chapter(page, base)
                lint_and_follow_a_new_chapter(page, base, engine)
                write_the_todo_file(page, base, engine, shots)
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Wiki checks passed")


if __name__ == "__main__":
    main()
