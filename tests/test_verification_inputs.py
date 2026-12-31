import asyncio
import threading
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard.app import register_all_pages
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import BindingRecord, CheckStatus, NodeKind
from groundcontrol.services.engine import GroundControlEngine


def project(root):
    engine = GroundControlEngine(root)
    engine.init_project(project_name="Evidence")
    tests = root / "tests"
    tests.mkdir()
    (tests / "test_ok.py").write_text("def test_ok(): pass\n")
    return engine


def test_independent_inputs(tmp_path):
    e = project(tmp_path)
    run = e.compiler.run()
    assert run.ok and e.status()["is_verified"]
    task = e.workflows.start_task("refactor", "Verify current evidence")
    e.workflows.transition(task.id, to_stage="baseline_green")
    for path in ["tests/test_ok.py", "uv.lock", "pytest.ini", "pyproject.toml"]:
        target = tmp_path / path
        original = target.read_bytes() if target.exists() else None
        target.write_text("# change")
        assert e.repo.compute_snapshot() == run.snapshot
        assert not e.status()["is_verified"]
        assert not e.diff_against_verified()["in_sync"]
        with pytest.raises(ValueError, match="Verified gate"):
            e.workflows.transition(task.id, to_stage="characterization_tests")
        if original is None:
            target.unlink()
        else:
            target.write_bytes(original)
    assert e.status()["is_verified"]


def test_execution_evidence(tmp_path):
    e = project(tmp_path)
    path = "tests/test_diff.py"
    e.create_node(
        node_id="T1",
        kind=NodeKind.test,
        title="Diff",
        payload={"method": "differential", "path": path},
    )
    for reason, source in [
        ("MISSING", ""),
        ("SKIPPED", "import pytest\ndef test_skip(): pytest.skip()\n"),
        ("FAILED", "def test_fail(): assert False\n"),
    ]:
        (tmp_path / path).write_text(source)
        result = e.compiler.run()
        assert not result.ok
        assert result.checks["conformance"] == CheckStatus.failed
        assert any(d.reason == "CONFORMANCE_" + reason for d in result.diagnostics)
    (tmp_path / path).write_text("def test_diff(): pass\n")
    assert e.compiler.run().ok


def test_complexity_limits(tmp_path):
    e = project(tmp_path)
    cfg = e.get_config()
    cfg.required_coverage_paths = ["pkg.py"]
    src = tmp_path / "pkg.py"
    src.write_text("a = 1\n" * 16 + "if a:\n    a = 0\n" + "b = 1\n" * 2)
    cfg.complexity_limit = 2
    e.repo.save_config(cfg)
    row = e.inspect()["complexity"][0]
    assert row["logical_lines"] == 20 and row["cyclomatic_complexity"] == 2
    src.write_text("a = 1\n" * 20 + "if a:\n    a = 0\n" * 5)
    assert e.inspect()["complexity"][0]["score"] == 2.5
    run = e.compiler.run()
    assert not run.ok
    assert any(d.code == "E506" and d.reason == "FILE_COMPLEXITY_EXCEEDED" for d in run.diagnostics)
    src.write_text("a = 1\n" * 10 + "if a:\n    a = 0\n" * 5)
    assert e.inspect()["complexity"][0]["score"] == 2
    assert e.inspect()["ok"]
    src.write_text(src.read_text() + "a = 2\n")
    assert any(d["code"] == "E506" for d in e.inspect()["diagnostics"])
    src.write_text("def foo(): pass\ndef bar(): pass\n")
    e.create_node(node_id="S1", kind=NodeKind.spec, title="One")
    for symbol in ["foo", "bar"]:
        e.bindings.register_binding("S1", "pkg.py", symbol)
    assert e.inspect()["complexity"][0]["distinct_specifications"] == 1
    src.write_text("if !")
    assert any(d["code"] == "E505" for d in e.inspect()["diagnostics"])
    from groundcontrol.services.complexity import measure_files

    e.repo.save_binding(
        BindingRecord(id="B042", path="../outside.py", spec_id="S1", qualified_name="foo")
    )
    assert any(d.location == "../outside.py" for d in measure_files(e.repo)[1])


def test_overview_heartbeat_and_failed_read(tmp_path, monkeypatch):
    engine = project(tmp_path)
    engine.submit_suggestion(
        title="Example", problem="Example", proposal="Example", request_approval=True
    )
    started = threading.Event()
    release = threading.Event()

    def blocked_read(self, **kwargs):
        started.set()
        assert release.wait(5)
        raise OSError("Unavailable")

    monkeypatch.setattr(GroundControlEngine, "overview", blocked_read)

    async def scenario():
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)
            register_all_pages(force=True)
            client = await user.open("/", built=False)
            assert await asyncio.to_thread(started.wait, 2)
            try:
                await user.should_see("Loading page")
                elements = list(client.elements.values())
                assert sum("gc-placeholder-overview-kpis" in e.classes for e in elements) == 6
                assert any("gc-overview-kpis" in e.classes for e in elements)
                response = await asyncio.wait_for(user.http_client.get("/workflows"), 2)
                assert response.status_code == 200 and not release.is_set()
            finally:
                release.set()
            await user.should_see("Could not load this page.", retries=20)
            await user.should_not_see("Loading page")

    asyncio.run(scenario())


def test_loading_feedback(tmp_path: Path):
    from groundcontrol.dashboard.layout import loading_page

    async def scenario():
        engine = project(tmp_path)
        async with user_simulation() as user:
            configure_context(tmp_path, read_only=True)

            @ui.page("/load-test")
            @loading_page
            def load_test():
                assert ui.context.client.content is not None
                raise RuntimeError("fixture failure")

            for dark in (True, False):
                engine.update_ui_preferences(dark_mode=dark)
                response = await user.http_client.get("/load-test")
                assert "Loading page" in response.text and "aria-busy" in response.text
                assert "gc-shimmer" in response.text and "prefers-reduced-motion" in response.text
                assert "Could not load this page." not in response.text
            client = await user.open("/load-test")
            for handler in client.connect_handlers:
                client.safe_invoke(handler)
            await user.should_see("Could not load this page.")
            await user.should_not_see("Loading page")

    asyncio.run(scenario())
