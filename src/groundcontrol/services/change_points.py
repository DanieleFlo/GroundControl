"""Change points: what a verified change is worth, by file complexity and affected specifications."""

from collections.abc import Collection, Mapping

from groundcontrol.ir.audits import POINT, ChangeBaseline, ChangeItem
from groundcontrol.ir.models import BindingRecord, ExclusionScope, PolicyMode, ProjectConfig
from groundcontrol.services.exclusions import ExclusionService, parse_inline_directives
from groundcontrol.storage.repository import SpecRepository

FILE_POINTS = POINT
SPEC_POINTS = POINT
PROTECTED_SPEC_POINTS = 2 * POINT
_PROTECTED = frozenset({PolicyMode.approval_required, PolicyMode.immutable})


def file_points(row: dict | None) -> int:
    """Value one changed file from its complexity row, or as a simple file without one."""
    if row is None:
        return FILE_POINTS
    return FILE_POINTS + round(POINT * row["score"] / row["limit"])


def spec_points(policy: PolicyMode | None) -> int:
    return PROTECTED_SPEC_POINTS if policy in _PROTECTED else SPEC_POINTS


def _changed(before: Mapping[str, str], after: Mapping[str, str]) -> set[str]:
    return {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}


def score_changes(
    before: ChangeBaseline,
    after: ChangeBaseline,
    *,
    invalidated: Collection[str],
    metrics: Collection[dict],
    policies: Mapping[str, PolicyMode],
) -> list[ChangeItem]:
    """List every changed file and affected specification once, with its points."""
    rows = {row["path"]: row for row in metrics}
    files = sorted(_changed(before.files, after.files))
    specs = sorted(_changed(before.specs, after.specs) | set(invalidated))
    return [ChangeItem(kind="file", id=path, points=file_points(rows.get(path))) for path in files] + [
        ChangeItem(kind="spec", id=key, points=spec_points(policies.get(key))) for key in specs
    ]


def _required_files(repo: SpecRepository, config: ProjectConfig) -> set[str]:
    extensions = {f".{ext.lower().lstrip('.')}" for ext in config.required_coverage_extensions}
    paths: set[str] = set()
    for name in config.required_coverage_paths:
        root = repo.resolve_project_path(name)
        if root and root.exists():
            files = [root] if root.is_file() else root.rglob("*")
            paths.update(
                repo.relative_posix(f) for f in files if f.is_file() and f.suffix.lower() in extensions
            )
    return paths


def fingerprint_sources(repo: SpecRepository, bindings: Collection[BindingRecord]) -> dict[str, str]:
    """Hash every covered or bound source file that no exclusion removes."""
    config = repo.load_config()
    exclusions = ExclusionService(repo)
    digests = {}
    for path in sorted(_required_files(repo, config) | {binding.path for binding in bindings}):
        file = repo.resolve_project_path(path)
        if exclusions.matches_path(path, scope=ExclusionScope.coverage, rules=config.exclusions):
            continue
        if file.suffix == ".py":
            source = file.read_text(encoding="utf-8", errors="replace")
            if parse_inline_directives(path, source)["ignore_file"]:
                continue
        digests[path] = repo.file_digest(file)
    return digests
