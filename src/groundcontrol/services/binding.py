"""Static multi-language symbol binding, fingerprinting, safe source preview, and coverage."""

from __future__ import annotations

import ast
import difflib
import hashlib
import io
import posixpath
import textwrap
import tokenize
from pathlib import Path
from typing import Any

from groundcontrol.config.project.behavior import holds_secrets
from groundcontrol.ir.models import BindingRecord, BindingStatus, ExclusionScope, utc_now
from groundcontrol.services.config_files import (
    SECTION_EXTENSIONS,
    SectionResolver,
    TextFileResolver,
)
from groundcontrol.services.exclusions import ExclusionService, parse_inline_directives
from groundcontrol.services.python_values import module_values
from groundcontrol.services.symbol_resolvers import (
    SymbolResolver,
    build_symbol_resolver_registry,
)
from groundcontrol.storage.repository import SpecRepository, decoded

VALUE_KINDS = frozenset({"values", "value"})
_CONTENT = ("node", "value")
SECRET_FILE = "holds secrets, so it is never read. Link its example file or the code that reads the variable."


def sha256_text(text: str, *, prefix: str) -> str:
    return hashlib.sha256(f"{prefix}\0{text}".encode()).hexdigest()


def ast_fingerprint(source: str) -> str:
    """Compute a structural Python AST fingerprint independent of formatting/line numbers."""
    return _tree_fingerprint(ast.parse(textwrap.dedent(source)))


def _tree_fingerprint(tree: ast.AST) -> str:
    return sha256_text(ast.dump(tree, include_attributes=False), prefix="python-ast-v1")


