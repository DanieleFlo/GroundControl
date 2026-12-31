"""Automatic record of what happens in a project, and the usage summary that the wiki log shows."""

from __future__ import annotations

import sqlite3
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel

from groundcontrol.config.activity import COMMAND_TYPES, KEPT_DAYS, KEPT_EVENTS, SERVERS, EventType
from groundcontrol.services.activity_events import Event, describe_change
from groundcontrol.storage.activity import ActivityStore
from groundcontrol.storage.local import LocalChange

_READ = "wiki.read"
_QUERY = "wiki.query"
_LISTED_PAGES = 5
_TARGET_LENGTH = 200
_SHOWN_AFTER_SECONDS = 1.0
SIGN_OF_LIFE_SECONDS = 10.0
_FAILURES = (OSError, sqlite3.Error, ValueError)


def now(*, ago: timedelta = timedelta()) -> str:
    return (datetime.now(UTC) - ago).isoformat(timespec="milliseconds")


class RunningCommand:
    """The CLI command of this process. It appears in the feed while it runs, if it is not over at once."""

    def __init__(self, service: ActivityService, event: Event) -> None:
        self.event = event
        self.caused_events = False
        self.number: int | None = None
        self._service = service
        self._over = threading.Event()
        self._thread = threading.Thread(target=self._show, daemon=True)
        self._thread.start()

    def _show(self) -> None:
        if self._over.wait(_SHOWN_AFTER_SECONDS):
            return
        self.number = self._service.save_event(self.event, source="cli", state="running")
        while self.number and not self._over.wait(SIGN_OF_LIFE_SECONDS):
            self._service.sign_of_life(self.number)

    def end(self) -> bool:
        """Stop the signs of life. Return False when the command had already ended."""
        if self._over.is_set():
            return False
        self._over.set()
        self._thread.join()
        return True


# The command that this process carries out, and the approval that is being applied.
_COMMAND: ContextVar[RunningCommand | None] = ContextVar("running_command", default=None)
_APPROVAL: ContextVar[str | None] = ContextVar("applied_approval", default=None)


@contextmanager
def applying(approval_id: str) -> Iterator[None]:
    """Give the approval ID to every event of the changes made inside this block."""
    token = _APPROVAL.set(approval_id)
    try:
        yield
    finally:
        _APPROVAL.reset(token)


