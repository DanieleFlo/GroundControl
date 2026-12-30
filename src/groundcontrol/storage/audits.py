"""Local storage of audit reminders, the change ledger and its last fingerprints."""

from pathlib import Path

from groundcontrol.ir.audits import AuditReminder, ChangeBaseline, ChangeEntry
from groundcontrol.storage.local import LocalDatabase


class AuditStore(LocalDatabase):
    def __init__(self, root: Path):
        super().__init__(root, "audits", "audits.sqlite3")

    def create_tables(self, db):
        # AUTOINCREMENT never hands out the number of a deleted reminder again.
        db.execute(
            "CREATE TABLE IF NOT EXISTS reminders(number INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS changes(number INTEGER PRIMARY KEY, points INTEGER NOT NULL, body TEXT NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS baseline(number INTEGER PRIMARY KEY CHECK (number = 1), body TEXT NOT NULL)"
        )

    @staticmethod
    def next_id(db) -> str:
        row = db.execute("SELECT seq FROM sqlite_sequence WHERE name='reminders'").fetchone()
        return f"AUD-{(row['seq'] if row else 0) + 1:04d}"

    @staticmethod
    def _number(key: str) -> int:
        prefix, _, digits = key.partition("-")
        return int(digits) if prefix == "AUD" and digits.isdecimal() and len(digits) < 19 else 0

    @classmethod
    def read(cls, db, key: str) -> AuditReminder:
        row = db.execute("SELECT body FROM reminders WHERE number=?", (cls._number(key),)).fetchone()
        if not row:
            raise ValueError(f"Unknown audit reminder {key}")
        return AuditReminder.model_validate_json(row["body"])

    @staticmethod
    def reminders(db) -> list[AuditReminder]:
        rows = db.execute("SELECT body FROM reminders ORDER BY number")
        return [AuditReminder.model_validate_json(row["body"]) for row in rows]

    @classmethod
    def save(cls, db, reminder: AuditReminder) -> None:
        db.execute(
            "INSERT OR REPLACE INTO reminders VALUES (?,?)",
            (cls._number(reminder.id), reminder.model_dump_json()),
        )

    @classmethod
    def delete(cls, db, key: str) -> None:
        db.execute("DELETE FROM reminders WHERE number=?", (cls._number(key),))

    @staticmethod
    def total(db) -> int:
        """Return all points recorded so far, in hundredths."""
        return db.execute("SELECT COALESCE(SUM(points), 0) FROM changes").fetchone()[0]

    @staticmethod
    def add_change(db, entry: ChangeEntry) -> None:
        db.execute(
            "INSERT INTO changes(points, body) VALUES (?,?)", (entry.points, entry.model_dump_json())
        )

    @staticmethod
    def changes_after(db, total: int) -> list[ChangeEntry]:
        """Return the entries recorded after the ledger had the given total, newest first."""
        entries, running = [], 0
        for row in db.execute("SELECT points, body FROM changes ORDER BY number"):
            running += row["points"]
            if running > total:
                entries.append(ChangeEntry.model_validate_json(row["body"]))
        return entries[::-1]

    @staticmethod
    def baseline(db) -> ChangeBaseline | None:
        row = db.execute("SELECT body FROM baseline").fetchone()
        return ChangeBaseline.model_validate_json(row["body"]) if row else None

    @staticmethod
    def save_baseline(db, baseline: ChangeBaseline) -> None:
        db.execute("INSERT OR REPLACE INTO baseline VALUES (1,?)", (baseline.model_dump_json(),))
