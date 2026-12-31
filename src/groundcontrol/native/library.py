"""Loads the optional C library and calls its functions (S081)."""

from __future__ import annotations

import ctypes
import hashlib
import os
import platform
import sys
from functools import lru_cache
from pathlib import Path

SOURCE = Path(__file__).with_name("scan.c")
# `-nostdlib`, because the compiler that comes with Lean has no C library for Windows programs.
BUILD_OPTIONS = ("-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib", "-shared")
SWITCH = "GROUNDCONTROL_NATIVE"
_LONGEST_PATH = 32_767


def library_file() -> Path:
    """Return where the library of the present sources belongs. Other sources give another name."""
    parts = [SOURCE.read_bytes(), *map(str.encode, (*BUILD_OPTIONS, sys.platform, platform.machine()))]
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "groundcontrol" / "native" / f"{hashlib.sha256(b'|'.join(parts)).hexdigest()[:16]}.dll"


@lru_cache(maxsize=1)
def load() -> ctypes.CDLL | None:
    """Open the library of the present sources, or return None when Python has to do the work."""
    if os.environ.get(SWITCH) == "0" or not library_file().is_file():
        return None
    try:
        library = ctypes.CDLL(str(library_file()))
        library.gc_scan.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p,
        ]
    except (OSError, AttributeError):
        return None
    return library


def scan(folder: Path | str, ending: str, *, deep: bool, hidden: bool) -> str | None:
    """Describe the files of a folder with one digest. None means that Python has to do it."""
    library = load()
    name = str(folder)
    if library is None or len(name) >= _LONGEST_PATH:
        return None
    path = ctypes.create_unicode_buffer(name, _LONGEST_PATH)
    digest = (ctypes.c_uint64 * 3)()
    if library.gc_scan(path, _LONGEST_PATH, ending, deep, hidden, digest):
        return None
    return f"{name}|{digest[0]:x}:{digest[1]:x}:{digest[2]}"
