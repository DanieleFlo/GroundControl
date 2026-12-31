"""Local record of CLI commands and events, kept outside Git and the snapshot."""

from pathlib import Path

from groundcontrol.storage.local import LocalDatabase


class ActivityStore(LocalDatabase):
    def __init__(self, root: Path):
        super().__init__(root, "activity", "activity.sqlite3")

    def create_tables(self, db):
        # Every command waits for this file, and losing the last event in a power cut does no harm.
        db.execute("PRAGMA synchronous = NORMAL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS commands(number INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
            "command TEXT NOT NULL, target TEXT NOT NULL, ok INTEGER NOT NULL, results INTEGER, "
            "reported INTEGER NOT NULL DEFAULT 0)"
        )
        # `seen` is the last sign of life of a running command.
        db.execute(
            "CREATE TABLE IF NOT EXISTS events(number INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
            "type TEXT NOT NULL, source TEXT NOT NULL, target TEXT NOT NULL, title TEXT NOT NULL, "
            "result TEXT NOT NULL, state TEXT NOT NULL, approval_id TEXT, seen TEXT NOT NULL)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS events_by_time ON events(at, number)")
