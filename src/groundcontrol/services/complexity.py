"""Static Python file metrics. THM032 uses integer sixtieths to avoid rounding at the gate."""

import ast
from collections import defaultdict
from pathlib import PurePosixPath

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
            nodes = list(ast.walk(ast.parse(file.read_bytes(), filename=path)))
        except (OSError, ValueError, SyntaxError) as exc:
            errors.append(
                Diagnostic(
                    code="E505",
                    reason="COMPLEXITY_UNAVAILABLE",
                    location=path,
                    message=f"Cannot measure {path}: {exc}",
                    suggested_action="Restore readable, valid Python source.",
                )
            )
            continue
        lines = sum(isinstance(n, ast.stmt) for n in nodes)
        decisions = sum(isinstance(n, _DECISIONS) for n in nodes)
        decisions += sum(len(n.values) - 1 for n in nodes if isinstance(n, ast.BoolOp))
        complexity = 1 + decisions
        count = len(specs[path])
        units = 3 * lines + 180 * count + 10 * complexity
        row = dict(
            path=path,
            logical_lines=lines,
            distinct_specifications=count,
            cyclomatic_complexity=complexity,
            score=round(units / 60, 2),
            limit=cfg.complexity_limit,
        )
        rows.append(row)
        if units > 60 * cfg.complexity_limit:
            errors.append(
                Diagnostic(
                    code="E504",
                    reason="FILE_COMPLEXITY_EXCEEDED",
                    location=path,
                    actual=row,
                    expected=cfg.complexity_limit,
                    message=f"{path} requires refactoring (score {row['score']} > {cfg.complexity_limit}).",
                    suggested_action="Extract cohesive responsibilities and simplify branching.",
                )
            )
    return sorted(rows, key=lambda row: -row["score"]), errors


def complexity_report(repo: SpecRepository) -> dict:
    """Present the verification metric and unmeasurable source paths without changing the gate."""
    rows, errors = measure_files(repo)
    config = repo.load_config()
    exceeded = {d.location for d in errors if d.code == "E504"}
    files = {
        row["path"]: {**row, "status": "exceeded" if row["path"] in exceeded else "within limit"}
        for row in rows
    }
    for diagnostic in errors:
        if diagnostic.code == "E505":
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
    }
