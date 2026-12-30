"""Chapters of Markdown pages, with line ranges computed only from the final text."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

# Sections that repeat the graph: readers follow them, but nobody chooses a page for them.
RELATION_TITLES = ("Code Bindings", "Outgoing Relations", "Backlinks (Referenced By)")
CHAPTER_LIST = "**Chapters**"
LONG_PAGE_TOKENS = 1000
_SPLIT_TOKENS = 400
_GIST_LENGTH = 90

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_LISTED_RANGE_RE = re.compile(r"^\s*- L(\d+)-(\d+) ~\d+ tok ")


@dataclass(frozen=True)
class Section:
    """A heading and its text. Lines count from 1 and `end` is included."""

    id: str
    title: str
    level: int
    start: int
    end: int
    tokens: int
    gist: str

    def entry(self) -> str:
        """Describe the section so that a reader can decide whether to open it."""
        return f"L{self.start}-{self.end} ~{self.tokens} tok {self.title}" + (
            f" — {self.gist}" if self.gist else ""
        )


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def slugify(text: str) -> str:
    """Create a deterministic filesystem-safe lowercase slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return cleaned[:64] or "untitled"


def chapter_slug(title: str) -> str:
    """Create the ID of a chapter. It keeps every letter and the whole title, so it stays distinct."""
    return re.sub(r"\W+", "-", title.lower()).strip("-") or "chapter"


def _section_ids(headings: list[tuple[int, str, int]]) -> dict[int, str]:
    """Return the ID of the heading on each line. Chapters take the plain ID before their subsections."""
    ids: dict[int, str] = {}
    used: dict[str, int] = {}
    for _level, title, line in sorted(headings, key=lambda item: (item[0] == 1, item[0], item[2])):
        slug = chapter_slug(title)
        used[slug] = used.get(slug, 0) + 1
        ids[line] = slug if used[slug] == 1 else f"{slug}-{used[slug]}"
    return ids


def shorten(text: str, limit: int) -> str:
    """Cut text at a word boundary."""
    if len(text) <= limit:
        return text
    return f"{text[:limit].rsplit(' ', 1)[0].rstrip(' ,;:-')}…"


def _headings(lines: list[str]) -> list[tuple[int, str, int]]:
    """Return level, title and line number of each heading outside frontmatter and code fences."""
    found: list[tuple[int, str, int]] = []
    fence = ""
    first = lines.index("---", 1) + 1 if lines[:1] == ["---"] and "---" in lines[1:] else 0
    for number, line in enumerate(lines[first:], first + 1):
        if mark := _FENCE_RE.match(line):
            if not fence:
                fence = mark[1]
            elif mark[1].startswith(fence):
                fence = ""
        elif not fence and (heading := _HEADING_RE.match(line)):
            found.append((len(heading[1]), heading[2], number))
    return found


def shift_headings(text: str, top_level: int) -> str:
    """Move all headings down so that the highest one has at least `top_level`."""
    lines = text.splitlines()
    headings = _headings(lines)
    shift = max(0, top_level - min((level for level, _, _ in headings), default=top_level))
    for level, title, number in headings:
        lines[number - 1] = f"{'#' * min(6, level + shift)} {title}"
    return "\n".join(lines)


def _content_end(lines: list[str]) -> int:
    """Return the last line of content, leaving out blank lines and the navigation footer."""
    end = len(lines)
    while end and (lines[end - 1].strip() in ("", "---") or lines[end - 1].startswith("Navigation:")):
        end -= 1
    return end


def _gist(body: list[str]) -> str:
    """Return the subtitle of a section, or the start of its first sentence."""
    text = [line.strip() for line in body if line.strip()]
    if text and text[0].startswith("> "):
        return text[0][2:]
    in_fence = False
    for line in text:
        if _FENCE_RE.match(line):
            in_fence = not in_fence
        if in_fence:
            continue
        plain = _LINK_RE.sub(r"\1", re.sub(r"\*\*|`", "", line.lstrip("-* "))).strip()
        if len(plain) > 15 and not line.startswith(("#", "```", "~~~", "|", ">")):
            return shorten(plain, _GIST_LENGTH)
    return ""


def scan_sections(text: str) -> list[Section]:
    """Return every section of a page. A section contains its subsections."""
    lines = text.splitlines()
    headings = _headings(lines)
    last = _content_end(lines)
    ids = _section_ids(headings)
    sections: list[Section] = []
    for position, (level, title, start) in enumerate(headings):
        following = (line - 1 for other, _, line in headings[position + 1 :] if other <= level)
        end = min(next(following, last), last)
        while end > start and not lines[end - 1].strip():
            end -= 1
        sections.append(
            Section(
                id=ids[start],
                title=_LINK_RE.sub(r"\1", title),
                level=level,
                start=start,
                end=max(start, end),
                tokens=estimate_tokens("\n".join(lines[start - 1 : end])),
                gist=_gist(lines[start:end]),
            )
        )
    return sections


def chapters(text: str, *, generated: bool) -> list[Section]:
    """Return the sections worth choosing from, in order and without overlaps.

    Pages generated from the IR leave out relations and replace a long section by its subsections.
    A short one has no chapters: reading all of it costs less than choosing.
    """
    if generated and estimate_tokens(text) <= _SPLIT_TOKENS:
        return []
    sections = [section for section in scan_sections(text) if section.level > 1]
    chosen: list[Section] = []
    for position, section in enumerate(sections):
        if chosen and section.start <= chosen[-1].end:
            continue
        if generated:
            has_parts = any(part.start <= section.end for part in sections[position + 1 : position + 2])
            if section.title in RELATION_TITLES or (section.tokens > _SPLIT_TOKENS and has_parts):
                continue
        chosen.append(section)
    return chosen


def introduction(text: str, *, has_chapters: bool = True) -> str:
    """Return the title and text before the chapters, without frontmatter and chapter list."""
    lines = text.splitlines()
    headings = _headings(lines)
    title = next((line for level, _, line in headings if level == 1), 1)
    after = _content_end(lines) + 1
    first = next((line for level, _, line in headings if level > 1), after) if has_chapters else after
    return "\n".join(lines[title - 1 : first - 1]).split(CHAPTER_LIST, 1)[0].strip()


def add_chapter_list(text: str, *, generated: bool) -> str:
    """Give a long page its own chapter list, so that its first lines tell which lines to read."""
    listed = chapters(text, generated=generated)
    if estimate_tokens(text) < LONG_PAGE_TOKENS or not listed:
        return text
    lines = text.splitlines()
    position = next(line for level, _, line in _headings(lines) if level > 1) - 1
    # The list has one line per chapter, so its length is known before the ranges are written.
    added = len(listed) + 3
    entries = [f"- {replace(s, start=s.start + added, end=s.end + added).entry()}" for s in listed]
    return "\n".join([*lines[:position], CHAPTER_LIST, "", *entries, "", *lines[position:]]) + "\n"


def own_chapter_list(text: str) -> list[str]:
    """Return the entries that `add_chapter_list` wrote into a page."""
    lines = text.splitlines()
    if CHAPTER_LIST not in lines:
        return []
    first = lines.index(CHAPTER_LIST) + 2
    return lines[first : lines.index("", first)]


def listed_range(line: str) -> tuple[int, int] | None:
    """Read the range of a chapter entry written by `Section.entry`."""
    match = _LISTED_RANGE_RE.match(line)
    return (int(match[1]), int(match[2])) if match else None
