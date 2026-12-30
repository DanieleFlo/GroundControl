"""Measure services, commands and dashboard pages on a generated project, to compare before and after.

uv run --no-sync --with playwright python tests/measure_speed.py [--repeat 5] [--json now.json] [--compare before.json]

It has no time limit to pass, so neither pytest nor the commit checks run it. For figures to rely
on, close other heavy programs and use --repeat 5 or more. `--only pages --page specs` measures one page.
"""

import argparse
import json
import re
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import urlopen

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalRequest,
    BindingRecord,
    EdgeType,
    NodeKind,
    NotificationEvent,
    PolicyConfig,
    RunRecord,
    SpecEdge,
    SpecNode,
    TaskRecord,
)
from groundcontrol.services.engine import GroundControlEngine

GROUPS = ("services", "commands", "pages", "idle")
COMMANDS = ("--help", "todo list", "status", "coverage", "bootstrap")
TABS = (1, 5)
IDLE_SECONDS = 4
MODULES, FUNCTIONS, SPECS, THEOREMS, RUNS, NOTICES, APPROVALS, TODOS = 130, 4, 120, 70, 130, 400, 130, 50
SETTLED = """() => {
  const text = document.body?.innerText ?? "";
  if (text.includes("Load failed")) return "failed";
  return text.includes("Sync: Live") && performance.now() - window.lastChange > 400 ? "ready" : false;
}"""
WATCH = """
window.longTasks = 0;
window.lastChange = 0;
new PerformanceObserver((list) => {
  for (const entry of list.getEntries()) window.longTasks += entry.duration;
}).observe({ type: "longtask", buffered: true });
new MutationObserver(() => (window.lastChange = performance.now())).observe(document, {
  childList: true, subtree: true, attributes: true, characterData: true,
});
"""
FACTS = """() => ({
  ready: window.lastChange,
  tasks: window.longTasks,
  elements: document.querySelectorAll("*").length,
  sent: performance.getEntriesByType("resource").reduce((sum, item) => sum + item.transferSize, 0) / 1024,
})"""


