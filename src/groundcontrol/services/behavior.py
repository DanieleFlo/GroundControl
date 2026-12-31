"""Finds the files that can change what the software does, and says which have no specification (S076)."""

from __future__ import annotations

import posixpath
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any

from groundcontrol.config.project import behavior as rules
from groundcontrol.ir.models import BindingStatus, Diagnostic, ExclusionScope, ProjectConfig
from groundcontrol.services.binding import BindingService
from groundcontrol.services.exclusions import ExclusionService, parse_inline_directives
from groundcontrol.services.symbol_resolvers import C_FAMILY_EXTENSIONS, WEB_ASSET_EXTENSIONS
from groundcontrol.storage.project_files import list_project_files
from groundcontrol.storage.repository import SpecRepository

UNDECIDED_FILE = "E510"
_CODE_EXTENSIONS = C_FAMILY_EXTENSIONS | WEB_ASSET_EXTENSIONS
_UNIT_KINDS = frozenset({"values", "config", "file"})


class FileAnswer(StrEnum):
    """What is known about one file. Each file has exactly one answer."""

    linked = "linked"
    not_behavior = "not_behavior"
    missing = "missing"
    undecided = "undecided"


@dataclass(frozen=True)
class FileResult:
    path: str
    answer: FileAnswer
    reason: str = ""
    # What to link: (symbol, kind). It is empty when coverage of the code already asks for it (S020).
    links: tuple[tuple[str, str], ...] = field(default_factory=tuple)


def _is_under(path: str, folders: Iterable[str]) -> bool:
    return any(folder in ("", ".") or path == folder or path.startswith(f"{folder}/") for folder in folders)


def _folder(name: str) -> str:
    return posixpath.normpath(name.replace("\\", "/")).strip("/")


