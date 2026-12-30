"""Decide approval requests on the simulated page, as a person does (S005)."""

from __future__ import annotations

import asyncio
from typing import Any

from nicegui import ui

FORMS = {"Reject": "Reject", "Request changes": "Send to the agent", "Reject new": "Reject new"}


def press(user: Any, label: str) -> None:
    """Click the only button with this text."""
    with user.client:
        buttons = [b for b in user.find(kind=ui.button).elements if b.text == label]
        assert len(buttons) == 1, (label, len(buttons))
    user.find(kind=ui.button, content=label).click()


async def decide(user: Any, label: str, text: str = "") -> None:
    """Take one decision, writing the mandatory text where the page asks for it, and wait for its result."""
    await user.should_see(label, retries=50)
    press(user, label)
    if label in FORMS:
        with user.client:
            next(iter(user.find(kind=ui.textarea).elements)).set_value(text)
        press(user, FORMS[label])
    for _ in range(100):
        await asyncio.sleep(0.02)
        with user.client:
            if not any(b.text == FORMS.get(label, label) for b in _buttons(user)):
                return
    raise AssertionError(f"{label} had no result")


def _buttons(user: Any) -> list[ui.button]:
    return [e for e in user.client.elements.values() if isinstance(e, ui.button)]
