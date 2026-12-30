"""Run with the project Python, Node Playwright and optionally CHROME_BIN."""

import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from approval_cases import search_by_words

from groundcontrol.ir.models import Lockfile, NodeKind
from groundcontrol.services.engine import GroundControlEngine


def main():
    script = Path(__file__).with_name("todo_browser.cjs").resolve()
    with tempfile.TemporaryDirectory() as directory:
        engine = GroundControlEngine(Path(directory))
        engine.init_project(project_name="Todo browser", write_docs=False, write_skills=False)
        search_by_words(engine)
        engine.create_node(node_id="S001", kind=NodeKind.spec, title="Mobile keyboard")
        engine.workflows.start_task("feature", "Adjust footer")
        engine.repo.save_lockfile(
            Lockfile(
                verified_run="R001",
                verified_snapshot=engine.repo.compute_snapshot(),
                verification_digest=engine.repo.verification_digest(),
            )
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        server = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "from groundcontrol.dashboard.app import run_dashboard; "
                f"run_dashboard(project_root='.',port={port},show=False)",
            ],
            cwd=directory,
        )
        try:
            for _ in range(120):
                try:
                    with urlopen(base + "/todos", timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("Todo dashboard did not start")
            subprocess.run(
                ["node", str(script), base, sys.executable, directory], check=True, timeout=120
            )
            assert engine.todos.search()["count"] == 0
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
