"""Finds the statements that run when a Python module loads, without importing it (S076)."""

from __future__ import annotations

import ast
import copy
from collections import defaultdict
from typing import Any

from groundcontrol.config.project.behavior import VALUES_UNIT

_DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom, ast.Pass)
_ASSIGNMENTS = (ast.Assign, ast.AnnAssign, ast.AugAssign)
_WITH_BLOCKS = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.TryStar, ast.With, ast.AsyncWith, ast.Match)
_BLOCKS = ("body", "orelse", "finalbody")
_PARTS = ("handlers", "cases")


def _targets(statement: ast.stmt) -> list[ast.expr]:
    if isinstance(statement, ast.Assign):
        return statement.targets
    return [statement.target] if isinstance(statement, (ast.AnnAssign, ast.AugAssign)) else []


def _names(statement: ast.stmt) -> list[str]:
    """Return the names that an assignment gives a value to."""
    return [
        node.id
        for target in _targets(statement)
        for node in ast.walk(target)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    ]


def _runs(statement: ast.stmt) -> bool:
    """Tell whether a simple statement does something when the module loads."""
    if isinstance(statement, _DEFINITIONS):
        return False
    if isinstance(statement, ast.AnnAssign) and statement.value is None:
        return False
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant):
        return False
    return _names(statement) != ["__all__"]


def _without_definitions(node: Any) -> tuple[Any, bool]:
    """Copy a block without the definitions inside it, and tell whether something is left."""
    copied, left = copy.copy(node), False
    for field in _BLOCKS:
        if isinstance(block := getattr(node, field, None), list):
            kept = _running(block)
            setattr(copied, field, kept)
            left = left or bool(kept)
    for field in _PARTS:
        if parts := getattr(node, field, None):
            pairs = [_without_definitions(part) for part in parts]
            setattr(copied, field, [part for part, _ in pairs])
            left = left or any(kept for _, kept in pairs)
    return copied, left


def _running(statements: list[ast.stmt]) -> list[ast.stmt]:
    kept = []
    for statement in statements:
        if isinstance(statement, _WITH_BLOCKS) and not isinstance(statement, _DEFINITIONS):
            copied, left = _without_definitions(statement)
            if left:
                kept.append(copied)
        elif _runs(statement):
            kept.append(statement)
    return kept


def _symbol(kind: str, qualified: str, local: str, statements: list[ast.stmt], **more: Any) -> dict[str, Any]:
    return {
        "name": local,
        "qualified_name": qualified,
        "local_name": local,
        "kind": kind,
        "language": "python",
        "node": ast.Module(body=statements, type_ignores=[]),
        "lineno": statements[0].lineno,
        "end_lineno": max(s.end_lineno or s.lineno for s in statements),
        **more,
    }


def module_values(tree: ast.Module, module: str) -> list[dict[str, Any]]:
    """Return one unit with all the statements that run, then each named value alone."""
    statements = _running(tree.body)
    if not statements:
        return []
    defined = {n.name for n in tree.body if isinstance(n, _DEFINITIONS[:3])}
    by_name: dict[str, list[ast.stmt]] = defaultdict(list)
    for statement in statements:
        inside = [n for n in ast.walk(statement) if isinstance(n, _ASSIGNMENTS)]
        for name in dict.fromkeys(name for node in inside for name in _names(node)):
            if name not in defined:
                by_name[name].append(statement)
    named = {id(statement) for group in by_name.values() for statement in group}
    unit = _symbol(
        "values",
        f"{module}:{VALUES_UNIT}",
        f":{VALUES_UNIT}",
        statements,
        # The single values describe the whole module only when nothing else runs.
        parts=[f"{module}.{name}" for name in by_name] if len(named) == len(statements) else [],
    )
    return [unit, *(_symbol("value", f"{module}.{name}", name, group) for name, group in by_name.items())]
