"""Live browser checks for /approvals. Run with uv run --no-sync --with playwright==1.63.0 python tests/live_approvals.py [screenshot-dir]."""

import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import seed_project, seed_requests
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
SIZES = ((1440, 900), (390, 844))

MEASURE = """() => {
  const top = el => el ? Math.round(el.getBoundingClientRect().top + scrollY) : null;
  const shown = [...document.querySelectorAll('button')].filter(b => b.checkVisibility());
  return {
    height: document.documentElement.scrollHeight,
    decision: top(shown.find(b => /Reject|Dismiss/.test(b.innerText))),
    change: top(document.querySelector('.gc-review-change')),
    overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth),
  };
}"""


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def open_request(page, base, approval_id):
    page.goto(f"{base}/approvals/{approval_id}")
    expect(page.locator(".gc-review")).to_contain_text(approval_id)
    page.wait_for_timeout(150)


def decision_in_view(page):
    bar = page.locator(".gc-review-bar")
    for position in ("0", "document.documentElement.scrollHeight / 2", "document.documentElement.scrollHeight"):
        page.evaluate(f"window.scrollTo(0, {position})")
        page.wait_for_timeout(60)
        box, height = bar.bounding_box(), page.viewport_size["height"]
        assert box["y"] >= 0 and box["y"] + box["height"] <= height + 1, (page.url, position, box)
    page.evaluate("window.scrollTo(0, 0)")


def check_cases(page, base, cases, shots, theme):
    """Every request answers the reader's questions, fits the screen and keeps its decision in view."""
    result = {}
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        for name, case in cases.items():
            open_request(page, base, case.approval_id)
            text = page.locator(".gc-review").inner_text()
            assert all(answer in text for answer in case.answers), (name, case.answers, text)
            assert not re.search(r"""[{\\[]['"]|\\bnull\\b|\\bNone\\b""", text), (name, text)
            if name != "stale":
                decision_in_view(page)
            measured = page.evaluate(MEASURE)
            assert not measured["overflow"], (name, width, measured)
            result[f"{name}-{width}"] = measured
            if shots:
                page.screenshot(path=shots / f"{name}-{theme}-{width}.png")
    return result


def agree(page, approval_id):
    """The address, the selected row and the shown request name the same request."""
    expect(page).to_have_url(re.compile(f"/approvals/{approval_id}$"))
    expect(page.locator('.gc-review-queue [aria-current="true"]')).to_contain_text(approval_id)
    expect(page.locator(".gc-review")).to_contain_text(approval_id)


