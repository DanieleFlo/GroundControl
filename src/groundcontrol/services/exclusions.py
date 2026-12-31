"""Domain service for file, symbol, line-region, and inline code exclusion rules (`S026`, `THM026`)."""

from __future__ import annotations

import ast
import fnmatch
import io
import re
import tokenize
from collections.abc import Callable
from functools import lru_cache, wraps
from pathlib import Path
from typing import Any

from groundcontrol.ir.models import (
    ApprovalAction,
    ApprovalCategory,
    ApprovalDiff,
    ApprovalDiffEntry,
    ApprovalSource,
    ApprovalStatus,
    ApprovalTrigger,
    ExclusionKind,
    ExclusionRule,
    ExclusionScope,
    utc_now,
)
from groundcontrol.services.approvals import ApprovalService
from groundcontrol.storage.project_files import list_project_files
from groundcontrol.storage.repository import SpecRepository

_REGION_RE = re.compile(r"^(.+):(\d+)-(\d+)$")
_INLINE_IGNORE_FILE_RE = re.compile(r"#\s*groundcontrol:\s*ignore-file\b", re.IGNORECASE)
_INLINE_IGNORE_START_RE = re.compile(r"#\s*groundcontrol:\s*ignore-start\b", re.IGNORECASE)
_INLINE_IGNORE_END_RE = re.compile(r"#\s*groundcontrol:\s*ignore-end\b", re.IGNORECASE)
_INLINE_IGNORE_LINE_RE = re.compile(
    r"#\s*groundcontrol:\s*ignore(?!-(?:file|start|end)\b)\b", re.IGNORECASE
)


def _normalize_posix(value: str) -> str:
    cleaned = value.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _targets_spec_meta(norm_path: str) -> bool:
    stripped = norm_path.lstrip("/")
    return stripped == ".spec" or stripped.startswith(".spec/") or "/.spec/" in f"/{stripped}"


def _matches_path_glob(rel_path: str, pattern: str) -> bool:
    norm_rel = _normalize_posix(rel_path)
    norm_pat = _normalize_posix(pattern)
    if _targets_spec_meta(norm_rel):
        return False
    # A name such as `[id]` is also a pattern, which does not match itself.
    if norm_rel == norm_pat or fnmatch.fnmatch(norm_rel, norm_pat):
        return True
    if norm_pat.endswith("/**"):
        prefix = norm_pat[:-3].rstrip("/")
        if norm_rel == prefix or norm_rel.startswith(f"{prefix}/"):
            return True
    if norm_pat.startswith("**/"):
        tail = norm_pat[3:]
        if fnmatch.fnmatch(norm_rel, tail):
            return True
    return False


def _scope_applies(rule_scope: ExclusionScope, target_scope: ExclusionScope) -> bool:
    return rule_scope == ExclusionScope.all or target_scope == ExclusionScope.all or rule_scope == target_scope


