"""Progressive reading of wiki pages: summary, chapter list, whole page, one chapter or some lines."""

from __future__ import annotations

import re
from typing import Any

from groundcontrol.services.wiki_sections import (
    Section,
    chapters,
    estimate_tokens,
    introduction,
    scan_sections,
)

LEVELS = ("summary", "outline", "full")
_LINES_RE = re.compile(r"^L?(\d+)-L?(\d+)$")


def _within(text: str, budget: int) -> str:
    return text if len(text) <= budget else text[: budget - 4].rstrip() + "\n..."


def _with_list(summary: str, listed: list[Section], budget: int) -> str:
    """Append as many whole chapter entries as the budget allows."""
    text = summary
    for number, section in enumerate(listed):
        line = f"\n- {section.entry()}"
        if len(text) + len(line) > budget - 4:
            return f"{text}\n..." if number else _within(summary, budget)
        text += line
    return text


def read_level(text: str, level: str, max_tokens: int, *, generated: bool) -> dict[str, Any]:
    """Return a page at one level. A page over the budget becomes its chapter list, never cut text."""
    if level not in LEVELS:
        raise ValueError(f"Invalid level '{level}'. Expected {'|'.join(LEVELS)}.")
    budget = max(40, max_tokens * 4)
    listed = chapters(text, generated=generated)
    title, _, rest = introduction(text).partition("\n")
    summary = f"{title}\n\n{rest.strip().split('\n\n', 1)[0]}".strip()
    outline = _with_list(summary, listed, budget)
    if len(outline) > len(text):
        outline = _within(text, budget)
    whole = len(text) <= budget
    if level == "full":
        content = text if whole else (outline if listed else _within(text, budget))
    else:
        content = outline if level == "outline" else _within(summary, min(budget, len(outline)))
    return {
        "level": level,
        "max_tokens": max_tokens,
        "estimated_tokens": estimate_tokens(content),
        "truncated": level == "full" and not whole,
        "content": content,
    }


def read_chapter(text: str, chapter_id: str) -> dict[str, Any]:
    """Return one section by its ID, or by a part of it that no other ID has."""
    sections = scan_sections(text)
    matches = [item for item in sections if item.id == chapter_id] or [
        item for item in sections if chapter_id in item.id
    ]
    if len(matches) != 1:
        problem = "Ambiguous" if matches else "Unknown"
        raise ValueError(f"{problem} chapter '{chapter_id}'. Use `--level outline` to list the chapters.")
    section = matches[0]
    return _slice(text, section.start, section.end)


def read_lines(text: str, lines: str) -> dict[str, Any]:
    """Return an inclusive range such as `16-28`."""
    match = _LINES_RE.match(lines.strip())
    start, end = (int(match[1]), int(match[2])) if match else (0, 0)
    total = len(text.splitlines())
    if not 1 <= start <= end or start > total:
        raise ValueError(f"Invalid lines '{lines}'. Expected START-END within 1-{total}.")
    return _slice(text, start, min(end, total))


def _slice(text: str, start: int, end: int) -> dict[str, Any]:
    content = "\n".join(text.splitlines()[start - 1 : end])
    return {"lines": f"{start}-{end}", "estimated_tokens": estimate_tokens(content), "content": content}
