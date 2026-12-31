"""Lists the files of a project, from Git or from its folders (S076)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path, PurePosixPath

from groundcontrol.config.project.behavior import SKIPPED_FOLDERS


def _git_files(root: Path) -> list[str]:
    """List what Git tracks and what it would add, without running anything of the project."""
    if not (git := shutil.which("git")):
        return []
    command = [git, "-c", "core.fsmonitor=false", "ls-files", "-z", "-co", "--exclude-standard"]
    done = subprocess.run(command, cwd=root, capture_output=True, check=False)
    return [] if done.returncode else done.stdout.decode("utf-8", errors="replace").split("\0")


def _folder_files(root: Path) -> list[str]:
    found = []
    for base, folders, names in os.walk(root):
        folders[:] = [f for f in folders if not f.startswith(".") and f not in SKIPPED_FOLDERS]
        relative = PurePosixPath(Path(base).relative_to(root).as_posix())
        found.extend(str(relative / name) for name in names)
    return found


def list_project_files(root: Path) -> list[str]:
    """Return the relative paths of the files inside a project, without `.spec/`."""
    names = {name for name in _git_files(root) if name} or set(_folder_files(root))
    return [
        name
        for name in sorted(names)
        if not name.startswith(".spec/") and (file := root / name).is_file() and file.resolve().is_relative_to(root)
    ]
