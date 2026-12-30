"""Wiki indexes: what each page contains, how long it is and which lines hold each chapter."""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from groundcontrol.services.wiki_layout import GENERATED_CATEGORIES, WIKI_CATEGORIES, WikiLayout
from groundcontrol.services.wiki_sections import (
    Section,
    chapters,
    estimate_tokens,
    introduction,
    listed_range,
    own_chapter_list,
    shorten,
)
from groundcontrol.storage.chapters import ChapterRow
from groundcontrol.storage.index import STOPWORDS

_TITLES = {
    "guides": "Guides",
    "overviews": "Overviews",
    "entities": "Entities (Domains, Specs, Contracts, Models)",
    "concepts": "Concepts (Invariants, Constraints, Theorems)",
    "comparisons": "Comparisons & Decisions",
    "summaries": "Raw Source Summaries",
}
_SNAPSHOT_RE = re.compile(r"Snapshot: `(\w+)`")
_PAGE_RE = re.compile(r"^- \[.*?\]\((?:\.\./)?([^)#]+\.md)\)")
_TOKEN_RE = re.compile(r"\w+")
_SUMMARY_LENGTH = 140


def page_summary(text: str, fallback_title: str) -> tuple[str, str]:
    """Extract the title and a one-line summary from the frontmatter or the first paragraph."""
    lines = text.splitlines()
    first = 0
    summary = ""
    if lines[:1] == ["---"] and "---" in lines[1:]:
        first = lines.index("---", 1) + 1
        summary = next((ln.split(":", 1)[1].strip() for ln in lines[:first] if ln.startswith("summary:")), "")
    title = ""
    for line in (ln.strip() for ln in lines[first:]):
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        elif line and not summary and not line.startswith((">", "#", "---", "|", "```", "**", "- **", "[Back to")):
            summary = shorten(re.sub(r"\s+", " ", line.lstrip("-* ")), _SUMMARY_LENGTH)
    return title or fallback_title, summary


@dataclass(frozen=True)
class IndexedPage:
    path: str
    title: str
    summary: str
    text: str
    chapters: list[Section]

    def entry(self, prefix: str = "") -> str:
        repeated = self.title.lower().endswith(self.summary.lower())
        size = f" ~{estimate_tokens(self.text)} tok"
        return f"- [{self.title}]({prefix}{self.path}){size}" + ("" if repeated else f" — {self.summary}")