def build_project(root, size):
    """Generate the same project at every run and return an ID for each page parameter."""
    engine = GroundControlEngine(root)
    engine.init_project(project_name="Speed", write_docs=False)
    repo = engine.repo
    config = repo.load_config()
    config.embedding.enabled = False  # No model is loaded or downloaded.
    config.required_coverage_paths = ["src"]
    repo.save_config(config)
    edges = []

    def add_node(key, kind, parent=None, edge=EdgeType.parent_of, **fields):
        repo.save_node(SpecNode(id=key, kind=kind, title=f"{kind.value} {key} keeps its result", **fields))
        if parent:
            source, target = (parent, key) if edge == EdgeType.parent_of else (key, parent)
            edges.append(SpecEdge(id=f"E{len(edges) + 1:03d}", source=source, target=target, type=edge))

    specs = [f"S{number:03d}" for number in range(1, SPECS * size + 1)]
    add_node("PRJ001", NodeKind.project)
    for index, key in enumerate(specs):
        text = f"The system SHALL return the documented result of case {index}. " * 6
        requirements = [{"id": f"R{n}", "pattern": "ubiquitous", "statement": text} for n in range(1, 5)]
        add_node(
            key, NodeKind.spec, "PRJ001" if index < 10 else specs[index // 10],
            payload={"spec_schema": "sdd-v1", "intent": text, "requirements": requirements},
            policy=PolicyConfig(mode="inherit" if index % 8 else "approval_required"),
        )
    theorems = [f"rule_{number}" for number in range(1, THEOREMS * size + 1)]
    lean = root / "formal" / "Speed.lean"
    lean.parent.mkdir(exist_ok=True)
    lean.write_text("\n".join(f"theorem {name} : 1 = 1 := rfl\n" for name in theorems), encoding="utf-8")
    source = {"path": "formal/Speed.lean", "module": "Speed"}
    add_node("FM001", NodeKind.formal_model, specs[0], EdgeType.formalizes, payload=source)
    for index, name in enumerate(theorems):
        add_node(f"THM{index + 1:03d}", NodeKind.theorem, specs[index % len(specs)], EdgeType.formalizes,
                 payload={**source, "theorem": name})
    for edge in edges:
        repo.save_edge(edge)

    (root / "src").mkdir()
    for index in range(MODULES * size):
        path = f"src/part_{index:04d}.py"
        names = [f"work_{number}" for number in range(FUNCTIONS)]
        body = "\n".join(f"    if value > {step}:\n        value -= {step}" for step in range(1, 31))
        code = "\n\n".join(f"def {name}(value):\n{body}\n    return value\n" for name in names)
        (root / path).write_text(code, encoding="utf-8")
        for number, name in enumerate(names):
            repo.save_binding(BindingRecord(
                id=f"B{index * FUNCTIONS + number + 1:03d}", spec_id=specs[index % len(specs)],
                path=path, qualified_name=f"src.part_{index:04d}.{name}",
            ))
    for number in range(1, RUNS * size + 1):
        repo.save_run(RunRecord(id=f"R{number:03d}", snapshot="0" * 12, ok=True, test_output="passed\n" * 300))
    for number in range(1, NOTICES * size + 1):
        repo.save_notification(NotificationEvent(id=f"NTF-{number:03d}", title=f"Run {number}", kind="info", read=True))
    for number in range(1, APPROVALS * size + 1):
        repo.save_approval(ApprovalRequest(
            id=f"APR-{number:03d}", category=ApprovalCategory.agent_decision_request, title=f"Decision {number}",
            status="approved" if number > 3 else "pending", action=ApprovalAction(operation="decision"),
        ))
    repo.save_task(TaskRecord(id="TSK-001", goal="Old task", workflow_id="bugfix", stage="guidance"))
    todos = [engine.todos.create(f"Improve part {number}") for number in range(TODOS * size)]
    nodes = [{"id": key, "label": key, "kind": "process", "spec_ids": [key]} for key in specs[:30]]
    links = [{"id": f"L{n}", "source": specs[n], "target": specs[n + 1]} for n in range(29)]
    flow = engine.create_flow("Main flow", nodes, links)
    reminder = engine.audits.create(
        {"title": "Check", "prompt": "Check it.", "workflow_ids": ["bugfix"], "every_days": 30}
    )
    engine.generate_docs(include_agents_md=False)
    repo.rebuild_index()
    skill = next((root / ".agents" / "skills").iterdir()).name
    return {
        "spec_id": specs[0], "binding_id": "B001", "model_id": "FM001", "flow_id": flow.id,
        "todo_id": todos[0]["id"], "run_id": "R001", "reminder_id": reminder["id"], "approval_id": "APR-001",
        "workflow_id": "bugfix", "task_id": "TSK-001", "target": "agents", "name": skill,
    }


def page_routes(samples):
    """List the registered pages, so that a new page is measured without changing this file."""
    from nicegui import app

    from groundcontrol.dashboard.app import register_all_pages

    register_all_pages()
    # NiceGUI leaves pages out of the API schema, unlike the request handlers and its own files.
    pages = [route.path for route in app.routes if getattr(route, "include_in_schema", None) is False]
    return sorted(re.sub(r"{(\w+)}", lambda match: samples[match[1]], path) for path in pages)


def clock(action):
    start = time.perf_counter()
    action()
    return (time.perf_counter() - start) * 1000


def measure_services(root, repeat, record):
    """Time each call on a new engine, as every request of the dashboard does, and count opened files."""
    def engine():
        return GroundControlEngine(root, wait_for_model=False)

    cases = {
        "state token": lambda: engine().state_token(),
        "status": lambda: engine().status(),
        "overview": lambda: engine().overview(include_grounding=True),
        "complexity report": lambda: engine().complexity_report(),
        "effective policies": lambda: engine().graph.effective_policies(),
        "coverage report": lambda: engine().coverage_report(),
        "Todo list": lambda: engine().todos.inbox(),
        "wiki query": lambda: engine().wiki_queries.query("documented result of a case"),
    }
    opened = []
    counting = threading.Event()
    sys.addaudithook(lambda event, _: opened.append(1) if event == "open" and counting.is_set() else None)
    for name, action in cases.items():
        counting.set()
        action()  # The first call also warms the file cache, so it is not timed.
        counting.clear()
        record(f"{name}: files opened", "files", len(opened))
        opened.clear()
        for _ in range(repeat):
            record(name, "ms", clock(action))


def measure_commands(root, repeat, record):
    cli = [sys.executable, "-c", "from groundcontrol.cli.app import main; main()", "--project", str(root)]
    for command in COMMANDS:
        for _ in range(repeat):
            record(f"spec {command}", "ms", clock(
                lambda command=command: subprocess.run([*cli, *command.split()], check=True, capture_output=True)
            ))


def fetch(url, timeout=60):
    with urlopen(url, timeout=timeout) as response:
        return response.read()


class Server:
    """A read-only dashboard in its own process, which also reports the processor time it used."""

    CODE = (
        "import sys, time\n"
        "from nicegui import app\n"
        "from groundcontrol.dashboard.app import run_dashboard\n"
        "app.get('/speed-cpu')(lambda: time.process_time())\n"
        "run_dashboard(project_root=sys.argv[1], port=int(sys.argv[2]), read_only=True, show=False)\n"
    )

    def __init__(self, root):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        self.process = subprocess.Popen(
            [sys.executable, "-c", self.CODE, str(root), str(port)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(300):
            try:
                self.cpu()
                return
            except OSError:
                time.sleep(0.1)
        self.stop()
        raise RuntimeError("Dashboard did not start")

    def cpu(self):
        return float(fetch(self.base + "/speed-cpu", timeout=5))

    def stop(self):
        self.process.terminate()
        self.process.wait(timeout=10)


class Waiting:
    """Send small requests all the time: the longest one shows how long the server was blocked."""

    def __init__(self, base):
        self._url = base + "/groundcontrol-logo.png"
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run)
        self.longest = 0.0

    def _run(self):
        while not self._stop.wait(0.02):
            self.longest = max(self.longest, clock(lambda: fetch(self._url)))

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join()


def open_page(browser, url):
    """Open a page in a browser without cache and return it with the size of its HTML."""
    page = browser.new_page(viewport={"width": 1440, "height": 950})
    page.add_init_script(WATCH)
    response = page.goto(url)
    if not response.ok:
        raise RuntimeError(f"HTTP {response.status}")
    if page.wait_for_function(SETTLED, timeout=60_000).json_value() != "ready":
        raise RuntimeError("the page shows Load failed")
    return page, len(response.body()) / 1024


def measure_pages(browser, base, routes, repeat, record, failures):
    for route in routes:
        for _ in range(repeat):
            try:
                with Waiting(base) as waiting:
                    page, html = open_page(browser, base + route)
            except Exception as exc:
                failures.append(f"{route}: {str(exc).splitlines()[0]}")
                break
            facts = page.evaluate(FACTS)
            page.close()
            record(f"{route}: ready", "ms", facts["ready"])
            record(f"{route}: others wait", "ms", waiting.longest)
            record(f"{route}: long tasks", "ms", facts["tasks"])
            record(f"{route}: HTML", "KB", html)
            record(f"{route}: other files", "KB", facts["sent"])
            record(f"{route}: elements", "count", facts["elements"])


def measure_idle(browser, server, repeat, record):
    """Report how much of one processor core the server uses while nobody does anything."""
    pages = []
    for tabs in TABS:
        while len(pages) < tabs:
            pages.append(open_page(browser, server.base + "/specs")[0])
        for _ in range(repeat):
            before = server.cpu()
            used = clock(lambda: time.sleep(IDLE_SECONDS))
            record(f"idle server, {tabs} open tab(s)", "% core", (server.cpu() - before) * 100_000 / used)
    for page in pages:
        page.close()


def summary(case):
    values = case["values"]
    return statistics.median(values), max(values) - min(values)


def report(cases, before):
    """Print the median and the spread of each case, and what changed since the saved result."""
    for name, case in cases.items():
        median, spread = summary(case)
        line = f"{name:<48}{median:>10.1f} {case['unit']:<7}spread {spread:<9.1f}"
        if name in before:
            old, old_spread = summary(before[name])
            change = median - old
            real = abs(change) > max(spread, old_spread) and abs(change) >= abs(old) * 0.1
            percent = f"{change / old:+.0%}" if old else f"{change:+.1f}"
            line += f"before {old:<10.1f}{percent:<8}{'CHANGED' if real else 'within the noise'}"
        print(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repeat", type=int, help="runs of each case (default: 5 services, 3 commands, 1 page)")
    parser.add_argument("--large", action="store_true", help="use a project three times as large")
    parser.add_argument("--only", action="append", choices=GROUPS)
    parser.add_argument("--page", action="append", help="measure only this page, such as specs/S001")
    parser.add_argument("--json", type=Path, help="save the result")
    parser.add_argument("--compare", type=Path, help="show the difference from a saved result")
    options = parser.parse_args()
    groups = options.only or GROUPS
    saved = json.loads(options.compare.read_text(encoding="utf-8")) if options.compare else {}
    if saved and saved["large"] != options.large:
        parser.error("The saved result has another project size.")
    cases, failures = {}, []

    def record(name, unit, value):
        cases.setdefault(name, {"unit": unit, "values": []})["values"].append(value)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        root = Path(directory).resolve()
        samples = build_project(root, 3 if options.large else 1)
        if "services" in groups:
            measure_services(root, options.repeat or 5, record)
        if "commands" in groups:
            measure_commands(root, options.repeat or 3, record)
        if {"pages", "idle"} & set(groups):
            from playwright.sync_api import sync_playwright

            server = Server(root)
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(channel="chrome")
                    open_page(browser, server.base + "/settings/appearance")[0].close()  # Warm up both sides.
                    if "pages" in groups:
                        routes = page_routes(samples)
                        if options.page:  # Without the first slash, which Git Bash would turn into a path.
                            routes = ["/" + page.strip("/") for page in options.page]
                        measure_pages(browser, server.base, routes, options.repeat or 1, record, failures)
                    if "idle" in groups:
                        measure_idle(browser, server, options.repeat or 1, record)
                    browser.close()
            finally:
                server.stop()
    report(cases, saved.get("cases", {}))
    if options.json:
        options.json.write_text(json.dumps({"large": options.large, "cases": cases}, indent=1), encoding="utf-8")
    for failure in failures:
        print("FAILED", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
