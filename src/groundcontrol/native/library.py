"""Loads the C library and calls its functions (S081)."""

from __future__ import annotations

import ctypes
import hashlib
import os
import platform
import sys
from array import array
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

_ALL = ("cosines.c", "embed.c", "gpu.c", "opencl.c")
_FOLDER = Path(__file__).parent
_OPTIONS = ("-O2", "-ffp-contract=fast", "-fno-math-errno", "-shared")
_SYSTEMS = {
    # `-nostdlib`, because the compiler that comes with Lean has no C library for Windows programs.
    "win32": ((*_ALL, "scan.c", "paths.c"), ("-ffreestanding", "-nostdlib"), ("-lkernel32",), ".dll"),
    "darwin": (
        ("cosines.c", "embed.c", "gpu.c", "metal.m"),
        ("-fvisibility=hidden", "-fPIC"),
        ("-framework", "Foundation", "-framework", "Metal", "-framework", "CoreGraphics"),
        ".dylib",
    ),
    "linux": (_ALL, ("-fvisibility=hidden", "-fPIC"), ("-lpthread", "-ldl"), ".so"),
}
_SOURCES, _EXTRA, LINK_OPTIONS, _ENDING = _SYSTEMS.get(sys.platform, _SYSTEMS["linux"])
SOURCES = tuple(_FOLDER / name for name in _SOURCES)
_HEADERS = tuple(_FOLDER / name for name in ("platform.h", "model.h", "gpu.h"))
BUILD_OPTIONS = (*_OPTIONS, *_EXTRA)
SWITCH = "GROUNDCONTROL_NATIVE"
_LONGEST_PATH = 32_767
_PLAIN_PATH = ctypes.c_wchar * 300
_PREFIX = 4 * ctypes.sizeof(ctypes.c_wchar)  # The system puts four characters before a path.


_ADDRESS, _TEXT, _NUMBER = ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32
_FUNCTIONS = {  # The result and then the arguments.
    "gc_cosines": (None, _ADDRESS, ctypes.c_char_p, _NUMBER, _NUMBER, _ADDRESS),
    "gc_embed_open": (_ADDRESS, _TEXT, _ADDRESS, _NUMBER, _ADDRESS, _NUMBER),
    "gc_embed_run": (ctypes.c_int, _ADDRESS, _ADDRESS, _ADDRESS, _NUMBER, _ADDRESS),
    "gc_embed_close": (None, _ADDRESS),
    "gc_gpu_open": (_ADDRESS, _TEXT, _ADDRESS, _NUMBER, _ADDRESS, ctypes.c_char_p, ctypes.c_int),
    "gc_gpu_run": (ctypes.c_int, _ADDRESS, _ADDRESS, _ADDRESS, _NUMBER, _ADDRESS),
    "gc_gpu_close": (None, _ADDRESS),
}
_READS_FILES = sys.platform == "win32"  # Elsewhere Python reads folders fast enough.
if _READS_FILES:
    _FUNCTIONS |= {
        "gc_scan": (ctypes.c_int, _ADDRESS, _NUMBER, _TEXT, ctypes.c_int, ctypes.c_int, _ADDRESS),
        "gc_resolve": (ctypes.c_int, _TEXT, _ADDRESS, _NUMBER),
    }


def library_file() -> Path:
    """Return where the library of the present sources belongs. Other sources give another name."""
    # Git may write other line endings at each checkout, and they change nothing.
    sources = (source.read_bytes().replace(b"\r\n", b"\n") for source in (*SOURCES, *_HEADERS))
    parts = [*sources, *map(str.encode, (*BUILD_OPTIONS, *LINK_OPTIONS, sys.platform, platform.machine()))]
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "groundcontrol" / "native" / f"{hashlib.sha256(b'|'.join(parts)).hexdigest()[:16]}{_ENDING}"


def is_switched_off() -> bool:
    return os.environ.get(SWITCH) == "0"


@lru_cache(maxsize=1)
def load() -> ctypes.CDLL | None:
    """Open the library of the present sources, or return None when Python has to do the work."""
    if is_switched_off() or not library_file().is_file():
        return None
    try:
        library = ctypes.CDLL(str(library_file()))
        for name, (result, *arguments) in _FUNCTIONS.items():
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
    except (OSError, AttributeError):
        return None
    return library


def scan(folder: Path | str, ending: str, *, deep: bool, hidden: bool) -> str | None:
    """Describe the files of a folder with one digest. None means that Python has to do it."""
    library = load()
    name = str(folder)
    if library is None or not _READS_FILES or len(name) >= _LONGEST_PATH:
        return None
    path = ctypes.create_unicode_buffer(name, _LONGEST_PATH)
    digest = (ctypes.c_uint64 * 3)()
    if library.gc_scan(path, _LONGEST_PATH, ending, deep, hidden, digest):
        return None
    return f"{name}|{digest[0]:x}:{digest[1]:x}:{digest[2]}"


def resolve(path: Path) -> Path:
    """Return the real place of a path, as `Path.resolve` does. Nothing is remembered, because links can change."""
    library = load()
    if library is not None and _READS_FILES:
        real = _PLAIN_PATH()
        if library.gc_resolve(str(path), real, len(real)):
            return Path(ctypes.wstring_at(ctypes.addressof(real) + _PREFIX))
    return path.resolve()


def cosines(wanted: Sequence[float], vectors: Sequence[bytes]) -> list[float] | None:
    """Compare a vector with others of the same size, stored as 32-bit numbers. None means that Python has to do it."""
    library = load()
    if library is None:
        return None
    question = array("d", wanted)
    found = (ctypes.c_double * len(vectors))()
    library.gc_cosines(question.buffer_info()[0], b"".join(vectors), len(vectors), len(question), found)
    return found[:]
