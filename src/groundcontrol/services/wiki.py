"""Karpathy LLM Wiki hierarchical documentation compiler, ingester, log, and linter.

Implements the three-layer LLM Wiki architecture:
- Layer 1 (`docs/raw/`): Immutable raw sources (agents read, never overwrite).
- Layer 2 (`docs/wiki/`): Interconnected compiled Markdown encyclopedia split into
  `overviews/`, `entities/`, `concepts/`, `comparisons/`, and `summaries/`, with the
  `guides/` that agents write chapter by chapter.
- Navigation & audit files: `docs/index.md` with one chapter index per category in
  `docs/index/`, and `docs/log.md` (append-only chronological trail with grep-friendly headers).
"""

from __future__ import annotations

import re
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from groundcontrol.config.activity import EventType
from groundcontrol.ir.models import EdgeType, NodeKind, SpecNode
from groundcontrol.services.activity import ActivityService
from groundcontrol.services.activity_events import Event
from groundcontrol.services.graph import GraphService
from groundcontrol.services.renderer import RenderingService
from groundcontrol.services.todo_export import TODO_FILE, TodoExportService
from groundcontrol.services.wiki_chapters import outdated_chapters
from groundcontrol.services.wiki_index import WikiIndex
from groundcontrol.services.wiki_layout import GENERATED_CATEGORIES, WIKI_CATEGORIES, WikiLayout
from groundcontrol.services.wiki_pages import NodePageRenderer, render_guide
from groundcontrol.services.wiki_reading import read_chapter, read_level, read_lines
from groundcontrol.services.wiki_sections import add_chapter_list, slugify
from groundcontrol.storage.repository import SpecRepository

OVERVIEW_VIEWS = (
    ("project-overview", "overview", "Project Overview", "High-level project summary and metrics."),
    ("architecture", "architecture", "Architecture Overview", "Domains, modules, components, and architectural decisions."),
    ("traceability", "traceability", "Traceability Matrix", "End-to-end links from specifications to code bindings and formal artifacts."),
    ("governance", "governance", "Governance & Approvals", "Protected specifications, inherited policies, and HITL approval history."),
    ("verification", "verification", "Verification Status", "Latest verification run checks, diagnostics, and test results."),
    ("workflows", "workflows", "Workflow Processes", "Configurable agent workflows, state transitions, and approval gates."),
    ("agent-suggestions", "agent_suggestions", "Agent DX Notes & Suggestions", "Firsthand AI-agent friction notes and improvement proposals."),
)
_CONCEPT_KINDS = {NodeKind.concept, NodeKind.invariant, NodeKind.constraint, NodeKind.theorem}
_FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)")
_MD_LINK_FULL_RE = re.compile(r"(\[[^\]]+\]\()([^)#]+)(#[^)]+)?(\))")
_DANGEROUS_HTML_RE = re.compile(
    r"<\s*/?\s*(script|iframe|object|embed|style)\b[^>]*>", re.IGNORECASE
)
_LOG_HEADER_RE = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\]\s+(\w+)\s+\|\s+(.+)$")


def _utc_date() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


