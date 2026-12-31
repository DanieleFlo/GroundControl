"""Finds the specifications that are close to a new or changed one (S075)."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Any

from groundcontrol.config.project import review as defaults
from groundcontrol.ir.models import EdgeType, NodeStatus, SpecNode
from groundcontrol.ir.spec_schema import SPEC_STRICT_KINDS
from groundcontrol.retrieval.ranking import join_rankings, rank_by_words
from groundcontrol.retrieval.semantic import RAGService
from groundcontrol.retrieval.text_vectors import TextVectors
from groundcontrol.services.config_files import place_of, share_place
from groundcontrol.storage.repository import SpecRepository

LINKS = (EdgeType.parent_of, EdgeType.refines, EdgeType.constrains, EdgeType.depends_on)
_TEXT_FIELDS = ("intent", "requirements", "scenarios", "out_of_scope")


@dataclass(frozen=True)
class Candidate:
    """A specification to compare, which may not be saved yet."""

    title: str
    payload: dict[str, Any]
    id: str | None = None
    linked_ids: frozenset[str] = field(default_factory=frozenset)
    # Files, or sections of TOML and JSON files, as `place_of` names them.
    paths: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class Neighbors:
    """The close specifications with the reasons of each one, in order of importance."""

    reasons: dict[str, list[str]]
    left_out: int = 0
    by_meaning: bool = False
    fallback_reason: str | None = None


def _statements(items: Iterable[Any]) -> Iterable[str]:
    for item in items:
        if isinstance(item, dict):
            yield " ".join(str(value) for key, value in item.items() if key not in ("id", "pattern") and value)
        else:
            yield str(item)


def comparable_text(title: str, payload: dict[str, Any]) -> str:
    """Return the sentences that say what a specification asks for."""
    requirements = _statements(payload.get("requirements") or [])
    scenarios = _statements(payload.get("scenarios") or [])
    return "\n".join([title, str(payload.get("intent") or ""), *requirements, *scenarios])


def specification_text(node: SpecNode) -> dict[str, Any]:
    """Return the fields that say what a specification asks for, and what it leaves out."""
    fields = {name: node.payload[name] for name in _TEXT_FIELDS if node.payload.get(name)}
    return {"title": node.title, **fields}


class NeighborService:
    """Compares one specification with all the active ones."""

    def __init__(self, repo: SpecRepository, rag: RAGService) -> None:
        self.repo = repo
        self.rag = rag

    def candidate(
        self, node: SpecNode, *, linked_ids: Iterable[str] = (), paths: Iterable[str] = ()
    ) -> Candidate:
        """Describe a specification, with the links and files that it is going to have."""
        bound = {place_of(b.path, b.qualified_name) for b in self.repo.list_bindings() if b.spec_id == node.id}
        return Candidate(
            title=node.title,
            payload=node.payload,
            id=node.id,
            linked_ids=frozenset(linked_ids),
            paths=frozenset(bound.union(paths)),
        )

    def _specifications(self) -> dict[str, SpecNode]:
        return {
            node.id: node
            for node in sorted(self.repo.list_nodes(), key=lambda node: node.id)
            if node.kind in SPEC_STRICT_KINDS and node.status == NodeStatus.active
        }

    def _vectors(self) -> TextVectors:
        return self.rag.text_vectors(self.repo.cache_dir / "spec_vectors.db", alike=True)

    def update_vectors(self) -> None:
        """Embed the specifications that changed since the last comparison."""
        self._vectors().update([comparable_text(n.title, n.payload) for n in self._specifications().values()])

    def related(self, spec_id: str, distance: int) -> dict[str, int]:
        """Return the specifications some links away from one, with the number of links."""
        known, near = self._specifications(), {spec_id: 0}
        edges = [e for e in self.repo.list_edges() if e.type in LINKS]
        for step in range(1, distance + 1):
            for edge in edges:
                for one, other in ((edge.source, edge.target), (edge.target, edge.source)):
                    if near.get(one) == step - 1 and other in known:
                        near.setdefault(other, step)
        return {sid: step for sid, step in near.items() if step}

    def _linked(self, candidate: Candidate) -> dict[str, str]:
        found = {target: "linked" for target in sorted(candidate.linked_ids)}
        for edge in self.repo.list_edges():
            if edge.type in LINKS and candidate.id in (edge.source, edge.target):
                other = edge.target if edge.source == candidate.id else edge.source
                found[other] = f"linked by {edge.type.value}"
        return found

    def _sharing_code(self, candidate: Candidate) -> dict[str, str]:
        found: dict[str, str] = {}
        for binding in sorted(self.repo.list_bindings(), key=lambda binding: binding.path):
            place = place_of(binding.path, binding.qualified_name)
            if any(share_place(place, path) for path in candidate.paths):
                what = "section" if "#" in place else "file"
                found.setdefault(binding.spec_id, f"bound to the same {what}, {place}")
        return found

    def find(self, candidate: Candidate, *, by_meaning: bool = True, limit: int | None = None) -> Neighbors:
        """Return the specifications close to a candidate: links, shared files, then similar texts."""
        limit = defaults.TEXT_MATCHES if limit is None else limit
        others = {sid: node for sid, node in self._specifications().items() if sid != candidate.id}
        reasons: dict[str, list[str]] = {}
        for source in (self._linked(candidate), self._sharing_code(candidate)):
            for sid, reason in source.items():
                if sid in others:
                    reasons.setdefault(sid, []).append(reason)

        ids = list(others)
        texts = [comparable_text(node.title, node.payload) for node in others.values()]
        query = comparable_text(candidate.title, candidate.payload)
        rankings = [rank_by_words(query, texts)]
        used, fallback = False, None
        if by_meaning and texts:
            try:
                ranking, late = self._vectors().rank(query, texts, limit=len(texts))
                fallback = late or None
                if not late:  # A partial ranking would favor the texts that are ready.
                    rankings.append(ranking)
                    used = True
            except Exception as exc:  # Each provider has its own errors, and BM25 still works.
                fallback = str(exc)
        order = join_rankings(rankings)
        for position in order[:limit]:
            reasons.setdefault(ids[position], []).append("similar text")
        return Neighbors(reasons, max(0, len(order) - limit), used, fallback)

    def describe(self, neighbors: Neighbors, *, brief: Collection[str] = ()) -> dict[str, Any]:
        """Return the neighbors with their full text, or only the title of those that are in `brief`."""
        nodes = self._specifications()
        return {
            "neighbors": [
                {
                    "id": sid,
                    "why": reasons,
                    **(
                        {"title": nodes[sid].title, "full_text": f"spec get {sid}"}
                        if sid in brief
                        else specification_text(nodes[sid])
                    ),
                }
                for sid, reasons in neighbors.reasons.items()
            ],
            "text_matches_left_out": neighbors.left_out,
            "semantic_used": neighbors.by_meaning,
            "fallback_reason": neighbors.fallback_reason,
        }
