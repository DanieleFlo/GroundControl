"""Local record of CLI commands, kept outside Git and the snapshot."""

from pathlib import Path

from groundcontrol.storage.local import LocalDatabase


class ActivityStore(LocalDatabase):
    def __init__(self, root: Path):
        super().__init__(root, "activity", "activity.sqlite3")

    def create_tables(self, db):
        db.execute(
            "CREATE TABLE IF NOT EXISTS commands(number INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
            "command TEXT NOT NULL, target TEXT NOT NULL, ok INTEGER NOT NULL, results INTEGER, "
            "reported INTEGER NOT NULL DEFAULT 0)"
        )
