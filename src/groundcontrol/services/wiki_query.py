"""Wiki questions answered with the chapters to read instead of whole pages."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from groundcontrol.ir.models import SpecNode
from groundcontrol.retrieval.semantic import RAGService
from groundcontrol.retrieval.text_vectors import TextVectors
from groundcontrol.services.wiki import WikiService
from groundcontrol.storage.chapters import ChapterRow, ChapterSearchIndex
from groundcontrol.storage.repository import SpecRepository

MAX_CHAPTERS = 5
_CANDIDATES = 60
_INDEX_MATCHES = 3
_NEIGHBORS = 5
_RRF_K = 60
_EMBEDDED_CHARACTERS = 1200


def _chapter_text(row: ChapterRow) -> str:
    """Return the start of a chapter with its titles, which is enough to compare its subject."""
    return f"{row.page_title}. {row.title}\n{row.gist}\n{row.body[:_EMBEDDED_CHARACTERS]}"


def _chapter_fields(row: ChapterRow) -> dict[str, Any]:
    fields = row._asdict()
    del fields["body"]
    return {**fields, "first": fields.pop("start"), "last": fields.pop("end")}


class WikiQueryService:
    """Ranks chapters by their own text and by how well their page matches the question."""

    def __init__(
        self,
        repo: SpecRepository,
        wiki: WikiService,
        search: Callable[..., dict[str, Any]],
        rag: RAGService,
    ) -> None:
        self.repo = repo
        self.wiki = wiki
        self.rag = rag
        self._search = search
        self._chapters = ChapterSearchIndex(repo.cache_dir / "chapters.db")

    def query(
        self, question: str, *, mode: str = "hybrid", limit: int = MAX_CHAPTERS, hops: int = 0
    ) -> dict[str, Any]:
        """Return at most five chapters with their lines, size and gist."""
        entities = self._search(question, mode=mode, limit=10)
        nodes = {node.id: node for node in self.repo.list_nodes()}
        matching = [nodes[item["id"]] for item in entities["items"] if item["id"] in nodes]
        chapters = self._rank(question, matching)
        reason = entities["fallback_reason"]
        if entities["semantic_used"]:
            try:
                chapters, late = self._with_meaning(question, chapters)
                reason = reason or late or None
            except Exception as exc:  # Each provider has its own errors, and BM25 still works.
                reason = str(exc)
        found = chapters[: max(1, min(limit, MAX_CHAPTERS))]
        return {
            "question": question,
            "index_present": self.wiki.index_path().is_file(),
            "mode": entities["mode"],
            "fallback_reason": reason,
            "count": len(found),
            "chapters": [self._result(chapter) for chapter in found],
            "index_matches": self.wiki.index.rank(question, limit=_INDEX_MATCHES),
            "graph_neighbors": self._neighbors([node.id for node in matching[:5]], nodes, hops),
        }

    def _version(self) -> str:
        """Identify the state of the wiki files, so that the chapter index follows every change."""
        digest = hashlib.sha256()
        for path in [*sorted(self.wiki.wiki_dir().rglob("*.md")), *self.wiki.project_documents()]:
            stat = path.stat()
            digest.update(f"{path.name}:{stat.st_mtime_ns}:{stat.st_size};".encode())
        return digest.hexdigest()

    def _rank(self, question: str, matching: list[SpecNode]) -> list[dict[str, Any]]:
        boosts = {
            f"wiki/{self.wiki.page_of_node(node)}": 1 / position for position, node in enumerate(matching, 1)
        }
        scored = self._chapters.search(
            question, self._version(), self.wiki.index.chapter_rows, limit=_CANDIDATES
        )
        ranked = sorted(scored, key=lambda item: -item[0] * (1 + boosts.get(item[1]["page"], 0)))
        return [chapter for _score, chapter in ranked]

    def _vectors(self) -> TextVectors:
        return self.rag.text_vectors(self.repo.cache_dir / "chapter_vectors.db")

    def _chapter_rows(self) -> list[ChapterRow]:
        return self._chapters.rows(self._version(), self.wiki.index.chapter_rows)

    def update_vectors(self) -> None:
        """Embed the chapters that changed since the last question."""
        self._vectors().update([_chapter_text(row) for row in self._chapter_rows()])

    def _with_meaning(
        self, question: str, by_words: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], str]:
        """Combine the ranking by words with the ranking by meaning, both with the same weight."""
        rows = self._chapter_rows()
        order, late = self._vectors().rank(question, [_chapter_text(row) for row in rows], limit=_CANDIDATES)
        by_meaning = [_chapter_fields(rows[position]) for position in order]
        scores: dict[tuple[str, int], float] = {}
        chapters: dict[tuple[str, int], dict[str, Any]] = {}
        for ranking in (by_words, by_meaning):
            for rank, chapter in enumerate(ranking, 1):
                key = (chapter["page"], int(chapter["first"]))
                chapters.setdefault(key, chapter)
                scores[key] = scores.get(key, 0) + 1 / (_RRF_K + rank)
        return [chapters[key] for key in sorted(scores, key=lambda key: -scores[key])], late

    @staticmethod
    def _result(chapter: dict[str, Any]) -> dict[str, Any]:
        """Describe a chapter so that it can be read by name or by lines."""
        name = f"{chapter['page']}#{chapter['chapter']}" if chapter["chapter"] else chapter["page"]
        return {
            "read": name,
            "lines": f"{chapter['first']}-{chapter['last']}",
            "tokens": chapter["tokens"],
            "title": chapter["title"] or chapter["page_title"],
            "gist": chapter["gist"],
        }

    def _neighbors(
        self, seeds: list[str], nodes: dict[str, SpecNode], hops: int
    ) -> list[dict[str, str]]:
        """Return the nodes related to the matching ones, nearest first."""
        neighbors: list[dict[str, str]] = []
        seen = set(seeds)
        frontier = seeds
        edges = self.repo.list_edges() if hops > 0 else []
        for _ in range(hops):
            following: list[str] = []
            for node_id in frontier:
                for edge in edges:
                    if node_id not in (edge.source, edge.target):
                        continue
                    other = edge.target if edge.source == node_id else edge.source
                    if other in seen or other not in nodes:
                        continue
                    seen.add(other)
                    following.append(other)
                    neighbors.append(
                        {
                            "id": other,
                            "title": nodes[other].title,
                            "kind": nodes[other].kind.value,
                            "via_edge": edge.type.value,
                            "from_id": node_id,
                        }
                    )
            frontier = following
        return neighbors[:_NEIGHBORS]