class WikiService(WikiLayout):
    """Manages Karpathy-style LLM Wiki compilation, raw source ingestion, indexing, logging, and linting."""

    def __init__(
        self,
        repo: SpecRepository,
        graph: GraphService,
        renderer: RenderingService,
        activity: ActivityService,
        todo_file: TodoExportService,
    ) -> None:
        super().__init__(repo)
        self.graph = graph
        self.renderer = renderer
        self.activity = activity
        self.todo_file = todo_file
        self.index = WikiIndex(self)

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

    def page_of_node(self, node: SpecNode) -> str:
        """Return the page of a node, relative to `docs/wiki/`."""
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
        self.activity.add(Event(EventType.docs, "", title, action.replace("_", " ")))

    def read_log(self, *, limit: int | None = 50) -> list[dict[str, Any]]:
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

    def rebuild_index_md(
        self, *, snapshot: str | None = None, _stage: Path | None = None
    ) -> dict[str, Any]:
        """Write `docs/index.md` and the chapter index of each category.

        Only a compile passes a snapshot: other changes keep the one of the last compile.
        """
        self.ensure_structure()
        files, counts = self.index.render(
            self.repo.load_config().project_name,
            snapshot or self.index.snapshot(),
            stage=_stage,
            reviews=outdated_chapters(self.repo),
        )
        root = _stage or self.docs_root()
        (root / "index").mkdir(exist_ok=True)
        for name, text in files.items():
            self._write_page(root / name, text)
        return {"index_path": self.repo.relative_posix(self.index_path()), "counts": counts}

    @staticmethod
    def _write_page(path: Path, text: str) -> None:
        try:
            path.write_text(text, encoding="utf-8", newline="\n")
        except OSError as exc:
            raise OSError(f"Cannot write wiki page {path.name}: {exc}") from exc

    def _overview_pages(self) -> dict[str, str]:
        pages: dict[str, str] = {}
        for slug, view_name, _title, desc in OVERVIEW_VIEWS:
            frontmatter = (
                "---\n"
                f"id: overview:{slug}\n"
                "category: overviews\n"
                f"summary: {desc}\n"
                "---\n\n"
                "[Back to Wiki Index](../../index.md)\n\n"
            )
            body = self.renderer.render(view=view_name, fmt="markdown", stamp=False)
            pages[f"overviews/{slug}.md"] = add_chapter_list(frontmatter + body, generated=True)
        return pages

    def _node_pages(self) -> dict[str, str]:
        """Render each IR node into entities/, concepts/, or comparisons/ with bi-directional links."""
        nodes = self.repo.list_nodes()
        renderer = NodePageRenderer(
            nodes, self.repo.list_edges(), self.repo.list_bindings(), page_path=self.page_of_node
        )
        policies = self.graph.effective_policies()
        return {
            self.page_of_node(node): renderer.render(
                node, category=self.category_for_node(node), policy=policies[node.id]
            )
            for node in nodes
        }

    def _guide_pages(self) -> dict[str, str]:
        return {f"guides/{guide.id}.md": render_guide(guide) for guide in self.repo.list_guides()}

    def _stage_files(self, stage: Path, pages: dict[str, str], categories: tuple[str, ...]) -> dict[str, set[str]]:
        """Write pages into the stage and return the expected file names of each category."""
        expected: dict[str, set[str]] = {category: set() for category in categories}
        for category in categories:
            (stage / category).mkdir()
        for path, text in pages.items():
            category, _, name = path.partition("/")
            expected[category].add(name)
            self._write_page(stage / path, text)
        return expected

    def _stage_pages(self, stage: Path) -> dict[str, set[str]]:
        # Raw material and ingested summaries stay outside the publication set.
        pages = {**self._overview_pages(), **self._node_pages(), **self._guide_pages()}
        return self._stage_files(stage, pages, ("guides", *GENERATED_CATEGORIES))

    def _publish_pages(self, stage: Path, expected: dict[str, set[str]], agents: bool) -> dict[str, int]:
        """Replace changed pages atomically per file and undo earlier changes on failure."""
        updates: dict[Path, Path | None] = {}
        for category, names in expected.items():
            folder = self.wiki_dir() / category
            for name in sorted(names):
                updates[folder / name] = stage / category / name
            for old in folder.glob("*.md"):
                if old.name not in names:
                    updates[old] = None
        pages = len(updates)
        if agents:
            updates[self.agents_md_path()] = stage / "AGENTS.md"
        for staged in sorted((stage / "index").glob("*.md")):
            updates[self.category_index_dir() / staged.name] = staged
        updates[self.index_path()] = stage / "index.md"
        changes = [
            (position < pages, target, source)
            for position, (target, source) in enumerate(updates.items())
            if source is None or not target.is_file() or target.read_bytes() != source.read_bytes()
        ]
        published: dict[Path, Path | None] = {}
        for _is_page, target, source in changes:
            try:
                backup = stage / f"previous-{len(published)}" if target.exists() else None
                if backup:
                    shutil.copy2(target, backup)
                if source is None:
                    target.unlink()
                else:
                    self.repo.replace_file(source, target)
                published[target] = backup
            except OSError as exc:
                for page, previous in reversed(published.items()):
                    if previous is None:
                        page.unlink(missing_ok=True)
                    else:
                        self.repo.replace_file(previous, page)
                raise OSError(f"Cannot publish wiki page {target.name}: {exc}") from exc
        pruned = sum(source is None for _, _, source in changes)
        return {"changed": sum(is_page for is_page, _, _ in changes) - pruned, "pruned": pruned}

    def publish_guides(self, guide_id: str, event: str) -> dict[str, Any]:
        """Publish the guides and the indexes without compiling the other pages."""
        self.ensure_structure()
        with tempfile.TemporaryDirectory(dir=self.docs_root(), prefix=".wiki-") as directory:
            stage = Path(directory)
            expected = self._stage_files(stage, self._guide_pages(), ("guides",))
            self.rebuild_index_md(_stage=stage)
            self._publish_pages(stage, expected, agents=False)
        self.append_log("write", event)
        page = self.wiki_dir() / "guides" / f"{guide_id}.md"
        return {"path": self.repo.relative_posix(page) if page.is_file() else None}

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
                expected = self._stage_pages(stage)
                phase = "index"
                idx_info = self.rebuild_index_md(snapshot=snap, _stage=stage)
                phase = "agents"
                agents_info = self.compile_agents_md(_stage=stage) if include_agents_md else None
                phase = "publish"
                published = self._publish_pages(stage, expected, include_agents_md)
        except Exception as exc:
            self.record_compile_failure(snap, phase, exc)
            raise
        if log_event:
            details = self.activity.take_usage()
            if any(published.values()):
                details.insert(0, f"Pages changed: {published['changed']}, Removed: {published['pruned']}")
            if details:
                self.append_log("compile", f"Compiled LLM Wiki for snapshot {snap}", details)
        return {
            "snapshot": snap,
            "index_path": idx_info["index_path"],
            "agents_md": agents_info,
            "counts": idx_info["counts"],
            **published,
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
        summary_file = self.wiki_dir() / "summaries" / f"{base_slug}.md"
        if raw_dest.exists():
            raise ValueError(
                f"Raw source '{raw_dest.name}' already exists; Layer 1 (`raw/`) is immutable."
            )
        if summary_file.exists():
            raise ValueError(f"Summary '{summary_file.name}' already exists; choose another title.")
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
                        f"- [{node.id} — {node.title}](../{self.page_of_node(node)})"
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

    def stale_pages(self, snapshot: str | None = None) -> list[str]:
        """Return the compiled pages whose text would change, and the extra ones."""
        snapshot = snapshot or self.repo.compute_snapshot()
        fresh = {**self._node_pages(), **self._guide_pages()}
        folders = {category: self.wiki_dir() / category for category in ("guides", *GENERATED_CATEGORIES)}
        overviews = {f"overviews/{slug}.md" for slug, *_ in OVERVIEW_VIEWS}
        published = {
            f"{category}/{page.name}": page
            for category, folder in folders.items()
            for page in sorted(folder.glob("*.md"))
        }
        # Reports also show runs and approvals, so only a new snapshot makes them stale.
        outdated = overviews if self.index.snapshot() != snapshot else set()
        return [
            self.repo.relative_posix(self.wiki_dir() / path)
            for path in sorted({*published, *fresh})
            if path in outdated
            or path not in overviews
            and (path not in published or published[path].read_text(encoding="utf-8") != fresh.get(path))
        ]

    def stale_pages_count(self, snapshot: str | None = None) -> int:
        """Count the stale pages, without rendering them while the last compile is still current."""
        snapshot = snapshot or self.repo.compute_snapshot()
        compiled = self.index.snapshot()
        if compiled is None or compiled == snapshot:
            return 0
        return len(self.stale_pages(snapshot))

    def lint_wiki(self, *, log_event: bool = True) -> dict[str, Any]:
        """Health-check the LLM Wiki for broken links, orphans, unindexed pages, missing raw summaries, staleness, and contradictions."""
        self.ensure_structure()
        docs_root = self.docs_root()
        wiki_pages = sorted(self.wiki_dir().rglob("*.md"))
        index_text = self.index.text()
        index_files = self.index_files()

        broken_links: list[dict[str, str]] = []
        inbound_counts: dict[Path, int] = {p.resolve(): 0 for p in wiki_pages}
        unindexed_pages: list[str] = []

        for page in [*index_files, *wiki_pages]:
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
                elif resolved_target in inbound_counts and page not in index_files:
                    inbound_counts[resolved_target] += 1

        for page in wiki_pages:
            rel_from_docs = page.relative_to(docs_root).as_posix()
            if rel_from_docs not in index_text:
                unindexed_pages.append(self.repo.relative_posix(page))

        # Orphan pages: wiki pages with zero inbound links from other wiki pages (excluding overviews)
        orphan_pages = [
            self.repo.relative_posix(p)
            for p, count in sorted(inbound_counts.items())
            if count == 0 and p.parent.name not in ("overviews", "summaries", "guides")
        ]

        # Raw sources without a matching summary in `wiki/summaries/`
        missing_raw_summaries: list[str] = []
        for rf in self.raw_sources():
            expected_summary = self.wiki_dir() / "summaries" / f"{rf.stem}.md"
            if not expected_summary.is_file():
                missing_raw_summaries.append(self.repo.relative_posix(rf))

        # Contradictions recorded in the Knowledge Graph
        contradictions = [
            {"edge_id": e.id, "source": e.source, "target": e.target, "reason": e.reason}
            for e in self.repo.list_edges()
            if e.type == EdgeType.contradicts
        ]

        stale_pages = self.stale_pages()
        wrong_ranges = self.index.wrong_ranges()

        issues_count = (
            len(broken_links)
            + len(unindexed_pages)
            + len(missing_raw_summaries)
            + len(stale_pages)
            + len(wrong_ranges)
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
            "wrong_ranges": wrong_ranges,
            "contradictions": contradictions,
        }
        if log_event:
            self._log_lint(
                f"Wiki lint {'PASSED' if result['ok'] else f'FOUND {issues_count} ISSUE(S)'}",
                f"Pages checked: {len(wiki_pages)}, Broken links: {len(broken_links)}, "
                f"Stale: {len(stale_pages)}, Unindexed: {len(unindexed_pages)}, "
                f"Wrong ranges: {len(wrong_ranges)}, Orphans (advisory): {len(orphan_pages)}, "
                f"Contradictions: {len(contradictions)}",
            )
        return result

    def _log_lint(self, title: str, details: str) -> None:
        """Log a lint only when its result differs from the last one."""
        last = next((entry["title"] for entry in self.read_log(limit=None) if entry["action"] == "lint"), "")
        if title != last:
            self.append_log("lint", title, [details])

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
        if self.todo_file.read() is not None:
            groups["navigation"].append(
                {"rel_path": TODO_FILE, "title": f"Todos ({TODO_FILE})", "summary": "Todos written on request"}
            )
        for file in self.index_files()[1:]:
            groups["navigation"].append(
                {
                    "rel_path": file.relative_to(self.docs_root()).as_posix(),
                    "title": f"{file.stem.title()} Index",
                    "summary": "Chapters with their lines and size",
                }
            )
        for cat in WIKI_CATEGORIES:
            groups[cat] = [
                {"rel_path": page.path, "title": page.title, "summary": page.summary}
                for page in self.index.pages(cat)
            ]
        groups["raw"] = [
            {
                "rel_path": source.relative_to(self.docs_root()).as_posix(),
                "title": source.name,
                "summary": "Immutable raw source",
            }
            for source in self.raw_sources()
        ]
        return groups

    def _resolve_page(self, name: str) -> str:
        """Return the path of a page given its path, IR node ID or guide name."""
        node = self.repo.get_node(name)
        if node is not None:
            return f"wiki/{self.page_of_node(node)}"
        if "/" not in name and self.repo.get_guide(name) is not None:
            return f"wiki/guides/{name}.md"
        return name

    def read_page_progressive(
        self,
        page_or_id: str,
        *,
        level: str = "full",
        max_tokens: int = 2000,
        lines: str | None = None,
    ) -> dict[str, Any]:
        """Read a page, one of its chapters (`page#chapter`) or some of its lines."""
        name, _, chapter = page_or_id.strip().partition("#")
        page = self.read_page(self._resolve_page(name))
        if not page["ok"]:
            return page
        text = str(page["content"])
        path = str(page["rel_path"])
        if chapter:
            content = read_chapter(text, chapter)
        elif lines:
            content = read_lines(text, lines)
        else:
            generated = path.startswith(tuple(f"wiki/{category}/" for category in GENERATED_CATEGORIES))
            content = read_level(text, level, max_tokens, generated=generated)
        return {"ok": True, "rel_path": path, **content}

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
        if normalized == TODO_FILE:
            text = self.todo_file.read()
            if text is None:
                return {"ok": False, "error": f"{TODO_FILE} not generated yet."}
            return {"ok": True, "rel_path": TODO_FILE, "content": text}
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
        # Markdown would show the frontmatter as a heading.
        content = _FRONTMATTER_RE.sub("", content)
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
