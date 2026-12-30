"""Live browser bench for /approvals. Run with uv run --no-sync --with playwright==1.63.0 python tests/live_approvals.py [screenshot-dir] [--measure]."""

import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import seed_project, seed_requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
SIZES = ((1440, 900), (390, 844))

MEASURE = """() => {
  const top = el => el ? Math.round(el.getBoundingClientRect().top + scrollY) : null;
  const shown = [...document.querySelectorAll('button')].filter(b => b.checkVisibility());
  return {
    height: document.documentElement.scrollHeight,
    decision: top(shown.find(b => /Reject|Dismiss/.test(b.innerText))),
    change: top(document.querySelector('.gc-review-change, .gc-diff-grid, .gc-diff-line-add, .gc-diff-line-del')),
    overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth),
  };
}"""


def measure(page, base, cases, shots, theme):
    """Return the position of the first change and of the decision for every case and size."""
    result = {}
    for width, height in SIZES:
        page.set_viewport_size({"width": width, "height": height})
        for name, case in cases.items():
            page.goto(f"{base}/approvals/{case.approval_id}")
            page.get_by_text(case.approval_id, exact=True).last.wait_for()
            page.wait_for_timeout(350)
            result[f"{name}-{width}"] = page.evaluate(MEASURE)
            if shots:
                page.screenshot(path=shots / f"{name}-{theme}-{width}.png")
    return result


def main():
    arguments = [a for a in sys.argv[1:] if not a.startswith("--")]
    shots = Path(arguments[0]) if arguments else None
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
                measures = measure(page, base, cases, shots, "light")
                engine.update_ui_preferences(dark_mode=True)
                measure(page, base, cases, shots, "dark")
                print(json.dumps(measures, indent=1))
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