class BehaviorService:
    """Gives an answer to every file of the project outside `.spec/`."""

    def __init__(self, repo: SpecRepository, bindings: BindingService, exclusions: ExclusionService) -> None:
        self.repo = repo
        self.bindings = bindings
        self.exclusions = exclusions

    def _reason_to_leave_out(self, path: str, config: ProjectConfig, required: bool) -> str:
        name = PurePosixPath(path).name
        if rules.holds_secrets(path):
            return "Secrets are never read"
        if rule := self.exclusions.matches_path(path, scope=ExclusionScope.coverage, rules=config.exclusions):
            return rule.reason
        reasons = dict(rules.NOT_BEHAVIOR_NAMES)
        if not required:
            if _is_under(path, [_folder(config.docs_dir)]):
                return "Documentation"
            if _is_under(path, [_folder(config.formal_dir)]):
                return "Formal proof"
            if _is_under(path, rules.TEST_FOLDERS):
                return "Test"
            if _is_under(path, rules.SKILL_FOLDERS):
                return "Installed agent skill"
            reasons = {key: (*reasons.get(key, ()), *rules.NOT_BEHAVIOR_OUTSIDE.get(key, ()))
                       for key in [*reasons, *rules.NOT_BEHAVIOR_OUTSIDE]}
        return next((reason for reason, patterns in reasons.items() if rules.matches(name, patterns)), "")

    def _without_link(
        self, path: str, unit: dict[str, Any], symbols: dict[str, dict[str, Any]], bound: set[str], config: ProjectConfig
    ) -> tuple[list[tuple[str, str]], bool]:
        """Return what still needs a link inside a unit, and whether a part of it has an answer."""
        name = unit["qualified_name"]
        if bound & {name, unit["local_name"], unit["name"]} or self.exclusions.match_symbol_exclusion(
            path, name, unit["local_name"], 0, 0, rules=config.exclusions
        ):
            return [], True
        if name in rules.DESCRIPTIVE_SECTIONS.get(PurePosixPath(path).name, ()):
            return [], False
        parts = [self._without_link(path, symbols[part], symbols, bound, config) for part in unit.get("parts") or ()]
        if any(answered for _, answered in parts):
            return [link for links, _ in parts for link in links], True
        return [(name, unit["kind"])], False

    def _ignored_inline(self, path: str) -> bool:
        # The list of project files holds only files inside the project.
        source = (self.repo.project_root / path).read_text(encoding="utf-8-sig", errors="replace")
        return "groundcontrol:" in source and parse_inline_directives(path, source)["ignore_file"]

    def _python_file(self, path: str, bound: set[str], config: ProjectConfig, required: bool) -> FileResult:
        if self._ignored_inline(path):
            return FileResult(path, FileAnswer.not_behavior, "# groundcontrol: ignore-file")
        symbols = {symbol["qualified_name"]: symbol for symbol in self.bindings.discover_file_symbols(path)}
        if unit := next((symbol for symbol in symbols.values() if symbol["kind"] == "values"), None):
            links, _ = self._without_link(path, unit, symbols, bound, config)
            return FileResult(path, FileAnswer.missing if links else FileAnswer.linked, links=tuple(links))
        if bound:
            return FileResult(path, FileAnswer.linked)
        code = [symbol for symbol in symbols.values() if symbol["kind"] in ("function", "class")]
        if code:
            # Coverage of the code already asks for public definitions in the required folders.
            asked = required and not PurePosixPath(path).name.startswith("_")
            public = asked and any(not symbol["name"].startswith("_") for symbol in code)
            links = () if public else tuple((symbol["qualified_name"], symbol["kind"]) for symbol in code[:1])
            return FileResult(path, FileAnswer.missing, "Its code has no specification", links)
        return FileResult(path, FileAnswer.not_behavior, "Nothing runs when it loads")

    def _data_file(self, path: str, bound: set[str], config: ProjectConfig) -> FileResult:
        symbols = {symbol["qualified_name"]: symbol for symbol in self.bindings.discover_file_symbols(path)}
        unit = next((symbol for symbol in symbols.values() if symbol["kind"] in _UNIT_KINDS), None)
        if unit is None:
            return FileResult(path, FileAnswer.undecided, "It cannot be read")
        links, _ = self._without_link(path, unit, symbols, bound, config)
        return FileResult(path, FileAnswer.missing if links else FileAnswer.linked, links=tuple(links))

    def _answer(self, path: str, bound: set[str], config: ProjectConfig) -> FileResult:
        required = _is_under(path, map(_folder, config.required_coverage_paths))
        if reason := self._reason_to_leave_out(path, config, required):
            return FileResult(path, FileAnswer.not_behavior, reason)
        if not (self.repo.project_root / path).stat().st_size:
            return FileResult(path, FileAnswer.not_behavior, "Empty file")
        suffix = PurePosixPath(path).suffix.lower()
        if not (required or bound or rules.matches(PurePosixPath(path).name, rules.KNOWN_INPUTS)):
            is_code = suffix == ".py" or suffix in _CODE_EXTENSIONS
            reason = "Code outside the folders to cover" if is_code else "Unknown kind of file"
            return FileResult(path, FileAnswer.undecided, reason)
        if suffix == ".py":
            return self._python_file(path, bound, config, required)
        if suffix in _CODE_EXTENSIONS:
            if bound:
                return FileResult(path, FileAnswer.linked)
            measured = {f".{ext.lower().lstrip('.')}" for ext in config.required_coverage_extensions}
            asked = suffix in measured and self.bindings.discover_file_symbols(path)
            answer = FileAnswer.missing if asked else FileAnswer.undecided
            return FileResult(path, answer, "Its code has no specification")
        return self._data_file(path, bound, config)

    def results(self) -> list[FileResult]:
        """Return the answer of every file, in order of path."""
        config = self.repo.load_config()
        bound: dict[str, set[str]] = defaultdict(set)
        for binding in self.repo.list_bindings():
            if binding.status == BindingStatus.resolved:
                bound[posixpath.normpath(binding.path)].add(binding.qualified_name)
        return [self._answer(path, bound[path], config) for path in list_project_files(self.repo.project_root)]

    def summary(self) -> dict[str, Any]:
        """Count the answers, and list what is missing with the command that links it."""
        results = self.results()
        counts = Counter(result.answer for result in results)
        inputs = counts[FileAnswer.linked] + counts[FileAnswer.missing]
        return {
            "required": self.repo.load_config().require_behavior_coverage,
            "files_found": len(results),
            **{answer.value: counts[answer] for answer in FileAnswer},
            "coverage_pct": round(100.0 * counts[FileAnswer.linked] / inputs, 2) if inputs else 100.0,
            "missing_links": [
                {
                    "path": result.path,
                    "qualified_name": name,
                    "kind": kind,
                    "command": f'spec bind <SPEC_ID> --path "{result.path}" --symbol "{name.replace(chr(34), chr(92) + chr(34))}"',
                }
                for result in results
                for name, kind in result.links
            ],
            "undecided_files": [
                {
                    "path": r.path,
                    "reason": r.reason,
                    "command": f'spec ignore add --kind path_glob --pattern "{r.path}" --reason "<why>"',
                }
                for r in results
                if r.answer == FileAnswer.undecided
            ],
            "left_out": dict(Counter(r.reason for r in results if r.answer == FileAnswer.not_behavior)),
        }

    def diagnostics(self) -> list[Diagnostic]:
        """Report every behavior input without a link and every undecided file, where the project asks for it."""
        if not self.repo.load_config().require_behavior_coverage:
            return []
        summary = self.summary()
        return [
            *(
                Diagnostic(
                    code="E501",
                    severity="error",
                    reason="REQUIRED_SPEC_COVERAGE_MISSING",
                    message=f"'{link['qualified_name']}' in '{link['path']}' can change behavior and has no specification.",
                    location=link["path"],
                    suggested_action=f"Run `{link['command']}`.",
                )
                for link in summary["missing_links"]
            ),
            *(
                Diagnostic(
                    code=UNDECIDED_FILE,
                    severity="error",
                    reason="BEHAVIOR_FILE_UNDECIDED",
                    message=f"Can '{file['path']}' change what the software does? {file['reason']}.",
                    location=file["path"],
                    suggested_action=(
                        f"If it can, link it with `spec bind <SPEC_ID> --path \"{file['path']}\" --symbol "
                        f"\"{file['path']}\"`. If it cannot, run `{file['command']}`."
                    ),
                )
                for file in summary["undecided_files"]
            ),
        ]
