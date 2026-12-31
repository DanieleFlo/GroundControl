"""Static Python file metrics. THM032 uses integer sixtieths to avoid rounding at the gate."""

import ast
from collections import defaultdict
from collections.abc import Iterable
from functools import lru_cache
from pathlib import PurePosixPath
from statistics import fmean, median, pstdev

from groundcontrol.ir.models import Diagnostic
from groundcontrol.services.symbol_resolvers import C_FAMILY_EXTENSIONS
from groundcontrol.storage.repository import SpecRepository

_DECISIONS = (
    ast.If,
    ast.For,
    ast.While,
    ast.AsyncFor,
    ast.ExceptHandler,
    ast.IfExp,
    ast.comprehension,
    ast.match_case,
)


_POINT = 60
_LIMIT_EXCEEDED = "E506"
_MEASUREMENT_UNAVAILABLE = "E505"


def _units(row: dict) -> int:
    """Exact score of one measured file, in sixtieths of a point."""
    return (
        3 * row["logical_lines"]
        + 180 * row["distinct_specifications"]
        + 10 * row["cyclomatic_complexity"]
    )


@lru_cache(maxsize=2048)
def _count(source: bytes, path: str) -> tuple[int, int]:
    """Count the statements and the decisions of a source text. An unchanged file is not parsed again."""
    nodes = list(ast.walk(ast.parse(source, filename=path)))
    decisions = sum(isinstance(n, _DECISIONS) for n in nodes)
    decisions += sum(len(n.values) - 1 for n in nodes if isinstance(n, ast.BoolOp))
    return sum(isinstance(n, ast.stmt) for n in nodes), decisions


def measure_files(repo: SpecRepository) -> tuple[list[dict], list[Diagnostic]]:
    """Measure each covered or bound Python file once, including private helpers."""
    cfg = repo.load_config()
    specs = defaultdict(set)
    for binding in repo.list_bindings():
        if binding.path.endswith(".py"):
            specs[binding.path].add(binding.spec_id)
    paths = set(specs)
    for name in cfg.required_coverage_paths:
        root = repo.resolve_project_path(name)
        if root and root.exists():
            files = [root] if root.is_file() else root.rglob("*.py")
            paths.update(repo.relative_posix(f) for f in files if f.suffix == ".py")
    rows, errors = [], []
    for path in sorted(paths):
        file = repo.resolve_project_path(path)
        try:
            if not file:
                raise ValueError("Invalid project path")
            lines, decisions = _count(file.read_bytes(), path)
        except (OSError, ValueError, SyntaxError) as exc:
            errors.append(
                Diagnostic(
                    code=_MEASUREMENT_UNAVAILABLE,
                    reason="COMPLEXITY_UNAVAILABLE",
                    location=path,
                    message=f"Cannot measure {path}: {exc}",
                    suggested_action="Restore readable, valid Python source.",
                )
            )
            continue
        complexity = 1 + decisions
        count = len(specs[path])
        row = dict(
            path=path,
            logical_lines=lines,
            distinct_specifications=count,
            cyclomatic_complexity=complexity,
        )
        row.update(score=round(_units(row) / _POINT, 2), limit=cfg.complexity_limit)
        rows.append(row)
        if files_above([row], cfg.complexity_limit):
            errors.append(
                Diagnostic(
                    code=_LIMIT_EXCEEDED,
                    reason="FILE_COMPLEXITY_EXCEEDED",
                    location=path,
                    actual=row,
                    expected=cfg.complexity_limit,
                    message=f"{path} requires refactoring (score {row['score']} > {cfg.complexity_limit}).",
                    suggested_action="Extract cohesive responsibilities and simplify branching.",
                )
            )
    return sorted(rows, key=lambda row: -row["score"]), errors


def files_above(files: Iterable[dict], limit: int) -> int:
    """Count the measured files whose exact score is above a limit (THM086)."""
    return sum(file["score"] is not None and _units(file) > _POINT * limit for file in files)


def _statistics(files: list[dict], limit: int) -> dict:
    """Describe the scores of some files. Without a measured file every statistic is None."""
    units = [_units(file) for file in files if file["score"] is not None]
    summary = {
        "mean": fmean,
        "deviation": pstdev,
        "median": median,
        "minimum": min,
        "maximum": max,
    }
    return {
        "measured": len(units),
        "unmeasured": len(files) - len(units),
        "exceeded": files_above(files, limit),
        **{key: round(of(units) / _POINT, 2) if units else None for key, of in summary.items()},
    }


def _folder_statistics(files: Iterable[dict], limit: int) -> dict[str, dict]:
    """Describe each folder by all files at any depth inside it. The key "." is the whole project."""
    contents = defaultdict(list)
    contents["."] = []
    for file in files:
        for folder in PurePosixPath(file["path"]).parents:
            contents[str(folder)].append(file)
    return {folder: _statistics(inside, limit) for folder, inside in contents.items()}


def limit_problem(value: float | None) -> str | None:
    """Explain why a value cannot be the complexity limit."""
    if value is not None and value >= 1 and value % 1 == 0:
        return None
    return "Enter a whole number of at least 1"


def set_complexity_limit(repo: SpecRepository, value: float | None) -> int:
    """Store a new limit in the project configuration, which makes a new verification necessary."""
    if problem := limit_problem(value):
        raise ValueError(problem)
    with repo.exclusive():
        config = repo.load_config()
        config.complexity_limit = int(value)
        repo.save_config(config)
    return config.complexity_limit


def complexity_report(repo: SpecRepository) -> dict:
    """Present the verification metric and unmeasurable source paths without changing the gate."""
    rows, errors = measure_files(repo)
    config = repo.load_config()
    exceeded = {d.location for d in errors if d.code == _LIMIT_EXCEEDED}
    files = {
        row["path"]: {**row, "status": "exceeded" if row["path"] in exceeded else "within limit"}
        for row in rows
    }
    for diagnostic in errors:
        if diagnostic.code == _MEASUREMENT_UNAVAILABLE:
            files[diagnostic.location] = {
                "path": diagnostic.location,
                "score": None,
                "status": diagnostic.message,
            }
    source_paths = {binding.path for binding in repo.list_bindings()}
    for name in config.required_coverage_paths:
        root = repo.resolve_project_path(name)
        if root and root.exists():
            paths = [root] if root.is_file() else root.rglob("*")
            source_paths.update(
                repo.relative_posix(path)
                for path in paths
                if path.is_file() and path.suffix.lower() in C_FAMILY_EXTENSIONS
            )
    for path in source_paths:
        if PurePosixPath(path).suffix.lower() in C_FAMILY_EXTENSIONS:
            files.setdefault(
                path,
                {
                    "path": path,
                    "score": None,
                    "status": "Complexity measurement is available for Python only",
                },
            )
    return {
        "limit": config.complexity_limit,
        "maximum": max((row["score"] for row in rows), default=None),
        "exceeded": len(exceeded),
        "files": [files[path] for path in sorted(files)],
        "folders": _folder_statistics(files.values(), config.complexity_limit),
    }
