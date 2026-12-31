"""Builds the C library with a compiler that is already on the computer (S081)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

from groundcontrol.native.library import (
    BUILD_OPTIONS,
    LINK_OPTIONS,
    SOURCES,
    forget,
    library_file,
    shipped_file,
)
from groundcontrol.services.processes import run_captured

BUILD_SECONDS = 60


class NativeBuildError(RuntimeError):
    """The library cannot be built on this computer."""


def _compilers() -> Iterator[tuple[Path, list[str]]]:
    """List the compilers of this computer with the options that each one needs, the best first."""
    if sys.platform == "win32":
        elan = Path(os.environ.get("ELAN_HOME") or Path.home() / ".elan")
        for clang in sorted(elan.glob("toolchains/*/bin/clang.exe"), reverse=True):
            yield clang, [f"-L{clang.parents[1] / 'lib'}"]
    if sys.platform == "darwin" and subprocess.run(["xcode-select", "-p"], capture_output=True).returncode:
        return  # Without the developer tools, the compiler of a Mac only opens a window that offers them.
    for name in ("clang", "gcc") if sys.platform != "win32" else ("clang",):
        if found := shutil.which(name):
            yield Path(found), []


def _remove_older(target: Path) -> None:
    """Keep one library for each system in the package."""
    for file in target.parent.glob(f"*{target.suffix}"):
        if file != target:
            file.unlink()


def build_native_library(*, for_package: bool = False) -> dict[str, str]:
    """Compile the library with the first compiler that can do it. Nothing is downloaded.

    `for_package` puts it in the package instead, in place of the one made from older sources.
    """
    target = shipped_file() if for_package else library_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    problems = []
    for compiler, options in _compilers():
        with tempfile.TemporaryDirectory(dir=target.parent) as folder:
            made = Path(folder) / target.name
            command = [str(compiler), *BUILD_OPTIONS, *map(str, SOURCES), "-o", str(made), *options, *LINK_OPTIONS]
            done = run_captured(command, cwd=folder, timeout=BUILD_SECONDS)
            if done.returncode == 0:
                if not target.exists():  # A library in use cannot be replaced, and it is the same.
                    made.replace(target)
                if for_package:
                    _remove_older(target)
                forget()
                return {"library": str(target), "compiler": str(compiler)}
            problems.append(f"{compiler}: {done.stderr.strip()[:500]}")
    if problems:
        raise NativeBuildError("\n".join(problems))
    raise NativeBuildError(
        "No C compiler was found. The one of Lean is enough on Windows, `clang` or `gcc` elsewhere. "
        "Search by meaning needs it."
    )
