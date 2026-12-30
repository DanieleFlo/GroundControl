"""Live browser checks for Audit Reminders. Run with uv run --no-project --with playwright python tests/live_audits.py [screenshot-dir]."""

import re
import socket
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.audits import ChangeEntry, ChangeItem
from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
SIZES = ((1440, 1000), (390, 844))


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Audit browser", write_docs=False, write_skills=False)
    search_by_words(engine)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="Handle requests")
    engine.audits.create(
        {
            "title": "Security review of the areas that changed since the previous pass",
            "prompt": "Look for security flaws in recent changes.\nReport each finding with its file and line.",
            "workflow_ids": ["security_audit", "bugfix"],
            "every_days": 30,
            "every_points": 5,
        }
    )
    items = [
        ChangeItem(kind="file", id="src/project/services/a_module_with_quite_a_long_name.py", points=182),
        ChangeItem(kind="spec", id="S001", points=100),
    ]
    with engine.audits.store.session(write=True) as db:
        engine.audits.store.add_change(db, ChangeEntry(run_id="R001", at=datetime.now(UTC), items=items))
    return engine


def button(scope, name):
    return scope.get_by_role("button", name=name, exact=True)


def create_with_the_keyboard(page, base, engine):
    page.goto(base + "/audits")
    button(page, "New reminder").focus()
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog")
    button(dialog, "Save").click()
    expect(dialog.get_by_text("Enter a title")).to_be_visible()
    expect(dialog.get_by_role("alert").filter(has_text="Set at least one limit")).to_be_visible()
    dialog.get_by_label("Title").fill("Bug hunt")
    dialog.get_by_label("Prompt for the agent").fill("Look for bugs.")
    dialog.get_by_label("Agent Workflows").click()
    page.get_by_role("option", name="bugfix").click()
    page.keyboard.press("Escape")
    dialog.get_by_label("Every (days)").fill("14")
    # A change made by the agent must not close the form or lose what was typed.
    engine.audits.edit("AUD-0001", 1, {"every_days": 31})
    expect(page.get_by_text("0 of 31 days")).to_be_visible(timeout=8000)
    expect(dialog.get_by_label("Title")).to_have_value("Bug hunt")
    button(dialog, "Save").click()
    expect(page.get_by_role("link", name="Bug hunt")).to_be_visible()
    expect(dialog).to_have_count(0)
    assert engine.audits.show("AUD-0002")["every_days"] == 14


def due_toast_opens_the_reminder(page, base, engine):
    page.goto(base + "/audits")
    expect(page.get_by_text("WAITING").first).to_be_visible()
    with engine.audits.store.session(write=True) as db:
        reminder = engine.audits.store.read(db, "AUD-0001")
        reminder.reset_at -= timedelta(days=40)
        engine.audits.store.save(db, reminder)
    page.reload()  # The due check runs at the first poll of a page, then once a minute.
    toast = page.locator(".q-notification a.gc-toast-link")
    expect(toast).to_be_visible(timeout=8000)
    expect(page.locator(".gc-audit-due")).to_have_count(1)
    toast.click()
    page.wait_for_url("**/audits/AUD-0001")
    expect(page.get_by_text("Report each finding")).to_be_visible()
    page.reload()
    page.wait_for_timeout(3500)
    assert page.locator(".q-notification").count() == 0


LOW_CONTRAST = """() => {
  const context = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d', {willReadFrequently: true});
  const paint = colors => {
    context.clearRect(0, 0, 1, 1);
    for (const color of colors) { context.fillStyle = color; context.fillRect(0, 0, 1, 1); }
    return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
  };
  const light = rgb => rgb.map(v => v / 255).map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const scope = document.querySelector('.q-dialog') || document;
  const failures = [];
  for (const el of scope.querySelectorAll('.q-page *, .q-dialog__inner *, .gc-sidebar .q-badge')) {
    const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim()).join('');
    if (!text || !el.checkVisibility()) continue;
    const layers = [];
    for (let up = el; up; up = up.parentElement) {
      const color = getComputedStyle(up).backgroundColor;
      layers.unshift(color);
      if (!/transparent|, 0\\)|\\/ 0\\)/.test(color) && !/rgba|\\/ /.test(color)) break;
    }
    const back = light(paint(layers)), front = light(paint([...layers, getComputedStyle(el).color]));
    const ratio = (Math.max(back, front) + 0.05) / (Math.min(back, front) + 0.05);
    if (ratio < (el.classList.contains('q-icon') ? 3 : 4.5)) failures.push([text, +ratio.toFixed(2)]);
  }
  return failures;
}"""


def themes_and_narrow_screen(page, base, engine, shots):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        for width, height in SIZES:
            page.set_viewport_size({"width": width, "height": height})
            for name, path in (("list", "/audits"), ("detail", "/audits/AUD-0001"), ("form", "/audits")):
                page.goto(base + path)
                expect(button(page, "Reset timer").first).to_be_visible()
                if name == "detail":
                    page.get_by_text(re.compile("points$")).last.click()
                    expect(page.get_by_text("View run R001")).to_be_visible()
                if name == "form":
                    button(page, "New reminder").click()
                    expect(page.get_by_role("dialog")).to_be_visible()
                page.wait_for_timeout(400)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (name, width)
                assert not (low := page.evaluate(LOW_CONTRAST)), (name, dark, width, low)
                if shots:
                    page.screenshot(path=shots / f"{name}-{'dark' if dark else 'light'}-{width}.png")


def copy_postpone_reset_delete(page, base, engine):
    page.goto(base + "/audits/AUD-0001")
    button(page, "Copy ID AUD-0001").click()
    expect(page.get_by_text("AUD-0001 copied")).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == "AUD-0001"
    for path in ("/audits", "/audits/AUD-0001"):
        page.goto(base + path)
        button(page, "Copy audit prompt").first.click()
        expect(page.get_by_text("AUD-0001 audit prompt copied")).to_be_visible()
        sentence = page.evaluate("navigator.clipboard.readText()")
        assert "`spec reminder show AUD-0001`" in sentence and "Security review" in sentence, sentence
    button(page, "Postpone").click()
    page.get_by_text("Choose a date…").click()
    page.get_by_label("Until").fill("2999-01-01")
    button(page.get_by_role("dialog"), "Postpone").click()
    expect(page.get_by_text("until 2999-01-01")).to_be_visible()
    button(page, "Reset timer").click()
    button(page.get_by_role("dialog"), "Reset timer").click()
    expect(page.get_by_text("0 of 5 points")).to_be_visible()
    button(page, "Delete").click()
    button(page.get_by_role("dialog"), "Delete").click()
    page.wait_for_url("**/audits")
    assert [row["id"] for row in engine.audits.list_reminders()] == ["AUD-0002"]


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
                context = browser.new_context(viewport={"width": 1440, "height": 1000})
                context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                page = context.new_page()
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                create_with_the_keyboard(page, base, engine)
                due_toast_opens_the_reminder(page, base, engine)
                themes_and_narrow_screen(page, base, engine, shots)
                copy_postpone_reset_delete(page, base, engine)
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)
    print("Audit reminder browser checks PASS")


if __name__ == "__main__":
    main()
