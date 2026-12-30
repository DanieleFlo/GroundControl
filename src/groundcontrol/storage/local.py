"""Shared access to project-local operational databases kept outside Git and the snapshot."""

import sqlite3
from abc import ABC, abstractmethod
from contextlib import closing, contextmanager
from pathlib import Path


class LocalDatabase(ABC):
    """One SQLite file in its own ignored folder under `.spec/`."""

    def __init__(self, root: Path, folder: str, filename: str, *, extra_files: tuple[str, ...] = ()):
        self.root = root
        self.folder = root / ".spec" / folder
        self.path = self.folder / filename
        self._guarded = (
            self.folder.parent,
            self.folder,
            self.path,
            *(self.folder / name for name in extra_files),
        )

    @abstractmethod
    def create_tables(self, db: sqlite3.Connection) -> None:
        """Create the missing tables of the concrete store."""

    @contextmanager
    def session(self, *, write=False):
        if any(path.is_symlink() or path.is_junction() for path in self._guarded):
            raise ValueError(f"Invalid storage path: {self.folder.name}")
        if write:
            self.folder.mkdir(parents=True, exist_ok=True)
            if not (self.folder / ".gitignore").exists():
                (self.folder / ".gitignore").write_text("*\n", encoding="utf-8")
        path = self.path if write or self.path.exists() else ":memory:"
        with closing(sqlite3.connect(path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            self.create_tables(db)
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