@lru_cache(maxsize=1024)
def _comments(source: str) -> tuple[tuple[int, str], ...] | None:
    """Return the line and the text of each comment, or None when Python cannot read the source."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError):
        return None
    return tuple((token.start[0], token.string) for token in tokens if token.type == tokenize.COMMENT)


def parse_inline_directives(rel_path: str, source: str) -> dict[str, Any]:
    """Parse real Python `# groundcontrol: ignore*` comments via `tokenize` (ignoring string literals)."""
    nothing: dict[str, Any] = {"ignore_file": False, "ignored_lines": set(), "ignored_ranges": [], "directives": []}
    if "groundcontrol:" not in source.lower():
        return nothing  # Reading every comment is slow, and most files have no directive.
    lines = source.splitlines()
    ignore_file = False
    ignored_lines: set[int] = set()
    ignored_ranges: list[tuple[int, int]] = []
    directives: list[dict[str, Any]] = []
    open_start: int | None = None

    comments = _comments(source)
    if comments is None:
        return nothing

    for idx, comment_text in comments:
        full_line = lines[idx - 1] if 1 <= idx <= len(lines) else comment_text
        if idx <= 10 and _INLINE_IGNORE_FILE_RE.search(comment_text):
            ignore_file = True
            directives.append(
                {"path": rel_path, "line": idx, "directive": "ignore-file", "text": comment_text.strip()}
            )
            continue
        if _INLINE_IGNORE_START_RE.search(comment_text):
            if open_start is None:
                open_start = idx
            directives.append(
                {"path": rel_path, "line": idx, "directive": "ignore-start", "text": comment_text.strip()}
            )
            continue
        if _INLINE_IGNORE_END_RE.search(comment_text):
            if open_start is not None:
                ignored_ranges.append((open_start, idx))
                open_start = None
            directives.append(
                {"path": rel_path, "line": idx, "directive": "ignore-end", "text": comment_text.strip()}
            )
            continue
        if _INLINE_IGNORE_LINE_RE.search(comment_text):
            ignored_lines.add(idx)
            # Comment placed directly above a def/class or decorator applies to the next line too
            if full_line.lstrip().startswith(("#", "@")) and idx < len(lines):
                ignored_lines.add(idx + 1)
            directives.append(
                {"path": rel_path, "line": idx, "directive": "ignore", "text": comment_text.strip()}
            )

    if open_start is not None:
        ignored_ranges.append((open_start, len(lines)))

    return {
        "ignore_file": ignore_file,
        "ignored_lines": ignored_lines,
        "ignored_ranges": ignored_ranges,
        "directives": directives,
    }


def _extract_public_symbols(rel_path: str, source: str) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return []
    norm = rel_path.replace("\\", "/")
    if norm.startswith("src/"):
        norm = norm[4:]
    if norm.endswith("/__init__.py"):
        norm = norm[: -len("/__init__.py")]
    elif norm.endswith(".py"):
        norm = norm[:-3]
    prefix = norm.replace("/", ".").strip(".")

    symbols: list[dict[str, Any]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name.startswith("_"):
                continue
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            qname = f"{prefix}.{node.name}" if prefix else node.name
            symbols.append(
                {
                    "name": node.name,
                    "qualified_name": qname,
                    "local_name": node.name,
                    "kind": kind,
                    "lineno": node.lineno,
                    "end_lineno": node.end_lineno or node.lineno,
                }
            )
    return symbols


def _one_at_a_time(change: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """Keep the changes that others make to the configuration at the same moment."""

    @wraps(change)
    def alone(self: ExclusionService, *args: Any, **options: Any) -> dict[str, Any]:
        with self.repo.exclusive():
            return change(self, *args, **options)

    return alone


class ExclusionService:
    """Manages authoritative exclusion rules, validation, HITL gating, and live impact previews."""

    def __init__(self, repo: SpecRepository, approvals: ApprovalService | None = None) -> None:
        self.repo = repo
        self.approvals = approvals

    def list_rules(self) -> list[ExclusionRule]:
        return list(self.repo.load_config().exclusions)

    def get_rule(self, rule_id: str) -> ExclusionRule | None:
        for rule in self.list_rules():
            if rule.id == rule_id:
                return rule
        return None

    def next_rule_id(self) -> str:
        existing = [rule.id for rule in self.list_rules()]
        for req in self.repo.list_approvals():
            if req.status == ApprovalStatus.pending and req.action.operation == "exclusion.add":
                existing.extend(req.action.target_ids)
        max_num = 0
        for rule_id in existing:
            if rule_id.startswith("EXC-"):
                suffix = rule_id[4:]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        return f"EXC-{max_num + 1:03d}"

    @staticmethod
    def validate_rule_inputs(kind: ExclusionKind, pattern: str, reason: str) -> tuple[str, str]:
        """Validate exclusion pattern and mandatory rationale; reject path traversal & `.spec/`."""
        clean_reason = reason.strip()
        if not clean_reason:
            raise ValueError("Exclusion rule requires a non-empty reason.")
        clean_pattern = _normalize_posix(pattern)
        if not clean_pattern:
            raise ValueError("Exclusion rule pattern cannot be empty.")

        if kind == ExclusionKind.path_glob:
            if clean_pattern.startswith("/") or re.match(r"^[A-Za-z]:/", clean_pattern):
                raise ValueError("Path exclusion pattern must be relative to the project root.")
            if ".." in Path(clean_pattern).parts:
                raise ValueError("Path traversal (`..`) is forbidden in exclusion patterns.")
            if _targets_spec_meta(clean_pattern):
                raise ValueError("Authoritative `.spec/` files cannot be excluded.")
        elif kind == ExclusionKind.code_region:
            m = _REGION_RE.match(clean_pattern)
            if not m:
                raise ValueError(
                    "Invalid code_region pattern: expected `<relative_path>:<start_line>-<end_line>`."
                )
            rel_part, start_s, end_s = m.group(1), int(m.group(2)), int(m.group(3))
            if rel_part.startswith("/") or re.match(r"^[A-Za-z]:/", rel_part) or ".." in Path(rel_part).parts:
                raise ValueError("Invalid code_region path: must stay strictly inside project root.")
            if _targets_spec_meta(rel_part):
                raise ValueError("Authoritative `.spec/` files cannot be excluded.")
            if start_s < 1 or end_s < start_s:
                raise ValueError(
                    "Invalid code_region line range: start_line must be >= 1 and <= end_line."
                )
            clean_pattern = f"{_normalize_posix(rel_part)}:{start_s}-{end_s}"

        return clean_pattern, clean_reason

    def matches_path(
        self,
        rel_path: str,
        *,
        scope: ExclusionScope,
        rules: list[ExclusionRule] | None = None,
    ) -> ExclusionRule | None:
        """Return the first active `path_glob` rule matching `rel_path` in `scope`, if any."""
        norm_rel = _normalize_posix(rel_path)
        if _targets_spec_meta(norm_rel):
            return None
        active_rules = rules if rules is not None else self.list_rules()
        for rule in active_rules:
            if not rule.enabled or rule.kind != ExclusionKind.path_glob:
                continue
            if not _scope_applies(rule.applies_to, scope):
                continue
            if _matches_path_glob(norm_rel, rule.pattern):
                return rule
        return None

    def match_symbol_exclusion(
        self,
        rel_path: str,
        qualified_name: str,
        local_name: str,
        line_start: int,
        line_end: int,
        *,
        inline_info: dict[str, Any] | None = None,
        scope: ExclusionScope = ExclusionScope.coverage,
        rules: list[ExclusionRule] | None = None,
    ) -> dict[str, Any] | None:
        """Return exclusion metadata if a symbol is excluded by a rule or inline directive."""
        norm_rel = _normalize_posix(rel_path)
        if _targets_spec_meta(norm_rel):
            return None
        active_rules = rules if rules is not None else self.list_rules()

        for rule in active_rules:
            if not rule.enabled or not _scope_applies(rule.applies_to, scope):
                continue
            if rule.kind == ExclusionKind.path_glob and _matches_path_glob(norm_rel, rule.pattern):
                return {"source": "rule", "rule_id": rule.id, "kind": rule.kind.value, "reason": rule.reason}
            if rule.kind == ExclusionKind.symbol_pattern and (
                fnmatch.fnmatch(qualified_name, rule.pattern)
                or fnmatch.fnmatch(local_name, rule.pattern)
            ):
                return {"source": "rule", "rule_id": rule.id, "kind": rule.kind.value, "reason": rule.reason}
            if rule.kind == ExclusionKind.code_region:
                m = _REGION_RE.match(rule.pattern)
                if m and _normalize_posix(m.group(1)) == norm_rel:
                    reg_start, reg_end = int(m.group(2)), int(m.group(3))
                    if line_start <= reg_end and line_end >= reg_start:
                        return {
                            "source": "rule",
                            "rule_id": rule.id,
                            "kind": rule.kind.value,
                            "reason": rule.reason,
                        }

        if inline_info:
            if inline_info.get("ignore_file"):
                return {
                    "source": "inline",
                    "rule_id": "inline:ignore-file",
                    "kind": "inline_directive",
                    "reason": "# groundcontrol: ignore-file",
                }
            for r_start, r_end in inline_info.get("ignored_ranges", []):
                if line_start <= r_end and line_end >= r_start:
                    return {
                        "source": "inline",
                        "rule_id": f"inline:L{r_start}-L{r_end}",
                        "kind": "inline_directive",
                        "reason": f"# groundcontrol: ignore-start..ignore-end (L{r_start}-L{r_end})",
                    }
            if line_start in inline_info.get("ignored_lines", set()):
                return {
                    "source": "inline",
                    "rule_id": f"inline:L{line_start}",
                    "kind": "inline_directive",
                    "reason": f"# groundcontrol: ignore (L{line_start})",
                }
        return None

    def _requires_approval(self, *, bypass_approval: bool) -> bool:
        if bypass_approval or self.approvals is None:
            return False
        return self.approvals.is_gated(ApprovalCategory.process_modification)

    def _create_process_approval(
        self,
        *,
        rule_id: str,
        title: str,
        operation: str,
        payload: dict[str, Any],
        pattern: str,
        before: dict[str, Any],
        after: dict[str, Any],
        rationale: str,
        actor: str,
        task_id: str | None,
        command: str,
    ) -> dict[str, Any]:
        assert self.approvals is not None
        req = self.approvals.create_request(
            category=ApprovalCategory.process_modification,
            title=title,
            rationale=rationale,
            action=ApprovalAction(
                operation=operation,
                target_ids=[rule_id],
                expected_revisions={},
                payload=payload,
            ),
            diff=ApprovalDiff(
                entries=[
                    ApprovalDiffEntry(
                        entity_id=rule_id,
                        entity_kind="exclusion_rule",
                        entity_title=pattern,
                        before=before,
                        after=after,
                    )
                ]
            ),
            source=ApprovalSource(actor=actor, task_id=task_id, command=command),
            trigger=ApprovalTrigger(
                policy="process_modification",
                policy_source="config.approval_modes.process_modification",
                reason="Exclusion rule changes alter the verified coverage/search perimeter.",
            ),
        )
        return {"status": "pending_approval", "approval_id": req.id, "rule_id": rule_id}

    @_one_at_a_time
    def execute_add_rule(self, payload: dict[str, Any]) -> dict[str, Any]:
        cfg = self.repo.load_config()
        kind = ExclusionKind(payload["kind"])
        scope = ExclusionScope(payload.get("applies_to", ExclusionScope.coverage.value))
        clean_pattern, clean_reason = self.validate_rule_inputs(
            kind, str(payload["pattern"]), str(payload["reason"])
        )
        rule_id = str(payload.get("id") or "")
        if not rule_id or any(rule.id == rule_id for rule in cfg.exclusions):
            rule_id = self.next_rule_id()
        rule = ExclusionRule(
            id=rule_id,
            kind=kind,
            pattern=clean_pattern,
            applies_to=scope,
            reason=clean_reason,
            enabled=bool(payload.get("enabled", True)),
            created_by=str(payload.get("created_by", "human")),
            created_at=utc_now(),
        )
        cfg.exclusions.append(rule)
        self.repo.save_config(cfg)
        return {"status": "applied", "rule": rule.model_dump(mode="json")}

    def add_rule(
        self,
        *,
        kind: ExclusionKind,
        pattern: str,
        reason: str,
        applies_to: ExclusionScope = ExclusionScope.coverage,
        created_by: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        clean_pattern, clean_reason = self.validate_rule_inputs(kind, pattern, reason)
        new_id = self.next_rule_id()
        payload = {
            "id": new_id,
            "kind": kind.value,
            "pattern": clean_pattern,
            "applies_to": applies_to.value,
            "reason": clean_reason,
            "enabled": True,
            "created_by": created_by,
        }
        if self._requires_approval(bypass_approval=bypass_approval):
            return self._create_process_approval(
                rule_id=new_id,
                title=f"Add exclusion rule {new_id}: {clean_pattern}",
                operation="exclusion.add",
                payload=payload,
                pattern=clean_pattern,
                before={},
                after=payload,
                rationale=clean_reason,
                actor=created_by,
                task_id=task_id,
                command=f"spec ignore add --kind {kind.value} --pattern {clean_pattern}",
            )
        return self.execute_add_rule(payload)

    @_one_at_a_time
    def execute_toggle_rule(self, rule_id: str, *, enabled: bool) -> dict[str, Any]:
        cfg = self.repo.load_config()
        for rule in cfg.exclusions:
            if rule.id == rule_id:
                rule.enabled = enabled
                self.repo.save_config(cfg)
                return {"status": "applied", "rule": rule.model_dump(mode="json")}
        raise ValueError(f"Exclusion rule '{rule_id}' not found.")

    def toggle_rule(
        self,
        rule_id: str,
        *,
        enabled: bool,
        reason: str = "",
        actor: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        existing = self.get_rule(rule_id)
        if existing is None:
            raise ValueError(f"Exclusion rule '{rule_id}' not found.")
        if self._requires_approval(bypass_approval=bypass_approval):
            before = existing.model_dump(mode="json")
            after = dict(before, enabled=enabled)
            verb = "Enable" if enabled else "Disable"
            return self._create_process_approval(
                rule_id=rule_id,
                title=f"{verb} exclusion rule {rule_id}: {existing.pattern}",
                operation="exclusion.toggle",
                payload={"rule_id": rule_id, "enabled": enabled},
                pattern=existing.pattern,
                before=before,
                after=after,
                rationale=reason or f"{verb} exclusion rule {rule_id}.",
                actor=actor,
                task_id=task_id,
                command=f"spec ignore toggle {rule_id} {'--enable' if enabled else '--disable'}",
            )
        return self.execute_toggle_rule(rule_id, enabled=enabled)

    @_one_at_a_time
    def execute_remove_rule(self, rule_id: str) -> dict[str, Any]:
        cfg = self.repo.load_config()
        kept = [r for r in cfg.exclusions if r.id != rule_id]
        if len(kept) == len(cfg.exclusions):
            raise ValueError(f"Exclusion rule '{rule_id}' not found.")
        cfg.exclusions = kept
        self.repo.save_config(cfg)
        return {"status": "applied", "removed_id": rule_id}

    def remove_rule(
        self,
        rule_id: str,
        *,
        reason: str = "",
        actor: str = "agent",
        bypass_approval: bool = False,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        existing = self.get_rule(rule_id)
        if existing is None:
            raise ValueError(f"Exclusion rule '{rule_id}' not found.")
        if self._requires_approval(bypass_approval=bypass_approval):
            return self._create_process_approval(
                rule_id=rule_id,
                title=f"Remove exclusion rule {rule_id}: {existing.pattern}",
                operation="exclusion.remove",
                payload={"rule_id": rule_id},
                pattern=existing.pattern,
                before=existing.model_dump(mode="json"),
                after={},
                rationale=reason or f"Remove exclusion rule {rule_id}.",
                actor=actor,
                task_id=task_id,
                command=f"spec ignore remove {rule_id}",
            )
        return self.execute_remove_rule(rule_id)

    def preview(self, *, candidate_rule: ExclusionRule | None = None) -> dict[str, Any]:
        """Compute live impact preview of active rules (or a single candidate rule) & inline directives."""
        cfg = self.repo.load_config()
        rules = [candidate_rule] if candidate_rule is not None else list(cfg.exclusions)
        rule_counts: dict[str, dict[str, int]] = {
            r.id: {"files": 0, "symbols": 0} for r in rules
        }
        excluded_files: list[dict[str, Any]] = []
        excluded_symbols: list[dict[str, Any]] = []
        inline_directives: list[dict[str, Any]] = []
        seen_files: set[str] = set()

        # 1. Scan Python files under required_coverage_paths
        for rel_dir in cfg.required_coverage_paths:
            folder = self.repo.resolve_project_path(rel_dir)
            if folder is None or not folder.exists():
                continue
            py_files = sorted(folder.rglob("*.py")) if folder.is_dir() else [folder] * (folder.suffix == ".py")
            for py_file in py_files:
                if py_file.name.startswith("_"):
                    continue
                rel = self.repo.relative_posix(py_file)
                source = py_file.read_text(encoding="utf-8-sig", errors="replace")
                inline_info = parse_inline_directives(rel, source)
                inline_directives.extend(inline_info["directives"])

                matched_path_rule = self.matches_path(rel, scope=ExclusionScope.coverage, rules=rules)
                if matched_path_rule is not None and rel not in seen_files:
                    seen_files.add(rel)
                    rule_counts[matched_path_rule.id]["files"] += 1
                    excluded_files.append(
                        {
                            "path": rel,
                            "source": "rule",
                            "rule_id": matched_path_rule.id,
                            "reason": matched_path_rule.reason,
                            "scope": matched_path_rule.applies_to.value,
                        }
                    )
                elif inline_info["ignore_file"] and rel not in seen_files and candidate_rule is None:
                    seen_files.add(rel)
                    excluded_files.append(
                        {
                            "path": rel,
                            "source": "inline",
                            "rule_id": "inline:ignore-file",
                            "reason": "# groundcontrol: ignore-file",
                            "scope": "coverage",
                        }
                    )

                for sym in _extract_public_symbols(rel, source):
                    match = self.match_symbol_exclusion(
                        rel,
                        sym["qualified_name"],
                        sym["local_name"],
                        sym["lineno"],
                        sym["end_lineno"],
                        inline_info=None if candidate_rule is not None else inline_info,
                        scope=ExclusionScope.coverage,
                        rules=rules,
                    )
                    if match is not None:
                        if match["source"] == "rule" and match["rule_id"] in rule_counts:
                            rule_counts[match["rule_id"]]["symbols"] += 1
                        excluded_symbols.append(
                            {
                                "qualified_name": sym["qualified_name"],
                                "path": rel,
                                "kind": sym["kind"],
                                "line_start": sym["lineno"],
                                **match,
                            }
                        )

        # 2. All other files: a rule can say that they do not change behavior (S076).
        for rel in list_project_files(self.repo.project_root):
            matched = self.matches_path(rel, scope=ExclusionScope.coverage, rules=rules)
            if matched is not None and rel not in seen_files and not rel.endswith(".md"):
                seen_files.add(rel)
                rule_counts[matched.id]["files"] += 1
                excluded_files.append(
                    {
                        "path": rel,
                        "source": "rule",
                        "rule_id": matched.id,
                        "reason": matched.reason,
                        "scope": matched.applies_to.value,
                    }
                )

        # 3. Scan Markdown docs for search-scoped path_glob exclusions
        raw_md_files: list[Path] = list(sorted(self.repo.project_root.glob("*.md")))
        docs_dir = self.repo.project_root / cfg.docs_dir
        if docs_dir.is_dir():
            raw_md_files.extend(sorted(docs_dir.rglob("*.md")))
        for md_file in raw_md_files:
            rel = self.repo.relative_posix(md_file)
            matched = self.matches_path(rel, scope=ExclusionScope.search, rules=rules)
            if matched is not None and rel not in seen_files:
                seen_files.add(rel)
                rule_counts[matched.id]["files"] += 1
                excluded_files.append(
                    {
                        "path": rel,
                        "source": "rule",
                        "rule_id": matched.id,
                        "reason": matched.reason,
                        "scope": matched.applies_to.value,
                    }
                )

        rule_sym_count = sum(1 for s in excluded_symbols if s["source"] == "rule")
        inline_sym_count = sum(1 for s in excluded_symbols if s["source"] == "inline")
        return {
            "summary": {
                "total_rules": len(cfg.exclusions),
                "active_rules": sum(1 for r in cfg.exclusions if r.enabled),
                "excluded_files_count": len(excluded_files),
                "excluded_symbols_count": len(excluded_symbols),
                "rule_excluded_symbols_count": rule_sym_count,
                "inline_ignored_symbols_count": inline_sym_count,
                "inline_directives_count": len(inline_directives),
            },
            "rule_match_counts": rule_counts,
            "excluded_files": excluded_files,
            "excluded_symbols": excluded_symbols,
            "inline_directives": inline_directives,
        }
