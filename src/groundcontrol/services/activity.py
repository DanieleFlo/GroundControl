"""Automatic record of CLI use, and the usage summary that the wiki log shows."""

from __future__ import annotations

import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from groundcontrol.storage.activity import ActivityStore

_READ = "wiki.read"
_QUERY = "wiki.query"
_LISTED_PAGES = 5
_TARGET_LENGTH = 200


class ActivityService:
    """Records commands. A failure here never reaches the command that is being recorded."""

    def __init__(self, project_root: Path) -> None:
        self._store = ActivityStore(project_root)

    def record(self, command: str, target: str, *, ok: bool, results: int | None = None) -> None:
        """Record one finished command."""
        at = datetime.now(UTC).isoformat(timespec="seconds")
        try:
            with self._store.session(write=True) as db:
                db.execute(
                    "INSERT INTO commands(at, command, target, ok, results) VALUES (?,?,?,?,?)",
                    (at, command, target[:_TARGET_LENGTH], ok, results),
                )
        except (OSError, sqlite3.Error, ValueError):
            return

    def take_usage(self) -> list[str]:
        """Summarize the wiki reads and queries since the last call. Query texts are left out."""
        try:
            with self._store.session(write=self._store.path.exists()) as db:
                rows = db.execute(
                    "SELECT command, target, results FROM commands WHERE reported = 0 AND ok AND command IN (?, ?)",
                    (_READ, _QUERY),
                ).fetchall()
                db.execute("UPDATE commands SET reported = 1 WHERE reported = 0")
        except (OSError, sqlite3.Error, ValueError):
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
        except (OSError, sqlite3.Error, ValueError):
            return []
        return [row["target"] for row in rows]