class WikiIndex:
    """Builds, checks and ranks the indexes. Every value comes from the published files."""

    def __init__(self, layout: WikiLayout) -> None:
        self.layout = layout

    def _page(self, file: Path, path: str, *, generated: bool) -> IndexedPage:
        text = file.read_text(encoding="utf-8", errors="replace")
        title, summary = page_summary(text, file.stem.replace("-", " ").title())
        return IndexedPage(path, title, summary, text, chapters(text, generated=generated))

    def pages(self, category: str, stage: Path | None = None) -> list[IndexedPage]:
        """Read the pages of a category, from the stage when they are being published."""
        staged = stage / category if stage else None
        folder = staged if staged and staged.is_dir() else self.layout.wiki_dir() / category
        generated = category in GENERATED_CATEGORIES
        return [
            self._page(file, f"wiki/{category}/{file.name}", generated=generated)
            for file in sorted(folder.glob("*.md"))
        ]

    def documents(self) -> list[IndexedPage]:
        return [self._page(file, file.name, generated=False) for file in self.layout.project_documents()]

    def snapshot(self) -> str | None:
        """Return the snapshot of the last compile."""
        path = self.layout.index_path()
        match = _SNAPSHOT_RE.search(path.read_text(encoding="utf-8")) if path.is_file() else None
        return match[1] if match else None

    def render(
        self,
        project_name: str,
        snapshot: str | None,
        *,
        stage: Path | None = None,
        reviews: Mapping[tuple[str, str], list[str]] | None = None,
    ) -> tuple[dict[str, str], dict[str, int]]:
        """Return the text of each index file and the number of pages in each category."""
        pages = {category: self.pages(category, stage) for category in WIKI_CATEGORIES}
        raw = self.layout.raw_sources()
        files = {
            f"index/{category}.md": "\n".join(
                [
                    f"# {_TITLES[category]}",
                    "",
                    "[Back to Wiki Index](../index.md)",
                    "",
                    *self._entries(pages[category], prefix="../"),
                    "",
                ]
            )
            for category in GENERATED_CATEGORIES
        }
        lines = [
            f"# {project_name} — LLM Wiki Index",
            "",
            f"> Compiled from GroundControl IR | Snapshot: `{snapshot or 'none'}`",
            "> `L16-28 ~128 tok` gives the lines and size of a chapter. Read only those lines of the file, "
            "or run `spec wiki read <page>#<chapter>`. History is in [log.md](log.md).",
            "",
            *self._section(_TITLES["guides"], self._entries(pages["guides"], reviews=reviews)),
            *self._section("Project Documents", self._entries(self.documents())),
            "## Specifications and Reports",
            "",
        ]
        for category in GENERATED_CATEGORIES:
            size = estimate_tokens(files[f"index/{category}.md"])
            lines.append(
                f"- [{_TITLES[category]}](index/{category}.md) ~{size} tok — "
                f"chapters of {len(pages[category])} page(s)"
            )
        lines += [
            "",
            *self._section(_TITLES["summaries"], self._entries(pages["summaries"])),
            *self._section(
                "Raw Sources — Immutable",
                [f"- [{file.name}](raw/{file.name}) _(immutable raw source)_" for file in raw],
            ),
        ]
        files["index.md"] = "\n".join(lines)
        return files, {**{category: len(items) for category, items in pages.items()}, "raw": len(raw)}

    @staticmethod
    def _section(title: str, entries: list[str]) -> list[str]:
        return [f"## {title}", "", *(entries or ["_None yet._"]), ""]

    @staticmethod
    def _entries(
        pages: list[IndexedPage],
        *,
        prefix: str = "",
        reviews: Mapping[tuple[str, str], list[str]] | None = None,
    ) -> list[str]:
        lines: list[str] = []
        for page in pages:
            lines.append(page.entry(prefix))
            for section in page.chapters:
                changed = (reviews or {}).get((Path(page.path).stem, section.id))
                note = f" [review: {', '.join(changed)} changed]" if changed else ""
                lines.append(f"  - {section.entry()}{note}")
        return lines

    def _listed(self) -> Iterator[tuple[Path, str, str]]:
        """Yield each entry of the indexes with its file and the page it belongs to."""
        for file in self.layout.index_files():
            page = ""
            for line in file.read_text(encoding="utf-8").splitlines():
                if match := _PAGE_RE.match(line):
                    page = match[1]
                if line.lstrip().startswith("- "):
                    yield file, page, line

    def wrong_ranges(self) -> list[dict[str, str]]:
        """Return the listed ranges that are not chapters of their page, and the missing ones."""
        listed: dict[tuple[Path, str], set[tuple[int, int]]] = {}
        for file, page, line in self._listed():
            ranges = listed.setdefault((file, page), set())
            if found := listed_range(line):
                ranges.add(found)
        problems: list[dict[str, str]] = []

        def compare(source: str, page: IndexedPage, found: set[tuple[int, int]]) -> None:
            actual = {(section.start, section.end) for section in page.chapters}
            problems.extend(
                {"source": source, "page": page.path, "range": f"L{start}-{end}"}
                for start, end in sorted(found ^ actual)
            )

        published = [page for category in WIKI_CATEGORIES for page in self.pages(category)]
        for page in [*published, *self.documents()]:
            for (file, path), found in listed.items():
                if path == page.path:
                    compare(self.layout.repo.relative_posix(file), page, found)
            if own := own_chapter_list(page.text):
                compare(page.path, page, {item for line in own if (item := listed_range(line))})
        return problems

    def text(self) -> str:
        return "\n".join(file.read_text(encoding="utf-8") for file in self.layout.index_files())

    def chapter_rows(self) -> list[ChapterRow]:
        """Return every chapter for the search index. The introduction of a page counts as one."""
        rows: list[ChapterRow] = []
        published = [page for category in WIKI_CATEGORIES for page in self.pages(category)]
        for page in [*published, *self.documents()]:
            lines = page.text.splitlines()
            intro = introduction(page.text, has_chapters=bool(page.chapters))
            if intro:
                start = page.text[: page.text.index(intro)].count("\n") + 1
                end = start + intro.count("\n")
                rows.append(ChapterRow(page.path, "", page.title, "", start, end, estimate_tokens(intro), page.summary, intro))
            rows.extend(
                ChapterRow(
                    page.path,
                    section.id,
                    page.title,
                    section.title,
                    section.start,
                    section.end,
                    section.tokens,
                    section.gist,
                    "\n".join(lines[section.start : section.end]),
                )
                for section in page.chapters
            )
        return rows

    def rank(self, question: str, *, limit: int = 10) -> list[str]:
        """Rank page entries by the rarity of the matching words, with a boost for titles."""
        words = [word.lower() for word in _TOKEN_RE.findall(question)]
        terms = [word for word in words if len(word) >= 2 and word not in STOPWORDS] or words
        entries: dict[str, tuple[str, set[str], set[str]]] = {}
        for _file, page, line in self._listed():
            if page and line.startswith("- [") and page not in entries and not page.startswith("index/"):
                title = line[3:].split("](", 1)[0]
                entries[page] = (line.replace("](../", "](", 1), _content_words(title), _content_words(line))
        frequency: dict[str, int] = {}
        for _line, _title, content in entries.values():
            for word in content:
                frequency[word] = frequency.get(word, 0) + 1
        scored: list[tuple[float, str]] = []
        for line, title, content in entries.values():
            score = 0.0
            for term in terms:
                in_title = _matches(term, title)
                if in_title or _matches(term, content):
                    rarity = math.log((len(entries) + 1) / (frequency.get(term, 1) + 1)) + 1.0
                    score += rarity * (2.5 if in_title else 1.0)
            if score:
                scored.append((-score, line))
        return [line for _, line in sorted(scored)[:limit]]


def _content_words(text: str) -> set[str]:
    words = (word.lower() for word in _TOKEN_RE.findall(text))
    return {word for word in words if len(word) >= 2 and word not in STOPWORDS}


def _matches(term: str, words: set[str]) -> bool:
    """Match a word exactly, or by its first letters when both are long enough."""
    if term in words:
        return True
    return len(term) >= 4 and any(
        word.startswith(term[:4]) or term.startswith(word[:4]) for word in words if len(word) >= 4
    )
