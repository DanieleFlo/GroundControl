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
_SOURCES, _EXTRA, LINK_OPTIONS, _ = _SYSTEMS.get(sys.platform, _SYSTEMS["linux"])
SOURCES = tuple(_FOLDER / name for name in _SOURCES)
BUILD_OPTIONS = (*_OPTIONS, *_EXTRA)
_HEADERS = ("platform.h", "model.h", "gpu.h")
_SHIPPED = _FOLDER / "built"  # Libraries that come with the package, one for each common kind of computer.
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


def library_name(system: str, machine: str) -> str:
    """Name the library of the present sources for one kind of computer. Other sources give another name."""
    names, extra, link_options, ending = _SYSTEMS.get(system, _SYSTEMS["linux"])
    # Git may write other line endings at each checkout, and they change nothing.
    sources = ((_FOLDER / name).read_bytes().replace(b"\r\n", b"\n") for name in (*names, *_HEADERS))
    parts = [*sources, *map(str.encode, (*_OPTIONS, *extra, *link_options, system, machine))]
    return hashlib.sha256(b"|".join(parts)).hexdigest()[:16] + ending


def _machine() -> str:
    """Name the processor. On Windows `platform` asks a system service for it, which takes longer than all the rest."""
    return (sys.platform == "win32" and os.environ.get("PROCESSOR_ARCHITECTURE")) or platform.machine()


def library_file() -> Path:
    """Return where a library compiled on this computer belongs."""
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(cache) / "groundcontrol" / "native" / library_name(sys.platform, _machine())


def shipped_file() -> Path:
    """Return where the package keeps the library for this kind of computer, if it has one."""
    return _SHIPPED / library_file().name


def is_switched_off() -> bool:
    return os.environ.get(SWITCH) == "0"


@lru_cache
def _open(file: Path) -> ctypes.CDLL | None:
    """Open a library, or return None when this computer cannot use it, for example because its system is older."""
    try:
        library = ctypes.CDLL(str(file))
        for name, (result, *arguments) in _FUNCTIONS.items():
            function = getattr(library, name)
            function.restype, function.argtypes = result, arguments
    except (OSError, AttributeError):
        return None
    return library


def find() -> ctypes.CDLL | None:
    """Look for a library that works here: first the one compiled on this computer, then the one of the package."""
    if is_switched_off():
        return None
    return next((opened for file in (library_file(), shipped_file()) if file.is_file() and (opened := _open(file))), None)


@lru_cache(maxsize=1)
def load() -> ctypes.CDLL | None:
    """Return the library, or None when Python has to do the work. The answer is kept, because it is asked often."""
    return find()


def forget() -> None:
    """Look for the library again at the next use."""
    _open.cache_clear()
    load.cache_clear()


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
