"""Chapters written by agents. Agents give a title and a text; files, order and ranges are derived."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from pydantic import ValidationError

from groundcontrol.ir.wiki import Chapter, Guide
from groundcontrol.services.wiki_sections import chapter_slug, shift_headings, slugify
from groundcontrol.storage.repository import SpecRepository

_CHAPTER_LEVEL = 2


class ChapterService:
    """Stores guides under `.spec/wiki/` and publishes them after every change."""

    def __init__(self, repo: SpecRepository, publish: Callable[[str, str], dict[str, Any]]) -> None:
        self.repo = repo
        self._publish = publish

    def write(
        self,
        page: str,
        title: str,
        body: str,
        *,
        subtitle: str = "",
        about: Iterable[str] = (),
        after: str | None = None,
        page_summary: str | None = None,
    ) -> dict[str, Any]:
        """Add a chapter, or replace the chapter that has the same title."""
        with self.repo.exclusive():
            guide = self._guide(page) or self._new_guide(page)
            chapter_id = chapter_slug(title)
            position = self._position(guide, chapter_id)
            updated = position is not None
            try:
                chapter = Chapter(
                    id=chapter_id,
                    title=title,
                    subtitle=subtitle,
                    body=shift_headings(body.strip(), _CHAPTER_LEVEL + 1),
                    about=self._revisions(about),
                )
                guide = Guide.model_validate(
                    {**guide.model_dump(), "summary": guide.summary if page_summary is None else page_summary}
                )
            except ValidationError as exc:
                field = str(exc.errors()[0]["loc"][0])
                raise ValueError(f"Invalid {field}: titles and texts are required, titles and subtitles are one line.") from exc
            if position is not None:
                guide.chapters[position] = chapter
            else:
                guide.chapters.append(chapter)
            if after is not None:
                self._place(guide, chapter_id, after)
            return self._save(guide, chapter, "Updated" if updated else "Added")

    def move(self, page: str, chapter_id: str, *, after: str) -> dict[str, Any]:
        """Put a chapter after another one, or first when `after` is empty."""
        with self.repo.exclusive():
            guide, chapter = self._find(page, chapter_id)
            self._place(guide, chapter_id, after)
            return self._save(guide, chapter, "Moved")

    def remove(self, page: str, chapter_id: str) -> dict[str, Any]:
        """Remove a chapter, and the page with its last chapter."""
        with self.repo.exclusive():
            guide, chapter = self._find(page, chapter_id)
            guide.chapters.remove(chapter)
            return self._save(guide, chapter, "Removed")

    def _guide(self, page: str) -> Guide | None:
        return self.repo.get_guide(slugify(page))

    @staticmethod
    def _new_guide(page: str) -> Guide:
        if not page.strip():
            raise ValueError("Invalid page: a name is required.")
        name = page.strip()
        return Guide(id=slugify(name), title=name[:1].upper() + name[1:].replace("-", " "))

    def _find(self, page: str, chapter_id: str) -> tuple[Guide, Chapter]:
        guide = self._guide(page)
        position = self._position(guide, chapter_id) if guide else None
        if guide is None or position is None:
            raise ValueError(f"Unknown chapter '{chapter_id}' in guide '{page}'.")
        return guide, guide.chapters[position]

    @staticmethod
    def _position(guide: Guide, chapter_id: str) -> int | None:
        ids = [chapter.id for chapter in guide.chapters]
        return ids.index(chapter_id) if chapter_id in ids else None

    def _place(self, guide: Guide, chapter_id: str, after: str) -> None:
        current = self._position(guide, chapter_id)
        target = self._position(guide, after) if after else -1
        if current is None or target is None or after == chapter_id:
            raise ValueError(f"Unknown chapter '{after}' to place '{chapter_id}' after.")
        chapter = guide.chapters.pop(current)
        guide.chapters.insert(target + (current > target), chapter)

    def _revisions(self, spec_ids: Iterable[str]) -> dict[str, int]:
        revisions: dict[str, int] = {}
        for spec_id in spec_ids:
            node = self.repo.get_node(spec_id)
            if node is None:
                raise ValueError(f"Unknown specification '{spec_id}'.")
            revisions[spec_id] = node.revision
        return revisions

    def _save(self, guide: Guide, chapter: Chapter, action: str) -> dict[str, Any]:
        """Store the guide and publish it. A failed publication restores the previous guide."""
        previous = self.repo.get_guide(guide.id)
        self._store(guide)
        try:
            published = self._publish(guide.id, f"{action} chapter: {guide.title} — {chapter.title}")
        except OSError:
            self._store(previous or guide.model_copy(update={"chapters": []}))
            raise
        return {"action": action.lower(), "page": guide.id, "chapter": chapter.id, **published}

    def _store(self, guide: Guide) -> None:
        if guide.chapters:
            self.repo.save_guide(guide)
        else:
            self.repo.delete_guide(guide.id)


def outdated_chapters(repo: SpecRepository) -> dict[tuple[str, str], list[str]]:
    """Return the chapters about specifications that were revised or removed since they were written."""
    guides = repo.list_guides()
    if not guides:
        return {}
    revisions = {node.id: node.revision for node in repo.list_nodes()}
    return {
        (guide.id, chapter.id): changed
        for guide in guides
        for chapter in guide.chapters
        if (changed := [key for key, revision in chapter.about.items() if revisions.get(key) != revision])
    }
