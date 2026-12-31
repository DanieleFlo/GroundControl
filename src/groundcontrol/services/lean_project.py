"""Builds the Lean project and reads its declarations, once for each version of its files (S077)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath

from groundcontrol.services.lean_declarations import Declaration, LeanData, from_compiled, from_text
from groundcontrol.services.processes import join_output, run_captured
from groundcontrol.storage.repository import SpecRepository

READER = Path(__file__).parent / "templates" / "lean" / "read_project.lean"
BUILD_SECONDS = 300
READ_SECONDS = 120
_UNKNOWN_MODULE = re.compile(r"unknown module(?: prefix)? [`']([^`']+)[`']")
_SETTINGS = ("lakefile.toml", "lakefile.lean", "lake-manifest.json", "lean-toolchain")


class LeanError(Exception):
    """The Lean project could not be built or read."""


class LakeMissing(LeanError):
    """The `lake` program is not installed."""


@dataclass(frozen=True)
class Build:
    """The files that Lake compiled, by module, and those that belong to no target."""

    modules: dict[str, str]
    outside: tuple[str, ...]


def _module_names(path: str) -> list[str]:
    """Return the names that a file can have: a library may keep its files in a folder of its own."""
    parts = PurePosixPath(path).with_suffix("").parts
    return [".".join(parts[start:]) for start in range(len(parts))]


class LeanProject:
    """The Lean files of a project, compiled by Lake and read by a script that runs none of them."""

    def __init__(self, repo: SpecRepository) -> None:
        self.repo = repo
        self._known: tuple[str, LeanData] | None = None
        self._read_as_text: tuple[str, dict[str, Declaration]] | None = None

    @property
    def _store(self) -> Path:
        return self.repo.cache_dir / "lean.json"

    def _files(self) -> dict[str, str]:
        """Return the text of each Lean file by its path in the Lean project."""
        root = self.repo.formal_root()
        return {
            path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
            for path in self.repo.list_formal_files()
        }

    def _key(self, files: dict[str, str]) -> str:
        """Identify what a result depends on: the files, the settings, the reader and the stored fields."""
        root = self.repo.formal_root()
        settings = [READER, *(root / name for name in _SETTINGS)] if root else []
        parts = [list(Declaration.__annotations__), *files.items(), *((p.name, p.read_text(encoding="utf-8")) for p in settings if p.is_file())]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()

    def _project_path(self, path: str) -> str:
        return f"{self.repo.relative_posix(self.repo.formal_root())}/{path}"

    def _lake(self, *arguments: str, seconds: int) -> subprocess.CompletedProcess[str]:
        lake = shutil.which("lake")
        if lake is None:
            raise LakeMissing("Lean `lake` executable not found in PATH.")
        try:
            return run_captured([lake, *arguments], cwd=str(self.repo.formal_root()), timeout=seconds)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LeanError(f"Lake build failed to execute: {exc}") from exc

    def _build(self, *targets: str) -> str:
        """Build some targets. Return the module that no target contains, if that is what failed."""
        done = self._lake("build", *targets, seconds=BUILD_SECONDS)
        if done.returncode == 0:
            return ""
        output = join_output(done.stdout, done.stderr)
        unknown = _UNKNOWN_MODULE.search(output)
        if targets and unknown and f"+{unknown[1]}" in targets:
            return unknown[1]
        raise LeanError((done.stderr or done.stdout or "Lake build failed.").strip()[:1000])

    def build(self) -> Build:
        """Build the project, and every file that its targets contain but nothing imports."""
        self._build()
        names = {path: _module_names(path) for path in self._files()}
        while names:
            modules = {candidates[0]: path for path, candidates in names.items()}
            unknown = self._build(*(f"+{module}" for module in modules))
            if not unknown:
                break
            path = modules[unknown]
            names[path] = names[path][1:]
            if not names[path] or names[path][0] in modules:
                del names[path]
        modules = {candidates[0]: path for path, candidates in names.items()}
        return Build(modules, tuple(sorted(set(self._files()) - set(modules.values()))))

    def _from_text(self, files: dict[str, str], problem: str) -> LeanData:
        key = self._key(files)
        if self._read_as_text is None or self._read_as_text[0] != key:
            described = {self._project_path(p): (_module_names(p)[0], text) for p, text in files.items()}
            self._read_as_text = (key, from_text(described))
        return LeanData(self._read_as_text[1], problem=problem)

    def _save(self, key: str, data: LeanData) -> None:
        self._known = (key, data)
        self._store.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._store.with_suffix(".tmp")
        temporary.write_text(json.dumps({"key": key, **asdict(data)}), encoding="utf-8")
        temporary.replace(self._store)

    def _saved(self, key: str) -> LeanData | None:
        if self._known and self._known[0] == key:
            return self._known[1]
        try:
            stored = json.loads(self._store.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if stored.pop("key", None) != key:
            return None
        stored["declarations"] = {
            name: Declaration(**{k: tuple(v) if isinstance(v, list) else v for k, v in fields.items()})
            for name, fields in stored["declarations"].items()
        }
        stored["imports"] = {name: tuple(modules) for name, modules in stored["imports"].items()}
        data = LeanData(**stored | {"axioms": tuple(stored["axioms"]), "outside": tuple(stored["outside"])})
        self._known = (key, data)
        return data

    def compile(self) -> LeanData:
        """Build the project and return its declarations, or raise `LeanError`."""
        files = self._files()
        built = self.build()
        key = self._key(files)  # The first build of a project writes its manifest.
        if saved := self._saved(key):
            return saved
        raw = {"modules": {}, "constants": [], "axioms": []}
        if built.modules:
            done = self._lake("env", "lean", "--run", str(READER), *built.modules, seconds=READ_SECONDS)
            try:
                raw = json.loads(done.stdout)
            except ValueError:
                output = join_output(done.stdout, done.stderr).strip()
                raise LeanError(f"The compiled Lean files could not be read: {output[:1000]}") from None
        described = {self._project_path(p): (module, files[p]) for module, p in built.modules.items()}
        data = LeanData(
            from_compiled(raw, described),
            {name: tuple(modules) for name, modules in raw["modules"].items()},
            tuple(raw["axioms"]),
            tuple(self._project_path(path) for path in built.outside),
            self.repo.read_lean_toolchain(),
        )
        self._save(key, data)
        return data

    def current(self) -> LeanData:
        """Return what is known without starting Lean: the last reading if still true, or the text."""
        files = self._files()
        if not files:
            return LeanData()
        reason = "The compiled Lean files were not read since the last change. Run `spec formal list`."
        return self._saved(self._key(files)) or self._from_text(files, reason)

    def read(self) -> LeanData:
        """Return the declarations, building the project when its files changed."""
        data = self.current()
        if data.compiled or not self.repo.has_lakefile():
            return data
        try:
            return self.compile()
        except LeanError as exc:
            return self._from_text(self._files(), str(exc))
