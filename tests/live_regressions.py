"""Live browser regressions of the frontend audit. Run with uv run --no-sync --with playwright python tests/live_regressions.py."""

import json
import re
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words
from playwright.sync_api import expect, sync_playwright

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalStatus,
    NodeKind,
)
from groundcontrol.services.engine import GroundControlEngine

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / (".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python")
NODES = [
    {"id": "start", "label": "Receive", "kind": "start", "spec_ids": ["S001"]},
    {"id": "end", "label": "Respond", "kind": "end", "spec_ids": ["S001"]},
]
EDGES = [{"id": "e1", "source": "start", "target": "end"}]


def seed(project):
    engine = GroundControlEngine(project)
    engine.init_project(project_name="Regressions", write_docs=False, write_skills=False)
    search_by_words(engine)
    for number in range(1, 4):
        engine.create_node(node_id=f"S00{number}", kind=NodeKind.spec, title=f"Rule {number}")
        engine.create_flow(f"Flow {number}", NODES, EDGES)
    engine.create_node(node_id="FM001", kind=NodeKind.formal_model, title="GroundControl.RetrievalWiki Formal Model",
                       payload={"path": "formal/Demo.lean", "module": "Demo"})
    engine.generate_docs(include_agents_md=False)
    return engine


def request_approval(engine, title, revisions=None):
    return engine.approvals.create_request(
        category=ApprovalCategory.agent_decision_request,
        title=title,
        rationale="Browser check",
        action=ApprovalAction(operation="decision", expected_revisions=revisions or {}),
        diff=ApprovalDiff(),
    ).id


def open_flows(page, base):
    page.goto(base + "/flows")
    expect(page.locator(".gc-flow-overlay")).to_be_visible(timeout=20000)


def flow_row(page, key):
    return page.locator(".gc-flow-row-open", has_text=key)


def failed_flow_offers_no_delete(page, base, _ro, _engine):
    """A flow that cannot load must not leave the actions of the previous one on screen."""
    open_flows(page, base)
    fail = {"on": True}

    def answer(route):
        if fail["on"] and json.loads(route.request.post_data)["action"] == "show":
            route.fulfill(status=500, body="boom")
        else:
            route.continue_()

    page.route("**/gc-flow", answer)
    flow_row(page, "FLW-0002").click()
    expect(page.get_by_role("alert").first).to_be_visible()
    expect(page.get_by_role("button", name="Delete flow", exact=True)).to_have_count(0)
    fail["on"] = False
    flow_row(page, "FLW-0002").click()
    page.get_by_role("button", name="Delete flow", exact=True).click()
    expect(page.locator("dialog[open]")).to_contain_text("FLW-0002")


def flow_selection_survives_refresh(page, base, _ro, _engine):
    page.add_init_script(
        """const send = window.fetch;
        window.fetch = async (url, options) => {
          const response = await send(url, options);
          if (window.slowFeed && options?.body?.includes?.('"feed"')) await new Promise((r) => setTimeout(r, 900));
          return response;
        };"""
    )
    open_flows(page, base)
    page.evaluate("() => { window.slowFeed = true; window.dispatchEvent(new Event('gc-flows-refresh')); }")
    flow_row(page, "FLW-0003").click()
    page.wait_for_timeout(1500)
    expect(page.locator(".gc-flow-row-active")).to_contain_text("FLW-0003")
    expect(page).to_have_url(base + "/flows/FLW-0003")


def approval_selection_and_note_stay(page, base, _ro, engine):
    first, second = request_approval(engine, "First choice"), request_approval(engine, "Second choice")
    page.goto(f"{base}/approvals/APR-999")
    expect(page.get_by_text("APR-999 does not exist.")).to_be_visible(timeout=20000)
    expect(page.get_by_role("button", name="Approve and apply")).to_have_count(0)

    page.goto(base + "/approvals")
    entry = page.locator(f'[data-gc-item="{first}"]')
    entry.focus()
    page.keyboard.press("Enter")
    expect(entry).to_have_attribute("aria-current", "true")
    expect(entry).to_be_focused()
    page.get_by_role("button", name="Reject", exact=True).click()
    page.locator("textarea").first.fill("my review note")
    engine.approvals.reject(second, reason="Decided elsewhere")
    expect(page.locator(f'[data-gc-item="{second}"]')).to_have_count(0, timeout=10000)
    expect(page.locator("textarea").first).to_have_value("my review note")
    engine.approvals.reject(first, reason="Decided elsewhere")
    expect(page.get_by_text("By you,")).to_be_visible(timeout=10000)
    expect(page.locator(".gc-review")).to_contain_text("First choice")


def read_only_approval_writes_nothing(page, _base, read_only, engine):
    key = request_approval(engine, "Stale choice", {"S001": 77})
    path = engine.repo.spec_dir / "approvals" / f"{key}.json"
    before = path.read_bytes()
    page.goto(f"{read_only}/approvals/{key}")
    expect(page.locator(".gc-review")).to_contain_text("Stale choice", timeout=20000)
    page.wait_for_timeout(500)
    assert path.read_bytes() == before
    assert engine.approvals.get_request(key).status == ApprovalStatus.pending


