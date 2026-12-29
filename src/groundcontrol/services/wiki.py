"""Karpathy LLM Wiki hierarchical documentation compiler, ingester, index, log, and linter.

Implements the three-layer LLM Wiki architecture:
- Layer 1 (`docs/raw/`): Immutable raw sources (agents read, never overwrite).
- Layer 2 (`docs/wiki/`): Interconnected compiled Markdown encyclopedia split into
  `overviews/`, `entities/`, `concepts/`, `comparisons/`, and `summaries/`.
- Navigation & audit files: `docs/index.md` (compact content-oriented routing table)
  and `docs/log.md` (append-only chronological trail with grep-friendly headers).
"""

from __future__ import annotations

import math
import re
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from groundcontrol.ir.models import EdgeType, NodeKind, SpecNode
from groundcontrol.services.graph import GraphService
from groundcontrol.services.renderer import RenderingService
from groundcontrol.storage.repository import SpecRepository

WIKI_CATEGORIES = ("overviews", "entities", "concepts", "comparisons", "summaries")
OVERVIEW_VIEWS = (
    ("project-overview", "overview", "Project Overview", "High-level project summary, metrics, and architecture diagram."),
    ("architecture", "architecture", "Architecture Overview", "Domains, modules, components, and architectural decisions."),
    ("traceability", "traceability", "Traceability Matrix", "End-to-end links from specifications to code bindings and formal artifacts."),
    ("governance", "governance", "Governance & Approvals", "Protected specifications, inherited policies, and HITL approval history."),
    ("verification", "verification", "Verification Status", "Latest verification run checks, diagnostics, and test results."),
    ("workflows", "workflows", "Workflow Processes", "Configurable agent workflows, state transitions, and approval gates."),
    ("agent-suggestions", "agent_suggestions", "Agent DX Notes & Suggestions", "Firsthand AI-agent friction notes and improvement proposals."),
)
_CONCEPT_KINDS = {NodeKind.concept, NodeKind.invariant, NodeKind.constraint, NodeKind.theorem}
_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
_MD_LINK_FULL_RE = re.compile(r"(\[[^\]]+\]\()([^)#]+)(#[^)]+)?(\))")
_DANGEROUS_HTML_RE = re.compile(
    r"<\s*/?\s*(script|iframe|object|embed|style)\b[^>]*>", re.IGNORECASE
)
_LOG_HEADER_RE = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\]\s+(\w+)\s+\|\s+(.+)$")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
_INDEX_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could",
        "did", "do", "does", "for", "from", "had", "has", "have", "how", "if",
        "in", "into", "is", "it", "its", "may", "not", "of", "on", "or", "our",
        "should", "so", "such", "than", "that", "the", "their", "them", "then",
        "there", "these", "they", "this", "to", "was", "we", "were", "what",
        "when", "where", "which", "who", "why", "will", "with", "would",
    }
)


