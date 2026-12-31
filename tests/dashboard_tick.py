"""Runs the periodic work of an open dashboard page at once, instead of waiting for its timers."""

import asyncio
from inspect import isawaitable
from unittest.mock import patch

from nicegui import background_tasks, ui


async def tick(user, *, only: str | None = None, settle: bool = True) -> None:
    """Run every timer of the page, or the one with a callback name, then wait for the refreshes it starts."""
    before = set(background_tasks.running_tasks)
    shared_reads = "groundcontrol.services.shared_reads"
    # Without intervals to share, each tick makes its own checks.
    with patch(f"{shared_reads}.CHECK_SECONDS", 0), patch(f"{shared_reads}.AUDIT_CHECK_SECONDS", 0), user.client:
        for timer in list(user.find(ui.timer).elements):
            if only in (None, timer.callback.__name__):
                result = timer.callback()
                if isawaitable(result):
                    await result
    started = background_tasks.running_tasks - before
    if settle and started:
        await asyncio.wait(started, timeout=10)