class ActivityService:
    """Records commands and events. A failure here never reaches the operation that is being recorded."""

    def __init__(self, project_root: Path) -> None:
        self._store = ActivityStore(project_root)
        self._config = project_root / ".spec" / "config.json"

    # --- Commands ---

    def begin(self, command: str, target: str) -> None:
        """Follow a command that starts. It ends with `record`, or with `close` if it gives no answer."""
        event = Event(COMMAND_TYPES.get(command, EventType.command), target, _spoken(command))
        if command in SERVERS:
            self.save_event(event, source="cli")
        else:
            _COMMAND.set(RunningCommand(self, event))

    def record(self, command: str, target: str, *, ok: bool, results: int | None = None) -> None:
        """Record one finished command."""
        if not self._config.is_file():
            return
        try:
            with self._store.session(write=True) as db:
                db.execute(
                    "INSERT INTO commands(at, command, target, ok, results) VALUES (?,?,?,?,?)",
                    (now(), command, target[:_TARGET_LENGTH], ok, results),
                )
        except _FAILURES:
            return
        found = "" if results is None else f"{results} result{'' if results == 1 else 's'}"
        self.close(ok=ok, result=found, target=target)

    def close(self, *, ok: bool, result: str = "", target: str = "") -> None:
        """End the running command: its own event is kept only if it caused no other."""
        command = _COMMAND.get()
        if command is None or not command.end():
            return
        _COMMAND.set(None)
        event = command.event._replace(result=result, target=target or command.event.target, ok=ok)
        if command.number:
            self._finish(command.number, None if command.caused_events else event)
        elif not command.caused_events:
            self.save_event(event, source="cli")

    def _finish(self, number: int, event: Event | None) -> None:
        """Complete the row of a command, or remove it when other events already tell what it did."""
        try:
            with self._store.session(write=True) as db:
                if event is None:
                    db.execute("DELETE FROM events WHERE number = ?", (number,))
                else:
                    db.execute(
                        "UPDATE events SET state = ?, result = ?, target = ? WHERE number = ?",
                        ("ok" if event.ok else "failed", event.result, event.target[:_TARGET_LENGTH], number),
                    )
        except _FAILURES:
            return

    def sign_of_life(self, number: int) -> None:
        """Say that a running command is still there."""
        try:
            with self._store.session(write=True) as db:
                db.execute("UPDATE events SET seen = ? WHERE number = ?", (now(), number))
        except _FAILURES:
            return

    # --- Events ---

    def saved(self, before: BaseModel | None, after: BaseModel | None) -> None:
        """Record that a project record was created, changed or deleted."""
        event = describe_change(before, after)
        if event is not None:
            self.add(event)

    def add(self, event: Event) -> None:
        """Record what an operation did. The command that caused it needs no row of its own."""
        command = _COMMAND.get()
        saved = self.save_event(event, source="cli" if command else "dashboard")
        if saved and command:
            command.caused_events = True

    def listener(self, kind: EventType) -> Callable[[LocalChange], None]:
        """Return a callback that records the changes of a local store as events of one type."""
        return lambda change: self.add(Event(kind, change.id, change.title, change.action.replace("_", " ")))

    def save_event(self, event: Event, *, source: str, state: str = "") -> int | None:
        """Store one event and return its number. Old events make room for it."""
        if not self._config.is_file():
            return None
        approval = _APPROVAL.get()
        kind = EventType.spec_approved if approval and event.type == EventType.spec_direct else event.type
        at = now()
        row = (
            at, kind, source, event.target[:_TARGET_LENGTH],
            event.title[:_TARGET_LENGTH], event.result[:_TARGET_LENGTH],
            state or ("ok" if event.ok else "failed"), approval, at,
        )  # fmt: skip
        try:
            with self._store.session(write=True) as db:
                number = db.execute(
                    "INSERT INTO events(at, type, source, target, title, result, state, approval_id, seen) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    row,
                ).lastrowid
                db.execute(
                    "DELETE FROM events WHERE number <= ? OR at < ?",
                    (number - KEPT_EVENTS, now(ago=timedelta(days=KEPT_DAYS))),
                )
                return number
        except _FAILURES:
            return None

    # --- Wiki summary ---

    def take_usage(self) -> list[str]:
        """Summarize the wiki reads and queries since the last call. Query texts are left out."""
        try:
            with self._store.session(write=self._store.path.exists()) as db:
                rows = db.execute(
                    "SELECT command, target, results FROM commands WHERE reported = 0 AND ok AND command IN (?, ?)",
                    (_READ, _QUERY),
                ).fetchall()
                db.execute("UPDATE commands SET reported = 1 WHERE reported = 0")
        except _FAILURES:
            return []
        reads = Counter(row["target"].partition("#")[0] for row in rows if row["command"] == _READ)
        queries = [row["results"] for row in rows if row["command"] == _QUERY]
        lines = []
        if reads:
            pages = ", ".join(f"{page} ({count})" for page, count in reads.most_common(_LISTED_PAGES))
            lines.append(f"Reads: {reads.total()}, most read: {pages}")
        if queries:
            lines.append(f"Queries: {len(queries)}, without results: {queries.count(0)}")
        return lines

    def unanswered_questions(self, limit: int = 5) -> list[str]:
        """Return the latest wiki questions without results: subjects that may need a chapter."""
        try:
            with self._store.session() as db:
                rows = db.execute(
                    "SELECT target FROM commands WHERE command = ? AND results = 0 "
                    "GROUP BY target ORDER BY MAX(number) DESC LIMIT ?",
                    (_QUERY, limit),
                ).fetchall()
        except _FAILURES:
            return []
        return [row["target"] for row in rows]


def _spoken(command: str) -> str:
    """Write a command as the user types it."""
    return f"spec {command.replace('.', ' ')}"
