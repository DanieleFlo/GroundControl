"""Live browser checks for Skills. Run with uv run --no-sync --with playwright python tests/live_skills.py [screenshot-dir]."""

import io
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from live_audits import LOW_CONTRAST, PYTHON, SIZES, button
from playwright.sync_api import expect, sync_playwright

from groundcontrol.services.engine import GroundControlEngine
from groundcontrol.services.skill_library import compose_skill

LONG = "a-skill-with-quite-a-long-name-for-a-narrow-screen"
BUNDLED = "groundcontrol-todos"


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Skill browser", write_docs=False, write_skills=False)
    search_by_words(engine)
    library = engine.skill_library
    code = "```\n" + "a_very_long_line_of_code = " * 12 + "\n```\n\n| Column | Other |\n|---|---|\n| " + "x" * 90 + " | y |"
    library.create("agents", LONG, "Checks long names, code and tables on narrow screens.", f"# Steps\n\n`inline`\n\n{code}")
    row = library.install_bundled("agents", BUNDLED)
    library.edit("agents", BUNDLED, row["digest"], library.show("agents", BUNDLED)["source"] + "\nMine\n")
    draft = project / ".claude" / "skills" / "draft"
    draft.mkdir(parents=True)
    (draft / "SKILL.md").write_text("No frontmatter", encoding="utf-8")
    return engine


def package():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("charts/SKILL.md", compose_skill("charts", "Draw charts", "Use the script."))
        zf.writestr("charts/scripts/draw.py", "print(1)\n")
    return {"name": "charts.zip", "mimeType": "application/zip", "buffer": buffer.getvalue()}


def create_with_the_keyboard(page, base, engine):
    page.goto(base + "/skills")
    button(page, "New skill").focus()
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog")
    button(dialog, "Create").click()
    expect(dialog.get_by_text("Enter a description")).to_be_visible()
    dialog.get_by_label("Name").focus()
    page.keyboard.type("release-notes")
    page.keyboard.press("Tab")
    page.keyboard.type("Write the notes of a release")
    page.keyboard.press("Tab")
    page.keyboard.type("Read the log.")
    button(dialog, "Create").focus()
    page.keyboard.press("Enter")
    page.wait_for_url("**/skills/agents/release-notes")
    expect(page.get_by_text("Read the log.")).to_be_visible()
    assert engine.skill_library.show("agents", "release-notes")["problems"] == []


def import_edit_and_delete(page, base, engine):
    page.goto(base + "/skills")
    button(page, "Import skill").click()
    dialog = page.get_by_role("dialog")
    chooser = dialog.locator("input[type=file]")
    chooser.set_input_files({"name": "bad.zip", "mimeType": "application/zip", "buffer": b"broken"})
    expect(dialog.get_by_role("alert").filter(has_text="damaged")).to_be_visible()
    chooser.set_input_files(package())
    expect(dialog.get_by_text("scripts/draw.py")).to_be_visible()
    button(dialog, "Import skill").click()
    page.wait_for_url("**/skills/agents/charts")
    button(page, "Edit").click()
    source = page.get_by_role("dialog").get_by_label("SKILL.md")
    source.fill(source.input_value().replace("Draw charts", "Draw better charts"))
    # A change elsewhere refreshes the page and leaves the open editor alone.
    engine.skill_library.create("claude", "other", "Other", "Other")
    page.wait_for_timeout(2500)
    assert "better" in source.input_value()
    button(page.get_by_role("dialog"), "Save").click()
    expect(page.locator(".gc-skill-panel").get_by_text("Draw better charts")).to_be_visible()
    button(page, "Delete").click()
    button(page.get_by_role("dialog"), "Delete").click()
    page.wait_for_url("**/skills")
    expect(page.get_by_role("dialog")).to_have_count(0)
    names = [row["folder"] for row in engine.skill_library.list_skills()]
    assert "charts" not in names and "release-notes" in names


def select_and_go_back(page, base, engine):
    library = engine.skill_library
    for number in range(12):
        library.create("agents", f"sample-{number:02}", f"Sample {number}", f"Body {number}.")
    page.goto(base + "/skills")
    items = page.locator(".gc-skill-items")
    item = page.locator("a.gc-skill-item", has_text="sample-11")
    item.scroll_into_view_if_needed()
    offset = items.evaluate("e => e.scrollTop")
    assert offset > 0
    item.click()
    page.wait_for_url("**/skills/agents/sample-11")
    expect(page.get_by_text("Body 11.")).to_be_visible()
    expect(item).to_have_attribute("aria-current", "page")
    page.wait_for_timeout(300)
    assert items.evaluate("e => e.scrollTop") == offset
    page.locator("a.gc-skill-item", has_text="sample-10").click()
    expect(page.get_by_text("Body 10.")).to_be_visible()
    page.go_back()
    expect(page.get_by_text("Body 11.")).to_be_visible()
    expect(item).to_be_in_viewport()

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/skills")
    expect(page.locator(".gc-skill-panel").first).to_be_hidden()
    item.click()
    expect(page.get_by_text("Body 11.")).to_be_visible()
    expect(item).to_be_hidden()
    page.get_by_role("link", name="All skills").click()
    expect(item).to_be_visible()
    page.set_viewport_size({"width": 1440, "height": 1000})
    for number in range(12):
        row = library.show("agents", f"sample-{number:02}")
        library.delete("agents", row["folder"], row["digest"])


def themes_and_narrow_screen(page, base, engine, shots):
    views = {
        "list": ("/skills", None),
        "detail": (f"/skills/agents/{LONG}", None),
        "create": ("/skills", "New skill"),
        "import": ("/skills", "Import skill"),
        "edit": (f"/skills/agents/{BUNDLED}", "Edit"),
        "delete": (f"/skills/agents/{BUNDLED}", "Delete"),
    }
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            for name, (path, action) in views.items():
                page.goto(base + path)
                expect(button(page, "New skill")).to_be_visible()
                if action:
                    button(page, action).click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                if name == "import":
                    page.locator("input[type=file]").set_input_files(package())
                    expect(page.get_by_role("dialog").get_by_text("Draw charts")).to_be_visible()
                # A focused label fades to its color after the dialog has opened.
                page.wait_for_timeout(900 if action else 400)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (name, width)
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
                page = browser.new_page(viewport={"width": 1440, "height": 1000})
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                create_with_the_keyboard(page, base, engine)
                import_edit_and_delete(page, base, engine)
                select_and_go_back(page, base, engine)
                themes_and_narrow_screen(page, base, engine, shots)
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Skills checks passed")


if __name__ == "__main__":
    main()
