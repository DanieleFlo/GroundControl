"""Project-local operational data, separate from the verification snapshot."""

import json
from pathlib import Path

from groundcontrol.ir.todos import TodoRecord
from groundcontrol.retrieval.semantic import chunk_text
from groundcontrol.storage.local import LocalChange, LocalDatabase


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


class TodoStore(LocalDatabase):
    def __init__(self, root: Path):
        super().__init__(root, "todos", "todos.sqlite3", extra_files=("vectors.sqlite3",))

    def create_tables(self, db):
        db.execute(
            "CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, state TEXT, updated TEXT, body TEXT)"
        )
        db.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(id UNINDEXED,anchor UNINDEXED,content)"
        )
        # User-only levels stay out of the record, which agents can read.
        db.execute("CREATE TABLE IF NOT EXISTS priorities(id TEXT PRIMARY KEY, level TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS deleted(id TEXT PRIMARY KEY, body TEXT)")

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
        title = TodoStore.read(db, key).title
        db.changes.append(LocalChange(key, title, "delete"))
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
        if record.activity:
            db.changes.append(LocalChange(record.id, record.title, record.activity[-1]["action"]))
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
