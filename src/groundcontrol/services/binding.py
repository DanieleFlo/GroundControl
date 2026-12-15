"""Static Python AST symbol binding, fingerprinting, safe source preview, and coverage."""

from __future__ import annotations

import ast
import hashlib
import textwrap
from typing import Any

from groundcontrol.ir.models import BindingRecord, BindingStatus, ExclusionScope, utc_now
from groundcontrol.services.exclusions import ExclusionService, parse_inline_directives
from groundcontrol.storage.repository import SpecRepository


def sha256_text(text: str, *, prefix: str) -> str:
    return hashlib.sha256(f"{prefix}\0{text}".encode()).hexdigest()


def ast_fingerprint(source: str) -> str:
    """Compute a structural Python AST fingerprint independent of formatting/line numbers."""
    tree = ast.parse(textwrap.dedent(source))
    normalized = ast.dump(tree, include_attributes=False)
    return sha256_text(normalized, prefix="python-ast-v1")


def signature_fingerprint(node: ast.AST) -> str:
    """Compute fingerprint of function/method signature or class bases/decorators."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        parts = {
            "kind": type(node).__name__,
            "name": node.name,
            "args": ast.dump(node.args, include_attributes=False),
            "returns": ast.dump(node.returns, include_attributes=False) if node.returns else None,
            "decorators": [ast.dump(d, include_attributes=False) for d in node.decorator_list],
        }
        return sha256_text(str(parts), prefix="python-sig-v1")
    if isinstance(node, ast.ClassDef):
        parts = {
            "kind": "ClassDef",
            "name": node.name,
            "bases": [ast.dump(b, include_attributes=False) for b in node.bases],
            "decorators": [ast.dump(d, include_attributes=False) for d in node.decorator_list],
        }
        return sha256_text(str(parts), prefix="python-sig-v1")
    return ""


class _SymbolVisitor(ast.NodeVisitor):
    """Collects functions, methods, and classes with qualified names without importing modules."""

    def __init__(self, module_prefix: str) -> None:
        self.module_prefix = module_prefix
        self.stack: list[str] = []
        self.symbols: list[dict[str, Any]] = []

    def _qualname(self, name: str) -> str:
        return ".".join(p for p in [self.module_prefix, *self.stack, name] if p)

    def _short_qualname(self, name: str) -> str:
        return ".".join([*self.stack, name])

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.symbols.append(
            {
                "name": node.name,
                "qualified_name": self._qualname(node.name),
                "local_name": self._short_qualname(node.name),
                "kind": "class",
                "node": node,
                "lineno": node.lineno,
                "end_lineno": node.end_lineno or node.lineno,
            }
        )
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.symbols.append(
            {
                "name": node.name,
                "qualified_name": self._qualname(node.name),
                "local_name": self._short_qualname(node.name),
                "kind": "method" if self.stack else "function",
                "node": node,
                "lineno": node.lineno,
                "end_lineno": node.end_lineno or node.lineno,
            }
        )
        self.stack.append(node.name)
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_func(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_func(node)


class BindingService:
    """Resolves Python code symbols statically and tracks candidate/verified fingerprints."""

    def __init__(self, repo: SpecRepository) -> None:
        self.repo = repo

    def list_bindings(self) -> list[BindingRecord]:
        return self.repo.list_bindings()

    def get_binding(self, binding_id: str) -> BindingRecord | None:
        return self.repo.get_binding(binding_id)

    def delete_for_spec(self, spec_id: str) -> list[str]:
        """Remove all bindings referencing a deleted specification."""
        removed: list[str] = []
        for binding in self.repo.list_bindings():
            if binding.spec_id == spec_id:
                self.repo.delete_binding(binding.id)
                removed.append(binding.id)
        return removed

    @staticmethod
    def _module_prefix(rel_path: str) -> str:
        norm = rel_path.replace("\\", "/")
        if norm.startswith("src/"):
            norm = norm[4:]
        if norm.endswith("/__init__.py"):
            norm = norm[: -len("/__init__.py")]
        elif norm.endswith(".py"):
            norm = norm[:-3]
        return norm.replace("/", ".").strip(".")

    def discover_file_symbols(self, rel_path: str) -> list[dict[str, Any]]:
        """Parse a Python file statically and list symbols."""
        target = self.repo.resolve_project_path(rel_path)
        if target is None or not target.is_file():
            return []
        try:
            source = target.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(target))
        except (OSError, SyntaxError):
            return []
        visitor = _SymbolVisitor(self._module_prefix(rel_path))
        visitor.visit(tree)
        return visitor.symbols

    def resolve_binding(self, binding: BindingRecord) -> BindingRecord:
        """Resolve symbol on disk and refresh observed hashes (without altering spec.lock)."""
        target = self.repo.resolve_project_path(binding.path)
        if target is None or not target.is_file():
            binding.status = BindingStatus.missing
            binding.source_hash = ""
            binding.ast_hash = ""
            binding.signature_hash = ""
            binding.line_start = None
            binding.line_end = None
            binding.candidates = []
            binding.updated_at = utc_now()
            return binding

        try:
            full_source = target.read_text(encoding="utf-8")
            lines = full_source.splitlines()
            tree = ast.parse(full_source, filename=str(target))
        except (OSError, SyntaxError):
            binding.status = BindingStatus.error
            binding.updated_at = utc_now()
            return binding

        visitor = _SymbolVisitor(self._module_prefix(binding.path))
        visitor.visit(tree)

        matches = [
            s
            for s in visitor.symbols
            if binding.qualified_name in (s["qualified_name"], s["local_name"], s["name"])
        ]
        exact = [s for s in matches if s["qualified_name"] == binding.qualified_name]
        if exact:
            matches = exact
        else:
            local = [s for s in matches if s["local_name"] == binding.qualified_name]
            if local:
                matches = local

        if len(matches) == 0:
            binding.status = BindingStatus.missing
            binding.source_hash = ""
            binding.ast_hash = ""
            binding.signature_hash = ""
            binding.line_start = None
            binding.line_end = None
            binding.candidates = [s["qualified_name"] for s in visitor.symbols[:8]]
        elif len(matches) > 1:
            binding.status = BindingStatus.ambiguous
            binding.candidates = [s["qualified_name"] for s in matches]
        else:
            sym = matches[0]
            start = sym["lineno"]
            end = sym["end_lineno"]
            snippet = "\n".join(lines[start - 1 : end])
            binding.status = BindingStatus.resolved
            binding.kind = sym["kind"]
            binding.line_start = start
            binding.line_end = end
            binding.source_hash = sha256_text(snippet, prefix="source-v1")
            binding.ast_hash = ast_fingerprint(snippet)
            binding.signature_hash = signature_fingerprint(sym["node"])
            binding.candidates = []

        binding.updated_at = utc_now()
        return binding

    def register_binding(
        self,
        spec_id: str,
        path: str,
        qualified_name: str,
        *,
        kind: str = "function",
        binding_id: str | None = None,
    ) -> BindingRecord:
        """Create or update a candidate code binding and resolve its current AST hashes."""
        norm_path = path.replace("\\", "/")
        existing = self.repo.get_binding(binding_id) if binding_id else None
        if existing is None and binding_id is None:
            for b in self.repo.list_bindings():
                if b.spec_id == spec_id and b.path == norm_path and b.qualified_name == qualified_name:
                    existing = b
                    break

        record = existing or BindingRecord(
            id=binding_id or self.repo.next_binding_id(),
            spec_id=spec_id,
            path=norm_path,
            qualified_name=qualified_name,
            kind=kind,
        )
        record.path = norm_path
        record.qualified_name = qualified_name
        record = self.resolve_binding(record)
        self.repo.save_binding(record)
        return record

    def read_source_preview(
        self, rel_path: str, line_start: int | None = None, line_end: int | None = None
    ) -> dict[str, Any]:
        """Safely read a bounded source snippet strictly within project_root."""
        target = self.repo.resolve_project_path(rel_path)
        if target is None:
            return {"ok": False, "error": "Path outside authorized project root."}
        if not target.is_file():
            return {"ok": False, "error": f"File not found: {rel_path}"}
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(1, (line_start or 1) - 2)
        end = min(len(lines), (line_end or min(len(lines), 80)) + 2)
        snippet_lines = [f"{i:>4} | {lines[i - 1]}" for i in range(start, end + 1)]
        return {
            "ok": True,
            "path": rel_path,
            "line_start": start,
            "line_end": end,
            "content": "\n".join(snippet_lines),
        }

    def coverage_summary(self) -> dict[str, Any]:
        """Compute public symbol coverage for required_coverage_paths with transparent exclusion accounting (S026/THM026)."""
        cfg = self.repo.load_config()
        exclusions = ExclusionService(self.repo)
        rules = list(cfg.exclusions)
        bindings = self.repo.list_bindings()
        bound_names = {b.qualified_name for b in bindings if b.status == BindingStatus.resolved}
        total_discovered = 0
        total_required = 0
        covered_required = 0
        rule_excluded = 0
        inline_excluded = 0
        excluded_files: set[str] = set()
        uncovered: list[dict[str, str]] = []

        for rel_dir in cfg.required_coverage_paths:
            folder = self.repo.resolve_project_path(rel_dir)
            if folder is None or not folder.exists():
                continue
            files = [folder] if folder.is_file() else sorted(folder.rglob("*.py"))
            for py_file in files:
                if py_file.name.startswith("_"):
                    continue
                rel = self.repo.relative_posix(py_file)
                source = py_file.read_text(encoding="utf-8", errors="replace")
                inline_info = parse_inline_directives(rel, source)
                if (
                    exclusions.matches_path(rel, scope=ExclusionScope.coverage, rules=rules) is not None
                    or inline_info["ignore_file"]
                ):
                    excluded_files.add(rel)

                for sym in self.discover_file_symbols(rel):
                    if sym["name"].startswith("_") or sym["kind"] not in ("function", "class"):
                        continue
                    total_discovered += 1
                    excl = exclusions.match_symbol_exclusion(
                        rel,
                        sym["qualified_name"],
                        sym["local_name"],
                        sym["lineno"],
                        sym["end_lineno"],
                        inline_info=inline_info,
                        scope=ExclusionScope.coverage,
                        rules=rules,
                    )
                    if excl is not None:
                        if excl["source"] == "inline":
                            inline_excluded += 1
                        else:
                            rule_excluded += 1
                        continue
                    total_required += 1
                    if sym["qualified_name"] in bound_names:
                        covered_required += 1
                    else:
                        uncovered.append(
                            {
                                "qualified_name": sym["qualified_name"],
                                "path": rel,
                                "kind": sym["kind"],
                            }
                        )

        excluded_total = rule_excluded + inline_excluded
        coverage_pct = (
            round(100.0 * covered_required / total_required, 2) if total_required else 100.0
        )
        return {
            "required_paths": cfg.required_coverage_paths,
            "total_discovered_symbols": total_discovered,
            "total_required_symbols": total_required,
            "covered_required_symbols": covered_required,
            "excluded_files_count": len(excluded_files),
            "excluded_symbols_count": excluded_total,
            "rule_excluded_symbols_count": rule_excluded,
            "inline_ignored_symbols_count": inline_excluded,
            "coverage_pct": coverage_pct,
            "uncovered_symbols": uncovered,
            "total_bindings": len(bindings),
            "resolved_bindings": sum(1 for b in bindings if b.status == BindingStatus.resolved),
            "missing_bindings": sum(1 for b in bindings if b.status == BindingStatus.missing),
            "ambiguous_bindings": sum(1 for b in bindings if b.status == BindingStatus.ambiguous),
        }
