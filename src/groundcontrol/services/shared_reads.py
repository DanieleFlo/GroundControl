"""Slow reads that all open tabs of the dashboard share, safe to call from several threads (S033)."""

from __future__ import annotations

import copy
import math
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, replace
from functools import cache as cached
from typing import Any

from groundcontrol.ir.models import NotificationEvent
from groundcontrol.services.engine import GroundControlEngine

CHECK_SECONDS = 1.5
AUDIT_CHECK_SECONDS = 60

REPORTS: dict[str, Callable[[GroundControlEngine], Any]] = {
    "overview": lambda engine: engine.overview(include_grounding=True),
    "complexity": lambda engine: engine.complexity_report(),
    "links": lambda engine: {"code": engine.bindings.coverage_summary(), "behavior": engine.behavior.summary()},
    "grounding": lambda engine: engine.graph.compute_grounding_report(),
    "exclusions": lambda engine: engine.preview_exclusions(),
}


class SharedReports:
    """Computes a report once for each state of the project, whoever asks for it."""

    def __init__(self, open_engine: Callable[[], GroundControlEngine]) -> None:
        # One engine for all reports, because it remembers the symbols of files that did not change.
        self._engine = cached(open_engine)
        self._guard = threading.Lock()
        self._kept: dict[str, tuple[str, Future]] = {}

    def get(self, name: str) -> Any:
        """Return a report of the current state. Never call it on the event loop: it can take seconds."""
        engine = self._engine()
        # Read before the report: a change made meanwhile gives another state, so it is never hidden.
        state = engine.reports_state()
        with self._guard:
            kept = self._kept.get(name)
            is_new = kept is None or kept[0] != state
            if is_new:
                kept = self._kept[name] = (state, Future())
        report = kept[1]
        if is_new:
            try:
                with engine.repo.one_reading():
                    report.set_result(REPORTS[name](engine))
            except BaseException as exc:
                with self._guard:
                    if self._kept.get(name) is kept:
                        del self._kept[name]
                report.set_exception(exc)
        return copy.deepcopy(report.result())


@dataclass(frozen=True)
class LiveState:
    """What the header of every page shows, and two texts that tell whether the project or its activity changed."""

    token: str
    activity: str
    pending_approvals: int
    due_audits: int
    notifications: tuple[NotificationEvent, ...]


class LiveCheck:
    """One check for changes that all tabs share. A caller waits for a check that is running."""

    def __init__(
        self,
        open_engine: Callable[[], GroundControlEngine],
        *,
        read_only: bool,
        activity: Callable[[], str] = lambda: "",
    ) -> None:
        self._open_engine = open_engine
        self._activity = activity
        self._read_only = read_only
        self._lock = threading.Lock()
        self._known: LiveState | None = None
        self._started = -math.inf
        self._audits_checked = -math.inf

    def now(self) -> LiveState:
        """Return the state of this moment, for a page that opens."""
        asked = time.perf_counter()
        with self._lock:
            # The first tick of a page that opens announces the audits that became due.
            self._audits_checked = -math.inf
            return self._read(asked)

    def periodic(self) -> LiveState:
        """Return the state of the current interval, which only the first tab has to read."""
        # Timers are not exact, so an interval ends a little earlier than the next tick.
        oldest = time.perf_counter() - 0.8 * CHECK_SECONDS
        with self._lock:
            # Passing time makes an audit due without changing the token, so check it first.
            if not self._read_only and time.perf_counter() - self._audits_checked >= AUDIT_CHECK_SECONDS:
                self._audits_checked = time.perf_counter()
                if self._open_engine().audits.notify_due():
                    oldest = math.inf
            return self._read(oldest)

    def _read(self, oldest: float) -> LiveState:
        """Return the known state if its check started late enough, or make a new check."""
        if self._known is not None and self._started >= oldest:
            return self._known
        started = time.perf_counter()
        engine = self._open_engine()
        token = engine.state_token()
        activity = self._activity()
        if self._known is None or self._known.token != token:
            self._known = LiveState(
                token,
                activity,
                engine.approvals.pending_count(),
                len(engine.audits.list_reminders(due_only=True)),
                tuple(engine.approvals.list_notifications()),
            )
        elif self._known.activity != activity:
            # Commands that only read change the activity and nothing that a report depends on (S084).
            self._known = replace(self._known, activity=activity)
        # Only now: a check that failed is made again.
        self._started = started
        return self._known
