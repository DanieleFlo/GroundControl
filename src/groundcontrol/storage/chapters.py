"""Rebuildable full-text index of wiki chapters with their line ranges."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable
from contextlib import closing
from pathlib import Path
from typing import Any, NamedTuple

from groundcontrol.storage.index import extract_query_terms


class ChapterRow(NamedTuple):
    page: str
    chapter: str
    page_title: str
    title: str
    start: int
    end: int
    tokens: int
    gist: str
    body: str


class ChapterSearchIndex:
    """Stores chapters derived from the wiki files and rebuilds itself when a file changes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _refresh(self, db: sqlite3.Connection, version: str, load: Callable[[], Iterable[ChapterRow]]) -> None:
        db.execute("BEGIN IMMEDIATE")  # Two processes must not rebuild at the same time.
        db.execute("CREATE TABLE IF NOT EXISTS source(version TEXT NOT NULL)")
        if db.execute("SELECT version FROM source").fetchone() == (version,):
            return
        db.execute("DROP TABLE IF EXISTS chapters")
        db.execute(
            "CREATE VIRTUAL TABLE chapters USING fts5(page UNINDEXED, chapter UNINDEXED, page_title, title, "
            "first UNINDEXED, last UNINDEXED, tokens UNINDEXED, gist, body, tokenize='porter unicode61')"
        )
        db.executemany("INSERT INTO chapters VALUES (?,?,?,?,?,?,?,?,?)", load())
        db.execute("DELETE FROM source")
        db.execute("INSERT INTO source VALUES (?)", (version,))

    def search(
        self, question: str, version: str, load: Callable[[], Iterable[ChapterRow]], *, limit: int
    ) -> list[tuple[float, dict[str, Any]]]:
        """Return scored chapters, best first. `load` runs only when `version` is new."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            return self._search(question, version, load, limit)
        except sqlite3.OperationalError:
            raise
        except sqlite3.DatabaseError:
            # A damaged file holds nothing that the wiki does not have.
            self.path.unlink(missing_ok=True)
            return self._search(question, version, load, limit)

    def rows(self, version: str, load: Callable[[], Iterable[ChapterRow]]) -> list[ChapterRow]:
        """Return every chapter. `load` runs only when `version` is new."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            self._refresh(db, version, load)
            return [ChapterRow(*row) for row in db.execute("SELECT * FROM chapters")]

    def _search(
        self, question: str, version: str, load: Callable[[], Iterable[ChapterRow]], limit: int
    ) -> list[tuple[float, dict[str, Any]]]:
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            self._refresh(db, version, load)
            terms = " OR ".join(f'"{term}"' for term in extract_query_terms(question))
            if not terms:
                return []
            rows = db.execute(
                "SELECT page, chapter, page_title, title, first, last, tokens, gist, "
                "bm25(chapters, 0, 0, 1.5, 3, 0, 0, 0, 2, 1) AS rank "
                "FROM chapters WHERE chapters MATCH ? ORDER BY rank LIMIT ?",
                (terms, limit),
            )
            names = ("page", "chapter", "page_title", "title", "first", "last", "tokens", "gist")
            return [(-row[-1], dict(zip(names, row[:-1], strict=True))) for row in rows]