def check_decisions(page, base, cases, engine, shots):
    page.set_viewport_size({"width": 1440, "height": 900})
    status = lambda name: engine.approvals.get_request(cases[name].approval_id).status.value  # noqa: E731

    # An empty rejection cannot be sent. Cancel keeps the text.
    open_request(page, base, cases["contract"].approval_id)
    button(page, "Reject").click()
    field = page.get_by_label("Why do you reject it?")
    expect(field).to_be_focused()
    expect(button(page, "Reject")).to_be_disabled()
    field.fill("   ")
    expect(button(page, "Reject")).to_be_disabled()
    field.fill("Two decimals are enough.")
    if shots:
        page.screenshot(path=shots / "form-1440.png")
    button(page, "Cancel").click()
    button(page, "Request changes").click()
    expect(page.get_by_label("What should the agent change?")).to_have_value("Two decimals are enough.")
    page.evaluate("window.scrollTo(0, 400)")
    before = page.evaluate("scrollY")
    button(page, "Send to the agent").click()
    bar = page.locator(".gc-review-bar")
    expect(bar).to_contain_text("Changes requested")
    expect(bar).to_contain_text("Two decimals are enough.")
    assert abs(page.evaluate("scrollY") - before) < 40, "The page moved after the decision"
    agree(page, cases["contract"].approval_id)
    assert status("contract") == "changes_requested"
    if shots:
        page.screenshot(path=shots / "decided-1440.png")

    # The next request opens from its beginning; Back returns to the decided one.
    page.get_by_role("button", name=re.compile("^Next request")).click()
    expect(page.locator(".gc-review")).not_to_contain_text(f"{cases['contract'].approval_id} ·")
    shown = page.url.rsplit("/", 1)[1]
    agree(page, shown)
    assert page.evaluate("scrollY") == 0
    page.go_back()
    agree(page, cases["contract"].approval_id)

    # A conflict has three decisions. Changing existing texts needs a selection and an instruction.
    page.set_viewport_size({"width": 390, "height": 844})
    open_request(page, base, cases["conflict"].approval_id)
    button(page, "Change existing").click()
    page.get_by_label("What must change in them?").fill("Keep them for one day.")
    expect(button(page, "Send to the agent")).to_be_disabled()
    page.get_by_role("checkbox", name=re.compile("^S001")).click()
    expect(button(page, "Send to the agent")).to_be_enabled()
    if shots:
        page.screenshot(path=shots / "conflict-form-390.png")
    decision_in_view(page)
    page.set_viewport_size({"width": 1440, "height": 900})
    if shots:
        page.screenshot(path=shots / "conflict-form-1440.png")
    button(page, "Send to the agent").click()
    expect(bar).to_contain_text("Existing text must change")
    expect(bar).to_contain_text("To change: S001")
    page.goto(base + "/specs/S130")
    expect(page.get_by_text("Close specifications")).to_be_visible()
    if shots:
        page.get_by_text("Close specifications").scroll_into_view_if_needed()
        page.screenshot(path=shots / "spec-review-1440.png")
    engine.update_node("S130", {"title": "Keep every export for one hour"})
    page.reload()
    expect(page.get_by_text("Before the last change: They disagree.").first).to_be_visible()
    if shots:
        page.get_by_text("Close specifications").scroll_into_view_if_needed()
        page.screenshot(path=shots / "spec-review-again-1440.png")

    # Approval applies the change and shows it here.
    open_request(page, base, cases["long_spec"].approval_id)
    button(page, "Approve and apply").click()
    expect(bar).to_contain_text("Approved")
    agree(page, cases["long_spec"].approval_id)
    assert engine.get_node("S002").payload["requirements"][16]["statement"].endswith("in any order.")

    # Dismissing a suggestion refuses it and creates nothing.
    nodes = len(engine.list_nodes())
    open_request(page, base, cases["suggestion"].approval_id)
    button(page, "Dismiss").click()
    expect(bar).to_contain_text("Dismissed")
    assert status("suggestion") == "rejected" and len(engine.list_nodes()) == nodes

    # Requests of one Todo stand together.
    group = page.locator(".gc-review-group")
    expect(group).to_contain_text("Clear report names (2)")

    # Edits can be read before and after, and the choice stays.
    open_request(page, base, cases["revision"].approval_id)
    button(page, "Before and after").click()
    expect(page.locator(".gc-review-side").first).to_contain_text("Before")
    page.reload()
    expect(page.locator(".gc-review-side").first).to_contain_text("Before")
    button(page, "In the text").click()
    expect(page.locator(".gc-review ins").first).to_be_visible()

    # A request decided elsewhere shows that decision, and typed text survives other changes.
    button(page, "Reject").click()
    page.get_by_label("Why do you reject it?").fill("Half written")
    engine.approvals.reject(cases["same_todo"].approval_id, reason="Not now.")
    page.wait_for_timeout(2500)
    expect(page.get_by_label("Why do you reject it?")).to_have_value("Half written")
    engine.approvals.reject(cases["revision"].approval_id, reason="Decided in the terminal.")
    expect(bar).to_contain_text("Decided in the terminal.")


def check_toast(page, base, engine):
    """A new request can be opened from its announcement."""
    page.goto(base + "/settings/views")
    expect(page.get_by_text("Show edits")).to_be_visible()
    page.wait_for_timeout(1800)
    result = engine.update_node("S118", {"title": "Total <b>column</b>"}, rationale="Clearer.")
    page.locator(".gc-toast-link").click()
    agree(page, result["approval_id"])
    return result["approval_id"]


def check_phone(page, base, shots):
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/approvals")
    rows = page.locator(".gc-review-row")
    expect(rows.first).to_be_visible()
    expect(page.locator(".gc-review")).to_be_hidden()
    if shots:
        page.screenshot(path=shots / "queue-390.png")
    rows.nth(1).click()
    expect(page.locator(".gc-review")).to_be_visible()
    expect(rows.first).to_be_hidden()
    button(page, "All requests").click()
    expect(rows.first).to_be_visible()
    expect(page.locator(".gc-review")).to_be_hidden()


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory, socket.socket() as sock:
        engine = seed_project(Path(directory))
        cases = seed_requests(engine)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        base = f"http://127.0.0.1:{port}"
        code = f"from groundcontrol.dashboard.app import run_dashboard; run_dashboard(project_root='.',port={port},show=False)"
        server = subprocess.Popen([str(PYTHON), "-c", code], cwd=directory, stdout=subprocess.DEVNULL)
        try:
            for _ in range(200):
                try:
                    with urlopen(base + "/", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                measures = check_cases(page, base, cases, shots, "light")
                engine.update_ui_preferences(dark_mode=True)
                check_cases(page, base, cases, shots, "dark")
                check_decisions(page, base, cases, engine, shots)
                check_toast(page, base, engine)
                check_phone(page, base, shots)
                assert not errors, errors
                print(json.dumps(measures))
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
