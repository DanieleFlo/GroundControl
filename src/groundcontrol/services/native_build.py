"""Builds the optional C library with a compiler that is already on the computer (S081)."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

from groundcontrol.native.library import BUILD_OPTIONS, SOURCES, library_file, load
from groundcontrol.services.processes import run_captured

BUILD_SECONDS = 60


class NativeBuildError(RuntimeError):
    """The library cannot be built on this computer."""


def _compilers() -> Iterator[tuple[Path, list[str]]]:
    """List the compilers of this computer with the options that each one needs, the best first."""
    elan = Path(os.environ.get("ELAN_HOME") or Path.home() / ".elan")
    for clang in sorted(elan.glob("toolchains/*/bin/clang.exe"), reverse=True):
        yield clang, [f"-L{clang.parents[1] / 'lib'}"]
    if found := shutil.which("clang"):
        yield Path(found), []


def build_native_library() -> dict[str, str]:
    """Compile the library with the first compiler that can do it. Nothing is downloaded."""
    if sys.platform != "win32":
        raise NativeBuildError("The C functions exist only for Windows. GroundControl works with Python here.")
    target = library_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    problems = []
    for compiler, options in _compilers():
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            made = Path(folder) / target.name
            command = [str(compiler), *BUILD_OPTIONS, *map(str, SOURCES), "-o", str(made), *options, "-lkernel32"]
            done = run_captured(command, cwd=folder, timeout=BUILD_SECONDS)
            if done.returncode == 0:
                if not target.exists():  # A library in use cannot be replaced, and it is the same.
                    made.replace(target)
                load.cache_clear()
                return {"library": str(target), "compiler": str(compiler)}
            problems.append(f"{compiler}: {done.stderr.strip()[:500]}")
    if problems:
        raise NativeBuildError("\n".join(problems))
    raise NativeBuildError("No C compiler was found. The one of Lean or `clang` is enough. GroundControl works without it.")