def slugify(text: str) -> str:
    """Create a deterministic filesystem-safe lowercase slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return cleaned[:64] or "untitled"


def _utc_date() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


class WikiService:
    """Manages Karpathy-style LLM Wiki compilation, raw source ingestion, indexing, logging, and linting."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        renderer: RenderingService,
    ) -> None:
        self.repo = repo
        self.graph = graph
        self.renderer = renderer

    def docs_root(self) -> Path:
        cfg = self.repo.load_config()
        resolved = self.repo.resolve_project_path(cfg.docs_dir)
        return resolved if resolved is not None else (self.repo.project_root / "docs").resolve()

    def raw_dir(self) -> Path:
        return self.docs_root() / "raw"

    def wiki_dir(self) -> Path:
        return self.docs_root() / "wiki"

    def index_path(self) -> Path:
        return self.docs_root() / "index.md"

    def log_path(self) -> Path:
        return self.docs_root() / "log.md"

    def agents_md_path(self) -> Path:
        return self.repo.project_root / "AGENTS.md"

    def agents_skills_outdated(self) -> bool:
        """Tell whether a managed AGENTS.md lists other skills than the installed ones."""
        path = self.agents_md_path()
        if not self.repo.load_config().manage_agents_md or not path.is_file():
            return False
        return "\n".join(self.renderer.skills_section()) not in path.read_text(encoding="utf-8")

    def compile_agents_md(self, *, _stage: Path | None = None) -> dict[str, Any]:
        """Generate repository root `AGENTS.md` deterministically from `.spec/` IR."""
        rendered = self.renderer.render(view="agents", fmt="markdown")
        target = self.agents_md_path()
        self._write_page((_stage / "AGENTS.md") if _stage else target, rendered)
        return {
            "path": self.repo.relative_posix(target),
            "bytes": len(rendered.encode("utf-8")),
        }

    def ensure_structure(self) -> None:
        """Create the canonical three-layer LLM Wiki directory layout."""
        (self.raw_dir() / "assets").mkdir(parents=True, exist_ok=True)
        for cat in WIKI_CATEGORIES:
            (self.wiki_dir() / cat).mkdir(parents=True, exist_ok=True)

    @staticmethod
    def category_for_node(node: SpecNode) -> str:
        if node.kind == NodeKind.decision:
            return "comparisons"
        if node.kind in _CONCEPT_KINDS:
            return "concepts"
        return "entities"

    @classmethod
    def filename_for_node(cls, node: SpecNode) -> str:
        return f"{node.id.lower()}-{slugify(node.title)}.md"

    def _node_page_rel_from_wiki(self, node: SpecNode) -> str:
        return f"{self.category_for_node(node)}/{self.filename_for_node(node)}"

    def append_log(self, action: str, title: str, details: list[str] | None = None) -> None:
        """Append a chronological grep-friendly entry to `docs/log.md`."""
        self.docs_root().mkdir(parents=True, exist_ok=True)
        log_file = self.log_path()
        if not log_file.is_file():
            header = (
                "# GroundControl Wiki Log\n\n"
                "> Append-only chronological audit trail (`## [YYYY-MM-DD] action | Title`).\n\n"
            )
            log_file.write_text(header, encoding="utf-8")
        lines = [f"## [{_utc_date()}] {action} | {title}"]
        for item in details or []:
            lines.append(f"- {item}")
        lines.append("")
        with log_file.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")

    def read_log(self, *, limit: int = 50) -> list[dict[str, Any]]:
        """Parse chronological entries from `docs/log.md` (newest first)."""
        log_file = self.log_path()
        if not log_file.is_file():
            return []
        entries: list[dict[str, Any]] = []
        current: dict[str, Any] | None = None
        for line in log_file.read_text(encoding="utf-8", errors="replace").splitlines():
            match = _LOG_HEADER_RE.match(line.strip())
            if match:
                if current is not None:
                    entries.append(current)
                current = {
                    "date": match.group(1),
                    "action": match.group(2),
                    "title": match.group(3),
                    "details": [],
                }
            elif current is not None and line.strip().startswith("- "):
                current["details"].append(line.strip()[2:])
        if current is not None:
            entries.append(current)
        entries.reverse()
        return entries[:limit]

    def _one_line_summary(self, md_path: Path) -> tuple[str, str]:
        """Extract title and a concise one-line summary from YAML frontmatter or body."""
        text = md_path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        idx = 0
        fm_summary = ""
        if lines and lines[0].strip() == "---":
            idx = 1
            while idx < len(lines) and lines[idx].strip() != "---":
                if lines[idx].startswith("summary:"):
                    fm_summary = lines[idx].split(":", 1)[1].strip()
                idx += 1
            idx += 1
        title = md_path.stem.replace("-", " ").title()
        summary = fm_summary
        for line in lines[idx:]:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("# "):
                title = stripped[2:].strip()
                continue
            if summary or stripped.startswith((">", "#", "---", "|", "```", "- **", "[Back to")):
                continue
            cleaned_line = re.sub(r"\s+", " ", stripped.lstrip("-* "))
            if len(cleaned_line) <= 140:
                summary = cleaned_line
            else:
                cut = cleaned_line[:140].rsplit(" ", 1)[0].rstrip(" ,;:-")
                summary = f"{cut or cleaned_line[:140]}…"
            break
        return title, summary or "Compiled wiki page."

    def rebuild_index_md(self, *, _stage: Path | None = None) -> dict[str, Any]:
        """Compile `docs/index.md` as a compact content-oriented routing table for LLMs and humans."""
        self.ensure_structure()
        cfg = self.repo.load_config()
        snap = self.repo.compute_snapshot()
        lines = [
            f"# {cfg.project_name} — LLM Wiki Index",
            "",
            f"> Content-oriented knowledge catalog compiled from GroundControl IR | Snapshot: `{snap}`",
            "> Start here when querying repository knowledge; raw immutable sources live in `raw/`, chronological history in [log.md](log.md).",
            "",
        ]
        counts: dict[str, int] = {}
        section_titles = {
            "overviews": "Overviews",
            "entities": "Entities (Domains, Specs, Contracts, Models)",
            "concepts": "Concepts (Invariants, Constraints, Theorems)",
            "comparisons": "Comparisons & Decisions",
            "summaries": "Raw Source Summaries",
        }
        for cat in WIKI_CATEGORIES:
            folder = (_stage if _stage and cat != "summaries" else self.wiki_dir()) / cat
            pages = sorted(folder.glob("*.md"))
            counts[cat] = len(pages)
            lines.append(f"## {section_titles[cat]} ({len(pages)})")
            lines.append("")
            if not pages:
                lines.append("_No pages in this category yet._")
                lines.append("")
                continue
            for page in pages:
                title, summary = self._one_line_summary(page)
                rel = f"wiki/{cat}/{page.name}"
                lines.append(f"- [{title}]({rel}) — {summary}")
            lines.append("")

        raw_files = sorted(
            p for p in self.raw_dir().iterdir() if p.is_file() and not p.name.startswith(".")
        )
        counts["raw"] = len(raw_files)
        lines.append(f"## Raw Sources — Immutable ({len(raw_files)})")
        lines.append("")
        if not raw_files:
            lines.append("_No raw sources ingested yet. Use `spec wiki ingest <file>` to add immutable sources._")
        else:
            for rf in raw_files:
                lines.append(f"- [{rf.name}](raw/{rf.name}) _(immutable raw source)_")
        lines.append("")

        self._write_page((_stage / "index.md") if _stage else self.index_path(), "\n".join(lines))
        return {"index_path": self.repo.relative_posix(self.index_path()), "counts": counts}

    @staticmethod
    def _write_page(path: Path, text: str) -> None:
        try:
            path.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise OSError(f"Cannot write wiki page {path.name}: {exc}") from exc

    def _stage_pages(self, stage: Path, snap: str) -> dict[str, set[str]]:
        nodes = self.repo.list_nodes()
        node_map = {n.id: n for n in nodes}
        edges = self.repo.list_edges()
        bindings = self.repo.list_bindings()

        # Keep raw material and ingested summaries outside the publication set.
        expected_files: dict[str, set[str]] = {
            "overviews": set(),
            "entities": set(),
            "concepts": set(),
            "comparisons": set(),
        }

        for cat in expected_files:
            (stage / cat).mkdir()

        # 1. Compile Overviews with cross-links to index and node pages
        for slug, view_name, _title, desc in OVERVIEW_VIEWS:
            fname = f"{slug}.md"
            expected_files["overviews"].add(fname)
            body = self.renderer.render(view=view_name, fmt="markdown")
            frontmatter = (
                "---\n"
                f"id: overview:{slug}\n"
                "category: overviews\n"
                f"snapshot: {snap}\n"
                f"summary: {desc}\n"
                "---\n\n"
                "[Back to Wiki Index](../../index.md)\n\n"
            )
            self._write_page(stage / "overviews" / fname, frontmatter + body)

        # 2. Compile each IR node into entities/, concepts/, or comparisons/ with bi-directional links
        for node in nodes:
            cat = self.category_for_node(node)
            fname = self.filename_for_node(node)
            expected_files[cat].add(fname)
            pol = self.graph.resolve_effective_policy(node.id)
            outgoing = [e for e in edges if e.source == node.id]
            incoming = [e for e in edges if e.target == node.id]
            node_bindings = [b for b in bindings if b.spec_id == node.id]
            intent = str(node.payload.get("intent") or node.payload.get("rationale") or node.title)

            page_lines = [
                "---",
                f"id: {node.id}",
                f"kind: {node.kind.value}",
                f"category: {cat}",
                f"scope: {node.scope or 'global'}",
                f"revision: {node.revision}",
                f"status: {node.status.value}",
                f"effective_policy: {pol.effective.value}",
                f"policy_source: {pol.source}",
                f"snapshot: {snap}",
                "---",
                "",
                f"# {node.id} — {node.title}",
                "",
                intent,
                "",
                f"- **Kind:** `{node.kind.value}` | **Status:** `{node.status.value}` | **Revision:** `{node.revision}`",
                f"- **Scope:** `{node.scope or '-'}` | **Effective Policy:** `{pol.effective.value}` (from `{pol.source}`)",
                "",
            ]

            if node.payload.get("spec_schema") == "sdd-v1":
                page_lines.append("## Purpose")
                page_lines.append("")
                page_lines.append(str(node.payload.get("intent", "")))
                page_lines.append("")

                for clause_key in ("property", "domain", "rule", "rationale", "context", "decision"):
                    val = node.payload.get(clause_key)
                    if val:
                        page_lines.append(f"- **{clause_key.replace('_', ' ').title()}:** {val}")
                for list_key in (
                    "inputs",
                    "outputs",
                    "preconditions",
                    "postconditions",
                    "errors",
                    "constraints",
                    "acceptance_criteria",
                    "consequences",
                    "alternatives",
                ):
                    items = node.payload.get(list_key)
                    if items:
                        page_lines.append("")
                        page_lines.append(f"## {list_key.replace('_', ' ').title()}")
                        page_lines.append("")
                        for item in items:
                            page_lines.append(f"- {item}")

                reqs = node.payload.get("requirements") or []
                if reqs:
                    page_lines.append("")
                    page_lines.append("## Requirements")
                    page_lines.append("")
                    for req in reqs:
                        page_lines.append(
                            f"### Requirement: {req['id']} (`{req.get('pattern', 'ubiquitous')}`)"
                        )
                        page_lines.append("")
                        page_lines.append(str(req["statement"]))
                        page_lines.append("")

                scens = node.payload.get("scenarios") or []
                if scens:
                    page_lines.append("## Scenarios")
                    page_lines.append("")
                    for sc in scens:
                        page_lines.append(f"#### Scenario: {sc['name']}")
                        page_lines.append(f"- **GIVEN** {sc['given']}")
                        page_lines.append(f"- **WHEN** {sc['when']}")
                        page_lines.append(f"- **THEN** {sc['then']}")
                        for extra in sc.get("and_also") or []:
                            page_lines.append(f"- **AND** {extra}")
                        page_lines.append("")

                for tail_key in ("assumptions", "out_of_scope"):
                    items = node.payload.get(tail_key)
                    if items:
                        page_lines.append(f"## {tail_key.replace('_', ' ').title()}")
                        page_lines.append("")
                        for item in items:
                            page_lines.append(f"- {item}")
                        page_lines.append("")
            elif node.payload:
                page_lines.append("## Details")
                page_lines.append("")
                for k, v in node.payload.items():
                    if k in ("intent", "rationale") and str(v) == intent:
                        continue
                    label = k.replace("_", " ").title()
                    if isinstance(v, list):
                        page_lines.append(f"### {label}")
                        page_lines.append("")
                        for item in v:
                            page_lines.append(f"- {item}")
                        page_lines.append("")
                    else:
                        page_lines.append(f"- **{label}:** {v}")
                page_lines.append("")

            if node_bindings:
                page_lines.append("## Code Bindings")
                page_lines.append("")
                for b in node_bindings:
                    page_lines.append(
                        f"- `{b.id}` → `{b.qualified_name}` in `{b.path}` (`{b.status.value}`)"
                    )
                page_lines.append("")

            if outgoing:
                page_lines.append("## Outgoing Relations")
                page_lines.append("")
                for e in outgoing:
                    target_node = node_map.get(e.target)
                    if target_node is not None:
                        rel_link = f"../{self._node_page_rel_from_wiki(target_node)}"
                        page_lines.append(
                            f"- `{e.type.value}` → [{target_node.id} — {target_node.title}]({rel_link})"
                            + (f" ({e.reason})" if e.reason else "")
                        )
                page_lines.append("")

            if incoming:
                page_lines.append("## Backlinks (Referenced By)")
                page_lines.append("")
                for e in incoming:
                    src_node = node_map.get(e.source)
                    if src_node is not None:
                        rel_link = f"../{self._node_page_rel_from_wiki(src_node)}"
                        page_lines.append(
                            f"- [{src_node.id} — {src_node.title}]({rel_link}) (`{e.type.value}`)"
                        )
                page_lines.append("")

            page_lines.append("---")
            page_lines.append("Navigation: [Wiki Index](../../index.md) | [Project Overview](../overviews/project-overview.md)")
            page_lines.append("")
            self._write_page(stage / cat / fname, "\n".join(page_lines))

        return expected_files

    def _publish_pages(self, stage: Path, expected: dict[str, set[str]], agents: bool) -> int:
        """Replace staged pages atomically per file and undo earlier changes on failure."""
        updates: dict[Path, Path | None] = {}
        for category, names in expected.items():
            folder = self.wiki_dir() / category
            for name in sorted(names):
                updates[folder / name] = stage / category / name
            for old in folder.glob("*.md"):
                if old.name not in names:
                    updates[old] = None
        if agents:
            updates[self.agents_md_path()] = stage / "AGENTS.md"
        updates[self.index_path()] = stage / "index.md"
        published: dict[Path, Path | None] = {}
        for target, source in updates.items():
            try:
                backup = stage / f"previous-{len(published)}" if target.exists() else None
                if backup:
                    shutil.copy2(target, backup)
                if source is None:
                    target.unlink()
                else:
                    source.replace(target)
                published[target] = backup
            except OSError as exc:
                for page, previous in reversed(published.items()):
                    if previous is None:
                        page.unlink(missing_ok=True)
                    else:
                        previous.replace(page)
                raise OSError(f"Cannot publish wiki page {target.name}: {exc}") from exc
        return sum(source is None for source in updates.values())

    def record_compile_failure(self, snapshot: str, phase: str, cause: Exception) -> None:
        """Append failure evidence independently of subsequent compile attempts."""
        details = [f"Phase: {phase}", f"Cause: {type(cause).__name__}: {' '.join(str(cause).splitlines())}"]
        try:
            self.append_log("compile_failed", f"Failed LLM Wiki compile for snapshot {snapshot}", details)
        except OSError as log_error:
            cause.add_note(f"Could not record wiki compile failure: {log_error}")

    def compile_wiki(
        self, *, log_event: bool = True, include_agents_md: bool = True
    ) -> dict[str, Any]:
        """Compile all IR nodes, synthesized views, `docs/index.md`, and optionally root `AGENTS.md`."""
        snap = self.repo.compute_snapshot()
        phase = "prepare"
        try:
            self.ensure_structure()
            with tempfile.TemporaryDirectory(dir=self.docs_root(), prefix=".wiki-") as directory:
                stage = Path(directory)
                phase = "stage_pages"
                expected = self._stage_pages(stage, snap)
                phase = "index"
                idx_info = self.rebuild_index_md(_stage=stage)
                phase = "agents"
                agents_info = self.compile_agents_md(_stage=stage) if include_agents_md else None
                phase = "publish"
                pruned = self._publish_pages(stage, expected, include_agents_md)
        except Exception as exc:
            self.record_compile_failure(snap, phase, exc)
            raise
        if log_event:
            details = [
                f"Overviews: {idx_info['counts']['overviews']}, Entities: {idx_info['counts']['entities']}, "
                f"Concepts: {idx_info['counts']['concepts']}, Comparisons: {idx_info['counts']['comparisons']}",
                f"Summaries preserved: {idx_info['counts']['summaries']}, Pruned stale pages: {pruned}",
            ]
            if agents_info is not None:
                details.append(f"Generated {agents_info['path']} ({agents_info['bytes']} bytes)")
            self.append_log(
                "compile",
                f"Compiled LLM Wiki for snapshot {snap}",
                details,
            )
        return {
            "snapshot": snap,
            "index_path": idx_info["index_path"],
            "agents_md": agents_info,
            "counts": idx_info["counts"],
            "pruned": pruned,
        }

    def ingest_raw(
        self,
        source_path: Path,
        *,
        title: str = "",
        summary: str = "",
        related_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Ingest a raw document immutably into `docs/raw/` and create its bridge summary in `docs/wiki/summaries/`."""
        src = source_path.resolve()
        if not src.is_file():
            raise ValueError(f"Source file not found: {source_path}")
        self.ensure_structure()
        effective_title = title.strip() or src.stem.replace("-", " ").replace("_", " ").title()
        date_prefix = _utc_date()
        base_slug = f"{date_prefix}-{slugify(effective_title)}"
        raw_dest = self.raw_dir() / f"{base_slug}{src.suffix or '.md'}"
        if raw_dest.exists():
            raise ValueError(
                f"Raw source '{raw_dest.name}' already exists; Layer 1 (`raw/`) is immutable."
            )
        shutil.copy2(src, raw_dest)

        # Generate bridge summary in Layer 2 (`wiki/summaries/`)
        raw_excerpt = ""
        if src.suffix.lower() in (".md", ".txt", ".rst"):
            raw_text = raw_dest.read_text(encoding="utf-8", errors="replace").strip()
            raw_excerpt = raw_text[:600]
        effective_summary = summary.strip() or (
            raw_excerpt.splitlines()[0].lstrip("# ").strip()
            if raw_excerpt
            else f"Summary of raw source {raw_dest.name}."
        )
        summary_file = self.wiki_dir() / "summaries" / f"{base_slug}.md"
        node_map = {n.id: n for n in self.repo.list_nodes()}
        lines = [
            "---",
            f"id: summary:{base_slug}",
            "category: summaries",
            f"raw_source: ../../raw/{raw_dest.name}",
            f"ingested_at: {date_prefix}",
            "---",
            "",
            f"# Summary — {effective_title}",
            "",
            effective_summary,
            "",
            f"- **Immutable Raw Source:** [{raw_dest.name}](../../raw/{raw_dest.name})",
            "",
        ]
        if related_ids:
            lines.append("## Related Wiki Pages")
            lines.append("")
            for rid in related_ids:
                node = node_map.get(rid)
                if node is not None:
                    lines.append(
                        f"- [{node.id} — {node.title}](../{self._node_page_rel_from_wiki(node)})"
                    )
            lines.append("")
        if raw_excerpt:
            lines.extend(["## Source Excerpt", "", "```text", raw_excerpt, "```", ""])
        lines.extend(["---", "Navigation: [Wiki Index](../../index.md)", ""])
        summary_file.write_text("\n".join(lines), encoding="utf-8", newline="\n")

        self.rebuild_index_md()
        self.append_log(
            "ingest",
            effective_title,
            [
                f"Raw source: raw/{raw_dest.name}",
                f"Summary page: wiki/summaries/{summary_file.name}",
                f"Linked specs: {', '.join(related_ids or []) or 'none'}",
            ],
        )
        return {
            "title": effective_title,
            "raw_path": self.repo.relative_posix(raw_dest),
            "summary_path": self.repo.relative_posix(summary_file),
            "related_ids": related_ids or [],
        }

    def stale_pages_count(self) -> int:
        """Return count of compiled wiki pages whose declared snapshot differs from current workspace snapshot."""
        if not self.wiki_dir().is_dir():
            return 0
        current_snap = self.repo.compute_snapshot()
        stale = 0
        for page in self.wiki_dir().rglob("*.md"):
            content = page.read_text(encoding="utf-8", errors="replace")
            match = re.search(r"^snapshot:\s*(\S+)$", content, re.MULTILINE)
            if match and match.group(1) != current_snap:
                stale += 1
        return stale

    def lint_wiki(self, *, log_event: bool = True) -> dict[str, Any]:
        """Health-check the LLM Wiki for broken links, orphans, unindexed pages, missing raw summaries, staleness, and contradictions."""
        self.ensure_structure()
        docs_root = self.docs_root()
        wiki_pages = sorted(self.wiki_dir().rglob("*.md"))
        index_text = self.index_path().read_text(encoding="utf-8") if self.index_path().is_file() else ""
        current_snap = self.repo.compute_snapshot()

        broken_links: list[dict[str, str]] = []
        inbound_counts: dict[Path, int] = {p.resolve(): 0 for p in wiki_pages}
        unindexed_pages: list[str] = []
        stale_pages: list[str] = []

        # Scan links in index.md and all wiki pages
        scan_files = [p for p in [self.index_path(), *wiki_pages] if p.is_file()]
        for page in scan_files:
            content = page.read_text(encoding="utf-8", errors="replace")
            scannable = _FENCED_CODE_RE.sub("", content)
            for target_raw in _LINK_RE.findall(scannable):
                if target_raw.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                resolved_target = (page.parent / target_raw).resolve()
                if not resolved_target.exists():
                    broken_links.append(
                        {
                            "source": self.repo.relative_posix(page),
                            "target": target_raw,
                        }
                    )
                elif resolved_target in inbound_counts and page != self.index_path():
                    inbound_counts[resolved_target] += 1

            # Check snapshot freshness on wiki pages that declare a snapshot
            if page != self.index_path():
                snap_match = re.search(r"^snapshot:\s*(\S+)$", content, re.MULTILINE)
                if snap_match and snap_match.group(1) != current_snap:
                    stale_pages.append(self.repo.relative_posix(page))

        for page in wiki_pages:
            rel_from_docs = page.relative_to(docs_root).as_posix()
            if rel_from_docs not in index_text:
                unindexed_pages.append(self.repo.relative_posix(page))

        # Orphan pages: wiki pages with zero inbound links from other wiki pages (excluding overviews)
        orphan_pages = [
            self.repo.relative_posix(p)
            for p, count in sorted(inbound_counts.items())
            if count == 0 and p.parent.name not in ("overviews", "summaries")
        ]

        # Raw sources without a matching summary in `wiki/summaries/`
        missing_raw_summaries: list[str] = []
        for rf in sorted(p for p in self.raw_dir().iterdir() if p.is_file() and not p.name.startswith(".")):
            expected_summary = self.wiki_dir() / "summaries" / f"{rf.stem}.md"
            if not expected_summary.is_file():
                missing_raw_summaries.append(self.repo.relative_posix(rf))

        # Contradictions recorded in the Knowledge Graph
        contradictions = [
            {"edge_id": e.id, "source": e.source, "target": e.target, "reason": e.reason}
            for e in self.repo.list_edges()
            if e.type == EdgeType.contradicts
        ]

        issues_count = (
            len(broken_links)
            + len(unindexed_pages)
            + len(missing_raw_summaries)
            + len(stale_pages)
            + len(contradictions)
        )
        result = {
            "ok": issues_count == 0,
            "issues_count": issues_count,
            "total_wiki_pages": len(wiki_pages),
            "broken_links": broken_links,
            "orphan_pages": orphan_pages,
            "unindexed_pages": unindexed_pages,
            "missing_raw_summaries": missing_raw_summaries,
            "stale_pages": stale_pages,
            "contradictions": contradictions,
        }
        if log_event:
            self.append_log(
                "lint",
                f"Wiki lint {'PASSED' if result['ok'] else f'FOUND {issues_count} ISSUE(S)'}",
                [
                    f"Pages checked: {len(wiki_pages)}, Broken links: {len(broken_links)}, "
                    f"Stale: {len(stale_pages)}, Unindexed: {len(unindexed_pages)}, "
                    f"Orphans (advisory): {len(orphan_pages)}, Contradictions: {len(contradictions)}",
                ],
            )
        return result

    def list_pages(self) -> dict[str, list[dict[str, str]]]:
        """List all LLM Wiki pages grouped by Karpathy layer/category for UI and CLI."""
        groups: dict[str, list[dict[str, str]]] = {
            "navigation": [],
            **{cat: [] for cat in WIKI_CATEGORIES},
            "raw": [],
        }
        for nav_file, label in ((self.index_path(), "Wiki Index"), (self.log_path(), "Chronological Log")):
            if nav_file.is_file():
                groups["navigation"].append(
                    {
                        "rel_path": nav_file.relative_to(self.docs_root()).as_posix(),
                        "title": label,
                        "summary": "Master routing catalog" if nav_file.name == "index.md" else "Append-only operation trail",
                    }
                )
        if self.agents_md_path().is_file():
            groups["navigation"].append(
                {
                    "rel_path": "AGENTS.md",
                    "title": "Agent Protocol (AGENTS.md)",
                    "summary": "Generated root agent bootstrap protocol",
                }
            )
        for cat in WIKI_CATEGORIES:
            folder = self.wiki_dir() / cat
            if not folder.is_dir():
                continue
            for page in sorted(folder.glob("*.md")):
                title, summary = self._one_line_summary(page)
                groups[cat].append(
                    {
                        "rel_path": page.relative_to(self.docs_root()).as_posix(),
                        "title": title,
                        "summary": summary,
                    }
                )
        if self.raw_dir().is_dir():
            for rf in sorted(p for p in self.raw_dir().iterdir() if p.is_file() and not p.name.startswith(".")):
                groups["raw"].append(
                    {
                        "rel_path": rf.relative_to(self.docs_root()).as_posix(),
                        "title": rf.name,
                        "summary": "Immutable raw source",
                    }
                )
        return groups

    def rank_index_matches(self, question: str, *, limit: int = 10) -> list[str]:
        """Rank `docs/index.md` routing lines via stopword-filtered IDF + title boost (T001)."""
        index_res = self.read_page("index.md")
        if not index_res["ok"]:
            return []
        raw_q = [w.lower() for w in _TOKEN_RE.findall(question)]
        q_terms = [w for w in raw_q if len(w) >= 2 and w not in _INDEX_STOPWORDS]
        if not q_terms:
            q_terms = [w for w in raw_q if w]
        if not q_terms:
            return []

        entries: list[tuple[str, set[str], set[str]]] = []
        df: dict[str, int] = {}
        for line in index_res["content"].splitlines():
            if not line.startswith("- ["):
                continue
            title_part = line.split("](", 1)[0][3:] if "](" in line else line
            title_toks = {
                w.lower()
                for w in _TOKEN_RE.findall(title_part)
                if len(w) >= 2 and w.lower() not in _INDEX_STOPWORDS
            }
            all_toks = {
                w.lower()
                for w in _TOKEN_RE.findall(line)
                if len(w) >= 2 and w.lower() not in _INDEX_STOPWORDS
            }
            for tok in all_toks:
                df[tok] = df.get(tok, 0) + 1
            entries.append((line, title_toks, all_toks))

        n_docs = len(entries)
        scored: list[tuple[float, str]] = []
        for line, title_toks, all_toks in entries:
            score = 0.0
            for qtok in q_terms:
                # Match exact token or simple morphological stem prefix (len >= 4)
                in_title = qtok in title_toks or (
                    len(qtok) >= 4 and any(t.startswith(qtok[:4]) or qtok.startswith(t[:4]) for t in title_toks if len(t) >= 4)
                )
                in_line = in_title or qtok in all_toks or (
                    len(qtok) >= 4 and any(t.startswith(qtok[:4]) or qtok.startswith(t[:4]) for t in all_toks if len(t) >= 4)
                )
                if in_line:
                    idf = math.log((n_docs + 1) / (df.get(qtok, 1) + 1)) + 1.0
                    score += idf * (2.5 if in_title else 1.0)
            if score > 0.0:
                scored.append((score, line))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [line for _, line in scored[:limit]]

    def read_page_progressive(
        self,
        page_or_id: str,
        *,
        level: str = "full",
        max_tokens: int = 2000,
    ) -> dict[str, Any]:
        """Read a wiki page (by relative path or IR node ID) with L0/L1/L2 progressive disclosure."""
        if level not in ("summary", "outline", "full"):
            raise ValueError(f"Invalid level '{level}'. Expected summary|outline|full.")
        target = page_or_id.strip()
        node = self.repo.get_node(target)
        if node is not None:
            rel_path = f"wiki/{self._node_page_rel_from_wiki(node)}"
        else:
            rel_path = target
        res = self.read_page(rel_path)
        if not res["ok"]:
            return res

        full_text = str(res["content"])
        lines = full_text.splitlines()
        if level == "summary":
            out_lines: list[str] = []
            in_fm = False
            saw_heading = False
            saw_body = False
            for idx, line in enumerate(lines):
                if idx == 0 and line.strip() == "---":
                    in_fm = True
                    out_lines.append(line)
                    continue
                if in_fm:
                    out_lines.append(line)
                    if line.strip() == "---":
                        in_fm = False
                    continue
                if line.startswith("# "):
                    saw_heading = True
                    out_lines.append(line)
                elif saw_heading and line.strip():
                    out_lines.append(line)
                    saw_body = True
                    break
            rendered = "\n".join(out_lines) if saw_body else "\n".join(lines[:12])
        elif level == "outline":
            out_lines = []
            in_fm = False
            for idx, line in enumerate(lines):
                if idx == 0 and line.strip() == "---":
                    in_fm = True
                    out_lines.append(line)
                    continue
                if in_fm:
                    out_lines.append(line)
                    if line.strip() == "---":
                        in_fm = False
                    continue
                stripped = line.strip()
                if (
                    stripped.startswith(("# ", "## ", "### ", "- **"))
                    or "](.." in stripped
                    or "→" in stripped
                ):
                    out_lines.append(line)
            rendered = "\n".join(out_lines)
        else:
            rendered = full_text

        char_budget = max(40, max_tokens * 4)
        truncated = len(rendered) > char_budget
        if truncated:
            rendered = rendered[:char_budget].rstrip() + "\n..."
        return {
            "ok": True,
            "rel_path": res["rel_path"],
            "level": level,
            "max_tokens": max_tokens,
            "estimated_tokens": max(1, len(rendered) // 4),
            "truncated": truncated,
            "content": rendered,
        }

    def read_page(self, rel_path: str) -> dict[str, Any]:
        """Safely read a Markdown/text file strictly inside `docs/` (or generated root `AGENTS.md`)."""
        normalized = rel_path.replace("\\", "/").lstrip("/")
        if normalized == "AGENTS.md":
            agents_file = self.agents_md_path()
            if not agents_file.is_file():
                return {"ok": False, "error": "AGENTS.md not generated yet."}
            return {
                "ok": True,
                "rel_path": "AGENTS.md",
                "content": agents_file.read_text(encoding="utf-8", errors="replace"),
            }
        docs_root = self.docs_root()
        target = (docs_root / normalized).resolve()
        try:
            target.relative_to(docs_root)
        except ValueError:
            return {"ok": False, "error": "Path outside authorized docs directory."}
        if not target.is_file():
            return {"ok": False, "error": f"Wiki page not found: {normalized}"}
        return {
            "ok": True,
            "rel_path": target.relative_to(docs_root).as_posix(),
            "content": target.read_text(encoding="utf-8", errors="replace"),
        }

    def rewrite_links_for_ui(self, rel_path: str, content: str) -> str:
        """Rewrite relative Markdown links to `/docs?page=...` and strip dangerous raw HTML tags."""
        docs_root = self.docs_root()
        normalized = rel_path.replace("\\", "/").lstrip("/")
        page_dir = (docs_root / normalized).resolve().parent

        def _rewrite_segment(segment: str) -> str:
            cleaned = _DANGEROUS_HTML_RE.sub("", segment)

            def _replace_link(match: re.Match[str]) -> str:
                prefix, target_raw, fragment, suffix = match.groups()
                stripped = target_raw.strip()
                if stripped.startswith(
                    ("http://", "https://", "mailto:", "file://", "/", "#")
                ) or stripped.lower().startswith("javascript:"):
                    return match.group(0)
                resolved = (page_dir / stripped).resolve()
                try:
                    rel_target = resolved.relative_to(docs_root).as_posix()
                except ValueError:
                    return match.group(0)
                encoded = quote(rel_target, safe="/")
                return f"{prefix}/docs?page={encoded}{fragment or ''}{suffix}"

            return _MD_LINK_FULL_RE.sub(_replace_link, cleaned)

        # Preserve fenced code blocks untouched while rewriting prose segments
        parts: list[str] = []
        last_idx = 0
        for m in _FENCED_CODE_RE.finditer(content):
            parts.append(_rewrite_segment(content[last_idx : m.start()]))
            parts.append(m.group(0))
            last_idx = m.end()
        parts.append(_rewrite_segment(content[last_idx:]))
        return "".join(parts)
