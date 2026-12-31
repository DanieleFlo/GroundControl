"""Reads what Live Activity shows: the recorded events and those of Git, newest first (S084)."""

from __future__ import annotations

import sqlite3
from collections.abc import Collection
from datetime import timedelta
from pathlib import Path
from typing import Any

from groundcontrol.config.activity import EVENT_LOOKS, KEPT_DAYS, EventGroup, EventType
from groundcontrol.services.activity import SIGN_OF_LIFE_SECONDS, now
from groundcontrol.storage.activity import ActivityStore
from groundcontrol.storage.git_log import GitEvent, GitLog

PAGE_EVENTS = 60
_PAGES = {"AUD": "audits", "APR": "approvals", "TD": "todos", "FLW": "flows", "TSK": "tasks", "R": "runs"}


def _address(target: str, kind: str) -> str:
    """Return the page of a record, or nothing when it has none."""
    if kind in (EventType.spec_direct, EventType.spec_approved, EventType.link):
        return f"/specs/{target}"
    prefix, digits = target.rstrip("0123456789").rstrip("-"), target[-1:]
    return f"/{_PAGES[prefix]}/{target}" if prefix in _PAGES and digits.isdigit() else ""


def _of_git(event: GitEvent) -> dict[str, Any]:
    return {
        "id": f"git-{event.at}-{event.commit}-{event.action}",
        "at": event.at,
        "type": EventType.git.value,
        "source": "git",
        "target": event.commit,
        "title": event.title,
        "result": event.action,
        "state": "ok",
        "approval_id": None,
        "url": "",
    }


class ActivityFeed:
    """One reader that all open pages share, because it keeps the parsed logs of Git."""

    def __init__(self, project_root: Path) -> None:
        self._store = ActivityStore(project_root)
        self._git = GitLog(project_root)

    def marker(self) -> str:
        """Return a cheap text that changes when the feed can have changed."""
        try:
            stat = self._store.path.stat()
            stored = f"{stat.st_mtime_ns}:{stat.st_size}"
        except OSError:
            stored = ""
        return f"{stored}|{self._git.marker()}"

    def page(
        self, *, group: str = "", hidden: Collection[str] = (), before: tuple[str, str] | None = None
    ) -> dict[str, Any]:
        """Return the newest events, or those older than the last one that a page shows."""
        kinds = [
            kind
            for kind, look in EVENT_LOOKS.items()
            if (not group or look.group == EventGroup(group)) and kind not in hidden
        ]
        found = self._stored(kinds, before[0] if before else "")
        if EventType.git in kinds:
            oldest = now(ago=timedelta(days=KEPT_DAYS))
            found += [_of_git(event) for event in self._git.events() if event.at >= oldest]
        found.sort(key=_position, reverse=True)
        if before:
            found = [event for event in found if _position(event) < before]
        return {"events": found[:PAGE_EVENTS], "more": len(found) > PAGE_EVENTS}

    def _stored(self, kinds: list[EventType], until: str) -> list[dict[str, Any]]:
        """Read one event more than a page, and all those of the same moment as the last one shown."""
        marks = ",".join("?" * len(kinds))
        silent = now(ago=timedelta(seconds=3 * SIGN_OF_LIFE_SECONDS))
        with self._store.session() as db:
            rows = db.execute(
                f"SELECT * FROM events WHERE type IN ({marks}) AND at < ? ORDER BY at DESC, number DESC LIMIT ?",
                (*kinds, until or "~", PAGE_EVENTS + 1),
            ).fetchall()
            if until:
                rows += db.execute(f"SELECT * FROM events WHERE type IN ({marks}) AND at = ?", (*kinds, until)).fetchall()
        return [
            {
                "id": f"{row['number']:012d}",
                **{name: row[name] for name in ("at", "type", "source", "target", "title", "result", "approval_id")},
                "state": "interrupted" if row["state"] == "running" and row["seen"] < silent else row["state"],
                "url": _address(row["target"], row["type"]),
            }
            for row in rows
        ]


def _position(event: dict[str, Any]) -> tuple[str, str]:
    return event["at"], event["id"]


def read_page(feed: ActivityFeed, **choice: Any) -> dict[str, Any] | None:
    """Read a page for the dashboard, or None when the store cannot be read now."""
    try:
        return feed.page(**choice)
    except (OSError, sqlite3.Error, ValueError):
        return None
