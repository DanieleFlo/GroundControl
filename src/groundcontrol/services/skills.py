"""Bundled agent skill catalog, workspace discovery, and non-destructive synchronization."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path
from typing import Any

from groundcontrol.storage.repository import SKILL_FOLDERS

BUNDLED_SKILLS_DIR = Path(__file__).resolve().parent / "templates" / "skills"

SKILL_FILE = "SKILL.md"
_BLOCK_HEADER = re.compile(r"[>|][+-]?[1-9]?[+-]?")

BUNDLED_SKILL_NAMES: tuple[str, ...] = (
    "groundcontrol-architecture",
    "groundcontrol-workflow-hitl",
    "groundcontrol-sdd-specs",
    "groundcontrol-lean4-formal",
    "groundcontrol-coverage-exclusions",
    "groundcontrol-llm-wiki",
    "groundcontrol-review-release",
    "groundcontrol-todos",
)


class SkillTarget(StrEnum):
    """Supported workspace destinations for materialized agent skills."""

    agents = "agents"
    claude = "claude"
    all = "all"


class ConflictMode(StrEnum):
    """Non-destructive or explicit conflict policy for existing project files."""

    warn = "warn"
    skip = "skip"
    replace = "replace"
    append = "append"


def make_conflict_warning(
    *,
    path: str,
    category: str,
    message: str,
    suggested_commands: list[dict[str, str]],
) -> dict[str, Any]:
    """Build a structured per-file conflict warning with actionable remediation commands."""
    return {
        "path": path,
        "category": category,
        "message": message,
        "suggested_commands": suggested_commands,
    }


def split_skill(text: str) -> tuple[list[str] | None, str]:
    """Separate the frontmatter lines of a SKILL.md (None when missing or not closed) from its body."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for end, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                return lines[1:end], "\n".join(lines[end + 1 :])
    return None, text


def _read_scalar(lines: list[str]) -> str:
    """Read a plain, quoted or block (`>`, `|`) YAML text as a single line."""
    if _BLOCK_HEADER.fullmatch(lines[0]):
        lines = lines[1:]
    value = " ".join(" ".join(lines).split())
    if value.startswith("'"):
        return value.strip("'").replace("''", "'")
    if value.startswith('"'):
        try:
            return " ".join(str(json.loads(value)).split())
        except ValueError:
            return value.strip('"')
    return value


def parse_skill_frontmatter(text: str) -> dict[str, Any]:
    """Parse minimal YAML frontmatter from a SKILL.md document without external dependencies."""
    values: dict[str, list[str]] = {}
    current: list[str] = []
    for line in split_skill(text)[0] or []:
        if line[:1].isspace():
            current.append(line.strip())
        elif ":" in line and not line.startswith("#"):
            key, _, value = line.partition(":")
            current = values.setdefault(key.strip().lower().replace("-", "_"), [])
            current[:] = [value.strip()]
    return {
        key: _read_scalar(values[key]) if key in values else ""
        for key in ("name", "description", "managed_by", "scope")
    }


