"""Wiki questions answered with the chapters to read instead of whole pages."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from groundcontrol.ir.models import SpecNode
from groundcontrol.services.wiki import WikiService
from groundcontrol.storage.chapters import ChapterSearchIndex
from groundcontrol.storage.repository import SpecRepository

MAX_CHAPTERS = 5
_CANDIDATES = 60
_INDEX_MATCHES = 3
_NEIGHBORS = 5


class WikiQueryService:
    """Ranks chapters by their own text and by how well their page matches the question."""

    def __init__(
        self, repo: SpecRepository, wiki: WikiService, search: Callable[..., dict[str, Any]]
    ) -> None:
        self.repo = repo
        self.wiki = wiki
        self._search = search
        self._chapters = ChapterSearchIndex(repo.cache_dir / "chapters.db")

    def query(
        self, question: str, *, mode: str = "hybrid", limit: int = MAX_CHAPTERS, hops: int = 0
    ) -> dict[str, Any]:
        """Return at most five chapters with their lines, size and gist."""
        entities = self._search(question, mode=mode, limit=10)
        nodes = {node.id: node for node in self.repo.list_nodes()}
        matching = [nodes[item["id"]] for item in entities["items"] if item["id"] in nodes]
        found = self._rank(question, matching)[: max(1, min(limit, MAX_CHAPTERS))]
        return {
            "question": question,
            "index_present": self.wiki.index_path().is_file(),
            "mode": entities["mode"],
            "fallback_reason": entities["fallback_reason"],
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
