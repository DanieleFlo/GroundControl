"""The code connections shown on `/lean` (S077)."""

import asyncio

from nicegui import ui
from nicegui.testing.user_simulation import user_simulation

from groundcontrol.dashboard.pages.lean import _render_connections

CODE = {"kind": "definition", "location": "formal/Shop/Cart.lean:10"}


def connections(**changes) -> dict:
    return {
        "problem": "", "advice": [], "uses": [], "used_by": [], "declares": [], "quotations": [], "notes": [],
    } | changes


def check_page(draw, check) -> None:
    """Open a page with the drawn content and check it."""
    async def run() -> None:
        async with user_simulation(root=draw) as user:
            await user.open("/")
            await check(user)

    asyncio.run(run())


def test_a_theorem_shows_its_code_quotations_and_advice() -> None:
    opened = []

    def theorem() -> None:
        lean = connections(
            problem="Run `spec formal list`.",
            advice=["Reuse Shop.total."],
            uses=[
                CODE | {"name": "Shop.total", "artifacts": ["FM001"]},
                CODE | {"name": "Shop.limit", "artifacts": []},
            ],
            quotations=[{"spec_id": "S001", "requirement": "REQ-01", "words": "SHALL add", "line": 3}],
            notes=[{"kind": "Not modelled", "text": "currencies."}],
        )
        _render_connections(lean, is_model=False, on_select=opened.append)

    async def check(user) -> None:
        for text in (
            "Lean Code Connections", "Run `spec formal list`.", "Reuse Shop.total.", "Uses (2)", "limit",
            "formal/Shop/Cart.lean:10", "Used by (0)", "No other code uses it.", "Quoted Requirements (1)",
            "S001 REQ-01", "«SHALL add»", "Not modelled", "currencies.",
        ):
            await user.should_see(text)
        with user.client:
            [link] = [link for link in user.find(ui.link).elements if link.text == "FM001 — total"]
            next(iter(link._event_listeners.values())).handler()

    check_page(theorem, check)
    assert opened == ["FM001"]


def test_a_model_shows_what_it_declares() -> None:
    async def check(user) -> None:
        await user.should_see("No declaration found.")
        await user.should_see("No requirement is quoted in this code.")
        await user.should_not_see("Used by (0)")

    check_page(lambda: _render_connections(connections(), is_model=True, on_select=print), check)
