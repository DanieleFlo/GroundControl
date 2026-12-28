"""Project-local operational data, separate from the verification snapshot."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from groundcontrol.ir.todos import TodoRecord
from groundcontrol.retrieval.semantic import chunk_text


def _chunks(record):
    yield "title", record.id + " " + record.title
    for block in record.blocks:
        yield (
            block.id,
            " ".join([block.text, block.alt, *(a.text for a in block.annotations)]),
        )
    if record.plan:
        for field, value in record.plan.model_dump().items():
            yield "plan", field + " " + json.dumps(value, ensure_ascii=False)


class TodoStore:
    def __init__(self, root: Path):
        self.root = root
        self.folder = root / ".spec" / "todos"
        self.path = self.folder / "todos.sqlite3"

    @contextmanager
    def session(self, *, write=False):
        paths = (self.folder.parent, self.folder, self.path, self.folder / "vectors.sqlite3")
        if any(path.is_symlink() or path.is_junction() for path in paths):
            raise ValueError("Invalid Todo storage path")
        if write:
            self.folder.mkdir(parents=True, exist_ok=True)
            if not (self.folder / ".gitignore").exists():
                (self.folder / ".gitignore").write_text("*\n", encoding="utf-8")
        path = self.path if write or self.path.exists() else ":memory:"
        with closing(sqlite3.connect(path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute(
                "CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, state TEXT, updated TEXT, body TEXT)"
            )
            db.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(id UNINDEXED,anchor UNINDEXED,content)"
            )
            # User-only levels stay out of the record, which agents can read.
            db.execute(
                "CREATE TABLE IF NOT EXISTS priorities(id TEXT PRIMARY KEY, level TEXT NOT NULL)"
            )
            if write:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS deleted(id TEXT PRIMARY KEY, body TEXT)")
            yield db

    @staticmethod
    def next_id(db):
        # Include archived IDs, including the last allocated one, under the write lock.
        last = db.execute(
            """SELECT MAX(CAST(substr(id, 4) AS INTEGER))
               FROM (SELECT id FROM records UNION ALL SELECT id FROM deleted)"""
        ).fetchone()[0]
        return f"TD-{(last or 0) + 1:04d}"

    @staticmethod
    def archive(db, key):
        db.execute("INSERT INTO deleted SELECT id, body FROM records WHERE id=?", (key,))
        db.execute("DELETE FROM chunks WHERE id=?", (key,))
        db.execute("DELETE FROM priorities WHERE id=?", (key,))
        db.execute("DELETE FROM records WHERE id=?", (key,))

    @staticmethod
    def priorities(db):
        """Return the levels chosen by the user, by Todo ID."""
        return {row["id"]: row["level"] for row in db.execute("SELECT id, level FROM priorities")}

    @staticmethod
    def save_priority(db, key, level):
        db.execute("INSERT OR REPLACE INTO priorities VALUES (?,?)", (key, level))

    @staticmethod
    def read(db, key):
        row = db.execute("SELECT body FROM records WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError(f"Unknown Todo {key}")
        return TodoRecord.model_validate_json(row["body"])

    @staticmethod
    def save(db, record):
        db.execute(
            "INSERT OR REPLACE INTO records VALUES (?,?,?,?)",
            (record.id, record.state, record.updated_at, record.model_dump_json()),
        )
        db.execute("DELETE FROM chunks WHERE id=?", (record.id,))
        db.executemany(
            "INSERT INTO chunks VALUES (?,?,?)",
            (
                (record.id, anchor, piece)
                for anchor, body in _chunks(record)
                for piece in chunk_text(body)
            ),
        )