class SkillService:
    """Manages bundled GroundControl core skills and workspace skill discovery."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = Path(project_root).resolve()

    @staticmethod
    def coerce_target(target: SkillTarget | str) -> SkillTarget:
        if isinstance(target, SkillTarget):
            return target
        try:
            return SkillTarget(str(target).strip().lower())
        except ValueError as exc:
            raise ValueError(
                f"Unsupported skills target '{target}'. Use one of: agents, claude, all."
            ) from exc

    @staticmethod
    def coerce_conflict_mode(
        mode: ConflictMode | str,
        *,
        allow_append: bool = False,
    ) -> ConflictMode:
        allowed = (
            (ConflictMode.warn, ConflictMode.skip, ConflictMode.replace, ConflictMode.append)
            if allow_append
            else (ConflictMode.warn, ConflictMode.skip, ConflictMode.replace)
        )
        if isinstance(mode, ConflictMode) and mode in allowed:
            return mode
        try:
            parsed = ConflictMode(str(mode).strip().lower())
        except ValueError as exc:
            allowed_str = ", ".join(m.value for m in allowed)
            raise ValueError(
                f"Unsupported conflict mode '{mode}'. Use one of: {allowed_str}."
            ) from exc
        if parsed not in allowed:
            allowed_str = ", ".join(m.value for m in allowed)
            raise ValueError(
                f"Unsupported conflict mode '{mode}'. Use one of: {allowed_str}."
            )
        return parsed

    def target_directories(self, target: SkillTarget) -> list[tuple[str, Path]]:
        return [
            (label, self.project_root / folder)
            for label, folder in SKILL_FOLDERS.items()
            if target in (label, SkillTarget.all)
        ]

    def installed_folders(self, target: SkillTarget) -> Iterator[tuple[str, Path]]:
        """Yield the destination and folder of every installed skill, by destination and name."""
        for label, base in self.target_directories(target):
            if base.is_dir():
                for folder in sorted(base.iterdir()):
                    if (folder / SKILL_FILE).is_file():
                        yield label, folder

    @classmethod
    def list_bundled_skills(cls) -> list[dict[str, Any]]:
        """Return metadata and contents for all core skills bundled with GroundControl."""
        items: list[dict[str, Any]] = []
        for skill_name in BUNDLED_SKILL_NAMES:
            skill_file = BUNDLED_SKILLS_DIR / skill_name / "SKILL.md"
            content = skill_file.read_text(encoding="utf-8")
            meta = parse_skill_frontmatter(content)
            items.append(
                {
                    "name": meta["name"] or skill_name,
                    "description": meta["description"],
                    "managed": meta["managed_by"] == "groundcontrol",
                    "content": content,
                }
            )
        return items

    def discover_installed_skills(
        self,
        *,
        target: SkillTarget | str = SkillTarget.agents,
    ) -> list[dict[str, Any]]:
        """Discover all installed workspace skills (managed and custom) for the selected target."""
        resolved_target = self.coerce_target(target)
        discovered: list[dict[str, Any]] = []
        for target_label, skill_dir in self.installed_folders(resolved_target):
            content = (skill_dir / SKILL_FILE).read_text(encoding="utf-8", errors="replace")
            meta = parse_skill_frontmatter(content)
            managed = meta["managed_by"] == "groundcontrol"
            discovered.append(
                {
                    "name": meta["name"] or skill_dir.name,
                    "description": meta["description"],
                    "path": f".{target_label}/skills/{skill_dir.name}/{SKILL_FILE}",
                    "target": target_label,
                    "managed": managed,
                    "scope": meta["scope"] or ("core" if managed else "custom"),
                }
            )
        return discovered

    def sync_skills(
        self,
        *,
        target: SkillTarget | str = SkillTarget.agents,
        conflict_mode: ConflictMode | str = ConflictMode.warn,
    ) -> dict[str, Any]:
        """Materialize bundled core skills without ever silently overwriting existing files."""
        resolved_target = self.coerce_target(target)
        resolved_mode = self.coerce_conflict_mode(conflict_mode, allow_append=False)
        bundled = self.list_bundled_skills()

        created: list[str] = []
        replaced: list[str] = []
        skipped: list[str] = []
        warnings: list[dict[str, Any]] = []

        for target_label, base_dir in self.target_directories(resolved_target):
            for skill in bundled:
                dest_file = base_dir / skill["name"] / "SKILL.md"
                rel_path = f".{target_label}/skills/{skill['name']}/SKILL.md"

                if not dest_file.exists():
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    dest_file.write_text(skill["content"], encoding="utf-8", newline="\n")
                    created.append(rel_path)
                    continue

                existing_text = dest_file.read_text(encoding="utf-8")
                existing_meta = parse_skill_frontmatter(existing_text)
                is_managed = existing_meta["managed_by"] == "groundcontrol"

                if resolved_mode == ConflictMode.replace:
                    if is_managed:
                        dest_file.write_text(skill["content"], encoding="utf-8", newline="\n")
                        replaced.append(rel_path)
                    else:
                        skipped.append(rel_path)
                        warnings.append(
                            make_conflict_warning(
                                path=rel_path,
                                category="skill",
                                message=(
                                    f"Custom non-managed skill '{rel_path}' already exists and was "
                                    "preserved (GroundControl never overwrites custom user skills)."
                                ),
                                suggested_commands=[
                                    {
                                        "action": "keep",
                                        "command": f"spec skills list --target {resolved_target.value}",
                                        "description": (
                                            "Inspect installed custom vs managed skills; rename or "
                                            "remove the custom file manually if you want the bundled skill."
                                        ),
                                    }
                                ],
                            )
                        )
                    continue

                skipped.append(rel_path)
                if resolved_mode == ConflictMode.warn:
                    warnings.append(
                        make_conflict_warning(
                            path=rel_path,
                            category="skill",
                            message=(
                                f"Skill file '{rel_path}' already exists and was not overwritten."
                            ),
                            suggested_commands=[
                                {
                                    "action": "replace",
                                    "command": (
                                        f"groundcontrol init --skills-mode replace "
                                        f"--skills-target {resolved_target.value}"
                                    ),
                                    "description": (
                                        "Replace pre-existing GroundControl-managed skill files "
                                        "with the bundled package versions."
                                    ),
                                },
                                {
                                    "action": "sync",
                                    "command": (
                                        f"spec skills sync --force --target {resolved_target.value}"
                                    ),
                                    "description": (
                                        "Synchronize all bundled GroundControl skills in place."
                                    ),
                                },
                            ],
                        )
                    )

        return {
            "target": resolved_target.value,
            "conflict_mode": resolved_mode.value,
            "created": created,
            "replaced": replaced,
            "skipped": skipped,
            "warnings": warnings,
            "has_warnings": bool(warnings),
        }

    def skills_summary(self) -> dict[str, Any]:
        """Compact workspace skill summary for `spec bootstrap`."""
        installed = self.discover_installed_skills(target=SkillTarget.all)
        return {
            "bundled_count": len(BUNDLED_SKILL_NAMES),
            "installed_count": len(installed),
            "installed": [
                {
                    "name": item["name"],
                    "path": item["path"],
                    "target": item["target"],
                    "managed": item["managed"],
                }
                for item in installed
            ],
        }
