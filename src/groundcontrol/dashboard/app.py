"""NiceGUI application factory and runner for GroundControl."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from nicegui import app as nicegui_app
from nicegui import ui

from groundcontrol.dashboard.assets.loader import LOGO_FILE, LOGO_URL
from groundcontrol.dashboard.pages.activity import register_activity_page
from groundcontrol.dashboard.pages.approvals import register_approvals_pages
from groundcontrol.dashboard.pages.audits import register_audits_pages
from groundcontrol.dashboard.pages.bindings import register_bindings_pages
from groundcontrol.dashboard.pages.complexity import register_complexity_page
from groundcontrol.dashboard.pages.docs import register_docs_page
from groundcontrol.dashboard.pages.exclusions import register_exclusions_page
from groundcontrol.dashboard.pages.flows import register_flows_pages
from groundcontrol.dashboard.pages.instructions import register_instructions_page
from groundcontrol.dashboard.pages.lean import register_lean_pages
from groundcontrol.dashboard.pages.overview import register_overview_page
from groundcontrol.dashboard.pages.search import register_search_page
from groundcontrol.dashboard.pages.settings import register_settings_page
from groundcontrol.dashboard.pages.skills import register_skills_pages
from groundcontrol.dashboard.pages.specifications import register_specifications_pages
from groundcontrol.dashboard.pages.todos import register_todo_pages
from groundcontrol.dashboard.pages.verification import register_verification_pages
from groundcontrol.dashboard.pages.workflows import register_workflows_pages
from groundcontrol.dashboard.state import configure_context

_REGISTERED = False


def register_all_pages(*, force: bool = False) -> None:
    """Register all GroundControl NiceGUI pages once (or re-register when force=True)."""
    global _REGISTERED
    if _REGISTERED and not force:
        return
    nicegui_app.add_static_file(local_file=LOGO_FILE, url_path=LOGO_URL)
    register_overview_page()
    register_activity_page()
    register_approvals_pages()
    register_specifications_pages()
    register_flows_pages()
    register_lean_pages()
    register_bindings_pages()
    register_workflows_pages()
    register_todo_pages()
    register_audits_pages()
    register_skills_pages()
    register_instructions_page()
    register_exclusions_page()
    register_verification_pages()
    register_search_page()
    register_docs_page()
    register_complexity_page()
    register_settings_page()
    _REGISTERED = True


def _handle_loop_exception(
    loop: asyncio.AbstractEventLoop, context: dict[str, Any]
) -> None:
    """Suppress harmless Windows ProactorEventLoop WinError 10054 reset noise on browser tab close."""
    exc = context.get("exception")
    if isinstance(exc, ConnectionResetError) and getattr(exc, "winerror", None) == 10054:
        return
    loop.default_exception_handler(context)


def run_dashboard(
    *,
    project_root: Path | str,
    host: str = "127.0.0.1",
    port: int = 8080,
    read_only: bool = False,
    show: bool = True,
) -> None:
    """Configure dashboard state, register all routes, and launch local NiceGUI server."""
    context = configure_context(project_root, read_only=read_only)
    register_all_pages()
    nicegui_app.on_startup(lambda: context.engine().rag.start())
    nicegui_app.on_startup(
        lambda: asyncio.get_running_loop().set_exception_handler(_handle_loop_exception)
    )
    ui.run(
        host=host,
        port=port,
        title="GroundControl",
        favicon=LOGO_FILE,
        reload=False,
        show=show,
    )