def _source_text(path: Path, data: bytes) -> str:
    """Return source text. Python files may start with a BOM or declare their encoding."""
    is_python = path.suffix.lower() == ".py"
    return decoded(data, tokenize.detect_encoding(io.BytesIO(data).readline)[0] if is_python else "utf-8")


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

    def generic_visit(self, node: ast.AST) -> None:
        """Visit the statements inside a node. An expression, by far the most frequent node, defines no name."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case)):
                self.visit(child)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.symbols.append(
            {
                "name": node.name,
                "qualified_name": self._qualname(node.name),
                "local_name": self._short_qualname(node.name),
                "kind": "class",
                "language": "python",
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
                "language": "python",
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


class _PythonAstResolver:
    """Static Python AST symbol resolver used by BindingService."""

    def discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        tree = ast.parse(source, filename=rel_path)
        module = BindingService._module_prefix(rel_path)
        visitor = _SymbolVisitor(module)
        visitor.visit(tree)
        return [*visitor.symbols, *module_values(tree, module)]

    def fingerprint(self, snippet: str, symbol: dict[str, Any]) -> tuple[str, str, str]:
        if symbol["kind"] in VALUE_KINDS:
            # Functions can stand between two values, so the text of the lines is not theirs alone.
            values = ast.dump(symbol["node"], include_attributes=False)
            return (
                sha256_text(values, prefix="source-v1"),
                sha256_text(values, prefix="python-values-v1"),
                sha256_text(symbol["qualified_name"], prefix="python-values-name-v1"),
            )
        try:
            structure = ast_fingerprint(snippet)
        except SyntaxError:
            # Text at column 0 inside a multi-line string keeps a method from being dedented.
            structure = _tree_fingerprint(ast.Module(body=[symbol["node"]], type_ignores=[]))
        return (
            sha256_text(snippet, prefix="source-v1"),
            structure,
            signature_fingerprint(symbol["node"]),
        )


class BindingService:
    """Resolves code symbols statically via per-extension resolvers and tracks fingerprints."""

    def __init__(self, repo: SpecRepository) -> None:
        self.repo = repo
        self._resolvers: dict[str, SymbolResolver] = build_symbol_resolver_registry(
            _PythonAstResolver()
        )
        self._resolvers.update(dict.fromkeys(SECTION_EXTENSIONS, SectionResolver()))
        self._text_resolver = TextFileResolver()
        self._last_discovery: tuple[str, str, list[dict[str, Any]]] | None = None
        self._listed: dict[str, tuple[str, list[dict[str, Any]]]] = {}

    def _resolver_for(self, rel_path: str) -> SymbolResolver:
        return self._resolvers.get(Path(rel_path).suffix.lower(), self._text_resolver)

    def _discover(self, source: str, rel_path: str) -> list[dict[str, Any]]:
        """List the symbols of a file. Many bindings share one, so the last one is kept.

        Of every file the list without content is kept too, until the text of the file changes.
        """
        last = self._last_discovery
        if last is None or last[:2] != (rel_path, source):
            last = (rel_path, source, self._resolver_for(rel_path).discover(source, rel_path))
            self._last_discovery = last
            self._listed[rel_path] = (source, [{k: v for k, v in s.items() if k not in _CONTENT} for s in last[2]])
        return last[2]

    def _readable_file(self, rel_path: str) -> Path | None:
        """Return a file of the project that may be read, if there is one."""
        target = self.repo.resolve_project_path(rel_path)
        if target is None or not target.is_file() or holds_secrets(rel_path) or holds_secrets(target.name):
            return None
        return target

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
        """List the symbols of a file, without their content. A file is parsed again only if it changed."""
        return self.repo.once(("symbols", rel_path), lambda: self._file_symbols(rel_path))

    def _file_symbols(self, rel_path: str) -> list[dict[str, Any]]:
        target = self._readable_file(rel_path)
        if target is None:
            return []
        try:
            source = _source_text(target, self.repo.file_bytes(target))
            known = self._listed.get(rel_path)
            if known is None or known[0] != source:
                self._discover(source, rel_path)
                known = self._listed[rel_path]
            return known[1]
        except (OSError, SyntaxError, ValueError):
            return []

    def resolve_binding(self, binding: BindingRecord) -> BindingRecord:
        """Resolve symbol on disk and refresh observed hashes (without altering spec.lock)."""
        target = self._readable_file(binding.path)
        resolver = self._resolver_for(binding.path)
        if target is None:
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
            full_source = _source_text(target, self.repo.file_bytes(target))
            # Python counts only line feeds, while splitlines() also breaks at form feeds and others.
            is_python = target.suffix.lower() == ".py"
            lines = full_source.split("\n") if is_python else full_source.splitlines()
            symbols = self._discover(full_source, binding.path)
        except (OSError, SyntaxError, ValueError):
            binding.status = BindingStatus.error
            binding.updated_at = utc_now()
            return binding

        named = [
            s
            for s in symbols
            if binding.qualified_name in (s["qualified_name"], s["local_name"], s["name"])
        ]
        # A definition wins over a value with the same name (S076).
        matches = [s for s in named if s["kind"] not in VALUE_KINDS] or named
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
            names = [s["qualified_name"] for s in symbols]
            binding.candidates = difflib.get_close_matches(binding.qualified_name, names, 8, 0.4) or names[:8]
        elif len(matches) > 1:
            binding.status = BindingStatus.ambiguous
            binding.candidates = [s["qualified_name"] for s in matches]
        else:
            sym = matches[0]
            start = sym["lineno"]
            end = sym["end_lineno"]
            snippet = "\n".join(lines[start - 1 : end])
            src_hash, ast_hash, sig_hash = resolver.fingerprint(snippet, sym)
            binding.status = BindingStatus.resolved
            binding.language = sym.get("language", binding.language)
            binding.kind = sym["kind"]
            binding.line_start = start
            binding.line_end = end
            binding.source_hash = src_hash
            binding.ast_hash = ast_hash
            binding.signature_hash = sig_hash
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
        """Create or update a candidate code binding and resolve its current hashes."""
        norm_path = path.replace("\\", "/")
        target = self.repo.resolve_project_path(norm_path)
        if holds_secrets(norm_path) or (target and holds_secrets(target.name)):
            raise ValueError(f"{path} {SECRET_FILE}")
        review = self.repo.get_review(spec_id)
        if review is not None and review.is_waiting:
            raise ValueError(f"{spec_id} waits for its neighbor review. Run `spec node review {spec_id}` first.")
        with self.repo.exclusive():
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
        if holds_secrets(rel_path) or holds_secrets(target.name):
            return {"ok": False, "error": f"{rel_path} {SECRET_FILE}"}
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

    def read_binding_preview(self, binding: BindingRecord) -> dict[str, Any]:
        """Return the source of a binding. The values of a module are shown without the code between them."""
        preview = self.read_source_preview(binding.path, binding.line_start, binding.line_end)
        if not preview["ok"] or binding.kind != "values":
            return preview
        path = self.repo.project_root / binding.path
        source = _source_text(path, self.repo.file_bytes(path))
        lines = source.split("\n")
        shown: list[str] = []
        try:
            unit = next(s for s in self._discover(source, binding.path) if s["kind"] == "values")
        except (SyntaxError, StopIteration):
            return preview  # The file changed after the last check.
        last = unit["lineno"] - 1
        for statement in unit["node"].body:
            if statement.lineno > last + 1:
                shown.append("     | ...")
            last = statement.end_lineno or statement.lineno
            shown.extend(f"{n:>4} | {lines[n - 1]}" for n in range(statement.lineno, last + 1))
        return {**preview, "content": "\n".join(shown)}

    def coverage_summary(self) -> dict[str, Any]:
        """Compute public symbol coverage for required_coverage_paths with transparent exclusion accounting (S026/THM026)."""
        cfg = self.repo.load_config()
        exclusions = ExclusionService(self.repo)
        rules = list(cfg.exclusions)
        allowed_exts = {
            ext.lower() if ext.startswith(".") else f".{ext.lower()}"
            for ext in (cfg.required_coverage_extensions or [".py"])
        }
        bindings = self.repo.list_bindings()
        bound_by_file = {
            (posixpath.normpath(b.path), b.qualified_name)
            for b in bindings
            if b.status == BindingStatus.resolved
        }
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
            if folder.is_file():
                files = [folder] if folder.suffix.lower() in allowed_exts else []
            else:
                files = sorted(
                    p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in allowed_exts
                )
            for src_file in files:
                if src_file.suffix.lower() == ".py" and src_file.name.startswith("_"):
                    continue
                rel = self.repo.relative_posix(src_file)
                source = self.repo.lenient_text(rel)
                inline_info = (
                    parse_inline_directives(rel, source)
                    if src_file.suffix.lower() == ".py"
                    else {
                        "ignore_file": False,
                        "ignored_lines": set(),
                        "ignored_ranges": [],
                        "directives": [],
                    }
                )
                if (
                    exclusions.matches_path(rel, scope=ExclusionScope.coverage, rules=rules) is not None
                    or inline_info["ignore_file"]
                ):
                    excluded_files.add(rel)

                for sym in self.discover_file_symbols(rel):
                    if sym["name"].startswith("_") or sym["kind"] not in (
                        "function",
                        "class",
                        "struct",
                        "asset",
                    ):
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
                    is_covered = (
                        (rel, sym["qualified_name"]) in bound_by_file
                        or (rel, sym["local_name"]) in bound_by_file
                        or (rel, sym["name"]) in bound_by_file
                    )
                    if is_covered:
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