def expansions_survive_live_refresh(page, base, _ro, engine):
    for route in ("/docs", "/workflows", "/settings/prompts"):
        page.goto(base + route)
        panel = page.locator(".q-page .q-expansion-item").last
        header = panel.locator(".q-item").first
        expect(header).to_be_visible(timeout=20000)
        header.click()
        expect(header).to_have_attribute("aria-expanded", "true")
        sync = page.get_by_text("Sync: Live")
        before = sync.inner_text()
        (engine.repo.project_root / "docs" / "note.md").write_text(f"{route} {time.time()}", encoding="utf-8")
        expect(sync).not_to_have_text(before, timeout=10000)
        page.wait_for_timeout(300)
        expect(header).to_have_attribute("aria-expanded", "true")


def todo_follows_agent_and_goes_back(page, base, _ro, engine):
    key = engine.todos.create("Agent probe")["id"]
    page.goto(f"{base}/todos/{key}")
    expect(page.locator("h1")).to_have_text("Agent probe", timeout=20000)
    engine.todos.change(key, "edit", 1, title="Changed by agent",
                        blocks=[{"id": "note", "text": "[docs](https://example.com/?a=1&b=snake_case_name) and snake_case_name"}])
    expect(page.locator("h1")).to_have_text("Changed by agent", timeout=10000)
    link = page.get_by_role("link", name="docs", exact=True)
    expect(link).to_have_attribute("href", "https://example.com/?a=1&b=snake_case_name")
    expect(page.locator(".td em")).to_have_count(0)
    # The page was opened directly, so there is no history entry to return to.
    page.get_by_role("button", name="Back to Todos").click()
    expect(page).to_have_url(re.compile(r"/todos(\?.*)?$"))


def rejected_subtask_is_unchecked(page, base, _ro, engine):
    key = engine.todos.create("Subtask probe")["id"]
    engine.todos.change(key, "publish", 1, plan={
        "problem": "p", "outcome": "o",
        "tasks": [{"id": f"{key}-T1", "title": "t", "workflow_id": "feature", "status": "in_progress",
                   "acceptance": ["a"], "verification": ["v"],
                   "subtasks": [{"id": f"{key}-T1-S1", "title": "s", "done": False}]}],
    })
    page.goto(f"{base}/todos/{key}#plan")
    box = page.locator(".td input[type=checkbox]").first
    expect(box).to_be_visible(timeout=20000)
    page.route("**/gc-todo", lambda route: route.fulfill(
        status=422, content_type="application/json", body='{"detail": "Rejected"}'))
    box.click()
    expect(page.get_by_role("alert").first).to_contain_text("Rejected")
    expect(box).not_to_be_checked()


def layout_and_theme_colors(page, base, _ro, engine):
    for dark in (False, True):
        engine.update_ui_preferences(dark_mode=dark)
        page.set_viewport_size({"width": 390, "height": 844})
        for route in ("/specs/S001", "/approvals", "/verification", "/docs", "/bindings", "/lean"):
            page.goto(base + route)
            expect(page.get_by_text("Sync: Live")).to_have_count(1, timeout=20000)
            page.wait_for_timeout(300)
            extra = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            assert extra <= 0, (route, dark, extra)
        colors = page.evaluate(
            """() => {
              const probe = document.body.appendChild(document.createElement("i"));
              const read = (name) => { probe.style.color = `var(${name})`; return getComputedStyle(probe).color; };
              const result = [read("--q-primary"), read("--gc-primary"), read("--q-negative"), read("--gc-danger")];
              probe.remove();
              return result;
            }"""
        )
        assert colors[0] == colors[1] and colors[2] == colors[3], (dark, colors)


def long_words_wrap_in_search_results(page, base, _ro, engine):
    engine.create_node(node_id="S009", kind=NodeKind.spec, title="Payments " + "verylongword" * 8)
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/search?q=payments")
    expect(page.locator(".gc-search-result").first).to_contain_text("S009", timeout=20000)
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0


CHECKS = (
    failed_flow_offers_no_delete, flow_selection_survives_refresh, approval_selection_and_note_stay,
    read_only_approval_writes_nothing, expansions_survive_live_refresh, todo_follows_agent_and_goes_back,
    rejected_subtask_is_unchecked, layout_and_theme_colors, long_words_wrap_in_search_results,
)


def serve(project, read_only):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    server = subprocess.Popen(
        [str(PYTHON), "-c", "from groundcontrol.dashboard.app import run_dashboard; "
         f"run_dashboard(project_root='.',port={port},read_only={read_only},show=False)"],
        cwd=project,
    )
    for _ in range(150):
        try:
            with urlopen(base + "/", timeout=1):
                return base, server
        except OSError:
            time.sleep(0.1)
    server.terminate()
    raise RuntimeError("Dashboard did not start")


def run_check(check):
    """Run one check in its own project, so that the checks can run at the same time."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        engine = seed(Path(directory))
        started = []
        try:
            # Only one check needs the second, read-only server.
            for read_only in (False, True) if check is read_only_approval_writes_nothing else (False,):
                started.append(serve(directory, read_only))
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome")
                page = browser.new_page(viewport={"width": 1440, "height": 950})
                page.set_default_timeout(8000)
                try:
                    check(page, started[0][0], started[-1][0], engine)
                    return None
                except Exception as exc:
                    return str(exc)[:900] or repr(exc)
                finally:
                    browser.close()
        finally:
            for _, server in started:
                server.terminate()
                server.wait(timeout=10)


def main():
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip((check.__name__ for check in CHECKS), pool.map(run_check, CHECKS), strict=True))
    for name, problem in results.items():
        print(name, problem or "PASS", flush=True)
    assert not any(results.values()), [name for name, problem in results.items() if problem]


if __name__ == "__main__":
    main()
