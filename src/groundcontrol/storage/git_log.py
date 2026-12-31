"""Reads what Git writes about its own operations, without running Git (S084)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

_TAIL_BYTES = 256 * 1024
# Old and new commit, the author (skipped, because it holds an email address), time, zone and message.
_LINE = re.compile(r"^\S+ (?P<commit>[0-9a-f]+) .*> (?P<time>\d+) [+-]\d{4}\t(?P<message>.*)$")
_ACTIONS = {
    "commit": "commit",
    "commit (initial)": "commit",
    "commit (amend)": "commit changed",
    "commit (merge)": "merge",
    "cherry-pick": "commit copied",
    "revert": "commit reverted",
    "reset": "reset",
    "clone": "clone",
}


class GitEvent(NamedTuple):
    at: str
    commit: str
    title: str
    action: str


def _describe(message: str) -> tuple[str, str] | None:
    """Turn the message of a local operation into a title and an action."""
    action, _, text = message.partition(": ")
    if action in _ACTIONS:
        return text, _ACTIONS[action]
    if action.startswith("merge "):
        return action.removeprefix("merge "), "merge"
    if action.startswith("pull"):
        return text or action, "pull"
    if action == "checkout":
        return text.removeprefix("moving "), "switch"
    return None


class GitLog:
    """The events of the repository that holds a project. A log is read again only after it changed."""

    def __init__(self, project_root: Path) -> None:
        self._root = project_root
        self._read: dict[Path, tuple[tuple[int, int], list[GitEvent]]] = {}

    def _folders(self) -> tuple[Path, Path] | None:
        """Return the Git folder of this checkout, and the one that all its worktrees share."""
        for folder in (self._root, *self._root.parents):
            git = folder / ".git"
            if git.is_dir():
                return git, git
            if git.is_file():
                own = folder / git.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
                shared = own / "commondir"
                return own, own / shared.read_text(encoding="utf-8").strip() if shared.is_file() else own
        return None

    def _logs(self) -> list[tuple[Path, str]]:
        """Return each log with the remote branch it belongs to. The log of this checkout has none."""
        folders = self._folders()
        if folders is None:
            return []
        own, shared = folders
        remotes = shared / "logs" / "refs" / "remotes"
        pushed = [(path, path.relative_to(remotes).as_posix()) for path in remotes.rglob("*") if path.is_file()]
        head = own / "logs" / "HEAD"
        return [*([(head, "")] if head.is_file() else []), *pushed]

    def marker(self) -> str:
        """Return a text that changes when any log changes."""
        try:
            return "|".join(f"{path}:{stat.st_mtime_ns}:{stat.st_size}" for path, _ in self._logs() if (stat := path.stat()))
        except (OSError, ValueError):
            return ""

    def events(self) -> list[GitEvent]:
        """Return the known operations, in no special order."""
        try:
            return [event for path, branch in self._logs() for event in self._events_of(path, branch)]
        except (OSError, ValueError):
            return []

    def _events_of(self, path: Path, branch: str) -> list[GitEvent]:
        stat = path.stat()
        state = (stat.st_mtime_ns, stat.st_size)
        known = self._read.get(path)
        if known is None or known[0] != state:
            known = self._read[path] = (state, self._parse(path, branch))
        return known[1]

    @staticmethod
    def _parse(path: Path, branch: str) -> list[GitEvent]:
        with path.open("rb") as file:
            file.seek(max(0, path.stat().st_size - _TAIL_BYTES))
            lines = file.read().decode("utf-8", errors="replace").splitlines()
        events = []
        for line in filter(None, map(_LINE.match, lines)):
            message = line["message"]
            # The log of a remote branch also holds fetches, which are not work of this project.
            what = (branch, "push") if branch and message == "update by push" else None if branch else _describe(message)
            if what:
                at = datetime.fromtimestamp(int(line["time"]), UTC).isoformat(timespec="milliseconds")
                events.append(GitEvent(at, line["commit"][:12], *what))
        return events
