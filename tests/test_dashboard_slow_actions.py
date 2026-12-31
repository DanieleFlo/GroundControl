"""Buttons and filters that work outside the event loop show their result when it is ready (S033)."""

import asyncio
from pathlib import Path
from unittest.mock import patch

import pytest
from nicegui import ui
from nicegui.testing.user_interaction import UserInteraction
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard import app as dash_app
from groundcontrol.dashboard.state import configure_context
from groundcontrol.ir.models import NodeKind
from groundcontrol.services.engine import GroundControlEngine


@pytest.fixture
def engine(tmp_path: Path) -> GroundControlEngine:
    engine = GroundControlEngine(tmp_path)
    engine.init_project(project_name="Slow actions", write_agents_md=False)
    (tmp_path / "src").mkdir(exist_ok=True)
    (tmp_path / "src" / "app.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    config = engine.get_config()
    config.required_coverage_paths = ["src"]
    engine.repo.save_config(config)
    engine.create_node(node_id="S001", kind=NodeKind.spec, title="First")
    return engine


def _browse(engine, scenario, *, read_only=False):
    async def run():
        async with user_simulation() as user:
            configure_context(engine.repo.project_root, read_only=read_only)
            dash_app.register_all_pages(force=True)
            await scenario(user)

    asyncio.run(run())


def _press(user, label):
    button = next(b for b in user.find(ui.button).elements if b.text == label)
    UserInteraction(user, {button}, None).trigger("click")


async def _choose(user, option, value):
    with user.client:
        next(s for s in user.find(ui.select).elements if option in s.options).set_value(value)


async def _until(ready):
    for _ in range(400):
        if ready():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("The result did not arrive")


@pytest.mark.parametrize("agents_md", [True, False])
def test_docs_are_generated_and_checked(engine, agents_md):
    config = engine.get_config()
    config.manage_agents_md = agents_md
    engine.repo.save_config(config)

    async def scenario(user):
        await user.open("/docs")
        _press(user, "Generate Docs & AGENTS.md" if agents_md else "Generate Docs")
        await user.should_see(
            "and AGENTS.md for snapshot" if agents_md else "AGENTS.md preserved because", retries=200
        )
        _press(user, "Lint Wiki")
        await user.should_see("Wiki lint", retries=200)

    _browse(engine, scenario)
    assert (engine.repo.project_root / "AGENTS.md").exists() is agents_md


def test_a_report_follows_its_format_and_can_be_downloaded(engine):
    async def scenario(user):
        await user.open("/docs")
        for fmt, kind, extension in (("mermaid", ui.mermaid, "mmd"), ("dot", ui.code, "dot"), ("html", ui.code, "html")):
            await _choose(user, "mermaid", fmt)
            rendered = engine.renderer.render(view="overview", fmt=fmt, scope=None)
            await _until(
                lambda kind=kind, rendered=rendered: any(
                    e.content.strip() == rendered.strip() for e in user.client.elements.values() if isinstance(e, kind)
                )
            )
            assert engine.get_ui_preferences().report_format == fmt
            with patch.object(ui, "download") as download:
                _press(user, "Download Export")
                await _until(lambda download=download: download.called)
            download.assert_called_once_with(rendered.encode(), f"groundcontrol-overview.{extension}")

    _browse(engine, scenario)


def test_a_candidate_rule_shows_its_impact_before_it_is_added(engine):
    async def scenario(user):
        await user.open("/exclusions")
        preview = "Preview Impact"
        pattern = next(i for i in user.find(ui.input).elements if "src/generated" in i.props.get("placeholder", ""))
        _press(user, preview)
        await user.should_see("Enter a pattern to preview its impact.")
        with user.client:
            pattern.set_value("../outside/**")
        _press(user, preview)
        await user.should_see("is forbidden in exclusion patterns", retries=100)
        with user.client:
            pattern.set_value("src/**")
        _press(user, preview)
        await user.should_see("• File: src/app.py", retries=100)

    _browse(engine, scenario)


def test_read_only_mode_adds_no_rule(engine):
    async def scenario(user):
        await user.open("/exclusions")
        _press(user, "Add Rule")
        await user.should_see("Disabled in --read-only mode.")

    _browse(engine, scenario, read_only=True)
    assert engine.list_exclusions() == []


def test_read_only_mode_records_no_wiki_check(engine):
    async def scenario(user):
        await user.open("/docs")
        _press(user, "Lint Wiki")
        await user.should_see("Wiki lint logging is disabled in --read-only mode.")

    _browse(engine, scenario, read_only=True)
