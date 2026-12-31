"""Skill library: validated changes to the agent skills installed in a project (S063)."""

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path

from groundcontrol.services.skills import (
    SKILL_FILE,
    SkillService,
    SkillTarget,
    parse_skill_frontmatter,
    split_skill,
)
from groundcontrol.storage.local import LocalChange

MAX_NAME = 64
MAX_DESCRIPTION = 1024
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_WINDOWS_DEVICE = re.compile(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?", re.IGNORECASE)


def is_windows_device(name: str) -> bool:
    """Tell whether Windows reserves this file name for a device."""
    return _WINDOWS_DEVICE.fullmatch(name) is not None


def name_problem(name: str) -> str | None:
    """Explain why a skill name is not valid, or return None."""
    if len(name) > MAX_NAME or not _NAME.fullmatch(name):
        return f"Use 1 to {MAX_NAME} lowercase letters, digits and single hyphens between them"
    return "Windows reserves this name" if is_windows_device(name) else None


def description_problem(description: str) -> str | None:
    """Explain why a skill description is not valid, or return None."""
    if not description.strip():
        return "Enter a description"
    if len(description) > MAX_DESCRIPTION:
        return f"Use at most {MAX_DESCRIPTION} characters for the description"
    return None


def instructions_problem(instructions: str) -> str | None:
    """Explain why skill instructions are not valid, or return None."""
    return None if instructions.strip() else "Enter the instructions"


def skill_problems(text: str, folder: str) -> list[str]:
    """List what stops a SKILL.md text from being a valid skill in the given folder."""
    lines, body = split_skill(text)
    if lines is None:
        return ["The file must start with frontmatter between two --- lines"]
    meta = parse_skill_frontmatter(text)
    problems = [name_problem(meta["name"]), description_problem(meta["description"]), instructions_problem(body)]
    if meta["name"] != folder:
        problems.insert(1, f"The name must equal its folder, {folder}")
    return [problem for problem in problems if problem]


def compose_skill(name: str, description: str, instructions: str) -> str:
    """Write a SKILL.md text. The quoted description is valid YAML whatever it contains."""
    quoted = json.dumps(" ".join(description.split()), ensure_ascii=False)
    return f"---\nname: {name}\ndescription: {quoted}\n---\n\n{instructions.strip()}\n"


def _portable(text: str) -> str:
    return text.replace("\r\n", "\n")


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _files(folder: Path) -> list[tuple[str, Path]]:
    """List the files of a skill by relative path, without following links to other folders."""
    found = [Path(base) / name for base, _, names in os.walk(folder) for name in names]
    return sorted((path.relative_to(folder).as_posix(), path) for path in found if path.is_file())


def _digest(files: list[tuple[str, Path]]) -> str:
    digest = hashlib.sha256()
    for name, path in files:
        digest.update(f"{name}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return digest.hexdigest()


class SkillLibraryService:
    """Reads installed skills and changes them one at a time, each by destination and folder."""

    def __init__(self, skills: SkillService, on_change: Callable[[LocalChange], None] = lambda _change: None) -> None:
        self._on_change = on_change
        self.skills = skills
        self._bundled = {item["name"]: item for item in skills.list_bundled_skills()}

    # --- Reading ---

    def _base(self, target: str) -> Path:
        """Return the skills folder of one destination."""
        folders = dict(self.skills.target_directories(SkillTarget.all))
        if target not in folders:
            raise ValueError(f"Unknown destination '{target}'. Use one of: {', '.join(folders)}.")
        return folders[target]

    def _folder(self, target: str, name: str) -> Path:
        self._base(target)
        for label, folder in self.skills.installed_folders(SkillTarget.all):
            if (label, folder.name) == (target, name):
                return folder
        raise ValueError(f"Skill '{name}' was not found in {target}")

    def _origin(self, folder: Path, text: str) -> str:
        bundled = self._bundled.get(folder.name)
        if bundled is None or parse_skill_frontmatter(text)["managed_by"] != "groundcontrol":
            return "custom"
        return "bundled" if _portable(text) == _portable(bundled["content"]) else "modified"

    def _linked(self, folder: Path) -> bool:
        base = folder.parent
        return any(_is_link(path) for path in (base.parent, base, folder, folder / SKILL_FILE))

    def _row(self, target: str, folder: Path) -> dict:
        text = (folder / SKILL_FILE).read_text(encoding="utf-8", errors="replace")
        meta = parse_skill_frontmatter(text)
        return {
            "target": target,
            "folder": folder.name,
            "name": meta["name"] or folder.name,
            "description": meta["description"],
            "path": f".{target}/skills/{folder.name}/{SKILL_FILE}",
            "origin": self._origin(folder, text),
            "problems": skill_problems(text, folder.name),
            "linked": self._linked(folder),
        }

    def list_skills(self) -> list[dict]:
        """List the skills of both destinations, valid or not, by name."""
        rows = [self._row(target, folder) for target, folder in self.skills.installed_folders(SkillTarget.all)]
        return sorted(rows, key=lambda row: (row["name"], row["target"]))

    def show(self, target: str, name: str) -> dict:
        """Return one skill with its source, its files and the digest that a change must present."""
        folder = self._folder(target, name)
        files = _files(folder)
        source = _portable((folder / SKILL_FILE).read_text(encoding="utf-8", errors="replace"))
        return {
            **self._row(target, folder),
            "source": source,
            "instructions": split_skill(source)[1].strip(),
            "files": [{"path": path, "size": file.stat().st_size} for path, file in files],
            "digest": _digest(files),
        }

    def missing_bundled(self) -> list[dict]:
        """List the bundled skills that neither destination has."""
        installed = {folder.name for _, folder in self.skills.installed_folders(SkillTarget.all)}
        return [
            {"name": name, "description": item["description"]}
            for name, item in self._bundled.items()
            if name not in installed
        ]

    # --- Changes ---

    def _staging(self, base: Path) -> tempfile.TemporaryDirectory:
        """Prepare changes next to the skills folder, so that agents never see a partial skill."""
        return tempfile.TemporaryDirectory(prefix=".gc-skill-", dir=base.parent, ignore_cleanup_errors=True)

    def _seen(self, target: str, name: str, digest: str) -> Path:
        """Return a folder that may be changed: not linked, and still as the user saw it."""
        folder = self._folder(target, name)
        if self._linked(folder):
            raise ValueError(f"'{name}' is reached through a link and cannot be changed here")
        if _digest(_files(folder)) != digest:
            raise ValueError(f"'{name}' changed on disk. Reload it before you change it")
        return folder

    def _replace_manifest(self, folder: Path, text: str) -> None:
        with self._staging(folder.parent) as stage:
            staged = Path(stage) / SKILL_FILE
            staged.write_text(text, encoding="utf-8", newline="\n")
            os.replace(staged, folder / SKILL_FILE)
        self._on_change(LocalChange(folder.name, f"Skill {folder.name}", "edit"))

    def add(self, target: str, files: Mapping[str, bytes]) -> dict:
        """Install a new skill from its files, all or nothing, under the name in its frontmatter."""
        text = files[SKILL_FILE].decode("utf-8")
        name = parse_skill_frontmatter(text)["name"]
        if problems := skill_problems(text, name):
            raise ValueError(". ".join(problems))
        base = self._base(target)
        folder = base / name
        if self._linked(folder):
            raise ValueError(f"{base.parent.name}/skills is reached through a link and cannot be changed here")
        if folder.exists():
            raise ValueError(f"A skill named '{name}' already exists in {target}")
        base.mkdir(parents=True, exist_ok=True)
        with self._staging(base) as stage:
            staged = Path(stage) / name
            for path, data in files.items():
                file = staged / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(data)
            os.rename(staged, folder)
        self._on_change(LocalChange(name, f"Skill {name}", "create"))
        return self.show(target, name)

    def create(self, target: str, name: str, description: str, instructions: str) -> dict:
        """Create a skill from the fields of the form."""
        text = compose_skill(name, description, _portable(instructions))
        return self.add(target, {SKILL_FILE: text.encode()})

    def install_bundled(self, target: str, name: str) -> dict:
        """Install one bundled skill that the destination does not have."""
        if name not in self._bundled:
            raise ValueError(f"'{name}' is not a bundled skill")
        return self.add(target, {SKILL_FILE: self._bundled[name]["content"].encode()})

    def edit(self, target: str, name: str, digest: str, text: str) -> dict:
        """Replace the SKILL.md text; name and supporting files stay as they are."""
        folder = self._seen(target, name, digest)
        text = _portable(text)
        if problems := skill_problems(text, name):
            raise ValueError(". ".join(problems))
        self._replace_manifest(folder, text)
        return self.show(target, name)

    def restore(self, target: str, name: str, digest: str) -> dict:
        """Give a modified bundled skill its bundled SKILL.md again."""
        folder = self._seen(target, name, digest)
        if self._row(target, folder)["origin"] != "modified":
            raise ValueError(f"'{name}' is not a modified bundled skill")
        self._replace_manifest(folder, self._bundled[name]["content"])
        return self.show(target, name)

    def delete(self, target: str, name: str, digest: str) -> None:
        """Remove one installed copy. Moving it away first makes the removal all or nothing."""
        folder = self._seen(target, name, digest)
        with self._staging(folder.parent) as stage:
            os.rename(folder, Path(stage) / name)
        self._on_change(LocalChange(name, f"Skill {name}", "delete"))
