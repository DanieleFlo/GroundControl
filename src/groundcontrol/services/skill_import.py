"""Inspection of uploaded skills: everything is checked in memory before anything is installed (S063)."""

import io
import re
import stat
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import PurePosixPath

from groundcontrol.services.skill_library import is_windows_device, skill_problems
from groundcontrol.services.skills import SKILL_FILE, parse_skill_frontmatter, split_skill

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 200
_UNSAFE_PART = re.compile(r'[<>:"|?*\\\x00-\x1f]|[. ]$')
_SYSTEM_FILES = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
_EXECUTABLE = frozenset(
    ".bat .cmd .com .dll .exe .js .mjs .cjs .jar .msi .php .pl .ps1 .py .rb .sh .bash .zsh .so .ts .vbs".split()
)
_DAMAGED = (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError, OSError)


@dataclass(frozen=True)
class SkillPackage:
    """A checked skill that is not installed yet."""

    name: str
    description: str
    instructions: str
    files: dict[str, bytes]

    def listing(self) -> list[dict]:
        """Describe the files for the preview, marking those that could be executed."""
        return [
            {
                "path": path,
                "size": len(data),
                "executable": path.startswith("scripts/") or PurePosixPath(path).suffix.lower() in _EXECUTABLE,
            }
            for path, data in sorted(self.files.items())
        ]


def _too_large() -> ValueError:
    return ValueError(f"The skill is larger than {MAX_BYTES // (1024 * 1024)} MB")


def _safe_path(info: zipfile.ZipInfo) -> str:
    """Return the path of an entry, or reject paths that some system would place elsewhere."""
    name = info.orig_filename
    parts = name.removesuffix("/").split("/")
    if any(not part or _UNSAFE_PART.search(part) or is_windows_device(part) for part in parts):
        raise ValueError(f"Unsafe path in the archive: {name!r}")
    kind = stat.S_IFMT(info.external_attr >> 16)
    if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ValueError(f"The archive contains a link or special file: {name!r}")
    if info.flag_bits & 1:
        raise ValueError(f"The archive contains an encrypted file: {name!r}")
    return "/".join(parts)


def _is_system_file(path: str) -> bool:
    return path.startswith("__MACOSX/") or path.rsplit("/", 1)[-1] in _SYSTEM_FILES


def _check_distinct(paths: list[str]) -> None:
    """Reject files that would share one place on a system that ignores case."""
    seen: dict[str, str] = {}
    for path in paths:
        folders = [f"{parent}/" for parent in PurePosixPath(path).parents if parent.name]
        for place in (*folders, path):
            key = place.rstrip("/").casefold()
            if seen.setdefault(key, place) != place or (place == path and paths.count(path) > 1):
                raise ValueError(f"The archive uses the same name twice: {path!r}")


def _read_archive(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = [(_safe_path(info), info) for info in archive.infolist()]
        entries = [(path, info) for path, info in entries if not info.is_dir() and not _is_system_file(path)]
        if len(entries) > MAX_FILES:
            raise ValueError(f"The archive has more than {MAX_FILES} files")
        _check_distinct([path for path, _ in entries])
        files: dict[str, bytes] = {}
        remaining = MAX_BYTES
        for path, info in entries:
            with archive.open(info) as stream:
                files[path] = stream.read(remaining + 1)
            remaining -= len(files[path])
            if remaining < 0:
                raise _too_large()
    return files


def _skill_root(files: dict[str, bytes]) -> dict[str, bytes]:
    """Return the files relative to the only skill, at the root or in one top folder."""
    manifests = [path for path in files if path.rsplit("/", 1)[-1] == SKILL_FILE]
    if not manifests:
        raise ValueError("The archive has no SKILL.md")
    if len(manifests) > 1:
        raise ValueError("The archive has more than one SKILL.md")
    root = manifests[0].removesuffix(SKILL_FILE)
    if root.count("/") > 1 or not all(path.startswith(root) for path in files):
        raise ValueError("SKILL.md must be at the root of the archive, or in one top folder with all its files")
    return {path.removeprefix(root): data for path, data in files.items()}


def read_skill_upload(filename: str, data: bytes) -> SkillPackage:
    """Check an uploaded SKILL.md or .zip and return its content. Nothing is written or executed."""
    if len(data) > MAX_BYTES:
        raise _too_large()
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix == ".md":
        files = {SKILL_FILE: data}
    elif suffix == ".zip":
        try:
            files = _skill_root(_read_archive(data))
        except _DAMAGED as exc:
            raise ValueError(f"The archive is damaged or not supported: {exc}") from exc
    else:
        raise ValueError("Choose a .md or .zip file")
    try:
        text = files[SKILL_FILE].decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("SKILL.md must be UTF-8 text") from exc
    files[SKILL_FILE] = text.encode()
    meta = parse_skill_frontmatter(text)
    if problems := skill_problems(text, meta["name"]):
        raise ValueError(". ".join(problems))
    return SkillPackage(meta["name"], meta["description"], split_skill(text)[1].strip(), files)
