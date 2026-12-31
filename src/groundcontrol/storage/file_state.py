"""Describes files by date and size, and keeps the text of records that did not change (S018)."""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from contextlib import suppress
from fnmatch import fnmatch
from pathlib import Path

from groundcontrol.native.library import scan

# Two writes can receive the same date when they are closer than the clock of the file system can tell.
_SAFE_AGE_NS = 100_000_000


def _describe(name: str, stat: os.stat_result) -> str:
    return f"{name}:{stat.st_mtime_ns}:{stat.st_size};"


def _files(folder: Path | str, pattern: str) -> list[tuple[str, os.stat_result]]:
    """List the files of a folder with the dates and sizes that Windows returns with the listing."""
    found = []
    with suppress(FileNotFoundError), os.scandir(folder) as entries:
        for entry in entries:
            if fnmatch(entry.name, pattern) and entry.is_file():
                with suppress(FileNotFoundError):  # Only this file was deleted meanwhile.
                    found.append((entry.name, entry.stat()))
    return sorted(found, key=lambda file: os.path.normcase(file[0]))


def folder_state(folder: Path | str, pattern: str) -> str:
    """Describe the files directly inside a folder."""
    return scan(folder, _ending(pattern), deep=False, hidden=True) or _folder_state(folder, pattern)


def _ending(pattern: str) -> str:
    """Return what the names end with. Every pattern here is one star and an ending."""
    return pattern.removeprefix("*").lower()


def _folder_state(folder: Path | str, pattern: str) -> str:
    return f"{folder}/" + "".join(_describe(*file) for file in _files(folder, pattern))


def tree_state(folder: Path, pattern: str, *, hidden: bool = True) -> str:
    """Describe the files at any depth. Python writes its own compiled files, so they are left out."""
    if native := scan(folder, _ending(pattern), deep=True, hidden=hidden):
        return native
    parts = []
    for base, folders, _ in os.walk(folder):
        folders[:] = sorted(f for f in folders if f != "__pycache__" and (hidden or not f.startswith(".")))
        parts.append(_folder_state(base, pattern))
    return "".join(parts)


def files_state(paths: list[Path]) -> str:
    """Describe some single files. A missing one is left out."""
    found = []
    for path in sorted(set(paths)):
        with suppress(FileNotFoundError, NotADirectoryError):
            found.append(_describe(str(path), path.stat()))
    return "".join(found)


class RecordTexts:
    """The texts of the records in a folder. A file is opened again only when its date or size changed."""

    def __init__(self) -> None:
        self._known: dict[Path, dict[str, tuple[int, int, str]]] = {}

    def read(self, folder: Path, read_text: Callable[[Path], str]) -> list[tuple[str, str]]:
        """Return the name and the text of each record, in order of name."""
        before = self._known.get(folder, {})
        now = time.time_ns()
        texts, keep = [], {}
        for name, stat in _files(folder, "*.json"):
            known = before.get(name)
            if known is None or known[:2] != (stat.st_mtime_ns, stat.st_size):
                try:
                    known = (stat.st_mtime_ns, stat.st_size, read_text(folder / name))
                except FileNotFoundError:
                    continue  # It was deleted after the listing.
            # A file that was just written may change again with the same date and size, so it is read again.
            if stat.st_mtime_ns < now - _SAFE_AGE_NS:
                keep[name] = known
            texts.append((name, known[2]))
        self._known[folder] = keep
        return texts
